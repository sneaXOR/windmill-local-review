# Named subflows on single-client PGlite

Two connection-management issues prevented named subflows from deploying on Windmill with a single PostgreSQL connection.

With two independent patches, the public-source engine now deploys and runs named subflows on PGlite and restarts on the same database, with dependency debouncing enabled.

| Build and configuration | Result |
| --- | --- |
| **Official CE 1.893.0, unchanged** — PGlite, pool 1 | Deployment times out after 30.079 s |
| **Same official binary** — native PostgreSQL, pool 1 / pool 4 | Same timeout / child created, parent returns `7` |
| **Public-source engine, both patches** — PGlite, pool 1 | Child created, nondefault settings persisted, parent returns `7`, same-database restart succeeds |

**[Recorded PGlite result](pglite-fixes/evidence/startup/pglite-1.json)** · [Full execution log](pglite-fixes/evidence/startup/pglite-1.startup.log) · [Unchanged CE control](pglite-fixes/evidence/release/pglite-1.json)

## Two independent fixes

- **[Deployment transaction](pglite-fixes/patches/transaction-settings.patch):** save runnable settings on the connection the caller already holds. Flow, job and settings commit or roll back together; uncommitted settings stay out of caches.
- **[Single-connection startup](pglite-fixes/patches/single-connection-startup.patch):** finish bootstrap before opening the runtime pool when one connection is configured. Ordinary pools keep asynchronous migrations.

Both apply independently to public revision `c3b145b5b6f97833a4b7668104a497f2bbc313a7`. The work isolates two blockers in the embedded PostgreSQL path without changing the execution engine or disabling dependency serialization.

[Regression test](pglite-fixes/reproduce/single_connection_flow_dependencies.rs) · [Before](pglite-fixes/evidence/release/queue-before.log) / [after](pglite-fixes/evidence/release/queue-after.log) · [Reproduce](pglite-fixes/REPRODUCE.md) · [Complete contribution](pglite-fixes/README.md)

The patched distributed CE edition is **not validated**. The public-source result covers this named-subflow path, not every embedded-engine feature. Transactional writes add SQL attempts and same-key contention; one-connection startup can wait for long migrations. [Measured costs and limits](pglite-fixes/docs/TECHNICAL.md) · [Negative results](pglite-fixes/docs/RELEASE.md).

## Earlier experiments

[Local flow preview](docs/preview.md) and the [CE 1.890.0 PGlite reproduction](pglite/README.md) remain available as earlier work. The contribution above is the current result.
