# Reproduce the public-source result

The bundle contains both independent patches, the actual queue regression, the HTTP/SQL replay driver, flow payloads, and the unchanged embedded launcher executable source and lockfile from [PR #9967](https://github.com/windmill-labs/windmill/tree/8e7c1ce8bb76335780cb7bf2ef55902e32da2a86/dev/embedded-db). The unrelated `schema-compat` target and source are omitted from this packaged crate because they reference a full backend migration tree; the launcher executable source and dependencies are unchanged. No prior mission checkout, private Cargo source, cached Docker image or private credentials are required. The commands below acquire/build ordinary public dependencies; this is not an offline binary distribution.

## Prerequisites

Use Linux x86-64 as a regular user, with unprivileged user/network namespaces enabled. The harness uses `unshare`, `ip`, Python 3.12+, `curl`, `sha256sum`, Git, Rust/Cargo and a C build toolchain. Windmill's pinned source Dockerfile uses Rust 1.97; the backend Cargo config uses Clang and mold. Install the upstream public build dependencies (including pkg-config, OpenSSL development headers, libclang, CMake, libxml2/xmlsec, Kerberos/SASL and curl development libraries). Use the upstream Dockerfile as the version reference, without enabling private features.

For replay, install PostgreSQL **16** server/client tools (including `pg_config`, `initdb`, `pg_ctl`, `createdb`, `psql`), Bun and uv. Their executables must be on PATH, or set `PG_BIN`, `PG_SHARE`, `BUN_BINARY`, `UV_BINARY`. The embedded run uses only `psql`; PostgreSQL server tools are needed for native controls and queue tests. Dynamic libraries for these installed tools must also be available normally.

All replay traffic stays in a new loopback-only network namespace. The harness clears the environment, uses disposable data/home/cache directories, and runs only the supplied inert fixtures. This is not a production sandbox: host files remain visible. Do not remove isolation to work around an unsupported host.

## Public source and independent patches

Run from the root of this extracted bundle:

```sh
export BUNDLE=$(pwd)
git clone https://github.com/windmill-labs/windmill.git source
cd source
git checkout c3b145b5b6f97833a4b7668104a497f2bbc313a7
git describe --tags --always
# Expected: v1.893.0-4-gc3b145b. Preserve the clone's real Git metadata.
git apply --check "$BUNDLE/patches/transaction-settings.patch"
git apply --check "$BUNDLE/patches/single-connection-startup.patch"
```

Each patch applies independently to this revision. Apply only the transaction patch to review it alone. For the complete recorded PGlite path, apply both:

```sh
git apply "$BUNDLE/patches/transaction-settings.patch"
git apply "$BUNDLE/patches/single-connection-startup.patch"
cd backend
SQLX_OFFLINE=true cargo build --locked --bin windmill --features python,quickjs
export WINDMILL_BINARY=$(realpath target/debug/windmill)
```

This builds the public default features plus Python and QuickJS. Do not enable private CE/EE features or disable dependency debouncing. Preserve Git metadata when building in a container: an `unknown-version` binary is legitimately rejected by the nondefault-setting worker-version gate.

## Named-child replay on PGlite

Build the included launcher with its own lockfile:

```sh
cd "$BUNDLE/reproduce/launcher"
cargo build --locked --bin wm-embedded-db
cd "$BUNDLE"
mkdir -p reproduce/.local
curl -fL 'https://github.com/astral-sh/python-build-standalone/releases/download/20261110/cpython-3.13.18%2B20261110-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz' \
  -o reproduce/.local/python-3.13.18.tar.gz
printf '%s\n' 'f2d2199eb25880e07863b391cf7124e7ffa1338b0d65600dfcec117c4223a7fb  reproduce/.local/python-3.13.18.tar.gz' | sha256sum -c -
chmod +x reproduce/uv-offline.sh
bash reproduce/run.sh pglite-1
bash reproduce/run.sh native-4
```

`WINDMILL_BINARY` remains the absolute path exported above. `WM_EMBEDDED_DB_BINARY` can select an already compiled copy of the exact included launcher. The driver prepares the pinned Python runtime before starting Windmill; uv runs offline. No fixture dependencies require a package index. Default-runtime preinstallation can still log an offline warning; the retained evidence distinguishes that warning from the successfully completed dependency job.

Each run writes `reproduce/pglite-1.json` or `native-4.json`, plus `.startup.log` and `.restart.log`. These fresh outputs do not overwrite the retained evidence. Expect child HTTP 201, parent success with result `7`, persisted `startup-final-nondefault` settings and migration markers, and successful same-database restart. The SQL observation proves persisted settings; the queue regression below separately proves their committed job linkage. First readiness includes Python extraction and is not pure startup latency.


Do not accept an exit code alone. Check these fields in each fresh JSON result (all must hold):

```sh
python3 - <<'PY'
import json
from pathlib import Path
for backend in ("pglite-1", "native-4"):
    r = json.loads((Path("reproduce") / f"{backend}.json").read_text())
    assert "driver_error" not in r, r
    assert r["create"]["status"] == 201, r
    assert r["parent"]["success"] is True and r["parent"]["result"] == 7, r
    assert any(s["debounce_key"] == "startup-final-nondefault" for s in r["persisted"]["settings"]), r
    assert {"retire_legacy_hub_sync_script", "audit_partitioned_workspace_operation_index", "retire_legacy_audit_table"} <= set(r["persisted"]["migrations"]), r
    assert r["restart"]["server"] == r["server"], r
    print(backend, "PASS")
PY
```

This explicit check matters because the retained driver skips parent submission after a non-201 create response; process exit alone is insufficient. Inspect the retained startup log for the dependency-lock job's successful completion as well.
The driver is unchanged from the successful experiment. Harness changes in this bundle only replace former lab asset paths with the installed prerequisites and bundle-contained files. Shell syntax and path independence were checked; the packaged setup has not been installed from scratch on a second clean machine.

## Queue regression before and after

Create two clean worktrees at the pinned revision from the clone above. The before tree receives only the test; the after tree receives the main patch. The startup patch is not needed.

```sh
cd "$BUNDLE/source"
git worktree add --detach "$BUNDLE/queue-before" c3b145b5b6f97833a4b7668104a497f2bbc313a7
git worktree add --detach "$BUNDLE/queue-after" c3b145b5b6f97833a4b7668104a497f2bbc313a7
git -C "$BUNDLE/queue-before" apply \
  --include=backend/windmill-queue/tests/single_connection_flow_dependencies.rs \
  "$BUNDLE/patches/transaction-settings.patch"
git -C "$BUNDLE/queue-after" apply "$BUNDLE/patches/transaction-settings.patch"
```

For each tree, compile the test and run the executable Cargo reports. The isolated runner creates a fresh native PostgreSQL cluster and fresh Windmill cache, with a test-only superuser able to create SQLx databases:

```sh
cd "$BUNDLE/queue-before/backend" # repeat with queue-after
SQLX_OFFLINE=true cargo test --locked -p windmill-queue \
  --test single_connection_flow_dependencies --no-run --message-format=json > test-build.jsonl
TEST_BINARY=$(python3 -c 'import json; print(next(x["executable"] for x in map(json.loads, open("test-build.jsonl")) if x.get("reason")=="compiler-artifact" and x.get("executable") and x["target"]["name"]=="single_connection_flow_dependencies"))')
bash "$BUNDLE/reproduce/run-queue-test.sh" "$TEST_BINARY"
```

Before: pool-acquisition timeout. After: pass, including rollback, same-hash retry, cache miss after rollback, dependency tag and committed worker-side settings lookup. The standalone copy at `reproduce/single_connection_flow_dependencies.rs` is byte-identical to the patch test. The runner sets `WMDEBUG_FORCE_RUNNABLE_SETTINGS_V0=true`, matching the retained public regression. This is the settings storage path selector, not a dependency-debouncing disable flag.

## Warm-cache cost

Use fresh separate baseline/patched worktrees and copy `reproduce/warm_settings.rs` into each `backend/windmill-queue/tests/`. Apply only production hunks of the transaction patch to the patched tree:

```sh
git apply --exclude=backend/windmill-queue/tests/single_connection_flow_dependencies.rs \
  "$BUNDLE/patches/transaction-settings.patch"
```

Build each test with `SQLX_OFFLINE=true cargo test --locked -p windmill-queue --test warm_settings --no-run --message-format=json`, extracting its executable as above with target name `warm_settings`. Copy the reported executables to distinct files before switching source state. Record `git rev-parse HEAD`, `git diff | sha256sum`, the test source SHA-256 and executable SHA-256 in four-line `stock.provenance`/`patched.provenance` files. Stock must have an empty tracked diff; test digests must match and binary digests must differ.

```sh
export WARM_EVIDENCE_DIR="$BUNDLE/warm-results"
mkdir -p "$WARM_EVIDENCE_DIR"
# Set STOCK_TEST and PATCHED_TEST to the separately recorded executables.
BENCH_OUTPUT="$WARM_EVIDENCE_DIR/stock.log" bash "$BUNDLE/reproduce/run-warm-test.sh" "$STOCK_TEST"
BENCH_OUTPUT="$WARM_EVIDENCE_DIR/patched.log" bash "$BUNDLE/reproduce/run-warm-test.sh" "$PATCHED_TEST"
python3 "$BUNDLE/reproduce/summarize.py"
```

The runner captures PostgreSQL statements as well as test output. Repeat with new output directories and alternate execution order. The test itself is unchanged: 80 deployments per scenario, pool 16, committed identical settings, serial/eight-concurrent/mixed pushes, plus new-hash contention followed by rollback. These short debug-build measurements include SQL logging and exclude HTTP/authentication/worker execution; they do not bound production overhead.

