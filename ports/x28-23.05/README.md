# X28 / OpenWrt 23.05 port — 1.6.7-12

This Full application targets a ZLT X28 running vendor OpenWrt 23.05.5, Linux 4.19.205, aarch64_generic. It is not a firmware image or a universal OpenWrt IPK.

`source/` preserves the readable C, ucode, UI, ACL and menu sources. `source/zram.init` is the optional 32-2 service adapter. It delegates to the same guarded backend; it is not a separate unguarded swapoff script.

[1.6.7-12 field report](../../docs/X28-R12.fa.md) · [1.6.7-11 benchmarks](../../docs/X28-R11.fa.md) · [Carbon UI previews and field report](../../docs/X28-R10.fa.md)

Reclaim and Compact check the vendor soc_max sensor before and after the traffic gate. Missing or invalid readings and temperatures at or above 85 °C block the operation. Overview adds no sensor polling.

## Refresh and traffic

Version 12 also coalesces Refresh immediately after loading. The short-lived Full worker requests lower scheduling priority for explicit traffic sampling as well as mutations. This does not change networking, the rpcd daemon priority or the system scheduler configuration. The Memory tab reports kernel movable allocation stalls and pages scanned for direct reclaim when available. Advanced check detects increases between counter samples, without treating missing counters as zero.

Repeated manual reads of the same kind share a three-second window in the current view. An advanced response covers lighter reads during that window. Failed reads may be retried immediately. No background timer is installed.

Cache Refresh calls `status_overview`. Advanced check calls `check` for memory, VM events and optional PSI. The read-only `traffic` method adds separate `wan` (ccmni1) and `lan` (br-lan) values. Each value sums RX and TX bytes at that interface. The UI shows changes over the time between clicks. Missing interfaces stay unavailable. A counter reset starts a new baseline. These scopes can overlap and hardware offload can bypass software counters.

**RPC migration** — clients reading `check.traffic` must request `traffic` and use the per-interface fields. Ordinary reads never trigger reclaim. The write-side traffic checks still include every interface.

## Packages

- `luci-app-dvram-cleaner_1.6.7-12_aarch64_generic.ipk`
- `zram-swap-x28_32-2_all.ipk` — optional, provides/conflicts with zram-swap; **not** a generic dependency to install blindly over another vendor service.

Download from the X28 GitHub release. Compare SHA256SUMS, inspect dependencies, then install the application with the device's standard opkg workflow. Do not force incompatible dependencies or architecture. This repository sync does not install or change anything on a router. The service adapter is separate because replacing a vendor boot service requires device-specific review.

## Build on Linux / WSL

Prerequisites: Zopfli 1.0.3 (build host only), Python 3, Node, Clang, GNU AArch64 binutils (`binutils-aarch64-linux-gnu`), terser and esbuild in a node_modules directory, and LuCI's compiled `jsmin` utility. Building does not use a router connection or a private signing key.

```sh
export DVRAM_JS_MODULES=/absolute/path/to/node_modules
export DVRAM_JSMIN=/absolute/path/to/luci/modules/luci-base/src/jsmin
python3 build.py
node test-ui.cjs
(cd source && python3 tests/compact-fixture.py && python3 tests/service-fixture.py)
```

The SDK/compiler versions and compression library can affect byte-for-byte package hashes. Existing released IPKs were built with Python 3.14.10/zlib 1.4; another zlib may produce different compressed bytes with the same payload. Compare unpacked payload hashes as well. Generated stage and minified intermediates are ignored by Git.

The small Overview avoids VM-counter/PSI/interface reads. Memory/Check remain explicit full reads. The ucode writer validates byte count and seek(0) so the older library's erroneous flush result cannot falsely reject a successful write. The lock, shared guards and confirmation model remain intact.

[Original acceptance notes](RELEASE.fa.md) · [Later network investigation](../../docs/X28-PKTMON-2026-12-26.fa.md)

The later investigation does not establish a complete RF/latency fix. Experimental IRQ/scan/timer changes are not part of this package.
