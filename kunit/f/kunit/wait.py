def main(vm_name, suite, unit, cursor, timeout, poll_interval, stream_logs):
    assert unit == "kunit@" + suite + ".service" and cursor == "fixture-cursor:" + suite
    ktap = f"KTAP version 1\n1..1\n    KTAP version 1\n    # Subtest: {suite}\n    1..1\n    ok 1 smoke_{suite}\nok 1 {suite}\n"
    return {"ktap": ktap, "result": "done", "exec_status": "", "crashed": False,
            "timed_out": False, "runtime": 0.125, "started_realtime_ms": 1_000,
            "ended_realtime_ms": 1_125}
