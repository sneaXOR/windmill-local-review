Historical independent technical review, before standalone packaging. References to laboratory assets describe the original execution environment. Final packaging review: [REVIEW.md](../docs/REVIEW.md).

# Independent final review

**PASS for scoped maintainer review.** This is not approval of a complete embedded Windmill distribution. I reviewed the patch, replay harness and recorded outputs independently; I did not author the fixes or rerun the builds.

The transaction patch fixes a concrete connection-ownership error: deployment holds the only connection while queue settings request another. Keeping those writes on the held transaction removes that dependency and makes their commit and rollback agree with the job. The separate bootstrap patch lets the tested public server complete the named-subflow path on single-client PGlite without disabling dependency debouncing.

## Decisive evidence

- The principal patch remains separate. Its public regression fails before the change and covers commit, rollback, retry, cache miss and dependency routing afterward. The existing schedule suite passes 46 tests.
- [PGlite replay](startup/pglite-1.json): version-stamped public build, child HTTP 201, parent result `7`, persisted non-default debounce setting and successful restart of the same database. [Native pool-four replay](startup/native-4.json) passes the same checks.
- The startup patch releases the migrator, awaits background work before further bootstrap queries only for explicitly configured pool size one, and closes the bootstrap pool before reconnecting. Ordinary pools retain asynchronous background migrations.
- [Verified warm pair](warm/verified-pair/results.json): identical test digest, clean stock source diff, different recorded binaries. Warm transactional deployments add two settings insert attempts each; the mixed case adds these only for its 40 transactional pushes. Serial medians were 4.82/4.71 ms before/after, parallel 16.84/19.04 ms, mixed 18.29/18.46 ms. One short local series cannot establish a speedup or rule out production regressions. Earlier identical-binary comparisons are rejected.
- The strongest observed cost is new contention on an uncommitted settings hash. Both transactional and isolated waiters remained unfinished at 100 ms after the patch and recovered after holder rollback. Before the patch they finished within that window because settings had already autocommitted. This is a real tradeoff of transactional consistency, not something to hide with aggregate throughput.

## Limits that matter

Final repeat check: the README table matches [three paired repeats](warm/repeats/aggregate.json). Median-of-run median latency changes are 4.66 to 4.68 ms serial, 15.80 to 17.44 ms parallel, and 16.19 to 17.45 ms mixed; throughput changes are 201.3 to 197.7, 211.7 to 209.2, and 298.1 to 283.9 deployments/s. These supersede the initial pair for the final presentation. They preserve the query-count and contention findings, show higher concurrent median latency, and still do not establish a production overhead bound. The final README correctly discloses this cost and the bootstrap metadata limitation. Acceptance remains scoped as above.

The published CE binary was not patched and rebuilt. Public-source validation must not be presented as validation of its private-feature behavior. The bootstrap before-run predates version-metadata repair, although its failure occurs in connection management before worker feature checks. The final SQL check proves persisted settings but does not join that row to the dependency job. The queue regression supplies the stronger transactional proof separately.

The background migration task can log an error and return normally. Awaiting it does not prove successful completion; the successful replay additionally checks migration markers. Blocked-migration cancellation was reviewed statically, not tested. Single-connection readiness can now wait for long migrations. The replay requires retained laboratory assets and is not a clean-machine installer. Routing and job-principal checks are not a full authorization-policy audit.

## Value and alternative

A maintainer working on embedded PostgreSQL has a concrete reason to retrieve this: a narrow causal fix, a regression, and a working public-engine deployment path that previously stalled. Increasing the pool is the practical native-PostgreSQL substitute, but it does not fit the tested single-client PGlite launcher. Disabling dependency debouncing changes behavior rather than repairing connection ownership.

The strongest reason to limit the claim is scope: this demonstrates one named-subflow path, not general one-connection compatibility or a finished local-development product. The evidence supports handing both patches to a maintainer separately. No broader architectural work is justified by these results.


