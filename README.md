# Dvram Cleaner

Dvram Cleaner is an on-demand memory utility for LuCI on OpenWrt 25.12. The dashboard reads memory on request. Cache reclaim and zram changes require confirmation. Dvram starts no periodic polling task or resident worker.

[Signed APKs for v1.4.2](https://github.com/Digitalvps-Ir/Dvram-Cleaner/releases/tag/v1.4.2) · [راهنمای فارسی](README.fa.md) · [Screenshot gallery](docs/SCREENSHOTS.fa.md)

| Package | LuCI menu | Features |
| --- | --- | --- |
| `luci-app-dvram-cleaner` | Status → Dvram Cleaner | Compact RAM and swap overview, three manual cache-reclaim modes, and zram controls for devices with `zram-swap` |
| `luci-app-dvram-cleaner-lite` | Status → Dvram Cleaner Lite | RAM and swap counters with manual cache reclaim |
| `luci-app-dvram-resources` | Status → Dvram Resources | On-demand resource counters and a separate read for filesystem capacity |

<img src="docs/screenshots/01-full-desktop-fa.png" alt="Dvram Cleaner Full with Persian localization in LuCI" width="920">

## Install on OpenWrt 25.12

Extract the release archive and transfer the chosen APK files, `SHA256SUMS`, and the release public key to a temporary directory on the device. For the command below, copy the complete archive contents so the checksum list can be checked in one pass. Root access and LuCI's standard package dependencies are required.

```sh
cd /tmp/dvram-cleaner
sha256sum -c SHA256SUMS || exit 1
keys=$(mktemp -d /tmp/dvram-keys.XXXXXX)
trap 'rm -rf "$keys"' EXIT
cp /etc/apk/keys/* dvram-cleaner-release.pem "$keys/"
apk --keys-dir "$keys" add \
  ./luci-app-dvram-cleaner-1.4.2-r1.apk \
  ./luci-i18n-dvram-cleaner-fa-1.4.2-r1.apk && /etc/init.d/rpcd reload
```

The second APK is the optional Persian translation. When upgrading an existing translation, pass the app and its matching translation to APK together. Lite and Resources each work as separate packages. The installer uses a temporary key directory.

## Verification

The release was tested on OpenWrt 25.12.6 in isolated x86_64 and ARM64 virtual machines, with responsive checks in Chromium and WebKit. The virtual network benchmark did not establish the requested 0.5 ms latency bound. Cache reclaim can increase disk I/O, and zram operations can use CPU while they run. [Release measurements](docs/RELEASE-1.4.2.fa.md)

The code is licensed under GPL-2.0-only. The bundled Vazir font files retain their OFL-1.1 license and attribution.
