# Deploy named flows without acquiring a second PostgreSQL connection

Flow deployment can wait on its own transaction when the queue saves dependency settings through the pool; the main patch keeps those writes atomic on the connection already held. A separate startup patch lets the public engine complete the tested named-subflow path on single-client PGlite, without disabling dependency debouncing.

[Main patch and regression](../patches/transaction-settings.patch) · [Separate startup patch](../patches/single-connection-startup.patch) · [PGlite result](../evidence/startup/pglite-1.json) · [Independent review](REVIEW.md)

## What was reproduced

| Build / database | Result |
| --- | --- |
| Released CE 1.893.0, native PostgreSQL 16.15, pool 1 | Deployment times out after 30.054 s |
| Same release, PGlite PostgreSQL 17.5, pool 1 | Same timeout after 30.079 s |
| Same release, native PostgreSQL, pool 4 | Child created; parent returns `7` |
| Public sources, main patch only, PGlite | Separate bootstrap connection timeout before API readiness |
| Public sources, both patches, PGlite, pool 1 | Child created; nondefault settings persisted; parent returns `7`; same-database restart succeeds |
| Public sources, both patches, native PostgreSQL, pool 4 | Same functional, persistence and restart checks pass |

The public build uses default OSS features plus Python and QuickJS at `c3b145b5b6f97833a4b7668104a497f2bbc313a7`. Its real Git-derived version is `CE v1.893.0-4-gc3b145b`; it is not the distributed CE build. [Release evidence](RELEASE.md) · [Public PGlite log](../evidence/startup/pglite-1.startup.log) · [Public native result](../evidence/startup/native-4.json).

## Main patch: transaction ownership

`create_flow` holds a transaction through the flow and audit writes and passes it into `push`. On a cold cache, `push_inner` saves individual runnable settings and their aggregate handle through the pool. With one connection, those inserts wait for the connection the caller cannot release until `push` returns. The native observer found that connection idle in transaction after the audit insert. [Observer](../evidence/release/native-1-observe.json).

Caller-held pushes now write both kinds of settings through the held transaction and do not publish uncommitted settings to either cache. Flow, job and settings commit or roll back together. Isolated pushes retain the cached autocommit path; settings hashes, conflict handling and routing rules are unchanged. Increasing a native pool avoids this reproduction but does not fit the tested single-client PGlite launcher. Moving settings ahead of deployment would require splitting queue preparation across callers.

The public regression fails before the patch and passes after it. It checks rollback, cache miss after rollback, retry with the same hashes, dependency routing and the worker reader's committed settings. The existing schedule suite passes all 46 tests. [Before](../evidence/release/queue-before.log) · [After](../evidence/release/queue-after.log) · [Existing suite](../evidence/release/schedule-queue-after.log).

## Separate patch: bootstrap connection ownership

Bootstrap allowed two connections regardless of `DATABASE_CONNECTIONS=1`. Background migrations retain the initial pool and detach a connection; dropping the pool in the main task does not wait for that ownership to end. The final pool can therefore contend with bootstrap on a single-client backend.

The second patch releases the migrator before spawning background work. For an explicitly configured one-connection pool, it also limits bootstrap to one connection, awaits background migration work before subsequent bootstrap queries, and closes the initial pool before reconnecting. Ordinary pools keep asynchronous background migrations. The main transaction patch remains independent.

The public PGlite replay verifies the stored `debounce_key` through SQL after server shutdown, successful dependency locking, parent result `7`, persisted migration markers and a restart on the same database. The native pool-four control passes the same checks. [Patch details, commands and complete logs](STARTUP.md).

## Warm-cache cost

On native PostgreSQL with a 16-connection pool, each scenario deploys 80 distinct flow versions sharing one already committed nondefault debounce setting. Three paired repeats use the same test and distinct, source-verified stock/patched executables, alternate execution order, and start with fresh databases and caches. Values below are medians of the three run-level measurements.

| Scenario | Extra SQL statements per 80 deployments | Median latency, before → after | Throughput, before → after |
| --- | ---: | ---: | ---: |
| Serial transactional | 160 | 4.66 → 4.68 ms | 201.3 → 197.7/s |
| Eight concurrent transactional | 160 | 15.80 → 17.44 ms | 211.7 → 209.2/s |
| Half transactional, half isolated | 80 | 16.19 → 17.45 ms | 298.1 → 283.9/s |

For this one-setting case, transactional enqueue adds two idempotent INSERT attempts; warm isolated pushes add none. Parallel median latency increases in this sample. These short, unoptimized local runs include SQL statement logging and exclude HTTP, authentication and worker execution. They neither demonstrate a speedup nor bound production overhead. [Method and reproduction](WARM-METHOD.md) · [Ranges and p95](../evidence/warm/repeats/aggregate.json) · [Repeated runs and raw results](../evidence/warm/repeats/README.md).

There is a real contention tradeoff: a newly inserted, uncommitted settings hash makes a competing transactional or isolated writer wait. In every repeat, both waiters remained blocked at 100 ms and completed after the holder rolled back; stock had already autocommitted the settings and its waiters finished sooner. Already committed identical settings did not cause this hold. Keep deployment transactions short. The tests preserve the dependency tag and supplied job principal; they do not audit all authorization policies. Earlier mislabeled identical-binary runs are retained but excluded.

## Reproduce

Use the pinned public revision above. The main patch also applies to tag `v1.893.0`; its affected files are identical. With a disposable PostgreSQL 16 database and a role allowed to create SQLx test databases:

```sh
git apply /path/to/transaction-settings.patch
cd backend
SQLX_OFFLINE=true WMDEBUG_FORCE_RUNNABLE_SETTINGS_V0=1 \
  cargo test --locked -p windmill-queue --test single_connection_flow_dependencies -- --nocapture
```

Set `DATABASE_URL` to that disposable database and give each run a fresh `WINDMILL_DIR`. For the before run, apply only the regression file to a clean checkout. See the [complete reproduction instructions](../REPRODUCE.md) for database setup and the included test sources. Apply `single-connection-startup.patch` separately for the embedded server replay, then build with `SQLX_OFFLINE=true cargo build --locked --bin windmill --features python,quickjs`. Preserve actual Git tags and metadata for Windmill's worker-version checks.

The [embedded replay instructions](../REPRODUCE.md) use the included pinned launcher source from PR #9967 and explicitly listed public runtime prerequisites. This is a source-level maintainer handoff, not a packaged Windmill distribution. Its initial readiness timing includes Python archive preparation; these runs demonstrate correctness, not a startup speedup.

## Limits

The released CE failure is reproduced, but a patched distributed CE build requires private sources and remains for Windmill to validate. The public regression and HTTP replay use explicit nondefault debounce settings because the release's synthesized dependency concurrency is private-feature gated. No equivalent private-feature validation is claimed.

One-connection startup now waits for background migration work, which can delay readiness on large existing databases. Cancellation during a deliberately blocked long migration was not runtime-tested. Existing migration errors are logged; awaiting the task is not itself proof of migration success. This replay verifies the resulting markers. Other one-connection engine paths, including separate configured-tag and export reads, are outside this result. The startup baseline predates Git metadata repair, but failed in bootstrap before worker-version checks. The final SQL observation proves persisted settings; the separate queue regression establishes their association with the committed job.

Prepared with AI assistance. No upstream submission has been made.




