# Local preview alpha

Run a checked-out flow with source files, fixtures and nested error paths in one CLI response. The executable reuses the libSQL queue and worker from [#7662](https://github.com/windmill-labs/windmill/pull/7662) and Windmill's flow types. Each run uses temporary state. The CLI resolves local Python scripts and subflows, evaluates input transforms and runs supported loops and branches.

## Run the demo

From the repository root on Linux x86-64:

```sh
docker build -t windmill-local-preview .
docker run --rm --network none --user 1000:1000 --cap-drop ALL \
  --security-opt seccomp=unconfined --mount "type=bind,source=$PWD,target=/review,readonly" \
  windmill-local-preview sh -c 'python3 /review/demo.py && python3 /review/test_local.py'
```

Docker's seccomp option allows Bubblewrap's user namespace creation. The replay runs as a non-root user with no external network and a read-only mount. The build downloads packages and compiles from Windmill commit [`ca1cb13`](https://github.com/windmill-labs/windmill/commit/ca1cb13ad9c349413bd8cff26ebe694595f1f0cf). The logs record the [locked build](../evidence/final-build.log) and [offline replay](../evidence/final-replay.log).

On a Linux host with the [build dependencies](../Dockerfile), install the patched CLI into a user-owned directory. Python 3, Node, Bubblewrap and unprivileged user namespaces are required at runtime.

```sh
bash build.sh windmill-local.patch "$HOME/.local/windmill-preview"
export PATH="$HOME/.local/windmill-preview/bin:$PATH"
python3 demo.py
cd kunit
wmill flow local f/kunit/run --data @input.json
```

The checked-in KUnit fixture contains the broken transform. To run it by hand, change the `ktap` input in [its flow YAML](../kunit/f/kunit/run.flow/flow.yaml) to `results.wait.ktap` after inspecting the first result. `demo.py` makes its edits in a temporary copy.

## Scope and tradeoff

- `--fixtures @fixtures.json` maps a script path to a fixed result. Input transforms still run for fixture steps. Supply inert values where an argument normally uses a Windmill resource or variable.
- `--python-path` mounts a directory of preinstalled Python dependencies. TypeScript is out of scope for this alpha. The official Bun worker passed typed argument and default-value probes on PGlite.
- The sandbox clears the environment, mounts the checkout read-only and isolates the network. Code can read the checkout and supplied dependency files. Use reviewed code and a checkout without secrets. Production resource quotas and hostile-code isolation are outside this alpha.
- Three new Rust tests and the [process-level tests](../test_local.py) cover JavaScript expressions, references, subflow scope, parallel children, fixtures, unresolved bindings and isolation. The [libSQL observations](../evidence/local-node-warm-results.json) and [official CE/native PostgreSQL control](../evidence/stock-native-results.json) contain matching parsed KUnit reports. Timings are exploratory.

This alpha is useful for the checkout-first path today. The [PGlite report](../pglite/README.md) describes the separation between the official execution engine, which already runs the KUnit workflow, and the current single-connection setup paths. Preserving the official engine remains the better long-term route for execution parity.

See the [patch](../windmill-local.patch) and [source and license notices](../LICENSE.md).
