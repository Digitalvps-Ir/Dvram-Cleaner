"""Measure a real populated-zram Compact in a disposable OpenWrt guest."""

import json
import re
import sys
import tempfile
import time
from pathlib import Path

from live import Guest, parse_measure, wait_for_rpc_registration


def main() -> None:
    base, release, zram_packages, pageout, action, output = map(Path, sys.argv[1:7])
    apk = release / "luci-app-dvram-cleaner-1.6.5-r2.apk"
    report = {"apk": str(apk), "attempts": []}
    with tempfile.TemporaryDirectory(prefix="dvram-populated-zram-") as temp:
        vm = Guest(base, Path(temp), 320, "qemu-system-x86_64", None)
        try:
            vm.boot()
            vm.run("mkdir -p /tmp/k /tmp/z; cp /etc/apk/keys/* /tmp/k/")
            vm.put((release / "dvram-cleaner-release.pem").read_bytes(), "/tmp/k/dvram.pem")
            vm.put(apk.read_bytes(), "/tmp/" + apk.name)
            vm.run("apk --no-network --keys-dir /tmp/k add /tmp/" + apk.name)
            wait_for_rpc_registration(vm, "dvram-cleaner")
            for package in zram_packages.glob("*.apk"):
                vm.put(package.read_bytes(), "/tmp/z/" + package.name)
            vm.run("apk --no-network --allow-untrusted add --no-scripts /tmp/z/*.apk && modprobe zram", timeout=60)
            vm.put(pageout.read_bytes(), "/tmp/load")
            vm.put(action.read_bytes(), "/tmp/action")
            vm.run("chmod +x /tmp/load /tmp/action")
            assert vm.rpc("zram_settings", {"size": "32", "priority": "90", "algorithm": "lzo"})["ok"]
            assert vm.rpc("zram_action", {"action": "start"})["ok"]
            raw, _ = vm.run("/tmp/load >/tmp/loadlog 2>&1 & echo LOAD_PID=$!")
            pid = int(re.search(r"LOAD_PID=(\d+)", raw).group(1))
            time.sleep(2)
            report["before"] = vm.rpc("status")["zram"]
            used = report["before"]["devices"][0]["swapUsedKiB"]
            assert used > 0, report["before"]
            report["stop_while_used"] = vm.rpc("zram_action", {"action": "stop"})
            assert report["stop_while_used"]["code"] == "swap_in_use"
            for attempt in range(1, 21):
                raw, _ = vm.run("echo '{}' | /tmp/action compact")
                match = re.search(r"\{\"ok\":(?:true|false).*?\}", raw)
                assert match, raw
                response = json.loads(match.group(0))
                row = {"attempt": attempt, "response": response,
                       "cpu_us": parse_measure(raw, "CPU_US"),
                       "peak_kib": parse_measure(raw, "PEAK_KIB")}
                report["attempts"].append(row)
                print(row, flush=True)
                if response.get("ok") and response.get("code") == "zram_compact":
                    break
                assert response.get("code") in ("traffic_busy", "io_busy", "system_busy"), row
                time.sleep(1)
            else:
                raise AssertionError("No quiet window for populated Compact")
            report["after"] = vm.rpc("status")["zram"]
            assert report["after"]["devices"][0]["active"] is True
            vm.run(f"kill {pid} 2>/dev/null || true")
            report["passed"] = True
        finally:
            vm.close()
            output.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
