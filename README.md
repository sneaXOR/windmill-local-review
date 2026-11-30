# Run Windmill flows without a Windmill instance

Edit, run and debug Python flows directly from a Git checkout, without a configured workspace or network access.

```sh
wmill flow local f/kunit/run --data @input.json
```

[![Terminal output. The KUnit collector fails in both iterations, then both suites pass after a YAML fix.](evidence/kunit-terminal.png)](evidence/kunit-terminal.txt)

Replay with `python3 demo.py`. The KUnit demo replaces VM and Grafana calls with fixtures.

- **[Local flow preview](docs/preview.md).** A Python-only alpha based on [#7662](https://github.com/windmill-labs/windmill/pull/7662), with support for local Python scripts and named subflows.

- **[Standalone PGlite reproduction](pglite/README.md).** A named-subflow creation timeout with embedded PostgreSQL ([#9967](https://github.com/windmill-labs/windmill/pull/9967)), reproduced on Windmill CE 1.890.0.
