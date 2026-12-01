# Source and attribution

The patches target Windmill public revision `c3b145b5b6f97833a4b7668104a497f2bbc313a7`. The bundled launcher source is copied from `dev/embedded-db` at public commit `8e7c1ce8bb76335780cb7bf2ef55902e32da2a86` (PR #9967); it is not a new execution engine.

Original upstream licensing notices are preserved in LICENSE, LICENSE-AGPL, LICENSE-APACHE, docs/BACKEND-LICENSE and docs/BACKEND-NOTICE. These notices describe upstream licensing, not the directory layout of this small handoff. No distributed CE binary, private source, Python runtime binary or Rust dependency cache is redistributed here. Dependencies are obtained separately as described in REPRODUCE.md.

The regression and measurement sources, harness path adaptations, patches and documentation were prepared with AI assistance. Historical raw logs and provenance are retained; their absolute build paths are observations, not runtime dependencies. The packaging changes do not alter the two accepted patches or their regression logic.

For public sharing, personal build-directory prefixes in historical evidence were replaced with `<workspace>` or `<build-home>`. Digests, SQL observations, timings and test results are unchanged. The two patch files are byte-identical to the accepted handoff.
