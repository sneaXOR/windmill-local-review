#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)


stage=${1:-}
if [[ $stage == --setup ]]; then
    ip link set lo up
    exec unshare --map-user="$PROBE_UID" --map-group="$PROBE_GID" bash "$here/run.sh" --run
elif [[ $stage == --run ]]; then
    [[ $(id -u) == "$PROBE_UID" && $(id -u) != 0 ]]
    [[ -z $(ip route) && -z $(ip -6 route) ]]
    umask 077
    mkdir -p "$HOME" "$TMPDIR" "$WINDMILL_DIR/cache/py_runtime"
    cd -- "$PROBE_SCRATCH"
    driver=(python3 -I "$here/probe.py" "$PROBE_WINDMILL" "$here/child-flow.json" "$here/$PROBE_LABEL.json")
    pg="$PROBE_PG_BIN"
    if [[ $PROBE_LABEL == pglite-1 ]]; then
        exec "$PROBE_PGLITE" -- "${driver[@]}"
    fi
    export PGPORT=15432 PGHOST=127.0.0.1 PGUSER=postgres
    export PGPASSWORD="$(python3 -c 'import secrets;print(secrets.token_hex(24))')"
    printf '%s\n' "$PGPASSWORD" >db.pw
    "$pg/initdb" -D pgdata -L "$PROBE_PG_SHARE" -U postgres \
        --no-locale -E UTF8 --auth=scram-sha-256 --pwfile=db.pw >init.log
    "$pg/pg_ctl" -D pgdata -l "$PROBE_SCRATCH/pg.log" \
        -o "-p $PGPORT -h 127.0.0.1 -k $PROBE_SCRATCH -c jit=off" -w start >/dev/null
    trap '"$pg/pg_ctl" -D pgdata -m immediate -w stop >/dev/null || true' EXIT
    "$pg/createdb" windmill
    export DATABASE_URL="postgres://postgres:$PGPASSWORD@127.0.0.1:$PGPORT/windmill"
    "${driver[@]}"
    exit
fi

case $stage in
    pglite-1|native-1|native-1-observe) connections=1 ;;
    native-4) connections=4 ;;
    *) echo 'Usage: bash run.sh pglite-1|native-1|native-4|native-1-observe' >&2; exit 2 ;;
esac
[[ $(id -u) != 0 ]] || { echo 'Run as a regular user' >&2; exit 1; }
launcher=$(realpath "${WM_EMBEDDED_DB_BINARY:-$here/launcher/target/debug/wm-embedded-db}")
windmill=$(realpath "${WINDMILL_BINARY:?Set WINDMILL_BINARY to the public source binary}")
pgbin=$(realpath "${PG_BIN:-$(pg_config --bindir)}")
pgshare=$(realpath "${PG_SHARE:-$(pg_config --sharedir)}")
bun=$(realpath "${BUN_BINARY:-$(command -v bun)}")
uv=$(realpath "${UV_BINARY:-$(command -v uv)}")
[[ -x "$windmill" && -x "$launcher" && -x "$pgbin/psql" && -x "$bun" && -x "$uv" ]]
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin \
    HOME="$scratch/home" TMPDIR="$scratch/tmp" WINDMILL_DIR="$scratch/windmill" \
    PROBE_UID="$(id -u)" PROBE_GID="$(id -g)" PROBE_SCRATCH="$scratch" \
    PROBE_PGLITE="$launcher" PROBE_WINDMILL="$windmill" PROBE_LABEL="$stage" \
    BUN_PATH="$bun" \
    UV_PATH="$here/uv-offline.sh" PROBE_UV_BIN="$uv" \
    PROBE_PG_BIN="$pgbin" PROBE_PG_SHARE="$pgshare" PROBE_PSQL="$pgbin/psql" \
    WM_PGDATA= DATABASE_CONNECTIONS="$connections" PORT=18000 SERVER_BIND_ADDR=127.0.0.1 \
    BASE_URL=http://127.0.0.1:18000 DISABLE_TELEMETRY=true DISABLE_EMBEDDING=true \
    MODE=standalone NUM_WORKERS=1 WORKER_GROUP=default NO_COLOR=1 \
    unshare --user --map-root-user --net --pid --fork --kill-child --mount-proc \
    bash "$here/run.sh" --setup
