#!/usr/bin/env python3
"""Exercise the package on a disposable OpenWrt VM."""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import re
import select
import shlex
import secrets
import socket
import subprocess
import tarfile
import tempfile
import time
from threading import Thread
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "luci-app-dvram-cleaner"
UBUS = "dvram-cleaner"


class Guest:
    def __init__(self, base: Path, folder: Path, memory: int, qemu: str, arm_uefi: Path | None, echo=False, links=()):
        if not base.is_file():
            raise ValueError(f"OpenWrt image does not exist: {base}")
        disk = folder / "test.qcow2"
        subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", "-F", "raw",
                        "-b", str(base.resolve()), str(disk)], check=True)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            self.port = listener.getsockname()[1]
            if echo:
                with socket.socket() as other:
                    other.bind(("127.0.0.1",0))
                    self.echo_port=other.getsockname()[1]
        self.blobs = {}
        blobs = self.blobs

        class FixtureDownload(BaseHTTPRequestHandler):
            def do_GET(handler):
                content = blobs.get(handler.path)
                if content is None:
                    handler.send_error(404)
                    return
                handler.send_response(200)
                handler.send_header("Content-Length", str(len(content)))
                handler.end_headers()
                handler.wfile.write(content)

            def log_message(handler, _format, *args):
                pass

        self.transfer = ThreadingHTTPServer(("127.0.0.1", 0), FixtureDownload)
        self.transfer_thread = Thread(target=self.transfer.serve_forever, daemon=True)
        self.transfer_thread.start()
        network = (f"user,id=lan,restrict=on,net=192.168.1.0/24,host=192.168.1.2,"
                   f"hostfwd=tcp:127.0.0.1:{self.port}-192.168.1.1:80,"
                   f"guestfwd=tcp:192.168.1.99:8000-cmd:socat STDIO TCP:127.0.0.1:{self.transfer.server_port}")
        if echo:
            network += f",hostfwd=tcp:127.0.0.1:{self.echo_port}-192.168.1.1:9876"
        platform = (["-machine", "virt", "-cpu", "cortex-a57", "-bios", str(arm_uefi),
                     "-drive", f"file={disk},format=qcow2,if=none,id=disk",
                     "-device", "virtio-blk-pci,drive=disk", "-device", "virtio-net-pci,netdev=lan"]
                    if arm_uefi else ["-machine", "accel=kvm:tcg", "-drive", f"file={disk},format=qcow2,if=ide",
                                      "-device", "e1000,netdev=lan"])
        # Private point-to-point links. No host interfaces, TAPs or bridge.
        for i,(sock,mac) in enumerate(links):
            platform.extend(['-netdev',f'socket,id=wire{i},fd={sock.fileno()}',
                             '-device',f'e1000,netdev=wire{i},mac=52:54:00:ab:cd:{mac:02x}'])
        self.proc = subprocess.Popen(
            [qemu, "-m", str(memory),
             "-smp", "2", "-display", "none", "-serial", "stdio", "-monitor", "none",
             "-netdev", network, *platform],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            bufsize=0, pass_fds=tuple(sock.fileno() for sock,_ in links),
        )
        self.tail = bytearray()
        self.command_id = 0

    def send(self, line: str) -> None:
        self.proc.stdin.write((line + "\n").encode())
        self.proc.stdin.flush()

    def await_match(self, pattern: bytes, timeout: int) -> re.Match:
        deadline = time.monotonic() + timeout * 3
        while True:
            match = re.search(pattern, self.tail)
            if match:
                return match
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(bytes(self.tail[-4000:]).decode(errors="replace"))
            readable, _, _ = select.select([self.proc.stdout], [], [], remaining)
            if readable:
                b = os.read(self.proc.stdout.fileno(), 65536)
                if not b:
                    raise RuntimeError(bytes(self.tail[-4000:]).decode(errors="replace"))
                self.tail.extend(b)

    def boot(self) -> None:
        self.await_match(rb"Please press Enter to activate this console|root@[^#]+#", 80)
        self.send("")
        self.await_match(rb"root@[^#\r\n]+# ", 45)
        time.sleep(8)
        self.send("dmesg -n 1; stty -echo; echo DVCONSOLE")
        self.await_match(rb"\r?\nDVCONSOLE\r?\n", 20)
        self.run("i=0; until ubus list session 2>/dev/null | grep -qx session; do "
                 "i=$((i+1)); if [ \"$i\" -ge 25 ]; then break; fi; sleep 1; done; "
                 "test -r /etc/openwrt_release && ubus list session | grep -qx session || "
                 "{ logread | tail -45; ls -l /etc/rc.d; exit 1; }", timeout=38)
        self.run("i=0; until ip -4 addr show | grep -q '192.168.1.1/24'; do "
                 "i=$((i+1)); if [ \"$i\" -ge 40 ]; then ip addr; logread | tail -30; exit 1; fi; "
                 "sleep 1; done", timeout=55)

    def run(self, cmd: str, timeout: int = 60, check: bool = True) -> tuple[str, int]:
        self.command_id += 1
        marker = f"__DV_TEST_{self.command_id}__"
        self.tail.clear()
        # Separate the marker from the echoed shell input and use an explicit exit status.
        self.send(f"""printf '\\n'; {cmd}; printf '\\n%s=%s\\n' '{marker}' "$?" """)
        match = self.await_match(rb"\r?\n" + marker.encode() + rb"=(\d+)\r?\n", timeout)
        rc = int(match.group(1))
        output = bytes(self.tail[:match.start()]).decode(errors="replace").replace("\r", "")
        if check and rc:
            raise RuntimeError(f"Guest command exited {rc}: {cmd}\n{output}")
        return output, rc

    def put(self, data: bytes, dest: str) -> None:
        path = f"/fixture-{self.command_id}"
        self.blobs[path] = data
        try:
            self.run(f"wget -qO {shlex.quote(dest)} http://192.168.1.99:8000{path}")
        finally:
            del self.blobs[path]

    def rpc(self, method: str, data: dict | None = None, target: str | None = None) -> dict:
        obj = target or UBUS
        cmd = f"ubus call {obj} {method} {shlex.quote(json.dumps(data or {}, separators=(',', ':')))}"
        out, rc = self.run(cmd, check=False)
        if rc:
            fallback, _ = self.run(f"/usr/libexec/rpcd/{obj} call {method} </dev/null", check=False)
            raise RuntimeError(f"ubus {method} failed ({rc}): {out}\n{fallback}")
        start = out.find("\n{")
        if start < 0:
            raise RuntimeError(f"No ubus JSON in {out!r}")
        value, _ = json.JSONDecoder().raw_decode(out[start+1:])
        return value

    def http(self, endpoint: str, data=None, cookie=None):
        headers = {}
        if data is not None:
            headers["Content-Type"] = "application/json"
        if cookie:
            headers["Cookie"] = cookie
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{endpoint}",
                                     data=json.dumps(data).encode() if data is not None else None,
                                     headers=headers)
        return urllib.request.urlopen(req, timeout=5)

    def close(self) -> None:
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        self.transfer.shutdown()
        self.transfer.server_close()


def parse_measure(out: str, key: str) -> int:
    result = re.search(rf"^{key}=([0-9]+)$", out, re.MULTILINE)
    if not result:
        raise AssertionError(f"Missing {key}: {out}")
    return int(result.group(1))


def output_snapshot(vm: Guest) -> str:
    out, _ = vm.run("printf 'STATE_BEGIN\\n'; hostname; find /etc/config -type f | sort | "
                    "xargs sha256sum; cat /proc/swaps; ip -4 route show; ls -l /etc/rc.d; printf 'STATE_END\\n'")
    return out.split("\nSTATE_BEGIN\n", 1)[1].split("\nSTATE_END", 1)[0]


def wait_for_rpc_registration(vm: Guest, name: str, installed: bool = True) -> None:
    check = f"ubus list {shlex.quote(name)} | grep -Fxq {shlex.quote(name)}"
    if not installed:
        check = "! " + check
    plugin = shlex.quote(f"/usr/libexec/rpcd/{name}")
    vm.run(f"(i=0; until {check}; do i=$((i+1)); [ \"$i\" -lt 12 ] || "
           f"{{ test ! -x {plugin} || {plugin} list; exit 1; }}; sleep 1; done)")


def access_checks(vm: Guest, read_methods: list[str]) -> dict:
    def call(token, obj, method, args):
        p = {"jsonrpc": "2.0", "id": 1, "method": "call", "params": [token, obj, method, args]}
        with vm.http("/ubus", p) as response:
            return json.load(response)

    no_session = "0"*32
    for method in read_methods:
        denied = call(no_session, UBUS, method, {})
        assert denied.get("result") == [6] or denied.get("error"), denied

    out, _ = vm.run("ubus call session create '{\"timeout\":120}'")
    token = re.search(r'"ubus_rpc_session"\s*:\s*"([0-9a-f]{32})"', out).group(1)
    scopes = {"ubus_rpc_session": token, "scope": "ubus", "objects": [[UBUS, method] for method in read_methods]}
    vm.run("ubus call session grant " + shlex.quote(json.dumps(scopes)))
    for method in read_methods:
        assert call(token, UBUS, method, {}).get("result", [None])[0] == 0
    if "check" in read_methods:
        for auth in (no_session,token):
            denied=call(auth,UBUS,"compact",{})
            assert denied.get("result")==[6] or denied.get("error"),denied
    denied = call(token, UBUS, "reclaim", {"mode": "all"})
    assert denied.get("result") == [6] or denied.get("error"), denied
    return {"anonymous_denied": True, "read_grant_status_allowed": True, "read_grant_write_denied": True,
            "read_methods_verified": read_methods}


def stage_source(vm: Guest) -> None:
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as archive:
        for directory in ("root", "htdocs"):
            for path in (APP / directory).rglob("*"):
                if not path.is_file():
                    continue
                dest = path.relative_to(APP / directory)
                if directory == "htdocs":
                    dest = Path("www") / dest
                info = archive.gettarinfo(str(path), str(dest))
                info.mode = 0o755 if dest.name == "dvram-cleaner" else 0o644
                with path.open("rb") as stream:
                    archive.addfile(info, stream)
    vm.put(data.getvalue(), "/tmp/dvram-source.tar.gz")
    vm.run("tar -xzf /tmp/dvram-source.tar.gz -C /")


def assert_code(response: dict, ok: bool, code: str) -> None:
    assert response.get("ok") is ok and response.get("code") == code, response


def call_when_quiet(vm: Guest, method: str, data: dict | None = None) -> dict:
    for _ in range(20):
        response = vm.rpc(method, data)
        if response.get("code") != "traffic_busy":
            return response
        time.sleep(1)
    return response


def zram_checks(vm: Guest, packages: Path, pageout: Path | None) -> dict:
    paths = sorted(packages.glob("*.apk"))
    assert any(p.name.startswith("zram-swap-") for p in paths), paths
    vm.run("mkdir -p /tmp/dvram-zram")
    for p in paths:
        vm.put(p.read_bytes(), "/tmp/dvram-zram/" + p.name)
    vm.run("apk --no-network --allow-untrusted add --no-scripts /tmp/dvram-zram/*.apk", timeout=45)
    vm.run("modprobe zram")
    z = vm.rpc("status_devices")["zram"]
    legacy = vm.rpc("status")["zram"]
    assert all(key in legacy for key in ("size", "algorithm", "priority")), legacy
    assert_code(vm.rpc("compact"), False, "zram_inactive")
    assert z["installed"] and not any(x["active"] for x in z["devices"]) and not z["boot"], z
    assert_code(vm.rpc("zram_settings", {"size": "30x", "algorithm": "", "priority": ""}), False, "invalid_size")
    assert_code(vm.rpc("zram_settings", {"size": "32", "algorithm": "x;bad", "priority": ""}),
                False, "invalid_algorithm")
    vm.run("uci set system.@system[0].hostname='dvram-pending-test'")
    assert_code(vm.rpc("zram_settings", {"size": "32", "algorithm": "lzo", "priority": "90"}),
                False, "pending_settings")
    vm.run("test $(uci get system.@system[0].hostname) = dvram-pending-test && uci revert system")
    out, _ = vm.run("uci -q show system")
    before = {l for l in out.splitlines() if l.startswith("system.")}
    assert_code(vm.rpc("zram_settings", {"size": "32", "algorithm": "lzo", "priority": "90"}),
                True, "settings_saved")
    actual = {"size": "32", "algorithm": "lzo", "priority": "90"}
    file_stats, _ = vm.run("ls -id /etc/config/system | sed 's/^/INODE=/'")
    assert_code(vm.rpc("zram_settings", actual), True, "settings_saved")
    assert vm.rpc("status_settings")["settings"] == actual
    legacy = vm.rpc("status")["zram"]
    assert all(legacy[key] == value for key, value in actual.items())
    again, _ = vm.run("ls -id /etc/config/system | sed 's/^/INODE=/'")
    assert re.search(r"^INODE=(.*)$", file_stats, re.M)[1] == re.search(r"^INODE=(.*)$", again, re.M)[1]
    out, _ = vm.run("uci -q show system")
    after = {l for l in out.splitlines() if l.startswith("system.") and ".zram_" not in l}
    assert before == after, (before, after)
    vm.run("mkdir -p /var/run/uci && cp /etc/config/system /var/run/uci/system")
    assert_code(vm.rpc("zram_settings", {**actual, "priority": "91"}), False, "pending_settings")
    vm.run("rm /var/run/uci/system")
    assert_code(vm.rpc("zram_action", {"action": "enable"}), True, "zram_enable")
    assert vm.rpc("status_devices")["zram"]["boot"]
    assert_code(vm.rpc("zram_action", {"action": "disable"}), True, "zram_disable")
    assert not vm.rpc("status_devices")["zram"]["boot"]
    assert_code(vm.rpc("zram_action", {"action": "start"}), True, "zram_start")
    active = next(d for d in vm.rpc("status_devices")["zram"]["devices"] if d["active"])
    assert active["capacity"] == 32*1024*1024 and active["priority"] == 90, active
    assert_code(call_when_quiet(vm, "compact"), True, "zram_compact")
    assert_code(call_when_quiet(vm, "zram_action", {"action": "compact"}), True, "zram_compact")
    pressure = None
    if pageout:
        vm.put(pageout.read_bytes(), "/tmp/dvram-pageout")
        vm.run("chmod 755 /tmp/dvram-pageout; /tmp/dvram-pageout >/tmp/dvram-pageout.log 2>&1 & testpid=$!")
        try:
            for _ in range(20):
                pressure = next(d for d in vm.rpc("status_devices")["zram"]["devices"] if d["active"])
                if pressure["swapUsedKiB"] > 0:
                    break
                time.sleep(0.1)
            assert pressure["swapUsedKiB"] > 0, vm.run("cat /tmp/dvram-pageout.log")[0]
            assert_code(call_when_quiet(vm, "compact"), True, "zram_compact")
            assert_code(vm.rpc("zram_action", {"action": "stop"}), False, "swap_in_use")
        finally:
            vm.run('kill "$testpid" 2>/dev/null || true; wait "$testpid" 2>/dev/null || true')
        sample = vm.rpc("status_devices")
        remaining = sum(d["swapUsedKiB"] for d in sample["zram"]["devices"] if d["active"])
        if remaining:
            # Drop the fixture-owned swap in this disposable VM, with ample available RAM.
            assert sample["memory"]["MemAvailable"] > remaining + 32768, sample
            vm.run("/etc/init.d/zram stop")
            assert_code(vm.rpc("zram_action", {"action": "start"}), True, "zram_start")
    assert_code(vm.rpc("zram_action", {"action": "stop"}), True, "zram_stop")
    assert not any(d["active"] for d in vm.rpc("status_devices")["zram"]["devices"])

    vm.put(b"#!/bin/sh\nexit 1\n", "/tmp/dvram-failing-busybox")
    vm.run("chmod 0755 /tmp/dvram-failing-busybox; "
           "sed 's@/bin/busybox@/tmp/dvram-failing-busybox@g' "
           "/usr/libexec/dvram-cleaner.uc > /tmp/dvram-failing-start")
    swaps_before, _ = vm.run("sha256sum /proc/swaps")
    failure, _ = vm.run("printf '%s\\n' '{\"action\":\"start\"}' | "
                        "ucode -S /tmp/dvram-failing-start call zram_action")
    assert '"zram_action_failed"' in failure, failure
    vm.run('test "$(cat /sys/block/zram0/disksize)" = 0')
    swaps_after, _ = vm.run("sha256sum /proc/swaps")
    assert swaps_before.splitlines()[-1] == swaps_after.splitlines()[-1]

    assert_code(vm.rpc("zram_action", {"action": "start"}), True, "zram_start")
    vm.run('test "$(cat /sys/class/zram-control/hot_add)" = 1 && '
           'echo 8388608 > /sys/block/zram1/disksize && busybox mkswap /dev/zram1 && busybox swapon /dev/zram1')
    vm.run('dd if=/dev/zero of=/overlay/foreign-zram.swap bs=1M count=4 2>/dev/null; '
           'chmod 600 /overlay/foreign-zram.swap; busybox mkswap /overlay/foreign-zram.swap; '
           'busybox swapon /overlay/foreign-zram.swap')
    assert_code(call_when_quiet(vm, "compact"), True, "zram_compact")
    assert_code(call_when_quiet(vm, "zram_action", {"action": "compact"}), True, "zram_compact")
    assert_code(vm.rpc("zram_action", {"action": "stop"}), True, "zram_stop")
    vm.run('grep -q "^/dev/zram1[[:space:]]" /proc/swaps && '
           'grep -q "^/overlay/foreign-zram.swap[[:space:]]" /proc/swaps && '
           'test "$(cat /sys/block/zram0/disksize)" = 0')
    assert_code(vm.rpc("zram_action", {"action": "start"}), False, "zram_other_active")
    vm.run('busybox swapoff /overlay/foreign-zram.swap && rm /overlay/foreign-zram.swap && '
           'busybox swapoff /dev/zram1 && echo 1 > /sys/block/zram1/reset && '
           'echo 1 > /sys/class/zram-control/hot_remove')

    marker = b"Dvram zram data preservation test".ljust(4096, b"\x00")
    vm.put(marker, "/tmp/dvram-zram-marker")
    vm.run("printf 8388608 > /sys/block/zram0/disksize && "
           "dd if=/tmp/dvram-zram-marker of=/dev/zram0 bs=4096 count=1 2>/dev/null")
    assert_code(vm.rpc("zram_action", {"action": "start"}), False, "zram_device_in_use")
    digest = hashlib.sha256(marker).hexdigest()
    vm.run("test \"$(cat /sys/block/zram0/disksize)\" = 8388608 && "
           "test \"$(dd if=/dev/zram0 bs=4096 count=1 2>/dev/null | sha256sum | cut -d' ' -f1)\" = " + digest)
    vm.run("printf 1 > /sys/block/zram0/reset")

    assert_code(vm.rpc("zram_settings", {"size": "", "algorithm": "", "priority": ""}),
                True, "settings_saved")
    z = vm.rpc("status_settings")["settings"]
    assert_code(vm.rpc("compact"), False, "zram_inactive")
    assert z["size"] == z["algorithm"] == z["priority"] == "", z
    return {"start_stop": True, "compaction": True, "boot_toggle": True, "configured_device_data_preserved": True,
            "secondary_zram_and_disk_swap_preserved": True, "failed_start_releases_initialized_device": True,
            "settings_roundtrip": True, "other_uci_keys_preserved": True,
            "pending_uci_preserved": True, "uci_override_preserved": True, "no_op_does_not_replace_config": True,
            "active_device": active,
            "stop_guard_with_live_swap": bool(pageout), "synthetic_pageout_device": pressure}


def main() -> None:
    global UBUS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True, type=Path, help="Verified raw 25.12.6 test image")
    parser.add_argument("--package", type=Path, help="If absent, stage source files for a smoke test")
    parser.add_argument("--translation", type=Path)
    parser.add_argument("--upgrade-from", type=Path, help="Earlier package with the same name")
    parser.add_argument("--upgrade-key", type=Path, help="Public key for an earlier signed package")
    parser.add_argument("--upgrade-translation", type=Path, help="Optional earlier translation to upgrade together")
    parser.add_argument("--key", type=Path, help="Local package signing public key")
    parser.add_argument("--zram-packages", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--memory", type=int, default=192)
    parser.add_argument("--qemu", default="qemu-system-x86_64")
    parser.add_argument("--arm-uefi", type=Path)
    parser.add_argument("--browser", type=Path)
    parser.add_argument("--managed-ui", action="store_true", help="Verify idle browser traces and the Full summary RPC")
    parser.add_argument("--edition", choices=["full", "lite"], default="full")
    parser.add_argument("--skip-faults", action="store_true", help="Use with the historical shell-RPC package")
    parser.add_argument("--pageout", type=Path)
    parser.add_argument("--cost-probe", type=Path)
    parser.add_argument("--screenshot", type=Path)
    args = parser.parse_args()
    if args.upgrade_translation and not (args.upgrade_from and args.translation):
        parser.error("--upgrade-translation requires --upgrade-from and --translation")
    lite = args.edition == "lite"
    summary = args.managed_ui and not lite
    UBUS = "dvram-cleaner-lite" if lite else "dvram-cleaner"
    app_name = "luci-app-" + UBUS
    translation_name = "luci-i18n-" + UBUS + "-fa"
    evidence = {"input": args.package.name if args.package else "source staging", "memory_mib": args.memory,
                "edition": args.edition}
    if args.package:
        evidence["sha256"] = hashlib.sha256(args.package.read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory(prefix="dvram-vm-") as work:
        vm = Guest(args.image, Path(work), args.memory, args.qemu, args.arm_uefi)
        try:
            vm.boot()
            version, _ = vm.run("grep DISTRIB_RELEASE /etc/openwrt_release")
            assert "25.12.6" in version, version
            arch, _ = vm.run("uname -m")
            evidence["openwrt"] = "25.12.6 " + arch.strip().splitlines()[-1]
            pre = output_snapshot(vm)
            space, _ = vm.run("printf 'USED=%s\\n' \"$(df -k /overlay | awk 'END {print $3}')\"")
            used_before = parse_measure(space, "USED")
            db, _ = vm.run("printf 'DB=%s\\n' \"$(du -sk /overlay/upper/lib/apk/db 2>/dev/null | awk '{print $1+0}'; true)\"")
            db_before = int(re.search(r"^DB=(\d*)$", db, re.M).group(1) or "0")
            if args.package:
                vm.put(args.package.read_bytes(), "/tmp/dvram.apk")
                trust = "--allow-untrusted"
                if args.key:
                    vm.run("mkdir -p /tmp/dvram-keys && cp /etc/apk/keys/* /tmp/dvram-keys/")
                    vm.put(args.key.read_bytes(), "/tmp/dvram-keys/dvram-cleaner-release.pem")
                    trust = "--keys-dir /tmp/dvram-keys"
                    if args.upgrade_key:
                        vm.put(args.upgrade_key.read_bytes(), "/tmp/dvram-keys/dvram-cleaner-previous.pem")
                if args.upgrade_from:
                    vm.put(args.upgrade_from.read_bytes(), "/tmp/dvram-older.apk")
                    old_packages = "/tmp/dvram-older.apk"
                    if args.upgrade_translation:
                        vm.put(args.upgrade_translation.read_bytes(), "/tmp/dvram-older-fa.apk")
                        old_packages += " /tmp/dvram-older-fa.apk"
                    vm.run(f"apk --no-network {trust} add {old_packages}", timeout=35)
                    assert pre == output_snapshot(vm)
                packages = "/tmp/dvram.apk"
                if args.translation:
                    vm.put(args.translation.read_bytes(), "/tmp/dvram-fa.apk")
                    packages += " /tmp/dvram-fa.apk"
                session, _ = vm.run('ubus call session create \'{"timeout":120}\'')
                token = re.search(r'"ubus_rpc_session"\s*:\s*"([0-9a-f]{32})"', session)[1]
                vm.run(f"apk --no-network {trust} add {packages}", timeout=50)
                wait_for_rpc_registration(vm, UBUS)
                vm.run("ubus call session list " + shlex.quote(json.dumps({"ubus_rpc_session": token})))
                evidence["package_hook_registered_rpc"] = True
                evidence["existing_rpc_session_survived_install"] = True
                if args.upgrade_from:
                    vm.run(f"test ! -e /usr/share/dvram-test-r0 && test -x /usr/libexec/rpcd/{UBUS}")
                    vm.run(f"apk --no-network list --installed {app_name} | grep -Fq {shlex.quote(args.package.stem)}")
                    evidence["upgrade_from"] = args.upgrade_from.name
                if args.upgrade_translation:
                    vm.run(f"apk --no-network list --installed {translation_name} | grep -Fq {shlex.quote(args.translation.stem)}")
                    evidence["translation_upgrade_from"] = args.upgrade_translation.name
                evidence["verified_package_signature"] = bool(args.key)
            else:
                stage_source(vm)
                vm.run("/etc/init.d/rpcd reload")
                wait_for_rpc_registration(vm, UBUS)
            assert pre == output_snapshot(vm), "Install changed UCI configuration, host name or swap."
            evidence["unchanged_on_install"] = ["hostname", "/etc/config manifest", "/proc/swaps",
                                                "IPv4 routes", "boot service links"]
            space, _ = vm.run("printf 'USED=%s\\n' \"$(df -k /overlay | awk 'END {print $3}')\"")
            evidence["overlay_used_delta_kib"] = parse_measure(space, "USED") - used_before
            db, _ = vm.run("printf 'DB=%s\\n' \"$(du -sk /overlay/upper/lib/apk/db 2>/dev/null | awk '{print $1+0}'; true)\"")
            evidence["overlay_apk_database_delta_kib"] = int(re.search(r"^DB=(\d*)$", db, re.M).group(1) or "0") - db_before
            initial = vm.rpc("status")
            assert initial["ok"] is True and initial["memory"]["MemAvailable"] > 0
            native, _ = vm.run("grep -E '^(oom_kill|pswpin|pswpout)[[:blank:]]+' /proc/vmstat || :")
            native_keys = re.findall(r"^(oom_kill|pswpin|pswpout)[ \t]+[0-9]+$", native, re.M)
            assert set(initial.get("counters", {})) == set(native_keys), (initial, native)
            evidence["vmstat_keys_match_kernel"] = sorted(native_keys)
            if lite:
                methods, _ = vm.run(f"ubus -v list {UBUS}")
                assert '"status"' in methods and '"reclaim"' in methods and "zram_action" not in methods, methods
            else:
                assert not initial["zram"]["installed"]
            if summary:
                checked = vm.rpc("check")
                assert checked["ok"] and checked["traffic"] >= 0 and "zram" not in checked
                overview = vm.rpc("status_summary")
                assert overview["ok"] and "zram" not in overview
                assert overview["memory"]["MemTotal"] == initial["memory"]["MemTotal"]
                evidence["summary_has_no_zram_payload"] = True
            evidence["initial_status"] = initial
            evidence["access"] = access_checks(vm, ["status", "status_devices", "status_summary", "check", "status_settings"] if summary else ["status"])
            if args.managed_ui:
                vm.run("test ! -e /var/run/dvram-cleaner.last && test ! -e /var/lock/dvram-cleaner.lock")
                evidence["read_only_creates_no_lock_or_stamp"] = True
            with vm.http(f"/luci-static/resources/view/{UBUS}.js") as response:
                script = response.read()
            assert b"dvram-cleaner" in script and b"setInterval" not in script
            evidence["js_http_bytes"] = len(script)
            if args.browser:
                secret = secrets.token_urlsafe(20)
                shadow = subprocess.run(["openssl", "passwd", "-6", "-stdin"],
                                        input=secret+"\n", capture_output=True, text=True, check=True).stdout.strip()
                vm.put(shadow.encode(), "/tmp/dvram-test-hash")
                vm.run("""h=$(cat /tmp/dvram-test-hash); sed -i "s|^root:[^:]*:|root:$h:|" /etc/shadow; rm /tmp/dvram-test-hash""")
                browser = ["node", str(ROOT / "tests/browser.mjs"), str(args.browser), f"http://127.0.0.1:{vm.port}"]
                if args.screenshot:
                    browser.append(str(args.screenshot))
                result = subprocess.run(browser, capture_output=True, text=True, timeout=300,
                                        env={**os.environ, "DVRAM_TEST_PASSWORD": secret, "DVRAM_TEST_ROUTE": UBUS,
                                             "DVRAM_TEST_MANAGED": "1" if args.managed_ui else "0"})
                if result.returncode:
                    raise RuntimeError(result.stderr)
                evidence["browser"] = json.loads(result.stdout)
                vm.run("if test -s /var/run/dvram-cleaner.last; then rm /var/run/dvram-cleaner.last; fi")
            assert_code(vm.rpc("reclaim", {"mode": "invalid"}), False, "invalid_mode")
            if not lite:
                assert_code(vm.rpc("zram_action", {"action": "start"}), False, "zram_missing")
            vm.run("test ! -e /var/run/dvram-cleaner.last")
            before = time.monotonic()
            result = call_when_quiet(vm, "reclaim", {"mode": "all"})
            evidence["reclaim_rpc_elapsed_ms"] = round((time.monotonic()-before)*1000, 1)
            assert_code(result, True, "reclaimed")
            assert result["before"] > 0 and result["snapshot"]["memory"]["MemAvailable"] > 0
            evidence["reclaim_with_snapshot"] = True
            cooldown = vm.rpc("reclaim", {"mode": "files"})
            assert_code(cooldown, False, "cooldown")
            assert 0 < cooldown["seconds"] <= 15
            vm.run("rm /var/run/dvram-cleaner.last")
            assert_code(call_when_quiet(vm, "reclaim", {"mode": "slab"}), True, "reclaimed")
            assert pre == output_snapshot(vm), "Cache reclaim altered the lab configuration, routes, swap or boot links"
            with vm.http(f"/luci-static/resources/view/{UBUS}.js") as response:
                assert response.read() == script
            evidence["management_http_after_reclaim"] = True
            start = time.monotonic()
            vm.run(f"i=0; while [ \"$i\" -lt 25 ]; do ubus call {UBUS} status >/dev/null || break; i=$((i+1)); done; test \"$i\" -eq 25",
                   timeout=38)
            evidence["status_mean_wall_ms_25_calls"] = round((time.monotonic()-start)*40, 1)
            if args.cost_probe:
                vm.put(args.cost_probe.read_bytes(), "/tmp/status-cost")
                vm.run("chmod 0755 /tmp/status-cost")

                def worker_cost(method):
                    sample, _ = vm.run(f"/tmp/status-cost /usr/libexec/rpcd/{UBUS} {method}")
                    return {"mean_cpu_us": parse_measure(sample, "CPU_US"),
                            "mean_elapsed_us": parse_measure(sample, "WALL_US"),
                            "peak_rss_kib": parse_measure(sample, "PEAK_KIB")}

                evidence["status_worker_cost_25_calls"] = worker_cost("")
                if summary:
                    evidence["summary_worker_cost_25_calls"] = worker_cost("status_summary")
                    evidence["devices_worker_cost_25_calls"] = worker_cost("status_devices")
            if args.package and not args.skip_faults:
                vm.put((ROOT / "tests/cache-faults.sh").read_bytes(), "/tmp/cache-faults.sh")
                faults, _ = vm.run(f"sh /tmp/cache-faults.sh {UBUS}", timeout=30)
                assert "DV_FAULT_OK" in faults
                evidence["synthetic_cache_checks"] = ["no global sync", "kernel write failure retains cooldown",
                                                     "all three modes", "cooldown", "malformed timer", "unwritable timer",
                                                     "missing uptime", "concurrent lock", "timer symlink and hardlink rejected"]
                if not lite:
                    evidence["synthetic_cache_checks"].extend(["malformed zram swap snapshot", "configured or unreadable zram0 is not reset",
                                                               "foreign zram and swap file are ignored", "read-only configuration staging",
                                                               "configuration publish failure preserves originals",
                                                               "unavailable zram counters stay unknown"])
            vm.run(f"test -z \"$(pidof {UBUS} 2>/dev/null)\"")
            evidence["no_resident_process_after_requests"] = True
            evidence["zram"] = zram_checks(vm, args.zram_packages, args.pageout) if args.zram_packages else "not exercised"
            if args.browser and args.zram_packages and not lite:
                result = subprocess.run(["node", str(ROOT / "tests/browser.mjs"), str(args.browser),
                                         f"http://127.0.0.1:{vm.port}"], capture_output=True, text=True, timeout=300,
                                        env={**os.environ, "DVRAM_TEST_PASSWORD": secret, "DVRAM_TEST_ROUTE": UBUS,
                                             "DVRAM_TEST_SETTINGS": "1"})
                if result.returncode:
                    raise RuntimeError(result.stderr)
                evidence["settings_browser"] = json.loads(result.stdout)
            if summary and args.zram_packages and args.cost_probe:
                evidence["workers_with_zram_installed"] = {
                    "full": worker_cost("status"), "devices": worker_cost("status_devices"),
                    "summary": worker_cost("status_summary")}
            if args.package:
                command = f"apk --no-network del {app_name}"
                if args.translation:
                    command += " " + translation_name
                vm.run(command, timeout=30)
                vm.run(f"test ! -f /usr/libexec/rpcd/{UBUS} && test ! -f /www/luci-static/resources/view/{UBUS}.js")
                wait_for_rpc_registration(vm, UBUS, installed=False)
                evidence["uninstall_files_removed"] = True
                evidence["uninstall_rpc_removed"] = True
        finally:
            vm.close()
    report = json.dumps(evidence, indent=2, ensure_ascii=False)
    if args.output:
        args.output.write_text(report+"\n", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
