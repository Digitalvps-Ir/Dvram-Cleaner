# Dvram Cleaner

Dvram Cleaner is an on-demand memory utility for LuCI on OpenWrt 25.12. The dashboard reads memory on request. Cache reclaim and zram changes require confirmation. Dvram starts no periodic polling task or resident worker.

File-cache reclaim synchronizes pending writes first. Slab-only reclaim skips that synchronization. Dvram checks that the default zram device is empty before asking OpenWrt to start swap.

Dvram's interface is English. When Vantage is active, Dvram uses the theme's typography for text, controls, and measurements. The app includes no font files.

| Package | LuCI menu | Features |
| --- | --- | --- |
| `luci-app-dvram-cleaner` | Services → Dvram Cleaner | Compact RAM and swap overview, three manual cache-reclaim modes, and zram controls for devices with `zram-swap` |
| `luci-app-dvram-cleaner-lite` | Services → Dvram Cleaner Lite | RAM and swap counters with manual cache reclaim |
| `luci-app-dvram-resources` | Services → Dvram Resources | On-demand resource counters and a separate read for filesystem capacity |

Each entry appears when its APK is installed and the LuCI session has access to it. On Vantage mobile, open **Services** in the bottom bar. The direct Full path is `/cgi-bin/luci/admin/services/dvram-cleaner`. Older bookmarks under `/cgi-bin/luci/admin/status/` continue to work.

[GitHub release](https://github.com/Digitalvps-Ir/Dvram-Cleaner/releases/tag/v1.4.10) · [Screenshots](docs/SCREENSHOTS.fa.md)

## Install on OpenWrt 25.12

Extract the release archive and transfer the files to `/tmp/dvram-cleaner` on the device so the complete checksum list can be checked. Root access and LuCI's standard package dependencies are required. The 1.4.10 release uses a new signing key, included in the archive as `dvram-cleaner-release.pem`.

```sh
cd /tmp/dvram-cleaner
sha256sum -c SHA256SUMS || exit 1
keys=$(mktemp -d /tmp/dvram-keys.XXXXXX)
trap 'rm -rf "$keys"' EXIT
cp /etc/apk/keys/* dvram-cleaner-release.pem "$keys/"
apk --keys-dir "$keys" add ./luci-app-dvram-cleaner-1.4.10-r1.apk
```

Lite and Resources are independently installable. For Lite use `luci-app-dvram-cleaner-lite-1.4.10-r1.apk`. For Resources use `luci-app-dvram-resources-1.4.10-r1.apk`. The APK refreshes LuCI's RPC registrations on a running system. Reload the browser page to see the Services entries.

If the older translation package for the edition being upgraded is installed, remove it before installing the new app. Those packages depend on the exact older application version. APK removes their translation files and any packaged fonts. LuCI's global language is independent of this step.

| Edition being upgraded | Older package to remove if present |
| --- | --- |
| Full | `luci-i18n-dvram-cleaner-fa` |
| Lite | `luci-i18n-dvram-cleaner-lite-fa` |
| Resources | `luci-i18n-dvram-resources-fa` |

## Source archive

The code is licensed under GPL-2.0-only. Create a buildable source archive with the command below.

```sh
sh tools/source-archive.sh /path/to/Dvram-Cleaner-source.tar.xz
```
