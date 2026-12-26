#!/usr/bin/env python3
"""Summarize independent routed windows without pooling their quantiles."""
import json
import statistics as stats
import sys
from collections import defaultdict
from pathlib import Path

data = json.loads(Path(sys.argv[1]).read_text())
groups = defaultdict(list)
for row in data["windows"]:
    groups[(row["mode"], row["version"])].append(row)
report = {}
for (mode, version), rows in sorted(groups.items()):
    report.setdefault(mode, {})[version] = {
        "windows": len(rows),
        "median_p99_ms": round(stats.median(r["p99"] for r in rows), 3),
        "median_jitter_ms": round(stats.median(r["jitter"] for r in rows), 3),
        "icmp_lost": sum(r["lost"] for r in rows),
        "udp_lost": sum(r["udp_lost"] for r in rows),
        "actions": sorted(set(r["action"] for r in rows if r["action"])),
    }
workers = defaultdict(list)
for row in data.get("cpu", []):
    if row["rc"] == 0:
        workers[(row["policy"], row["version"])].append(row)
if workers:
    report["workers"] = {}
    for (policy, version), rows in sorted(workers.items()):
        report["workers"].setdefault(policy, {})[version] = {
            "batches": len(rows),
            "median_cpu_us": stats.median(r["CPU_US"] for r in rows),
            "peak_rss_kib": max(r["PEAK_KIB"] for r in rows),
        }
print(json.dumps(report, indent=2))
