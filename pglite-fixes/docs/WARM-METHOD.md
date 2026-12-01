# Warm-cache measurements

The actual public FlowDependencies queue path is exercised while each deployment transaction creates a distinct flow and version. Pool size is 16. Each scenario has 80 deployments sharing identical, already committed nondefault debounce settings, warmed once through an isolated enqueue. Scenarios run serially, eight concurrently, and with an equal mix of caller-held and isolated pushes.

A separate probe leaves a fresh hash uncommitted for 100 ms, starts a same-key competing writer, rolls the first transaction back and waits for the competitor to commit. Both transactional and isolated competitors are covered. Dependency routing and the supplied job principal are checked; authorization policy evaluation is not benchmarked.

The identical test source was compiled against clean stock production files and against the principal patch. The copied executables have different recorded digests. Source revision, diff digest, test digest and binary digest are retained in each provenance file. Earlier identical-binary runs were rejected.

[Verified initial pair](../evidence/warm/verified-pair/results.json) · [Stock provenance](../evidence/warm/verified-pair/stock.provenance) · [Patched provenance](../evidence/warm/verified-pair/patched.provenance) · [Three paired repeats](../evidence/warm/repeats/README.md).

Each repeat starts a fresh database and cache. Order alternates patched/stock, stock/patched, patched/stock. PostgreSQL statement logging counts actual settings INSERT attempts between scenario markers. Logs, unoptimized Rust binaries, short runs and the absence of HTTP/authentication/worker execution make these local diagnostic measurements, not production throughput estimates.

For this single-setting case, transactional enqueue adds two idempotent INSERT attempts; isolated warm-cache pushes add none. A new uncommitted hash introduces a wait for competitors until commit or rollback. The repeated concurrent median latency increased. The evidence supports documenting that cost, not claiming a speedup or a universal overhead bound.

[Exact source and reproduction](../REPRODUCE.md). Original provenance paths are historical labels, not required directories.

