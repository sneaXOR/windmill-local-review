#!/usr/bin/env bash
set -euo pipefail
exec "${PROBE_UV_BIN:?}" "$@" --offline
