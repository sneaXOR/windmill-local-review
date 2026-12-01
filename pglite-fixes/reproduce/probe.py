"""Observe one flow-create request with the same Windmill binary and payload."""
import json
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import threading
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import UUID

BASE = "http://127.0.0.1:18000"
SPACE = "/api/w/admins"
CREATE = f"{SPACE}/flows/create?skip_ci_tests=true"


def request(path, *, data=None, token=None, timeout=10):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = json.dumps(data).encode() if data is not None else None
    try:
        with urlopen(Request(BASE + path, data=body, headers=headers), timeout=timeout) as response:
            return response.status, response.read().decode().strip()
    except HTTPError as error:
        return error.code, error.read().decode().strip()


def wait_for_api(process):
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Windmill exited with code {process.returncode}")
        try:
            status, version = request("/api/version", timeout=1)
            if status == 200:
                return version
        except OSError:
            pass
        time.sleep(0.5)
    raise RuntimeError("Windmill did not become ready within 120 seconds")


def prepare_python():
    asset = Path(__file__).resolve().parent / ".local/python-3.13.18.tar.gz"
    with asset.open("rb") as stream:
        sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
    if sha256 != "f2d2199eb25880e07863b391cf7124e7ffa1338b0d65600dfcec117c4223a7fb":
        raise RuntimeError("Unexpected Python runtime asset")
    cache = Path(os.environ["WINDMILL_DIR"]) / "cache/py_runtime/cpython-3.13.18-linux-x86_64-gnu"
    cache.mkdir()
    with tarfile.open(asset) as archive:
        archive.extractall(cache.parent, filter="data")
    cache.rmdir()
    cache.with_name("python").rename(cache)


def parent(token, payload, output):
    endpoint = f"{SPACE}/jobs/run/preview_flow"
    code, body = request(endpoint, data=payload, token=token, timeout=40)
    output.update({"request": f"POST {endpoint}", "status": code, "body": body})
    if code != 201:
        raise RuntimeError(f"Parent preview submission returned HTTP {code}")
    job_id = str(UUID(body))
    deadline = time.monotonic() + 50
    while time.monotonic() < deadline:
        code, body = request(f"{SPACE}/jobs_u/completed/get/{job_id}", token=token)
        if code == 200:
            job = json.loads(body)
            output.update({"success": job["success"], "result": job["result"]})
            if not job["success"] or job["result"] != 7:
                raise RuntimeError("Expected the named child to return 7")
            return
        if code != 404:
            raise RuntimeError(f"Parent job lookup returned HTTP {code}")
        time.sleep(0.5)
    raise RuntimeError("Parent preview did not finish in 50 seconds")


def observe_transactions(stop, observations):
    query = """select coalesce(json_agg(a), '[]') from (
      select pid, application_name, state, wait_event_type, wait_event, query
      from pg_stat_activity where datname = current_database()
        and backend_type = 'client backend' and pid != pg_backend_pid()
      order by pid) a"""
    timepoints = (2, 7, 20)
    delays = (timepoints[0], *(later - earlier for earlier, later in zip(timepoints, timepoints[1:])))
    start = time.monotonic()
    for delay in delays:
        if stop.wait(delay):
            return
        completed = subprocess.run(
            [os.environ["PROBE_PSQL"], "-X", "-A", "-t", "-d", "windmill", "-c", query],
            text=True, capture_output=True, check=True, timeout=4,
        )
        observations.append({"seconds": round(time.monotonic() - start, 3),
                             "clients": json.loads(completed.stdout)})


def main():
    binary, payload_path, destination = map(Path, sys.argv[1:])
    started = time.monotonic()
    observation = {"backend": os.environ["PROBE_LABEL"],
                   "database_connections": int(os.environ["DATABASE_CONNECTIONS"])}
    log = Path("windmill.log")
    prepare_python()
    with log.open("w") as stream:
        server = subprocess.Popen([binary], stdout=stream, stderr=subprocess.STDOUT)
        try:
            version = wait_for_api(server)
            observation["server"] = version
            observation["ready_seconds"] = round(time.monotonic() - started, 3)
            if version != "CE v1.893.0-4-gc3b145b":
                raise RuntimeError(f"Unexpected release: {version}")
            status, token = request("/api/auth/login", data={"email": "admin@windmill.dev", "password": "changeme"})
            if status != 200:
                raise RuntimeError(f"Local login returned HTTP {status}")
            payload = json.loads(payload_path.read_text())
            payload["value"]["debounce_key"] = "startup-final-nondefault"
            started = time.monotonic()
            if observation["backend"] == "native-1-observe":
                observation["pg_stat_activity"] = []
                stop = threading.Event()
                observer = threading.Thread(
                    target=observe_transactions, args=(stop, observation["pg_stat_activity"])
                )
                observer.start()
                try:
                    status, body = request(CREATE, data=payload, token=token, timeout=42)
                finally:
                    stop.set()
                    observer.join()
            else:
                status, body = request(CREATE, data=payload, token=token, timeout=42)
            observation["create"] = {
                "request": f"POST {CREATE}", "status": status, "body": body,
                "seconds": round(time.monotonic() - started, 3),
            }
            print(json.dumps({"backend": observation["backend"], **observation["create"]}), flush=True)
            if status in (200, 201):
                observation["parent"] = {}
                parent(token, json.loads(payload_path.with_name("parent-preview.json").read_text()),
                       observation["parent"])
        except Exception as error:
            observation["driver_error"] = f"{type(error).__name__}: {error}"
        finally:
            server.terminate()
            try:
                server.wait(timeout=8)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
            query = """SELECT json_build_object('settings', (SELECT coalesce(json_agg(t), '[]') FROM (SELECT r.hash, d.debounce_key FROM runnable_settings r JOIN debouncing_settings d ON r.debouncing_settings=d.hash WHERE d.debounce_key='startup-final-nondefault') t), 'migrations', (SELECT coalesce(json_agg(name), '[]') FROM windmill_migrations))"""
            try:
                sql = subprocess.run([os.environ["PROBE_PSQL"], "-XAt", os.environ["DATABASE_URL"], "-c", query], text=True, capture_output=True, timeout=15, check=True)
                observation["persisted"] = json.loads(sql.stdout)
                if not observation["persisted"]["settings"]:
                    observation["driver_error"] = "Nondefault runnable settings were not persisted"
            except Exception as error:
                observation["driver_error"] = f"SQL validation: {error}"
            if "driver_error" not in observation:
                restarted = time.monotonic()
                with Path("restart.log").open("w") as restart_log:
                    second = subprocess.Popen([binary], stdout=restart_log, stderr=subprocess.STDOUT)
                    try:
                        observation["restart"] = {"server": wait_for_api(second), "ready_seconds": round(time.monotonic() - restarted, 3)}
                    except Exception as error:
                        observation["driver_error"] = f"Restart: {error}"
                    finally:
                        second.terminate()
                        try:
                            second.wait(timeout=8)
                        except subprocess.TimeoutExpired:
                            second.kill()
                            second.wait()
                destination.with_suffix(".restart.log").write_text(re.sub(r"postgres(?:ql)?://[^\s]+", "<disposable database URL>", Path("restart.log").read_text()))
            relevant = []
            if True:
                sanitized = re.sub(r"postgres(?:ql)?://[^\s]+", "<disposable database URL>", log.read_text())
                destination.with_suffix(".startup.log").write_text(sanitized)
            for line in log.read_text().splitlines():
                line = re.sub(r"\x1b\[[0-9;]*m", "", line)
                if line.startswith("PostgreSQL version: "):
                    observation["database"] = line.split(": ", 1)[1]
                    relevant.append(line)
                elif "/flows/create?" in line and ("pool timed out" in line or "response latency" in line):
                    relevant.append(line.split(" traceId=", 1)[0])
            destination.with_suffix(".log").write_text("\n".join(relevant) + "\n")
            destination.write_text(json.dumps(observation, indent=2) + "\n")
    return int("driver_error" in observation)


if __name__ == "__main__":
    sys.exit(main())
