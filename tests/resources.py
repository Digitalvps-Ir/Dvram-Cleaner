#!/usr/bin/env python3
"""Verify the optional read-only resource snapshot on a disposable OpenWrt VM."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile

from live import Guest, ROOT, output_snapshot, parse_measure, wait_for_rpc_registration

TARGET = 'dvram-resources'


def browser_check(vm, browser, screenshot):
    password = secrets.token_urlsafe(20)
    shadow = subprocess.run(['openssl', 'passwd', '-6', '-stdin'], input=password+'\n',
                            capture_output=True, text=True, check=True).stdout.strip()
    vm.put(shadow.encode(), '/tmp/dvram-test-hash')
    vm.run('h=$(cat /tmp/dvram-test-hash); sed -i "s|^root:[^:]*:|root:$h:|" /etc/shadow; rm /tmp/dvram-test-hash')
    command = ['node', str(ROOT/'tests/browser.mjs'), str(browser), f'http://127.0.0.1:{vm.port}']
    if screenshot:
        command.append(str(screenshot))
    result = subprocess.run(command, capture_output=True, text=True, timeout=60,
                            env={**os.environ, 'DVRAM_TEST_ROUTE': TARGET,
                                 'DVRAM_TEST_MANAGED': '1', 'DVRAM_TEST_PASSWORD': password})
    if result.returncode:
        raise RuntimeError(result.stderr)
    return json.loads(result.stdout)


def fixture(vm):
    vm.put(b'21 1 8:2 / / rw - ext4 /dev/sda2 rw\n22 21 0:31 / /tmp rw - nfs4 host:/share rw\n', '/tmp/res-mounts')
    vm.put(b'some avg10=1.25 avg60=2.00 avg300=0.25 total=123\n', '/tmp/res-psi')
    vm.put(b'#!/bin/sh\nprintf "%s" "$*" > /tmp/res-df-args\nprintf "%s\\n" "/dev/sda2 128 64 48 57% /"\n',
           '/tmp/res-df')
    vm.run("chmod 0755 /tmp/res-df; sed -e s@/proc/self/mountinfo@/tmp/res-mounts@g "
           "-e s@/proc/pressure/io@/tmp/res-psi@g -e s@/bin/df@/tmp/res-df@g "
           r"-e 's@type([[:alnum:]_$]*\.statvfs)@\"null\"@g' "
           "/usr/libexec/rpcd/dvram-resources > /tmp/res-fixture")
    vm.run('ucode -S /tmp/res-fixture call status_quick >/dev/null && test ! -e /tmp/res-df-args')
    data, _ = vm.run('ucode -S /tmp/res-fixture call status')
    report = json.JSONDecoder().raw_decode(data[data.index('\n{')+1:])[0]
    assert report['volumes']['writable']['totalKiB'] == 128, report
    assert report['volumes']['writable']['usedKiB'] == 64, report
    assert report['volumes']['writable']['availableKiB'] == 48, report
    assert report['volumes']['writable']['path'] == '/', report
    assert 'firmware' not in report['volumes'], report
    assert report['volumes']['temporary']['type'] == 'nfs4' and 'totalKiB' not in report['volumes']['temporary'], report
    assert report['ioPressure'] == 1.25, report
    vm.run('test "$(cat /tmp/res-df-args)" = "-Pk /"')

    vm.put(b'21 1 0:30 / / rw - overlay overlay rw\n'
           b'22 21 0:31 / /overlay rw - ubifs ubi0:rootfs_data rw\n'
           b'23 21 31:1 / /rom ro - squashfs /dev/root ro\n'
           b'24 21 0:32 / /tmp rw - tmpfs tmpfs rw\n', '/tmp/res-mounts')
    vm.put(b'#!/bin/sh\nprintf "%s" "$*" > /tmp/res-df-args\n'
           b'printf "%s\\n" "ubi0:rootfs_data 100000 12000 88000 12% /overlay" '
           b'"/dev/root 1024 1024 0 100% /rom" "tmpfs 65536 1024 64512 2% /tmp"\n', '/tmp/res-df')
    vm.run('chmod 0755 /tmp/res-df')
    data, _ = vm.run('ucode -S /tmp/res-fixture call status')
    report = json.JSONDecoder().raw_decode(data[data.index('\n{')+1:])[0]
    assert report['volumes']['writable']['type'] == 'ubifs', report
    assert report['volumes']['writable']['availableKiB'] == 88000, report
    assert report['volumes']['firmware']['readonly'] and report['volumes']['firmware']['availableKiB'] == 0, report
    assert report['volumes']['temporary']['type'] == 'tmpfs' and report['io'] is None, report
    vm.run('test "$(cat /tmp/res-df-args)" = "-Pk /overlay /tmp /rom"')
    return {'direct_root_fallback': True, 'missing_rom_omitted': True, 'remote_filesystem_not_polled': True,
            'psi_when_present': True, 'quick_skips_df': True, 'nand_ubifs_overlay_supported': True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('image', 'package', 'translation', 'key', 'browser', 'screenshot', 'output', 'cost-probe', 'arm-uefi'):
        parser.add_argument('--'+name, type=Path, required=name in ('image', 'package', 'key'))
    parser.add_argument('--qemu', default='qemu-system-x86_64')
    parser.add_argument('--memory', type=int, default=192)
    args = parser.parse_args()
    evidence = {'package': args.package.name, 'sha256': hashlib.sha256(args.package.read_bytes()).hexdigest()}
    with tempfile.TemporaryDirectory(prefix='dvram-resources-') as name:
        vm = Guest(args.image, Path(name), args.memory, args.qemu, args.arm_uefi)
        try:
            vm.boot()
            arch, _ = vm.run('uname -m')
            evidence['architecture'] = arch.strip().splitlines()[-1]
            before = output_snapshot(vm)
            vm.run('mkdir /tmp/resource-keys && cp /etc/apk/keys/* /tmp/resource-keys/')
            vm.put(args.key.read_bytes(), '/tmp/resource-keys/dvram-cleaner-release.pem')
            vm.put(args.package.read_bytes(), '/tmp/resources.apk')
            packages = '/tmp/resources.apk'
            if args.translation:
                vm.put(args.translation.read_bytes(), '/tmp/resources-fa.apk')
                packages += ' /tmp/resources-fa.apk'
            vm.run(f'apk --no-network --keys-dir /tmp/resource-keys add {packages}')
            wait_for_rpc_registration(vm, TARGET)
            evidence['package_hook_registered_rpc'] = True
            assert before == output_snapshot(vm)
            sample = vm.rpc('status', target=TARGET)
            assert sample['ok'] and sample['memoryAvailableKiB'] > 0, sample
            mounts = sample['volumes']
            quick = vm.rpc('status_quick', target=TARGET)
            assert quick['ok'] and all('totalKiB' not in mount for mount in quick['volumes'].values()), quick
            assert mounts['writable']['path'] == '/overlay' and mounts['writable']['availableKiB'] > 0, sample
            assert mounts['temporary']['path'] == '/tmp' and mounts['temporary']['type'] == 'tmpfs', sample
            assert mounts['firmware']['path'] == '/rom' and mounts['firmware']['readonly'], sample
            assert all(mounts[key]['totalKiB'] > 0 for key in mounts), sample
            if args.browser:
                evidence['browser'] = browser_check(vm, args.browser, args.screenshot)
            vm.run('test ! -e /var/run/dvram-cleaner.last && test ! -e /var/lock/dvram-cleaner.lock')
            vm.run('test -z "$(pidof dvram-resources 2>/dev/null)"')
            assert before == output_snapshot(vm)
            acl, _ = vm.run('ubus -v list dvram-resources')
            assert sorted(re.findall(r'^\s*"(\w+)":\{', acl, re.M)) == ['status', 'status_quick'], acl
            evidence.update(snapshot=sample, signed_install=True, snapshots_unchanged=True, no_resident_process=True,
                            only_one_read_rpc=True, fixtures=fixture(vm))
            if args.cost_probe:
                vm.put(args.cost_probe.read_bytes(), '/tmp/resource-cost')
                sample, _ = vm.run('chmod 0755 /tmp/resource-cost && /tmp/resource-cost /usr/libexec/rpcd/dvram-resources')
                evidence['worker_cost_25_calls'] = {key: parse_measure(sample, key) for key in ('CPU_US', 'WALL_US', 'PEAK_KIB')}
            vm.run('apk --no-network del luci-app-dvram-resources' + (' luci-i18n-dvram-resources-fa' if args.translation else ''))
            vm.run('test ! -e /usr/libexec/rpcd/dvram-resources')
            wait_for_rpc_registration(vm, TARGET, installed=False)
            assert before == output_snapshot(vm)
            evidence['uninstall_verified'] = True
            evidence['uninstall_rpc_removed'] = True
        finally:
            vm.close()
    report = json.dumps(evidence, indent=2)
    if args.output:
        args.output.write_text(report+'\n')
    print(report)


if __name__ == '__main__':
    main()
