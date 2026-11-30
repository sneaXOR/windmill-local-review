FROM ubuntu:24.04@sha256:fe81560990fae86dc4743202b2cb4d3df98d0bcf949173cecef15ce1127ef852
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends bash build-essential ca-certificates curl git libclang-dev libssl-dev pkg-config bubblewrap python3 iproute2 unzip xz-utils nodejs npm util-linux
RUN curl -fLsS https://static.rust-lang.org/rustup/dist/x86_64-unknown-linux-gnu/rustup-init -o /tmp/rustup-init && chmod +x /tmp/rustup-init && /tmp/rustup-init -y --profile minimal --default-toolchain 1.100.1
ENV PATH=/root/.cargo/bin:/opt/bun/bin:$PATH CARGO_NET_GIT_FETCH_WITH_CLI=true CARGO_BUILD_JOBS=4 CARGO_PROFILE_DEV_DEBUG=0
RUN npm install --prefix /opt/bun --no-audit --no-fund @oven/bun-linux-x64@1.4.5 && mkdir -p /opt/bun/bin && ln -s /opt/bun/node_modules/@oven/bun-linux-x64/bin/bun /opt/bun/bin/bun && bun --version && cargo --version
RUN apt-get install -y --no-install-recommends clang mold
RUN npm install --prefix /opt/node --no-audit --no-fund node@23.5.0
ENV PATH=/opt/node/node_modules/.bin:$PATH
COPY build.sh windmill-local.patch /build/
RUN bash /build/build.sh /build/windmill-local.patch /opt/windmill-local
ENV PATH=/opt/windmill-local/bin:$PATH
