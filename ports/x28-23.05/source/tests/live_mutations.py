"""Exercise the signed Full APK's write paths in a disposable OpenWrt VM."""

import hashlib
import json
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError

from live import Guest, wait_for_rpc_registration


def main() -> None:
    base, release, zram_packages, output = map(Path, sys.argv[1:5])
    apk = release / "luci-app-dvram-cleaner-1.6.5-r2.apk"
    key = release / "dvram-cleaner-release.pem"
    expected = dict(line.split()[::-1] for line in (release / "SHA256SUMS").read_text().splitlines())
    assert hashlib.sha256(apk.read_bytes()).hexdigest() == expected[apk.name]
    report = {"apk": str(apk), "apk_sha256": expected[apk.name], "events": []}

    with tempfile.TemporaryDirectory(prefix="dvram-live-mutations-") as temp:
        vm = Guest(base, Path(temp), 320, "qemu-system-x86_64", None)
        try:
            vm.boot()
            vm.run("mkdir -p /tmp/dvram-keys /tmp/dvram-zram; cp /etc/apk/keys/* /tmp/dvram-keys/")
            vm.put(key.read_bytes(), "/tmp/dvram-keys/dvram.pem")
            vm.put(apk.read_bytes(), "/tmp/" + apk.name)
            vm.run("apk --no-network --keys-dir /tmp/dvram-keys add /tmp/" + apk.name)
            wait_for_rpc_registration(vm, "dvram-cleaner")

            def event(name, method, args, expected_code):
                for attempt in range(1, 13):
                    started = time.monotonic()
                    response = vm.rpc(method, args)
                    row = {"name": name, "attempt": attempt, "response": response,
                           "wall_ms": round((time.monotonic() - started) * 1000, 1)}
                    report["events"].append(row)
                    print(name, attempt, response.get("code"), flush=True)
                    if response.get("ok") is True and response.get("code") == expected_code:
                        return row
                    if response.get("code") not in ("traffic_busy", "io_busy", "system_busy"):
                        raise AssertionError(row)
                    time.sleep(2)
                raise AssertionError(row)

            report["before"] = vm.rpc("status")
            for mode in ("slab", "files", "all"):
                event("reclaim_" + mode, "reclaim", {"mode": mode}, "reclaimed")
                report["events"][-1]["post_status"] = vm.rpc("status_summary")
                if mode != "all":
                    time.sleep(16)

            for package in zram_packages.glob("*.apk"):
                vm.put(package.read_bytes(), "/tmp/dvram-zram/" + package.name)
            vm.run("apk --no-network --allow-untrusted add --no-scripts /tmp/dvram-zram/*.apk && modprobe zram", timeout=60)
            event("settings", "zram_settings", {"size": "32", "priority": "90", "algorithm": "lzo"}, "settings_saved")
            event("zram_start", "zram_action", {"action": "start"}, "zram_start")
            report["zram_before_compact"] = vm.rpc("status")["zram"]
            event("zram_compact", "compact", {}, "zram_compact")
            report["zram_after_compact"] = vm.rpc("status")["zram"]
            event("zram_stop", "zram_action", {"action": "stop"}, "zram_stop")
            event("boot_enable", "zram_action", {"action": "enable"}, "zram_enable")
            assert vm.rpc("status")["zram"]["boot"] is True
            event("boot_disable", "zram_action", {"action": "disable"}, "zram_disable")
            assert vm.rpc("status")["zram"]["boot"] is False
            report["after"] = vm.rpc("status")
            report["network"] = vm.run("ping -c 5 -W 1 192.168.1.2", check=False)[0]
            assert "5 packets received, 0% packet loss" in report["network"]
            try:
                report["http_status"] = vm.http("/cgi-bin/luci/").status
            except HTTPError as error:
                report["http_status"] = error.code
            assert report["http_status"] in (200, 302, 403)
            report["passed"] = True
        finally:
            vm.close()
            output.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
