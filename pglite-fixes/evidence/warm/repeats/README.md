# Three paired repeats

Reused the verified-pair immutable executables, checking their recorded SHA-256 before every run. Each invocation starts a disposable native PostgreSQL instance and a new process/cache. No rebuild or source change. Order: patched/stock, stock/patched, patched/stock. Each scenario has 80 deployments; each pair has raw test output, PostgreSQL statements, executable provenance and results.json. All six invocations passed.

Values below are the median of three per-run observations, with min–max in parentheses. They exclude the initial verified pair.

| Scenario | Median deployment ms, stock | Median deployment ms, patched | Throughput ops/s, stock | Throughput ops/s, patched |
|---|---:|---:|---:|---:|
| Serial | 4.66 (4.03–4.82) | 4.68 (4.66–4.81) | 201.3 (193.8–230.0) | 197.7 (195.4–199.5) |
| Eight concurrent | 15.80 (15.51–17.35) | 17.44 (16.88–17.92) | 211.7 (177.9–223.8) | 209.2 (206.8–212.6) |
| Mixed | 16.19 (16.13–17.96) | 17.45 (16.86–18.09) | 298.1 (268.4–302.2) | 283.9 (281.1–286.8) |

Every repeat records exactly two extra INSERT attempts per transactional deployment: 160 per serial/parallel scenario and 80 per mixed scenario. Every fresh-key contention probe blocks the patched transactional and isolated waiter past 100 ms, then completes after rollback; stock waiters already finish before rollback. Routing/principal and rollback assertions pass throughout.

These are short local diagnostic samples with SQL statement logging, an unoptimized Rust build and no HTTP handler, authorization policy evaluation or worker execution. The concurrent median latency is higher in these repeats; variability and short windows prevent a stable production overhead estimate. There is no speedup claim and no evidence here requiring a more complex cache design. Remote database round-trip cost and sustained load remain unmeasured.

See [reproduction instructions](../../../REPRODUCE.md) for rebuilding the test against stock and patched sources. The original measurements used the immutable executables identified by the included provenance files. [Pair 1](pair-1/results.json) · [Pair 2](pair-2/results.json) · [Pair 3](pair-3/results.json) · [Aggregate](aggregate.json).
