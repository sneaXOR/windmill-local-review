def main(vm_name, suite, runnable):
    assert runnable
    return {"cursor": "fixture-cursor:" + suite, "unit": "kunit@" + suite + ".service"}
