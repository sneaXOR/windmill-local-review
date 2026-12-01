#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
runner="$here/run-warm-test.sh"
output=${BENCH_OUTPUT:?output path}

if [[ ${1:-} != --setup && ${1:-} != --run ]]; then
    binary=$(realpath "${1:?Compiled test binary}")
    shift
    pgbin=$(realpath "${PG_BIN:-$(pg_config --bindir)}")
    pgshare=$(realpath "${PG_SHARE:-$(pg_config --sharedir)}")
    scratch=$(mktemp -d)
    trap 'rm -rf -- "$scratch"' EXIT
    env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin \
    HOME="$scratch" SCRATCH="$scratch" TEST_BINARY="$binary" \
    PROBE_PG_BIN="$pgbin" PROBE_PG_SHARE="$pgshare" \
    BENCH_OUTPUT="$output" OWNER_UID="$(id -u)" OWNER_GID="$(id -g)" \
    unshare --user --map-root-user --net --pid --fork --kill-child --mount-proc \
    bash "$runner" --setup "$@"
    exit
fi

if [[ $1 == --setup ]]; then
    shift
    ip link set lo up
    exec unshare --map-user="$OWNER_UID" --map-group="$OWNER_GID" \
    bash "$runner" --run "$@"
fi
shift
[[ $(id -u) == "$OWNER_UID" && $(id -u) != 0 && -z $(ip route) ]]
umask 077
cd "$SCRATCH"
pg="$PROBE_PG_BIN"
export PGPORT=15432 PGHOST=127.0.0.1 PGUSER=postgres
export PGPASSWORD="$(python3 -c 'import secrets;print(secrets.token_hex(24))')"
printf '%s\n' "$PGPASSWORD" > db.pw
"$pg/initdb" -D pgdata -L "$PROBE_PG_SHARE" -U postgres \
    --no-locale -E UTF8 --auth=scram-sha-256 --pwfile=db.pw > init.log
"$pg/pg_ctl" -D pgdata -l postgres.log -o "-p $PGPORT -h 127.0.0.1 -k $SCRATCH -c log_statement=all" -w start >/dev/null
trap '"$pg/pg_ctl" -D pgdata -m immediate -w stop >/dev/null || true' EXIT
export DATABASE_URL="postgres://postgres:$PGPASSWORD@127.0.0.1:$PGPORT/postgres"
export WMDEBUG_FORCE_RUNNABLE_SETTINGS_V0=true
export WINDMILL_DIR="$SCRATCH/windmill"
set +e
"$TEST_BINARY" --nocapture "$@" >"$BENCH_OUTPUT" 2>&1
status=$?
cp "$SCRATCH/postgres.log" "$BENCH_OUTPUT.pg.log"
cat "$BENCH_OUTPUT"
exit "$status"
