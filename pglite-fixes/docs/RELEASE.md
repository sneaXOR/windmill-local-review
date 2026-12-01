# Release controls and unsuccessful attempts

These runs used the unchanged distributed CE 1.893.0 Linux amd64 binary, SHA256 `2ca9edff87bcab15c0ffac3977fd3e4c28839f64e1c1b48a58d180134b3d07ac`, one worker, disposable databases and isolated loopback networks.

| Configuration | Observation |
| --- | --- |
| [PGlite 17.5, pool 1](../evidence/release/pglite-1.json) | Flow create HTTP 400 after 30.079s, pool timeout |
| [Native PostgreSQL 16.15, pool 1](../evidence/release/native-1.json) | Same timeout after 30.054s |
| [Native PostgreSQL 16.15, pool 4](../evidence/release/native-4.json) | Child HTTP 201, parent result 7 |

The [native observer](../evidence/release/native-1-observe.json) saw the sole application connection idle in transaction, waiting ClientRead after the flow audit insert. The failure is not specific to PGlite.

Disabling dependency debouncing on the unchanged release let the same path finish on [native PostgreSQL](../evidence/release/no-debouncing-native-1.json) and [PGlite](../evidence/release/no-debouncing-pglite-1.json). This diagnostic changes scheduling semantics and is not the proposed solution. Neither final patch disables debouncing.

The [initial native pool-four attempt](../evidence/release/native-4-missing-python.json) discovered that the release required Python 3.13.18. Staging that exact runtime enabled the final control.

The main patch's [public-source native run](../evidence/release/oss-patched-native-1.json) passed before the separate startup correction. Its [PGlite run](../evidence/release/oss-patched-pglite-1.json) failed during bootstrap; that separate issue and its corrective experiment are documented in [STARTUP.md](STARTUP.md).

[Public queue before](../evidence/release/queue-before.log) and [after](../evidence/release/queue-after.log) use the same regression. The former fails with the matching settings-insert timeout. The latter passes rollback, retry, routing and committed-settings lookup. [All 46 existing schedule tests pass](../evidence/release/schedule-queue-after.log).

Earlier warm-cache measurements accidentally used the same patched executable as both variants. They were rejected and retained under `evidence/warm/invalid-provenance/`. Only the distinct, source-verified executables in `verified-pair/` and their subsequent repeated runs support the final measurements.

No patched distributed CE binary was built or tested. [Reproduction](../REPRODUCE.md).

