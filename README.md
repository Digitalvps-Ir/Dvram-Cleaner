[X28 · 1.7.0-1 · Release notes](ports/x28-23.05/RELEASE.fa.md)

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/dvram-hero-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/dvram-hero-light.svg">
  <img src="docs/assets/dvram-hero-dark.svg" alt="Dvram Cleaner — Memory, on your terms. On-demand OpenWrt LuCI tools." width="1280">
</picture>

# Dvram Cleaner

**A focused memory toolkit for your OpenWrt router.**<br>Inspect RAM. Understand cache. Manage zram. Stay in control.

[![Validate sources](https://github.com/Digitalvps-Ir/Dvram-Cleaner/actions/workflows/validate.yml/badge.svg)](https://github.com/Digitalvps-Ir/Dvram-Cleaner/actions/workflows/validate.yml) [![OpenWrt LuCI](https://img.shields.io/badge/OpenWrt-LuCI-0099c7?style=flat-square)](https://openwrt.org/docs/guide-user/luci/start) [![C and ucode](https://img.shields.io/badge/Core-C_%2B_ucode-237a5a?style=flat-square)](#how-it-works) [![License GPL-2.0-only](https://img.shields.io/badge/License-GPL--2.0--only-687782?style=flat-square)](COPYING)

[**Download**](#choose-your-build) &nbsp; · &nbsp; [**Features**](#the-toolkit) &nbsp; · &nbsp; [**Architecture**](#how-it-works) &nbsp; · &nbsp; [**Build & test**](#build--test) &nbsp; · &nbsp; [**فارسی**](README.fa.md)

</div>

[Optional X28 command-line tools and host monitor](ports/x28-23.05/targeted/README.md)

---

## Less background work. More deliberate control.

Dvram brings memory, cache and zram controls into LuCI with an English interface, responsive layouts and typography inherited from your theme, including **Vantage**. Reads happen on request. Memory-changing actions require confirmation.

**No resident Dvram worker · No scheduled cache drops · No bundled fonts · No background retry loop**

## The toolkit

| 🧠 Memory | 🧹 Cache | 🗜️ zram |
| :--- | :--- | :--- |
| RAM and swap overview, available memory and detailed counters when requested. | Three manual reclaim modes, contextual advice and before/after memory snapshots. | Device details, settings and confirmed manual actions with supported service integration. |
| **📊 Resources** | **⚙️ Native readers** | **🎨 Theme-aware UI** |
| Explicit resource and filesystem-capacity reads in the optional APK edition. | C readers with bounded parsing and fixed-path ucode delegation for supported operations. | Compact tabs and controls, mobile layouts and the active theme's typography. |

### Pick the interface you need

| Edition | What you get | LuCI menu |
| :--- | :--- | :--- |
| **Full** | Memory overview, cache tools and zram controls | `Services → Dvram Cleaner` |
| **Lite** | RAM/swap counters and manual cache reclaim | `Services → Dvram Cleaner Lite` |
| **Resources** | Resource counters and filesystem capacity | `Services → Dvram Resources` |

Full and Lite are alternatives. Resources is optional. **Lite and Resources are currently published in the OpenWrt 25.12 APK track; the X28 IPK track publishes Full only.**

## Choose your build

> [!IMPORTANT]
> Match the **firmware, architecture and package manager**. The APK and X28 IPK tracks are separate; a higher version number does not make one compatible with the other.

| | OpenWrt 25.12 | X28 vendor OpenWrt 23.05.5 |
| :--- | :--- | :--- |
| **Version** | `1.6.8-r2` | `1.6.7-12` pre-release |
| **Format** | Signed **APK** | **IPK** / opkg |
| **Architecture** | `x86_64` or `aarch64_cortex-a53` | `aarch64_generic` |
| **Editions** | Full · Lite · Resources | Full · optional zram service adapter |
| **Source** | [Repository root](luci-app-dvram-cleaner) | [X28 port](ports/x28-23.05) |
| **Status** | Experimental; existing lab packages | Previously verified installed payload; network acceptance open |
| **Get started** | [Download APK archives](https://github.com/Digitalvps-Ir/Dvram-Cleaner/releases/tag/v1.6.8-r2) | [Download X28 IPKs](https://github.com/Digitalvps-Ir/Dvram-Cleaner/releases/tag/x28-v1.6.7-12) |

[X28 r12 benchmarks](docs/X28-R12.fa.md) · [X28 mobile previews and field report](docs/X28-R10.fa.md)

<details>
<summary><strong>Installer sizes & package verification</strong></summary>

These are installer bytes, **not installed footprint or runtime RAM**.

| Package | x86_64 APK | aarch64_cortex-a53 APK | X28 IPK |
| :--- | ---: | ---: | ---: |
| Full | 18,289 B | 18,018 B | 21,376 B |
| Lite | 6,573 B | 6,619 B | — |
| Resources | 5,978 B | 6,103 B | — |
| Optional X28 zram adapter | — | — | 989 B |

Each release includes **SHA256SUMS** and the source archive. Architecture-specific APK ZIPs also include their internal checksums and signing public key. Verify checksums and establish trust in the public key before installation. Details: [package manifest](docs/validation/publication-assets.json) and [validation notes](docs/PUBLICATION-2026-12-26.md).

The optional X28 adapter provides/conflicts with `zram-swap`; review the existing vendor service before replacing it.

</details>

## How it works

```mermaid
flowchart TD
    UI["LuCI panel · explicit request"] --> RPC["rpcd · access controls"]
    RPC --> READ["C readers · bounded parsing"]
    RPC --> ACT["Manual action · user confirmation"]
    READ --> DATA["Kernel memory / swap / resource data"]
    ACT --> GUARD["Shared lock + cooldown + available pressure / traffic guards"]
    GUARD --> APPLY["Supported native action or fixed-path ucode helper"]
    APPLY --> RESULT["Result returned to the panel"]
    DATA --> RESULT
    classDef panel fill:#102d29,stroke:#39b886,color:#eefbf5
    classDef step fill:#122532,stroke:#6593ad,color:#f0f7fc
    class UI,RESULT panel
    class RPC,READ,ACT,DATA,GUARD,APPLY step
```

The diagram summarizes the two build tracks; exact RPC paths differ. On **X28**, Overview reads `/proc/meminfo` without VM-counter, PSI or interface sampling. Full counters remain available on demand. Confirmed settings and boot writes reuse their returned result to avoid redundant reads.

## Built to be measured

| Evidence | What it establishes |
| :--- | :--- |
| **Native guard fixtures** | Rejection paths, input checks and exact dispatch rules in private test filesystems |
| **X28 UI & service fixtures** | Request behavior, draft retention and shared service routing |
| **WSL rebuild comparison** | X28 rebuilt IPK payloads match the preserved originals |
| **Six APK signatures** | Existing packages verify against their matching public key |
| **[GitHub Actions](https://github.com/Digitalvps-Ir/Dvram-Cleaner/actions/workflows/validate.yml)** | Repeatable isolated checks on pushes and pull requests |

Read the [publication validation](docs/PUBLICATION-2026-12-26.md) for scopes and results. Fixtures and VM timings are not physical-router network acceptance.

> [!NOTE]
> **Free RAM is not the whole goal.** Reclaiming clean cache can cause later reads and increase I/O or CPU. Missing optional sensors do not prove an action is latency-safe. Cache reclaim and Compact are not scheduled automatically.

<details>
<summary><strong>Network investigation — what is still open?</strong></summary>

The live X28 investigation identified an approximately **16 ms `hw_nat` accounting callback** on CPU0 and a separate **603 ms late packet** in the NIC/radio path. Moving IRQs, suppressing scans and relocating the timer did not establish all CPU, throughput and latency requirements. Those experiments were restored and **are not shipped as fixes**.

No zero-jitter, zero-loss or unchanged-throughput guarantee is made. A second client or wired control was unavailable; PktMon alone cannot separate the Windows adapter, RF conditions and vendor radio firmware for the remaining gap.

[Read the complete report](docs/X28-PKTMON-2026-12-26.fa.md) · [Inspect the separate lab tools](labs/windows-pktmon)

</details>

## Build & test

| Guide | Start here |
| :--- | :--- |
| **OpenWrt 25.12** | [Installation, signatures, SDK build and isolated lab](docs/OPENWRT-25.12.md) |
| **X28 / 23.05** | [IPK compatibility, dependencies and build prerequisites](ports/x28-23.05/README.md) |
| **Release history** | [Changelog](CHANGELOG.md) · [X28 release notes](ports/x28-23.05/RELEASE.fa.md) |

Run the isolated checks on Linux or WSL:

```sh
python3 tests/compact-fixture.py

(cd ports/x28-23.05/source &&   python3 tests/compact-fixture.py &&   python3 tests/service-fixture.py)

node ports/x28-23.05/test-ui.cjs
```

The generic build requires its documented SDK, minifiers and your signing key. The X28 build uses Clang and AArch64 GNU binutils. Builds do not connect to a router. Historical QEMU harnesses require their own lab fixtures; keep them separate from production devices.

<details>
<summary><strong>Repository map</strong></summary>

```text
Dvram-Cleaner/
├── luci-app-dvram-cleaner/   Full LuCI source + ucode fallback
├── profiles/                Lite + Resources
├── tools/                   Native readers, guards + build tools
├── tests/                   Isolated fixtures + historical lab harnesses
├── ports/x28-23.05/         Matching X28 source, builder + service adapter
├── labs/windows-pktmon/     Separate diagnostic tools
└── docs/                    Guides, validation + investigation reports
```

The source archive includes both tracks. It excludes credentials, signing private keys, live router configuration backups and raw household packet captures. Screenshots under `docs/screenshots` are historical, not previews of the latest build. The header artwork is an illustration, not a dashboard or performance measurement.

</details>

---

<div align="center">

**Dvram Cleaner** · Built by [DigitalVPS](https://github.com/Digitalvps-Ir)<br>[GPL-2.0-only](COPYING) · [Report an issue](https://github.com/Digitalvps-Ir/Dvram-Cleaner/issues) · [فارسی](README.fa.md)

</div>


## DvTools 0.5.1

The optional unified DvTools view opens the full Dvram controls from its memory tab. Keep the existing safety checks and back up before package changes.
