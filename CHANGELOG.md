# Changelog

## Repository synchronization — 2026-12-26

- Publish the accumulated 1.4.11–1.6.8-r2 APK sources, Full/Lite/Resources profiles and isolated lab harnesses.
- Preserve the separate X28 23.05 port at 1.6.7-8: shared service controls, low-cost Overview and older-ucode write-result correction.
- Add isolated CI fixtures and explicit build/compatibility instructions for both tracks.
- Publish the PktMon/driver-accounting investigation and rejected trial results; no unverified radio, IRQ or timer workaround is enabled.
- Package publication does not upgrade a router or certify zero jitter.


## v1.6.8

- Reject overflowing zram and swap counters in the native detail reader and fall back to the existing ucode path. Leave dashboard reads and manual actions unchanged.
- r2: Check the 64-bit boundary only for a twentieth digit, avoiding division on ordinary counters.

## v1.6.7

- Read Full zram device details with a bounded native worker. Ambiguous kernel data falls back to the existing ucode reader. Preserve the existing `status` RPC response for compatibility.
- Load UCI zram settings only when the Settings section is opened. No polling, background task or automatic memory action was added.
- Preserve the same zram controls, traffic and pressure guards, and manual cache reclaim behavior.
- Validate the read path against a running OpenWrt VM and the Linksys device before installation.

## v1.6.6

- Explain why traffic safety blocks an action without adding any background reads.
- Show available RAM in the cache advisory and warn that later reads may refill dropped cache.
- Disable the Full zram Compact button when swap has no used pages; keep the backend and all other controls unchanged.
- Preserve the existing traffic, pressure, locking and cooldown guards.

## v1.6.4 experimental

- Defer reclaim and compact on elevated optional CPU or memory PSI.
- Avoid immediate repeated reads on cooldown and pressure rejection.
- Add isolated three-guest routed benchmarks, NAT verification and scheduler comparisons.

## v1.6.3 experimental

- Full reads procfs with a bounded reader and emits JSON in one write. Full no longer loads a C runtime on startup.
- Preserve the dedicated Compact RPC and lock, active swap, block device, pressure and ACL checks.
- Keep Lite, Resources, settings and the LuCI interface unchanged.
- Compare timestamped normal and stress windows with 1.6.2.

## v1.6.2 experimental

- Dedicated Full compact RPC with write ACL and compatibility path.
- Keep scheduling adjustment on manual operations only. Use single-threaded buffered reads and parse only required traffic columns.
- Add loaded zram comparisons and timestamped guest ICMP and RPC overlap measurements.

## v1.6.1 experimental

- End field scans once all requested keys have been found. Filter vmstat candidates before parsing.
- Use read-only pointer tables, integer counter formatting and link-time section removal.
- Drop repeated method metadata from the packaged action helpers and share repeated ucode constants.
- Lower CPU scheduling priority for the current RPC worker, including delegated actions.
- Defer reclaim and zram compact on positive I/O PSI some avg10. No background retries.
- Compare alternating read windows and isolated local ICMP, UDP and forwarded TCP echo.

## v1.6.0

- C readers for the dashboard, pressure, traffic, Lite and Resources.
- Fixed-path ucode delegation for zram details and manual operations.
- Separate signed x86_64 and aarch64_cortex-a53 packages and isolated network tests.

## v1.5.1

- Process mount records individually and retain only the four relevant mount points.
- Avoid duplicate memory and VM counter buffers. Read VM counters after zram inspection.

## v1.5.0

- Return the post-reclaim snapshot in the same RPC and show available RAM before and after.
- Add an optional pressure check, an estimated file cache budget and manual follow-up measurements in Full.
- Reduce counter parsing and mount processing. Bundle styles at build time.

## v1.4.20

- Render zram detail tables on first expansion and reuse them until refresh.
- Reject oversized or future cache timestamps in Full and Lite.
- Trim redundant tab rules and fix browser-specific meter colors in Lite and Resources.

## v1.4.19

- Align controls, tabs, dialogs and mobile settings across the LuCI views.

## v1.4.18

- Add on-demand English field help to Full using the current snapshot and local cache selection.

## v1.4.17

- Update Full Memory, Cache and zram views with snapshot meters, boot counters and device details.

## v1.4.16

- Group RAM and swap into one responsive overview with separate meters for free RAM, page cache and reclaimable slab.

## v1.4.15

- Redesigned the Full memory overview with a RAM gauge, free and cached memory, and explicit inactive swap status.

## v1.4.14

- Resources detects a read-only filesystem even when the mount options say `rw`.
- Full lists compressors for zram0 and preserves the saved selection.
- Lite reuses its stylesheet when LuCI renders the view again.

## v1.4.13

- Updated the Full, Lite and Resources interfaces for Vantage on desktop and mobile.
- Require CSS minification in the release build and remove unused Full styles.
- Cache reclaim defaults to reclaimable slab and leaves dirty-page writeback to the kernel.

## v1.4.10

### Changed

- Full, Lite, and Resources appear under Services. Bookmarks under Status still open and are hidden from the menu.
- Standalone APKs refresh RPC registrations during installation, upgrade and removal on a running OpenWrt system.
- The English interface uses the active LuCI theme's typography without bundled fonts. Swap stays on one line on narrow screens.
- Slab-only reclaim skips global write synchronization. Files and All synchronize first. All cache actions remain manual.

### Fixed

- Starting zram leaves an already initialized device untouched, and refuses unreadable device state. Missing zram counters are displayed separately from measured zeroes.
- Stopping zram refuses to call the stock service when it could also select an unrelated swap file.
- Opening zram details issues one request. Switching tabs and idling issue none.
- Resource values and labels stay inside their table cells on small screens. Both read buttons use the native LuCI control styling.

## v1.4.2

### Added

- A compact Full dashboard with a browser-side low-memory advisory and advanced tools on the same page.
- Local Vazir fonts and responsive Full panels for desktop and mobile, including right-to-left Persian layouts.
- A lightweight Resources read that skips filesystem-size queries. A separate control retains on-demand capacity readings.

### Changed

- Full and Lite refresh the view once after a request completes and disable their action buttons while the request runs.
- Resources retains the full `status` RPC and exposes `status_quick` for its lightweight read.

### Fixed

- Narrow-screen layout and clipped cache options in the Full controls.
- Extra `null` text and negative zero in the zram display.
- Keyboard focus after dismissing a Full confirmation dialog.

## Earlier releases

See the release notes for [1.4.0](docs/RELEASE-1.4.0.fa.md), [1.3.0](docs/RELEASE-1.3.0.fa.md), and earlier releases in [docs](docs).
