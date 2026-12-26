# Dvram Cleaner

On-demand memory, cache, zram and resource tools for OpenWrt LuCI. English interface, responsive layouts and typography inherited from the active theme, including Vantage. No bundled fonts, resident Dvram daemon, scheduled cache drops or automatic retry loop.

This repository was synchronized with the local development work on **2026-12-26**. The previous public source was 1.4.10. Two build tracks are available; version numbers alone do not make their packages interchangeable.

| Track | Source | Package format | Status |
|---|---|---|---|
| OpenWrt 25.12, Full / Lite / Resources | Repository root, **1.6.8-r2** | Signed APK; separate x86_64 and aarch64_cortex-a53 archives | Experimental; existing lab packages, not newly accepted on every physical router |
| ZLT X28 vendor OpenWrt 23.05.5, kernel 4.19.205 | [ports/x28-23.05](ports/x28-23.05), **1.6.7-8** | IPK, aarch64_generic | Installed payload previously verified on X28; end-to-end network acceptance remains open |

Download packages and checksums from [Releases](https://github.com/Digitalvps-Ir/Dvram-Cleaner/releases). Check the actual firmware, architecture and package manager before choosing a build. Full and Lite are alternatives. Resources is optional in the 25.12 track. The X28 track currently publishes Full and a separate, optional zram service adapter; it does not publish X28 Lite/Resources IPKs.

## Interface and behavior

- **Services → Dvram Cleaner**: memory/swap overview, detailed Memory and Cache panels, confirmed manual reclaim and zram settings/actions.
- **Services → Dvram Cleaner Lite**: smaller RAM/swap and manual-reclaim interface, in the APK track.
- **Services → Dvram Resources**: explicit resource and filesystem-capacity reads, in the APK track.
- Manual operations use locking, cooldown and available pressure/traffic guards. Missing optional sensors are not a guarantee of safe latency.
- The X28 Overview reads only meminfo; full VM counters remain available on demand. Saving confirmed settings avoids unnecessary follow-up reads.
- Reclaiming clean cache can require later reads and increase I/O. Free RAM alone is not a measure of network quality. Reclaim and zram Compact are not scheduled automatically.

## Changes since the previous public source

The [changelog](CHANGELOG.md) covers the UI revisions, minification, C/ucode hybrid readers, bounded resource parsing, native Compact guards, lazy zram details and overflow checks through 1.6.8-r2. The X28 port adds shared service guards, reduced Overview work and a write-result fix for its older ucode implementation. See [X28 release notes](ports/x28-23.05/RELEASE.fa.md).

The historical screenshots under docs/screenshots show older releases and are not an acceptance preview of these builds.

## Installation and building

- [OpenWrt 25.12 installation, APK signature verification and development lab](docs/OPENWRT-25.12.md)
- [X28 IPK installation, source and build prerequisites](ports/x28-23.05/README.md)
- [Publication validation and package manifest](docs/PUBLICATION-2026-12-26.md)

The source archive includes both tracks. It does not contain signing private keys, modem credentials, router configuration backups or raw household packet captures. Generic APK builds require your own signing key and the documented SDK/minifier toolchain. X28 uses Clang and the AArch64 GNU linker; its build creates packages locally and does not connect to a router.

## Network investigation: unresolved limits

The [live X28 PktMon report](docs/X28-PKTMON-2026-12-26.fa.md) identifies an approximately 16 ms hw_nat accounting callback on CPU0, and a separate 603 ms late packet in the NIC/radio path. Moving IRQs, suppressing scans and relocating the timer did not establish all CPU/throughput/latency requirements, so those experiments were restored. They are **not shipped as fixes**.

No zero-jitter, zero-loss or unchanged-throughput guarantee is made. A second client or wired control was unavailable. PktMon cannot independently distinguish the Windows adapter, RF conditions and vendor radio firmware for that remaining gap. [Lab tools](labs/windows-pktmon) are separate from the installed application.

## Local checks

```sh
python3 tests/compact-fixture.py
(cd ports/x28-23.05/source && python3 tests/compact-fixture.py && python3 tests/service-fixture.py)
node ports/x28-23.05/test-ui.cjs
```

These are isolated fixture tests; they are not live WAN or RF benchmarks. The CI workflow runs these checks without router credentials. Historical QEMU benchmark scripts require their own documented firmware/toolchain fixtures and should not be pointed at production devices.

GPL-2.0-only; see [COPYING](COPYING).
