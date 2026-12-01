# Bootstrap connection ownership

The initial pool allowed two connections regardless of DATABASE_CONNECTIONS=1. The background migration task retains that pool and detaches its SQLx connection. Dropping the initial pool in the main task does not wait for cloned ownership; reconnecting the runtime pool can therefore contend with bootstrap on single-client PGlite.

The separate startup patch releases the migrator before spawning background work. For an explicitly configured one-connection pool, it also limits bootstrap to one connection, awaits the background task before further bootstrap queries, and closes the initial pool before reconnecting. Ordinary pools retain asynchronous migrations.

## Evidence

- [Before: transaction patch only](../evidence/release/oss-patched-pglite-1.json), [complete startup log](../evidence/release/oss-patched-pglite-1.startup.log): background migration pool timeout at live_migrations.rs:155:20, followed by database connection timeout before API readiness. The transaction patch does not change bootstrap files.
- [First default-settings attempt](../evidence/startup/first-default.json): startup and parent7 succeeded, but offline Python preparation was too late for dependency locking. This is not a clean dependency-lock validation.
- [Unknown-version attempt](../evidence/startup/unknown-version-gate.json): startup worked; nondefault debouncing was legitimately refused by the worker-version gate. The source-build container lacked accessible Git metadata.
- [Final PGlite run](../evidence/startup/pglite-1.json), [complete startup log](../evidence/startup/pglite-1.startup.log), [restart log](../evidence/startup/pglite-1.restart.log): actual Git version CE v1.893.0-4-gc3b145b, child201, parent7, persisted nondefault settings and migration markers, same-database restart.
- [Native pool-four control](../evidence/startup/native-4.json), [startup log](../evidence/startup/native-4.startup.log): same checks passed.

The final PGlite dependency-lock job `01a22e15-d397-4f2f-98e6-cd1c4ab6c47d` completed successfully. Offline default-runtime preinstall warnings remain visible; execution used the prepared pinned runtime. Dependency debouncing and version checks were not disabled.

The before-run predates Git metadata repair, but failed in bootstrap connection management before worker feature checks. The final SQL observation proves persisted settings; the separate queue regression checks their association with the committed job.

## Cost and limits

Explicit one-connection startup now waits for background migration work. Large existing databases may take longer to become ready. Cancellation during a deliberately blocked long migration was not runtime-tested. Existing migration failures can be logged without a failed task return, so awaiting the task alone is not proof of success; the recorded successful run additionally inspects migration markers.

Initial ready_seconds includes offline Python archive preparation and is not pure server startup latency. These are correctness runs, not a startup benchmark. Patched distributed CE remains a maintainer validation because its exact build uses private sources.

[Reproduction instructions](../REPRODUCE.md) · [Independent patch](../patches/single-connection-startup.patch).
