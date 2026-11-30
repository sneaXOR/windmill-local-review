def main(vm_name):
    suites = ["rust_rxarray", "rust_doctests_kernel"]
    return {"kernel_version": "6.12.fixture", "runnable": suites, "suites": suites}
