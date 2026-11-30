#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
[[ $(uname -sm) == 'Linux x86_64' ]] || { echo 'Requires x86_64 Linux' >&2; exit 1; }
commit=8e7c1ce8bb76335780cb7bf2ef55902e32da2a86
mkdir -p .local/upstream/src
for file in Cargo.toml Cargo.lock src/main.rs src/schema_compat.rs; do
    curl -fLsS "https://raw.githubusercontent.com/windmill-labs/windmill/$commit/dev/embedded-db/$file" \
        -o ".local/upstream/$file"
done
(
    cd .local/upstream
    sha256sum -c ../../upstream.sha256
    cargo +1.100.1 build --locked --target-dir target --bin wm-embedded-db
)
install -m 755 .local/upstream/target/debug/wm-embedded-db .local/wm-embedded-db
if [[ ! -f .local/windmill-amd64 ]]; then
    curl -fLsS https://github.com/windmill-labs/windmill/releases/download/v1.890.0/windmill-amd64 \
        -o .local/windmill-amd64.part
    mv .local/windmill-amd64.part .local/windmill-amd64
fi
(cd .local && sha256sum -c ../windmill.sha256)
chmod 755 .local/windmill-amd64
