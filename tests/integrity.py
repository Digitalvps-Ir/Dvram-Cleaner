#!/usr/bin/env python3
"""Verify cache reclamation and file integrity in a disposable OpenWrt VM."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import tempfile

from live import Guest, assert_code, call_when_quiet, output_snapshot, parse_measure, wait_for_rpc_registration

PACKAGES = (
    "luci-app-dvram-cleaner", "luci-app-dvram-cleaner-lite", "luci-app-dvram-resources",
)


def manifest(vm, installed=False):
    command = r"""set -e
printf 'INTEGRITY_START\n'
for file in /bin/busybox /sbin/procd /sbin/ubusd /usr/bin/ucode /usr/bin/apk /sbin/apk /usr/sbin/dnsmasq /usr/sbin/uhttpd /etc/openwrt_release; do
    [ ! -f "$file" ] || sha256sum "$file"
done
find /etc/config /etc/apk -type f | sort | sed '\|/etc/apk/world$|d' | xargs sha256sum
"""
    if installed:
        command += """find /lib/apk/db /usr/libexec /www/luci-static/resources/view -type f | sort | xargs sha256sum
sha256sum /etc/apk/world
apk --no-network list --installed | sort
"""
    command += r"""printf 'INTEGRITY_END\n'
"""
    vm.put(command.encode(), "/tmp/dvram-integrity-collect.sh")
    output, _ = vm.run("sh /tmp/dvram-integrity-collect.sh", timeout=45)
    return output.split("\nINTEGRITY_START\n", 1)[1].split("\nINTEGRITY_END\n", 1)[0]


def health(vm):
    vm.run('ubus call system board >/dev/null && apk --no-network info -e busybox >/dev/null && '
           '(for name in dnsmasq uhttpd ubusd; do pidof "$name" >/dev/null || exit 1; done) && '
           'nslookup localhost 127.0.0.1 >/dev/null')
    with vm.http("/luci-static/resources/luci.js") as response:
        assert response.status == 200 and response.read()


def file_hash(vm, path):
    output, _ = vm.run(f"sha256sum {path}")
    return re.search(r"^([0-9a-f]{64})  " + re.escape(path) + "$", output, re.M)[1]


def package_list(vm):
    output, _ = vm.run("apk --no-network list --installed | sort | sha256sum")
    return re.search(r"^([0-9a-f]{64})  -$", output, re.M)[1]


def run(vm, args):
    fixture = "/overlay/dvram-persist-audit"
    recent = "/overlay/dvram-recent-audit"
    vm.boot()
    vm.put(args.cache_probe.read_bytes(), "/tmp/dvram-cache-pages")
    vm.run("chmod 0755 /tmp/dvram-cache-pages && mkdir /tmp/dvram-integrity /tmp/dvram-int-keys && "
           "cp /etc/apk/keys/* /tmp/dvram-int-keys/")
    vm.put(args.key.read_bytes(), "/tmp/dvram-int-keys/lab.pem")
    original_files = manifest(vm)
    original_state = output_snapshot(vm)
    original_packages = package_list(vm)
    hashes = {}
    for package in PACKAGES:
        path = args.packages / f"{package}-{args.version}.apk"
        data = path.read_bytes()
        hashes[path.stem] = hashlib.sha256(data).hexdigest()
        vm.put(data, "/tmp/dvram-integrity/" + path.name)
    vm.run("apk --no-network --keys-dir /tmp/dvram-int-keys add /tmp/dvram-integrity/*.apk", timeout=50)
    for package in PACKAGES:
        wait_for_rpc_registration(vm, package.removeprefix("luci-app-"))
    assert manifest(vm) == original_files and output_snapshot(vm) == original_state
    installed = manifest(vm, installed=True)
    health(vm)

    vm.run(f"dd if=/dev/zero of={fixture} bs=1M count=8 2>/dev/null && "
           f"dd if=/dev/zero of={recent} bs=1M count=1 2>/dev/null && sync")
    digest = file_hash(vm, fixture)
    marker = b"dvram-unflushed-test"
    recent_digest = hashlib.sha256(marker.ljust(1048576, b"\0")).hexdigest()
    phases = {}
    for mode in ("slab", "files", "all"):
        vm.run(f"cat {fixture} >/dev/null && rm -f /var/run/dvram-cleaner.last")
        before, _ = vm.run(f"/tmp/dvram-cache-pages {fixture}")
        warm = parse_measure(before, "RESIDENT")
        assert warm == parse_measure(before, "PAGES")
        vm.run(f"printf dvram-unflushed-test | dd of={recent} conv=notrunc 2>/dev/null")
        assert_code(call_when_quiet(vm, "reclaim", {"mode": mode}), True, "reclaimed")
        after, _ = vm.run(f"/tmp/dvram-cache-pages {fixture}")
        cold = parse_measure(after, "RESIDENT")
        assert (cold == warm if mode == "slab" else cold < warm), (mode, cold, warm)
        assert file_hash(vm, fixture) == digest and file_hash(vm, recent) == recent_digest
        assert manifest(vm, installed=True) == installed and output_snapshot(vm) == original_state
        health(vm)
        phases[mode] = {
            "resident_pages_before": warm, "resident_pages_after": cold,
            "fixture_sha256_preserved": True, "recent_write_sha256_preserved": True,
            "system_repo_packages_sha256_preserved": True, "local_management_and_dns_healthy": True,
        }

    assert vm.rpc("status_quick", target="dvram-resources")["ok"]
    assert vm.rpc("status", target="dvram-resources")["ok"]
    assert manifest(vm, installed=True) == installed and output_snapshot(vm) == original_state
    vm.run("apk --no-network del " + " ".join(PACKAGES), timeout=45)
    for package in PACKAGES:
        wait_for_rpc_registration(vm, package.removeprefix("luci-app-"), installed=False)
    assert manifest(vm) == original_files and output_snapshot(vm) == original_state
    assert package_list(vm) == original_packages
    health(vm)
    return {
        "packages": hashes, "platform": "OpenWrt 25.12.6 x86_64 isolated QEMU",
        "phases": phases, "package_catalog_and_repositories_verified": True,
        "resources_read_only": True, "uninstall_preserved_baseline": True,
        "checked_files": len(re.findall(r"^[0-9a-f]{64}  /", installed, re.M)),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("image", "packages", "key", "cache-probe", "output"):
        parser.add_argument("--" + option, required=True, type=Path)
    parser.add_argument("--version", required=True, help="APK version including the release suffix")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="dvram-integrity-") as work:
        vm = Guest(args.image, Path(work), 320, "qemu-system-x86_64", None)
        try:
            result = run(vm, args)
            args.output.write_text(json.dumps(result, indent=2) + "\n")
        finally:
            vm.close()


if __name__ == "__main__":
    main()
