"""Observe page-cache eviction and refill after a real Dvram Files action."""

import json
import re
import sys
import tempfile
import time
from pathlib import Path

from live import Guest, wait_for_rpc_registration


def main() -> None:
    base, release, probe, output = map(Path, sys.argv[1:5])
    apk = release / "luci-app-dvram-cleaner-1.6.5-r2.apk"
    report = {"apk": str(apk), "attempts": []}
    with tempfile.TemporaryDirectory(prefix="dvram-cache-rebuild-") as temp:
        vm = Guest(base, Path(temp), 320, "qemu-system-x86_64", None)
        try:
            vm.boot()
            vm.run("mkdir -p /tmp/k; cp /etc/apk/keys/* /tmp/k/")
            vm.put((release / "dvram-cleaner-release.pem").read_bytes(), "/tmp/k/dvram.pem")
            vm.put(apk.read_bytes(), "/tmp/" + apk.name)
            vm.run("apk --no-network --keys-dir /tmp/k add /tmp/" + apk.name)
            wait_for_rpc_registration(vm, "dvram-cleaner")
            vm.put(probe.read_bytes(), "/tmp/cache-pages")
            vm.run("chmod +x /tmp/cache-pages")
            vm.run("dd if=/dev/zero of=/root/dvram-cache-fixture bs=1M count=8; sync; cat /root/dvram-cache-fixture >/dev/null")

            def pages():
                raw, _ = vm.run("/tmp/cache-pages /root/dvram-cache-fixture")
                return {key.lower(): int(value) for key, value in re.findall(r"^(PAGES|RESIDENT)=(\d+)$", raw, re.MULTILINE)}

            report["warm"] = pages()
            assert report["warm"]["resident"] >= 1024, report["warm"]
            for attempt in range(1, 21):
                response = vm.rpc("reclaim", {"mode": "files"})
                report["attempts"].append({"attempt": attempt, "response": response})
                print(attempt, response.get("code"), flush=True)
                if response.get("ok") and response.get("code") == "reclaimed":
                    break
                assert response.get("code") in ("traffic_busy", "io_busy", "system_busy"), response
                time.sleep(1)
            else:
                raise AssertionError("No quiet window for Files action")
            report["after_reclaim"] = pages()
            vm.run("cat /root/dvram-cache-fixture >/dev/null")
            report["after_refill"] = pages()
            assert report["after_reclaim"]["resident"] < report["warm"]["resident"]
            assert report["after_refill"]["resident"] > report["after_reclaim"]["resident"]
            report["passed"] = True
        finally:
            vm.close()
            output.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
