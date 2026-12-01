# Cold maintainer review of the shareable bundle

**PASS for a scoped, standalone source-and-evidence dossier.** A maintainer can identify the working result from the README, inspect the two independent patches, and follow public-source reproduction instructions without the author's former laboratory directories. This is a static packaging review, not a new execution or clean-machine installation test. I did not author either patch or rerun the engine.

The first screen states the concrete result: the public engine creates a named child on single-client PGlite, executes its parent to `7`, persists nondefault settings, and restarts on the same database. The linked [recorded JSON](../evidence/startup/pglite-1.json) contains those functional, persistence and restart observations. The [full startup log](../evidence/startup/pglite-1.startup.log), [restart log](../evidence/startup/pglite-1.restart.log), patch files and reproduction instructions are directly accessible. The result is explicitly limited to the tested public-source build and path.

## Checks performed

- Read the README, technical and historical evidence documents, reproduction instructions, replay driver and shell runners. Checked that Markdown relative links resolve within this bundle.
- Checked that the main replay resolves its launcher, payloads, driver and runtime asset from the bundle, with installed tools selected through documented variables. Historical absolute paths remain provenance rather than reproduction prerequisites.
- Checked that [REPRODUCE.md](../REPRODUCE.md) identifies the public revision, separate patch application, actual Git metadata requirement, launcher lockfile, Python download and digest, Linux architecture, non-root namespace requirements and build/runtime prerequisites.
- Checked that reproduction outputs are written separately from retained evidence, and that expected HTTP, parent result, SQL and restart fields are stated. A zero driver exit status alone is not the acceptance test; inspect those fields and the dependency-job output in the startup log.
- Read the disclosed failure history, warm-cache provenance correction and transaction contention cost. The bundle preserves negative evidence and does not claim a production overhead bound.

## Remaining limits

The packaged setup has not been installed and executed on a second clean machine. It requires acquiring and building public dependencies; it is not a prebuilt or offline distribution. Host namespace support and upstream native build dependencies remain prerequisites. Only the `wm-embedded-db` launcher target is included; the unused upstream `schema-compat` utility and its manifest target were omitted to remove their dependency on a different repository layout. The launcher main source and lockfile remain unchanged.

The successful artifact proves persisted settings but does not itself join those settings to the dependency job. The separate queue regression provides the stronger transaction-level check. No patched distributed CE binary, private-feature path, universal embedded compatibility or blocked-migration cancellation test is claimed. Explicit one-connection startup may wait for long migrations; transactional settings writes add SQL attempts and same-key contention.

The [historical independent technical review](../evidence/technical-review.md) records the earlier patch assessment and its original lab-replay limitations. This review addresses the subsequent portable packaging, without upgrading any historical experiment into a fresh execution.

No blocking packaging issue remains for sharing this dossier with a maintainer. Acceptance is limited to the usefulness and inspectability of these two patches and their retained evidence.

