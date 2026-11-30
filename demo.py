"""Replay the coding agent's KUnit task on a disposable project copy."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def replace(path, before, after):
    text = path.read_text(encoding="utf-8")
    assert text.count(before) == 1, path
    path.write_text(text.replace(before, after), encoding="utf-8")


def run(project):
    result = subprocess.run(
        ["wmill", "flow", "local", "f/kunit/run", "--data", "@input.json"],
        cwd=project,
        capture_output=True,
        text=True,
        timeout=95,
        env={**os.environ, "WM_TOKEN": "dummy-host-token"},
    )
    try:
        response = json.loads(result.stdout)
    except ValueError:
        raise RuntimeError(f"Expected JSON from wmill.\n{result.stderr}") from None
    return result.returncode, response


with tempfile.TemporaryDirectory(prefix="windmill-kunit-") as directory:
    project = Path(directory) / "project"
    shutil.copytree(Path(__file__).resolve().parent / "kunit", project)

    replace(project / "f/kunit/report.py", '            "guest": vm_name or "?",',
            '            "guest": vm_name or "?",\n            "suite_count": len(suites),')
    code, failed = run(project)
    assert code == 1 and not failed["ok"], failed
    errors = failed["output"]["flow_status"]["handled_errors"]
    assert [error["step_path"] for error in errors] == [
        ["suites", "iteration:0", "collect"],
        ["suites", "iteration:1", "collect"],
    ]
    for error in errors:
        detail = error["details"]["error"]
        assert detail["name"] == "AttributeError", detail
        print("/".join(error["step_path"]), detail["message"], flush=True)

    replace(project / "f/kunit/run.flow/flow.yaml", "expr: results.wait\n", "expr: results.wait.ktap\n")
    code, passed = run(project)
    assert code == 0 and passed["ok"], passed
    info, suites, cases = passed["output"]["result"]["render_all"]
    assert info[0]["suite_count"] == 2
    assert len(suites) == len(cases) == 2
    assert all(suite["passed"] == 1 and suite["failed"] == 0 for suite in suites)
    print("suite_count=2, both suites passed")
