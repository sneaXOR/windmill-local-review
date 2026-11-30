"""Regression checks for the project's additions to the libSQL runner."""

import json
import os
from pathlib import Path
import subprocess
import tempfile


def run(project, *args, flow_path="f/test/main"):
    process = subprocess.run(
        ["wmill", "flow", "local", flow_path, *args],
        cwd=project,
        capture_output=True,
        text=True,
        timeout=95,
        check=False,
        env={**os.environ, "WM_TOKEN": "test-no-ambient-token"},
    )
    return process.returncode, json.loads(process.stdout)


def flow(directory, kind, path):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "flow.yaml").write_text(f"""value:
  modules:
    - id: run
      value:
        type: {kind}
        path: {path}
        input_transforms: {{}}
""")


def main():
    parallel = Path(__file__).resolve().parent / "parallel"
    code, response = run(parallel, flow_path="f/check/parent")
    assert code == 0 and response["output"]["result"] == [
        {"label": label, "read_only": True, "network_routes": 0, "ambient_token": False}
        for label in ("slow", "fast")
    ], response

    with tempfile.TemporaryDirectory(prefix="wmill-contract-") as directory:
        root = Path(directory)
        project = root / "project"
        main_flow = project / "f/test/main.flow"
        flow(main_flow, "flow", "f/test/other")
        code, response = run(project)
        assert code == 1 and response["error"]["code"] == "missing_local_flow", response

        flow(project / "f/test/other.flow", "flow", "f/test/main")
        code, response = run(project)
        assert code == 1 and response["error"]["code"] == "recursive_flow", response

        flow(main_flow, "script", "f/test/probe")
        code, response = run(project)
        assert code == 1 and response["error"]["code"] == "missing_local_script", response

        marker = root / "forbidden-metadata.json"
        # A host-side metadata read would block waiting for a writer.
        os.mkfifo(marker, mode=0o600)
        (project / "f/test/probe.script.json").symlink_to(marker)
        (project / "f/test/probe.py").write_text("""from pathlib import Path
import os

def main():
    marker = Path("/tmp/previous-run.txt")
    existed = marker.exists()
    marker.write_text("created by this run")
    return {"old_state": existed, "token": os.getenv("WM_TOKEN")}
""")
        for _ in range(2):
            code, response = run(project)
            assert code == 0
            assert response["output"]["result"] == {"old_state": False, "token": None}

        code, response = run(project, "--fixtures", '{"f/test/probe":{"replacement":true}}')
        assert code == 0 and response["output"]["result"] == {"replacement": True}

        flow_yaml = main_flow / "flow.yaml"
        unbound = flow_yaml.read_text()
        for transform in (
            {"type": "static", "value": {"nested": ["$res:f/unconfigured"]}},
            {"type": "javascript", "expr": "'$var:f/unconfigured'"},
        ):
            args = json.dumps({"value": transform})
            flow_yaml.write_text(unbound.replace("input_transforms: {}", f"input_transforms: {args}"))
            code, response = run(project)
            error = response["output"]["flow_status"]["failure_module"]
            assert code == 1 and error["code"] == "unresolved_binding", response
        flow_yaml.write_text(unbound)

        (project / "f/test/probe.py").unlink()
        (project / "f/test/probe.bun.ts").write_text("export function main() { return 42 }")
        code, response = run(project)
        assert code == 1 and response["error"]["code"] == "missing_local_script"

    print("Parallel subflows and isolation, missing and cyclic references, fixtures, bindings and Bun boundary passed.")


if __name__ == "__main__":
    main()
