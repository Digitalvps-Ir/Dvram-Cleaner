# Publication validation — 2026-12-26

This publication synchronizes development newer than public 1.4.10. It does not change any router. Root sources are the OpenWrt 25.12 experimental 1.6.8-r2 track; ports/x28-23.05 preserves the Full 1.6.7-8 port for the vendor X28 firmware.

## Checks repeated for publication

Run as user star in Ubuntu-Dev WSL:

- Root native Compact fixture: PASS, including private filesystem guards, malformed inputs and exact dispatch allowlist.
- X28 native Compact fixture: PASS, including swap-empty, cooldown and low-cost Overview checks.
- X28 service adapter fixture: PASS for start, stop, Compact and status routing/exit status.
- X28 UI fixture: PASS for drafts, failed save, settings/boot confirmation and expected RPC calls.
- X28 IPKs rebuilt from the published sources: original and rebuilt unpacked payloads identical for both application and optional service adapter.
- All six existing APK signatures: verified using the matching public key with the OpenWrt SDK apk tool.
- All existing package checksum manifests: verified before packaging.
- 52 Python source files parsed, four LuCI view bodies parsed by Node, shell syntax checked; published PktMon worker parsed by Windows PowerShell.

The root Compact fixture had become stale: it did not copy native-zram.h and expected an older RPC allowlist. Those two test setup/expectation issues were corrected to match the actual current source. No installed application behavior was changed by that correction.

The X28 build now requires explicit minifier paths instead of a workstation-specific default. The public PktMon worker requires explicit target addresses and association values. It was syntax-checked, not run as a new live capture in this publication turn.

## Existing evidence, not newly repeated acceptance

Selected earlier functional VM, write-result and benchmark summaries are under validation/. Each retains its original scope. The 1.6.8-r2 comparison is a small VM benchmark, not a physical router speed claim. Source tests and kernel callback durations are not proof of end-to-end network quality.

The later [PktMon investigation](X28-PKTMON-2026-12-26.fa.md) leaves RF/driver attribution and full latency acceptance open. Rejected IRQ, scan and timer-placement trials are not enabled in these packages. One final UCI hash difference in digitalwrt-dns was recorded, not silently reverted or marked as a passing whole-config audit.

## Package identity

See [publication-assets.json](validation/publication-assets.json) for exact installer/archive sizes and SHA-256 values. Release SHA256SUMS also covers the source archive. Original IPK compressed bytes are preserved; a different Python/zlib can create identical payloads with different archive hashes.

The APK signing public key file SHA-256 is `1818b0a48da5b1f63e2fef25109b5c956ad8ec60d53c43b1c670d69b0303ec47`. A checksum bundled with a download establishes consistency, not independent trust; confirm the key through a trusted channel before adding it.

No credentials, signing private keys, live router configuration backups or raw household packet captures are published. Historical local worktrees and delivery archives remain on the workstation.
