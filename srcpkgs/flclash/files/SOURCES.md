# FlClash 0.9.5 sources

VCN repackages the Linux DEBs from the [upstream release](https://github.com/chen08209/FlClash/releases/tag/v0.9.5).

- [FlClash source, including the Linux helper and build scripts](https://github.com/chen08209/FlClash/tree/deba70d80d2af509171f9c6465de9d14719f0399)
- [Clash.Meta source at the pinned submodule commit](https://github.com/chen08209/Clash.Meta/tree/fea29264f541cba170bb8b7dda84697aa1dbcc3b)
- [Upstream workflow used to build the release](https://github.com/chen08209/FlClash/blob/deba70d80d2af509171f9c6465de9d14719f0399/.github/workflows/build.yaml)
- [VCN XBPS template and launcher](https://github.com/voidlinuxcn/void-packages/tree/main/srcpkgs/flclash)

The FlClash source checkout uses a gitlink for the core. Initialize submodules
recursively to build it, using HTTPS for GitHub submodules if you do not use SSH.
