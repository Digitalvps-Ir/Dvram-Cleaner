#!/usr/bin/env python3
"""Compare signed packages on fresh x86_64 guests and time both workers in one guest."""
import argparse
import json
from pathlib import Path
import re
from statistics import median
import tempfile

from live import Guest, parse_measure


def space(vm):
    out, _ = vm.run('sync; printf "USED=%s\n" "$(df -k /overlay | awk \'END {print $3}\')"; '
                    'printf "DB=%s\n" "$(du -sk /overlay/upper/lib/apk/db 2>/dev/null | '
                    'awk \'{print $1}\'; true)"')
    return parse_measure(out, 'USED'), int(re.search(r'^DB=(\d*)$', out, re.M)[1] or 0)


def measure(vm, methods):
    samples = {'baseline': [], 'candidate': []}
    for label in ('baseline', 'candidate', 'candidate', 'baseline', 'baseline', 'candidate'):
        out, _ = vm.run(f'/tmp/status-cost /tmp/worker-{label} {methods[label]}', timeout=30)
        samples[label].append({name: parse_measure(out, name) for name in ('CPU_US', 'WALL_US', 'PEAK_KIB')})
    return {label: {
        'median_cpu_us': int(median(batch['CPU_US'] for batch in batches)),
        'median_wall_us': int(median(batch['WALL_US'] for batch in batches)),
        'max_rss_kib': max(batch['PEAK_KIB'] for batch in batches),
        'batches': batches
    } for label, batches in samples.items()}


def install(vm, package):
    vm.put(package.read_bytes(), '/tmp/bench.apk')
    vm.run('apk --no-network --keys-dir /tmp/keys add /tmp/bench.apk', timeout=40)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('image', 'baseline', 'candidate', 'key', 'cost-probe', 'zram-packages', 'output'):
        parser.add_argument('--' + name, type=Path, required=name not in ('zram-packages', 'output'))
    parser.add_argument('--edition', choices=('full', 'lite', 'resources'), default='full')
    for label in ('baseline', 'candidate'):
        parser.add_argument(f'--{label}-method', choices=('status', 'status_devices', 'status_summary', 'status_quick'), default='status')
    args = parser.parse_args()
    worker = {'full': 'dvram-cleaner', 'lite': 'dvram-cleaner-lite', 'resources': 'dvram-resources'}[args.edition]
    methods = {'baseline': args.baseline_method, 'candidate': args.candidate_method}
    evidence = {'edition': args.edition, 'memory_mib': 192, 'batches_per_version': 3,
                'calls_per_batch': 25, 'clean_install': {},
                'rpc_methods': methods}
    for label, package in (('baseline', args.baseline), ('candidate', args.candidate)):
        with tempfile.TemporaryDirectory(prefix='dvram-compare-') as name:
            vm = Guest(args.image, Path(name), 192, 'qemu-system-x86_64', None)
            try:
                vm.boot()
                before, database = space(vm)
                vm.run('mkdir /tmp/keys && cp /etc/apk/keys/* /tmp/keys/')
                vm.put(args.key.read_bytes(), '/tmp/keys/dvram-cleaner-release.pem')
                install(vm, package)
                after, new_database = space(vm)
                evidence['clean_install'][label] = {'package': package.name, 'apk_bytes': package.stat().st_size,
                                                    'overlay_delta_kib': after-before,
                                                    'apk_db_delta_kib': new_database-database}
                if label != 'baseline':
                    continue
                vm.run(f'cp /usr/libexec/rpcd/{worker} /tmp/worker-baseline')
                install(vm, args.candidate)
                vm.run(f'cp /usr/libexec/rpcd/{worker} /tmp/worker-candidate')
                vm.put(args.cost_probe.read_bytes(), '/tmp/status-cost')
                vm.run('chmod 0755 /tmp/status-cost /tmp/worker-baseline /tmp/worker-candidate')
                evidence['without_zram'] = measure(vm, methods)
                if args.zram_packages:
                    vm.run('mkdir /tmp/zram')
                    for path in sorted(args.zram_packages.glob('*.apk')):
                        vm.put(path.read_bytes(), '/tmp/zram/' + path.name)
                    vm.run('apk --no-network --allow-untrusted add --no-scripts /tmp/zram/*.apk && modprobe zram',
                           timeout=45)
                    if args.edition == 'full' and 'status_devices' in methods.values():
                        assert vm.rpc('zram_settings', {'size': '32', 'priority': '90', 'algorithm': 'lzo'})['ok']
                        assert vm.rpc('zram_action', {'action': 'start'})['ok']
                    evidence['with_zram'] = measure(vm, methods)
            finally:
                vm.close()
    report = json.dumps(evidence, indent=2)
    if args.output:
        args.output.write_text(report + '\n')
    print(report)


if __name__ == '__main__':
    main()
