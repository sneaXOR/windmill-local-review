# Named subflows on single-client PGlite

Two connection-management issues prevented named subflows from deploying on Windmill with a single PostgreSQL connection.

With two independent patches, the public-source engine now deploys and runs named subflows on PGlite and restarts on the same database, with dependency debouncing enabled.

| Build / database | Recorded result |
| --- | --- |
| Official CE 1.893.0, unchanged — PGlite, pool 1 | Deployment times out after 30.079 s |
| Same official binary — native PostgreSQL, pool 1 | Same timeout after 30.054 s |
| Same official binary — native PostgreSQL, pool 4 | Child created; parent returns `7` |
| Public sources, transaction patch only — PGlite | Separate bootstrap timeout before API readiness |
| Public sources, both patches — PGlite, pool 1 | Child HTTP 201; nondefault settings persisted; parent `7`; same-database restart succeeds |
| Public sources, both patches — native PostgreSQL, pool 4 | Same functional, persistence and restart checks pass |

[**PGlite result**](evidence/startup/pglite-1.json) · [Execution log](evidence/startup/pglite-1.startup.log) · [Restart log](evidence/startup/pglite-1.restart.log) · [Official CE controls](docs/RELEASE.md)

## Apply and verify

1. [Transaction patch, including regression](patches/transaction-settings.patch): use the caller's transaction for runnable settings; do not cache uncommitted rows.
2. [Independent startup patch](patches/single-connection-startup.patch): serialize bootstrap for an explicit one-connection pool; keep ordinary pools asynchronous.
3. [Reproduction commands](REPRODUCE.md), pinned to public revision `c3b145b5b6f97833a4b7668104a497f2bbc313a7`. [Independent and combined application checks](evidence/patch-application.txt).

The [queue regression](reproduce/single_connection_flow_dependencies.rs) fails [before](evidence/release/queue-before.log) and passes [after](evidence/release/queue-after.log), checking rollback, same-hash retry, cache behavior, dependency routing and committed settings lookup. All [46 existing schedule tests](evidence/release/schedule-queue-after.log) pass. The PGlite run also completes dependency locking; its settings are inspected through SQL after server shutdown.

## Scope and cost

This is public-source validation, **not validation of a patched distributed CE binary or all embedded-engine paths**. In the measured one-setting case, transactional enqueue adds two idempotent INSERT attempts. Concurrent median latency rose from 15.80 to 17.44 ms in three short local repeats; a new uncommitted settings hash makes same-key writers wait. Explicit one-connection startup can wait for long migrations.

[Architecture and limits](docs/TECHNICAL.md) · [Performance and raw results](evidence/warm/repeats/README.md) · [Negative results](docs/RELEASE.md) · [Independent reviews](docs/REVIEW.md)

The reproduction includes test sources, fixtures and the pinned public launcher source. It needs the public build prerequisites listed in [REPRODUCE.md](REPRODUCE.md); no former lab directories or private sources are required. The repackaged setup has not been rerun on a second clean machine.

[Source attribution and licenses](ATTRIBUTION.md). Prepared with AI assistance. Personal build-path labels are redacted in published logs; test outcomes and patch bytes are unchanged. Verify file integrity with `sha256sum -c SHA256SUMS` from this directory.
