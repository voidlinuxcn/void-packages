# Void Linux CN packages

Unofficial community packaging overlay for Void Linux. Not affiliated with the Void Linux project.

## Binary repository

Native glibc builds for x86_64 and aarch64. Choose one mirror in `/etc/xbps.d/20-voidlinuxcn.conf`:

```ini
repository=https://gitlab.com/api/v4/projects/89736315/packages/generic/xbps/current
```

or:

```ini
repository=https://github.com/voidlinuxcn/void-packages/releases/download/repo-xbps
```

Verify the repository key before accepting it. XBPS fingerprint: `62:5a:f4:ab:ac:6b:22:e1:6f:fa:30:1a:8e:d5:04:e0`. The SHA-256 of the PEM public key (`repo-public.pem`) is `2a0800c9c7107ce4f3cbf6b0b21b9d8b8c45bcd741d5755273e4320d20729c75` (not the XBPS key fingerprint displayed by the client).

## Build and publish

Recipes live under `srcpkgs/` and use official Void xbps-src. Build workflow creates native artifacts; Publish workflow automatically publishes successful main builds or accepts an existing successful run ID. Published package filenames are immutable: bump revision to replace a build. Each package name and architecture retains only the newest version according to XBPS version comparison. GitHub Release is the primary copy; GitLab is a public generic registry mirror. Package files/signatures precede index updates. GitHub obsolete package assets and signatures are pruned after both indexes pass remote validation. GitLab runs its own daily scheduled cleanup using the short-lived CI job token, with a one-hour grace period. The cleanup verifies both public manifests and index checksums before deleting obsolete package files and duplicate indexes. No personal access token is required.

Required repository secrets: XBPS_PRIVATE_KEY and GITLAB_DEPLOY_TOKEN. The latter is restricted to the GitLab package registry. GitLab CI is used only for scheduled mirror cleanup, not for builds or publication.

Initial packages: Dux and DMS. See upstream/README.md for provenance.

### vcn

Install with `sudo xbps-install -S vcn`. Use `vcn search qq` to search both
XBPS repositories and local-build recipes, or `vcn --help` for command usage.
The [source catalog](https://github.com/voidlinuxcn/source-packages) maintains
the helper and the recipes it builds locally.

### ydotool

Install with `sudo xbps-install -S ydotool`. The package includes the upstream AGPL-3.0-or-later license, source archive and Void build recipe under `/usr/share/ydotool/source`. The runit service is opt-in. To let one user send input, set `YDOTOOL_SOCKET_OWNER` in `/etc/sv/ydotoold/conf` to their numeric UID:GID, then enable `/etc/sv/ydotoold` and set `YDOTOOL_SOCKET=/run/ydotoold/socket` for the client. The socket mode is 0600.

### iio-niri

Install with `sudo xbps-install -S iio-niri`. It uses the system D-Bus
`net.hadess.SensorProxy` service, provided by iio-sensor-proxy on typical
systems or zhiyu-sensord on the Zhiyu tablet.

Add this to your Niri configuration, using the internal output name shown by
`niri msg outputs`:

```kdl
spawn-at-startup "iio-niri" "listen" "--monitor" "DSI-1"
```

Use `iio-niri msg toggle-lock-rotation` to toggle rotation lock and
`iio-niri msg print-state` to check its current state.

### Dux Modular Shell development snapshots

`dms-git` builds a pinned commit from Dux's `master` for x86_64 and
aarch64. It embeds the matching QML submodule and uses the packaged
`dux-qt-base` runtime. The stable `dms` package remains available.
Both packages install the `dms` command and use the same user configuration.
To switch an existing install, back up your DMS configuration, then run:

```sh
sudo xbps-remove dms
sudo xbps-install -S dms-git
dms restart
```

To go back to stable, remove `dms-git` and install `dms`. To publish a newer
snapshot, update the shell commit and the QML gitlink in the template, refresh
both archive checksums, and advance the version using the shell commit's UTC
timestamp.

### GUI.for.Clash and GUI.for.SingBox

Install `gui-for-clash` or `gui-for-singbox` with XBPS. Both are available for
x86_64 and aarch64 on glibc. VCN packages the upstream release binaries with
desktop launchers and Void runtime dependencies. The templates pin the matching
GPL-licensed source archives and install their license.

The clients manage their proxy cores separately. Use the app's core settings to
install Mihomo or sing-box, and import a profile before starting it.

- [GUI.for.Clash source and releases](https://github.com/GUI-for-Cores/GUI.for.Clash/releases)
- [GUI.for.SingBox source and releases](https://github.com/GUI-for-Cores/GUI.for.SingBox/releases)

### FlClash

Install `flclash` with XBPS on glibc x86_64 or aarch64. The package includes
the upstream proxy core and records the corresponding source commits in
`/usr/share/doc/flclash/SOURCES.md`.

The launcher selects Flutter's GTK/OpenGL rendering path on Wayland to work
around a black window seen with fractional scaling on Niri. To start one
session under XWayland, use `GDK_BACKEND=x11 flclash`. The package does not
install a runit service. Privileged TUN and Wayland global hotkeys were not
verified.

### Clash Verge Rev

Install `clash-verge-rev` with XBPS on glibc x86_64 or aarch64 and launch
`clash-verge`. When the upstream system service dialog appears on Void, select
**Continue with Sidecar** to start the unprivileged Mihomo core for that session.
This mode was tested with a local HTTP request through the proxy on aarch64.

The package does not install a runit service. The upstream repair action
expects systemd, and service mode and TUN are unavailable on the tested
configuration. Use a short `XDG_DATA_HOME` if the Sidecar socket path exceeds
the Unix-domain socket length limit.
