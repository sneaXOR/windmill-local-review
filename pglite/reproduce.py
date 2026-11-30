"""Authenticate to the fresh local database and test named-child registration."""

import json
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen


BASE = "http://127.0.0.1:18000"
CREATE = "/api/w/admins/flows/create?skip_ci_tests=true"
EXPECTED = "SqlErr: pool timed out while waiting for an open connection @mod.rs:119:21"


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


def main():
    binary, payload_path = sys.argv[1:]
    log = Path("windmill.log")
    with log.open("w") as stream:
        server = subprocess.Popen([binary], stdout=stream, stderr=subprocess.STDOUT)
        try:
            version = wait_for_api(server)
            if version != "CE v1.890.0":
                raise RuntimeError(f"Unexpected Windmill release: {version}")
            status, token = request(
                "/api/auth/login",
                data={"email": "admin@windmill.dev", "password": "changeme"},
            )
            if status != 200:
                raise RuntimeError(f"Local login returned {status}")

            payload = json.loads(Path(payload_path).read_text())
            started = time.monotonic()
            status, body = request(CREATE, data=payload, token=token, timeout=40)
            elapsed = round(time.monotonic() - started, 3)
            database = next(line for line in log.read_text().splitlines()
                            if line.startswith("PostgreSQL version: "))
            result = {
                "server": version,
                "database": database.split(": ", 1)[1],
                "database_connections": int(os.environ["DATABASE_CONNECTIONS"]),
                "request": f"POST {CREATE}",
                "status": status,
                "body": body,
                "seconds": elapsed,
            }
            print(json.dumps(result, indent=2), flush=True)
            return 0 if status == 400 and body == EXPECTED else 1
        except Exception:
            for line in log.read_text().splitlines():
                if line.startswith("PostgreSQL version: "):
                    print(line, file=sys.stderr)
                    break
            raise
        finally:
            server.terminate()
            try:
                server.wait(timeout=8)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


if __name__ == "__main__":
    sys.exit(main())
