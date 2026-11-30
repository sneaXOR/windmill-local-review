# Source and license notices

The [Windmill patch](windmill-local.patch) derives from Windmill and its [libSQL draft #7662](https://github.com/windmill-labs/windmill/pull/7662). The patch targets public Windmill commit `ca1cb13ad9c349413bd8cff26ebe694595f1f0cf`. Windmill Labs' [license terms](licenses/windmill/LICENSE), [notice](licenses/windmill/NOTICE), [AGPL](licenses/windmill/LICENSE-AGPL) and [Apache license](licenses/windmill/LICENSE-APACHE) accompany those sources. The build, demo and reproduction code in this repository is made available under the [AGPLv3](licenses/windmill/LICENSE-AGPL).

The [KUnit fixture](kunit) comes from [kdevops-ng at `3188f7a`](https://github.com/dagomez137/kdevops-ng/tree/3188f7a17bcb0b843554befe8e16a308783fe3d3), with [original file hashes](kunit/upstream-sha256.json) and [upstream licensing](kunit/COPYING). The fixture preserves the collector, shared helper, reporter and judge. The checkout overlay stubs VM and Grafana calls, removes worker routing and the failure cleanup module, and changes the collector's KTAP binding to reproduce the failure.

The PGlite reproduction downloads the public experimental launcher and the exact unmodified CE binary from upstream. Neither binary is distributed here.
