# Changelog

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
