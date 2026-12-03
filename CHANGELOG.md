# Changelog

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
