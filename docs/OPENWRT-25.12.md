# OpenWrt 25.12 build: Dvram Cleaner 1.6.8-r2

This build targets OpenWrt 25.12 with musl and 4 KiB pages. Choose the exact architecture reported by the package manager. Each archive contains identically named files specific to its architecture. Do not mix archives. Full and Lite are alternatives. Resources is optional.

Full dispatches status_summary and check directly in C. Lite dispatches status in C. Resources uses a bounded parser for mountinfo and native statvfs for local filesystems. It no longer executes df. Full status includes zram configuration and uses the existing ucode implementation. Reclaim and legacy zram actions replace the dispatcher process with a fixed ucode helper using exec. No shell is used for dispatch. Never install a standalone helper or a binary copied from another architecture.

These are experimental builds. The time and RSS results are for a simulated router. Manual reclaim can increase I/O. Avoid using it during latency-sensitive traffic.

Dvram Cleaner is an on-demand memory utility for LuCI on OpenWrt 25.12. The dashboard reads memory on request. Cache reclaim and zram changes require confirmation. Dvram starts no periodic polling task or resident worker.

The cache advisory uses the existing memory snapshot to show available RAM and the possibility of later cache refill. When the kernel's traffic check rejects an action, the UI says that no action ran. Full disables its Compact button while zram swap has no used pages. These are presentation safeguards and add no RPC, timer or background process. Full reads zram device details through the new `status_devices` RPC with a bounded native worker; if kernel data is ambiguous, it falls back to the existing ucode reader. The original `status` RPC retains its complete response for callers that use it. The panel fetches UCI settings only when the Settings section is opened.

The kernel reclaims clean cache on request and keeps dirty pages. Dvram leaves filesystem writeback to the kernel and defaults the manual selector to reclaimable slab. Cache reconstruction can raise I/O or CPU temporarily. Manual zram actions target zram0. Optional boot activation uses the native OpenWrt service. Saving zram settings uses UCI formatting and may remove comments from the system configuration.

Dvram's interface is English. When Vantage is active, Dvram uses the theme's typography for text, controls, and measurements. The app includes no font files.

| Package | LuCI menu | Features |
| --- | --- | --- |
| `luci-app-dvram-cleaner` | Services → Dvram Cleaner | Compact RAM and swap overview, three manual cache-reclaim modes, and zram controls for devices with `zram-swap` |
| `luci-app-dvram-cleaner-lite` | Services → Dvram Cleaner Lite | RAM and swap counters with manual cache reclaim |
| `luci-app-dvram-resources` | Services → Dvram Resources | On-demand resource counters and a separate read for filesystem capacity |

Each entry appears when its APK is installed and the LuCI session has access to it. On Vantage mobile, open **Services** in the bottom bar. The direct Full path is `/cgi-bin/luci/admin/services/dvram-cleaner`. Older bookmarks under `/cgi-bin/luci/admin/status/` continue to work.



## Checking pressure in Full

Open Cache and press Refresh. This single read adds the 10-second memory and I/O PSI averages if the kernel exports them. A dash means unavailable. A nonzero I/O sample disables the button in that view until refreshed. This is a snapshot and cannot guarantee safe latency. Other callers and Lite do not apply this UI check.

A second manual refresh shows the difference in combined RX and TX bytes across non-loopback interfaces. Bridges, tunnels and physical interfaces may count the same bytes more than once. Interface changes and resets invalidate comparisons. This is an activity indicator, not a WAN speed or packet loss measurement.

The clean file estimate subtracts shared memory and dirty pages from Cached. Kernel state, concurrent allocations and writeback affect the actual result. After a successful reclaim, Full and Lite display MemAvailable immediately before and after the write. A subsequent manual refresh in Full compares Cached with the post-action value. These readings stay in the page and never start a polling loop. Use the existing zram estimated savings figure to compare original bytes with allocated RAM.

## Install on OpenWrt 25.12

Extract the release archive and transfer the files to `/tmp/dvram-cleaner` on the device so the complete checksum list can be checked. Root access and LuCI's standard package dependencies are required. Verify the included public key `dvram-cleaner-release.pem` against a trusted fingerprint before installation.

```sh
cd /tmp/dvram-cleaner
sha256sum -c SHA256SUMS || exit 1
keys=$(mktemp -d /tmp/dvram-keys.XXXXXX)
trap 'rm -rf "$keys"' EXIT
cp /etc/apk/keys/* dvram-cleaner-release.pem "$keys/"
apk --keys-dir "$keys" add ./luci-app-dvram-cleaner-1.6.8-r2.apk
```

Lite and Resources are independently installable. For Lite use `luci-app-dvram-cleaner-lite-1.6.8-r2.apk`. For Resources use `luci-app-dvram-resources-1.6.8-r2.apk`. The APK refreshes LuCI's RPC registrations on a running system. Reload the browser page to see the Services entries.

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

## Building the hybrid APKs

Use build.sh from the archive root for the hybrid release. The LuCI package folder alone is an input to this build. Build each architecture separately and save dist before switching. Set DVRAM_ARCH to x86_64 or aarch64_cortex-a53, DVRAM_CC to a matching compiler, and DVRAM_STRIP to a matching GNU strip with --strip-section-headers. For a cross-compiler that needs a target and linker selection, set DVRAM_CC_FLAGS. Set DVRAM_ESBUILD, DVRAM_TERSER and DVRAM_ZOPFLI to the host tool executables for the optimized build. Provide an OpenWrt SDK with apk, LuCI sources and your own signing key.

```sh
sh build.sh "$SDK" "$LUCI" "$SIGNING_KEY"
```

The sample compiler wrapper in tools/lab-cc.sh uses GCC for x86 and Clang with cross-binutils for ARM. LAB contains unpacked musl-dev and musl packages, with ARM equivalents under arm. Lite and Resources use dynamic musl. Full uses a Linux LP64 freestanding PIE with a small syscall wrapper and target musl headers. It has separate RX and RW segments, an NX stack, a kernel-seeded stack protector and no runtime relocations. The helper for settings, detailed status and other actions still requires ucode. The x86 and ARM code use different Linux entry conventions. Require readelf and a compiler with -Oz and global stack guard support. For ARM the supplied wrapper selects the tiny code model. The test guest accepts the included release key only in a temporary directory.

For the x86 tests compile tests/status-cost.c, tests/echo.c, tests/udp-test.c, tests/ping.c and tests/netload.c statically in one temporary folder as probe, echo, udp-test, ping and netload. Run tests/hybrid.py with paths to base.img, the 1.6.2 x86_64 APK folder, output folder with x86_64 APKs, probe and echo. tests/hybrid-150.py compares 1.5.0 using serial commands. Network probes use local QEMU forwarding and UDP to the guest's own address. tests/resources.py requires a test fixture compiled from tools/reader.c with -DRESOURCES, replacing /proc/self/mountinfo and /proc/pressure/io with /tmp/res-mounts and /tmp/res-psi in a private test copy.

## 1.6.3 scheduling and reproducibility

Manual mutations request a nice increment of 10 after dispatch validation. This is a process-local best effort. A positive I/O PSI some avg10 defers manual reclaim and zram compact before the write. Missing PSI keeps the original manual behavior. This signal describes recent I/O stalls and cannot detect every burst of network traffic. Do not schedule cache drops. The OS may need to refill clean cache later.

Run tests/alternating.py with the same arguments as tests/hybrid.py. It alternates only read workers. ICMP and UDP stay inside the guest, while TCP goes through QEMU user networking on localhost. Each normal window sends one pair of requests per second and stress sends twenty pairs per second. Jitter is the average absolute change between adjacent RTTs. tests/summarize.py takes the output directory and gives each window equal weight.

Compile tests/action-cost.c statically as action beside probe. tests/actions.py takes base.img, the prior x86_64 package directory, the output directory, action and the matching offline zram module directory. It measures real Slab and empty zram compact operations in a disposable guest. Between actions it rechecks the native check path while respecting the cooldown.
Pass --compact as the final argument to tests/actions.py to run the independent 80-call empty zram compact comparison.

## Compact path and network traces

The Full UI now sends the write-only compact method after confirmation. The native worker checks the shared lock, init script, active swap, block device and I/O pressure before a single fixed sysfs write. Legacy zram_action remains supported by ucode. The base LuCI tree has a ucode fallback for compact. Reload LuCI after updating.

For --compact compile pageout.c with sleep(90) in place of sleep(12) as pageout-long beside action. The benchmark includes empty and populated zram and a separate check repeat. No scripts here are for execution on physical routers. Each worker measurement excludes subsequent UI refreshes.

In tests/alternating.py the normal profile records guest CLOCK_MONOTONIC microseconds for ICMP probes and both RPCs including ubus client overhead. The trace is diagnostic. Temporal overlap cannot prove causality. TCP and ICMP use different paths and clocks. The normal profile is synthetic sustained activity. An idle open page does not run these polls.

Use --repeat-normal after the standard alternating.py arguments for the independent second run. Keep both captures. For the two compact runs, preserve the first compact-repeat.json, compact-loaded.json and check-repeat.json as *-first.json before the second run. Run tests/overlap.py and tests/summarize.py with the output directory. The standalone tests/compact-fixture.py uses a private simulated filesystem. The supplementary tests/check-loop.sh measures the check body excluding startup using the lab compiler wrapper and musl loader on WSL.

Testing scope: the bundled APKs are experimental. Normal-load timing varies across VM sessions. Do not treat these measurements as physical router measurements or a guarantee of latency. Manual operations are not scheduled.
Create repeat-stress.flag in the output directory before running --repeat-normal to repeat both loads. The combined run keeps the repeat-normal.json filename.

## 1.6.4 experimental routed lab

Full and Lite retain the last visible snapshot when cooldown, CPU or memory pressure or I/O pressure rejects an operation. Explicit Refresh still fetches new data. No background polling. Reclaim and zram compact sample kernel PSI at the point of action. The chosen CPU some avg10 threshold is 10 percent of time stalled and the memory threshold is 1 percent. These are experimental thresholds, independent of CPU utilization. Missing optional sensors retain existing behavior. No automatic retries. Priority changes apply only to manual worker processes.

Run tests/routed.py with a fresh OpenWrt raw base image, previous x86_64 package directory, output directory containing new x86_64 packages, and a tools directory. Build flow.c, route-ping.c, status-cost.c and netload.c with gcc -static -Os into that directory as flow, route-ping, cost164 and load164. Place offline matching zram APKs under zram-pkgs next to the base image. Each run creates three disposable overlays and two private socketpair links. The server requires SNAT to 198.18.1.1. Management transfers use separate restricted QEMU networks. Only endpoint guests disable their own firewall in this disposable lab. No host routing changes.

Normal mode explicitly requests a summary and full Resources each second. Check mode requests one check per second. Stress runs 40 requests per second. Idle sends no Dvram RPCs. These are synthetic workloads. The panel does not automatically poll. The scheduler experiment changes the policy of isolated Check workers only. BATCH and IDLE remain lab-only. Older hybrid and alternating scripts are reference harnesses for 1.6.2 vs 1.6.3.
