# Windows PktMon investigation tools

Research tools, not application components. They install no Dvram task and are not run by the package or CI. The live experiments and limits are documented in [the public report](../../docs/X28-PKTMON-2026-12-26.fa.md).

The published capture worker requires explicit RunDirectory, ExpectedSSID, ExpectedBSSID, ClientIPv4 and RouterIPv4 parameters. Its directory must be a precreated child of pktmon-runs beside the script. It requires an Administrator token, refuses existing captures/filters, waits for start.trigger and stops on stop.trigger or its independent time limit. Its observed 384 MiB Windows capture buffers are diagnostic overhead, not router RAM consumption. netsh field matching was tested on English Windows; an unsupported layout must fail rather than capture unrelated traffic. SSID/BSSID matching is a scope guard, not cryptographic device authentication.

No raw household captures, credential connectors, rollback experiments or kernel binaries are included. The original C metadata observer contains fixed private lab addresses and tagged-packet checks; review and rebuild for a separately authorized lab. lan-burst.c is a bounded test server, not a resident speed test service. Never deploy a test server as part of Dvram.

analyze-pktmon.py takes a capture directory and the matching router trace directory. It expects x28-icmp-hex.txt generated from the same ETL, plus the synthetic tagged probes and metadata used in the original protocol. NIC component IDs are host-specific. Missing capture records are not packet-loss proof; clock models are conditional and may be incoherent over a complete capture.

analyze-timers.py pairs ftrace callbacks by CPU and timer. Durations include nested IRQ/preemption time and are not exclusive CPU time. These tools do not identify RF ACK timing or prove which physical device caused the remaining radio gap.
