#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
stage=${1:-}
if [[ $stage == --setup ]]; then
    ip link set lo up
    exec unshare --map-user="$PROBE_UID" --map-group="$PROBE_GID" bash "$here/reproduce.sh" --run
elif [[ $stage == --run ]]; then
    [[ $(id -u) == "$PROBE_UID" && $(id -u) != 0 ]]
    [[ -z $(ip route) && -z $(ip -6 route) ]]
    umask 077
    mkdir -p "$HOME" "$TMPDIR" "$WINDMILL_DIR"
    cd -- "$PROBE_SCRATCH"
    exec "$PROBE_PGLITE" -- python3 -I "$here/reproduce.py" "$PROBE_WINDMILL" "$here/child-flow.json"
elif [[ $# -ne 0 ]]; then
    echo 'Usage: bash reproduce.sh' >&2
    exit 2
fi
[[ $(id -u) != 0 ]] || { echo 'Run as a regular user' >&2; exit 1; }
launcher=$(realpath "${WM_EMBEDDED_DB_BINARY:-$here/.local/wm-embedded-db}")
windmill=$(realpath "${WINDMILL_BINARY:-$here/.local/windmill-amd64}")
[[ -x $launcher && -x $windmill ]] || { echo 'Run bash prepare.sh first' >&2; exit 1; }
expected=$(cut -d' ' -f1 "$here/windmill.sha256")
actual=$(sha256sum "$windmill")
[[ ${actual%% *} == "$expected" ]] || { echo 'Unexpected Windmill asset SHA-256' >&2; exit 1; }
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin \
    HOME="$scratch/home" TMPDIR="$scratch/tmp" WINDMILL_DIR="$scratch/windmill" \
    PROBE_UID="$(id -u)" PROBE_GID="$(id -g)" PROBE_SCRATCH="$scratch" \
    PROBE_PGLITE="$launcher" PROBE_WINDMILL="$windmill" \
    WM_PGDATA= DATABASE_CONNECTIONS=1 PORT=18000 SERVER_BIND_ADDR=127.0.0.1 \
    BASE_URL=http://127.0.0.1:18000 DISABLE_TELEMETRY=true DISABLE_EMBEDDING=true \
    MODE=standalone NUM_WORKERS=1 WORKER_GROUP=default NO_COLOR=1 \
    unshare --user --map-root-user --net --pid --fork --kill-child --mount-proc \
    bash "$here/reproduce.sh" --setup
