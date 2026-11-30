#!/usr/bin/env bash
set -euo pipefail

base=ca1cb13ad9c349413bd8cff26ebe694595f1f0cf
patch=$(realpath "${1:?Path to the Windmill patch}")
prefix=$(realpath -m "${2:?Destination directory}")
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT

git -C "$scratch" init -q
git -C "$scratch" remote add origin https://github.com/windmill-labs/windmill.git
git -C "$scratch" sparse-checkout set backend cli windmill-yaml-validator
git -C "$scratch" fetch -q --depth=1 --filter=blob:none origin "$base"
git -C "$scratch" checkout -q --detach FETCH_HEAD
test "$(git -C "$scratch" rev-parse HEAD)" = "$base"
git -C "$scratch" apply --check "$patch"
git -C "$scratch" apply "$patch"

(
    cd "$scratch/backend"
    cargo test --locked -p windmill-local --lib flow_executor::tests
    cargo build --locked -p windmill-local --bin windmill-local
)
(
    cd "$scratch/cli"
    bash gen_wm_client.sh && bash windmill-utils-internal/gen_wm_client.sh
    bun install --frozen-lockfile
    bun build src/main.ts --target node --format esm --outfile "$scratch/wmill-local.mjs"
)

install -Dm755 "$scratch/backend/target/debug/windmill-local" "$prefix/bin/windmill-local"
install -Dm644 "$scratch/wmill-local.mjs" "$prefix/lib/wmill-local.mjs"
cat >"$prefix/bin/wmill" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
prefix=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
export PATH="$prefix/bin:$PATH"
exec node "$prefix/lib/wmill-local.mjs" "$@"
EOF
chmod 755 "$prefix/bin/wmill"
