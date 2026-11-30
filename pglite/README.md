# Named flow registration on the PGlite experiment

The released Windmill engine starts on Ruben's [#9967 embedded PostgreSQL launcher](https://github.com/windmill-labs/windmill/pull/9967) with `pglite-oxide 0.5.1` and one pool connection. Making one ordinary request to create a one-step named flow returns a pool acquisition timeout. That blocks a checkout workflow from registering its named child through this API before previewing its parent.

## Reproduce on Linux

Use x86-64 Linux with unprivileged user namespaces enabled, Python 3, `curl`, GNU coreutils, `iproute2`, `util-linux`, Rustup, a C and C++ toolchain, CMake, `pkg-config`, and the usual OpenSSL 3 and zlib runtime libraries. Run as a regular user.

```sh
cd pglite
rustup toolchain install 1.100.1
bash prepare.sh
bash reproduce.sh
```

`prepare.sh` downloads and checks four files at [#9967 commit `8e7c1ce8`](https://github.com/windmill-labs/windmill/tree/8e7c1ce8bb76335780cb7bf2ef55902e32da2a86/dev/embedded-db), builds the upstream launcher using its unchanged lockfile, and checks the published SHA-256 of the [Windmill CE v1.890.0 Linux asset](https://github.com/windmill-labs/windmill/releases/tag/v1.890.0). The asset is about 720 MB. Setup goes into the ignored `.local/` directory.

`reproduce.sh` creates a private loopback network and ephemeral database. It uses only the fresh instance's default local login and sends [the checked-in JSON payload](child-flow.json) to `POST /api/w/admins/flows/create?skip_ci_tests=true`. No Windmill CLI, Docker, external workspace, or Python dependency installation is needed. The driver exits 0 when it observes the exact signature below. The probe uses only trusted code and a fresh scratch environment. It makes no claim about isolating untrusted scripts.

```text
HTTP 400
SqlErr: pool timed out while waiting for an open connection @mod.rs:119:21
```

[Recorded response](observed.json) and [targeted log excerpt](observed.log). Timings describe one occurrence.

The earlier [KUnit checkout replay](https://github.com/dagomez137/kdevops-ng/tree/3188f7a17bcb0b843554befe8e16a308783fe3d3/f/kunit/run.flow) reached both nested collector errors and produced the same corrected report as native PostgreSQL after pushing one Python import directly. The stock CLI's full sync hit a workspace-key acquisition timeout. The official worker also passed typed Bun argument and default-value checks. [Earlier observations](earlier-observations.json).

## Scope

[PR #9970](https://github.com/windmill-labs/windmill/pull/9970) fixes migration bootstrap. [PR #10658](https://github.com/windmill-labs/windmill/pull/10658) fixes a related issue during schedule creation. [PR #11843](https://github.com/windmill-labs/windmill/pull/11843) moves some flow create and update reads out of their transactions. All three are ancestors of the release used here. The response identifies the failure at the route boundary. The exact code path retaining the connection is unverified.

The maintainer [reverted #9967 to its standalone launcher and write-up](https://github.com/windmill-labs/windmill/pull/9967#issuecomment-5265235161) and said the separate in-process integration stayed in the `minimill` fork. The probe covers the public standalone launcher with CE v1.890.0. A source comparison found the same create-flow handler, workspace export and variables blobs on public main at `d4829680`. Runtime results are for the released binary.
