# X28 tools 1.0.0

Optional CLI for Tozed,X28P with the 4.19.205 kernel and 4 KiB pages.
The LuCI package and its defaults stay unchanged. No boot script or timer.
Run `python3 build.py` and `python3 test.py` on Linux with gcc-aarch64-linux-gnu,
libc6-dev-arm64-cross and qemu-user. Check the release SHA256SUMS before installing
with opkg. Remove with `opkg remove dvram-targeted-cache`.

### Manual use as root

* `dvram-cache scan` lists the module name and resident KiB before and after (same snapshot in scan mode).
* Only for an idle device, `dvram-cache reclaim --confirm` requests eviction of file pages in 256 KiB chunks with 50 ms pauses. Skip if all rows are zero. Do not run during package changes, module loads or active calls.
* Only ten fixed .ko files with a live module are eligible. No path arguments, module unloads, global cache drops or file writes to modules. Active driver pools are separate.
* Exit 2 means invalid arguments, 3 unsupported device or no eligible files, 4 deferred or interrupted, 5 measurement or advice failure. A stopped operation can have partial results. Scan again.
* Requires both radio carriers, temperature below 84 C and a free Dvram lock for reclaim. Defers above 10 IPv4 forwards in the initial half second or above two between subsequent checks. These are conservative heuristics. Offloaded, IPv6 and local traffic can escape detection.
* [DONTNEED](https://man7.org/linux/man-pages/man2/posix_fadvise.2.html) is advisory. Future reads can incur I/O. More free pages may leave available memory unchanged. Never schedule reclaim.

### Host monitor

From the repository root on Linux or WSL with an existing verified SSH alias for this X28 only, run

```sh
python3 labs/x28/tracker.py new-run --hours 72 --reader ssh -o StrictHostKeyChecking=yes -o BatchMode=yes x28
```

The reader receives a single command. Keep the host awake. Use --once before --reader with a separate output directory for a smoke test. Never include a password in arguments. Reader exit 75 marks a gap. Other nonzero exits stop collection. CSV timestamps are UTC. The JSON arrays show first, minimum, maximum and last values for the latest observed uptime segment. Decreasing uptime starts a segment. A reboot during a long gap can go undetected. Memory and RSS are KiB, temperature is millidegrees C, uptime is seconds, carriers are flags and vmstat values are native counters. Deep slab and allocation estimates use 4 KiB pages every fifteenth sample. Missing fields are unknown. Do not sum overlapping kernel allocations, RSS and cache. Check the CSV for missing rows and elapsed time before interpreting trends.
