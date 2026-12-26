#!/usr/bin/env python3
"""Observe memory counters around repeated read-only dashboard refreshes in QEMU."""
import argparse
import json
import tempfile
from pathlib import Path
from live import Guest, wait_for_rpc_registration

KEYS = ('MemFree', 'MemAvailable', 'Cached', 'Buffers', 'Slab',
        'SReclaimable', 'SUnreclaim', 'AnonPages', 'Shmem')


def sample(vm):
    raw, _ = vm.run('cat /proc/meminfo')
    values = {}
    for line in raw.splitlines():
        name, sep, rest = line.partition(':')
        if sep and name in KEYS:
            values[name] = int(rest.split()[0])
    assert len(values) == len(KEYS), values
    raw, _ = vm.run('for name in rpcd uhttpd; do for pid in $(pidof "$name"); do echo PROCESS=$name:$pid; cat /proc/$pid/status | grep -E "^(VmRSS|RssAnon|RssFile|VmData):"; done; done')
    values['service_memory'] = raw
    return values


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--image', type=Path, required=True)
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--key', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--refreshes', type=int, default=50)
    p.add_argument('--batches', type=int, default=1)
    args = p.parse_args()
    if not 1 <= args.refreshes <= 2000:
        p.error('--refreshes must be between 1 and 2000')
    result = {'package': args.package.name, 'samples_kib': []}
    with tempfile.TemporaryDirectory(prefix='dvram-refresh-') as name:
        vm = Guest(args.image, Path(name), 320, 'qemu-system-x86_64', None)
        try:
            vm.boot()
            vm.run('mkdir /tmp/keys && cp /etc/apk/keys/* /tmp/keys/')
            vm.put(args.key.read_bytes(), '/tmp/keys/dvram.pem')
            vm.put(args.package.read_bytes(), '/tmp/dvram.apk')
            vm.run('apk --no-network --keys-dir /tmp/keys add /tmp/dvram.apk', timeout=40)
            wait_for_rpc_registration(vm, 'dvram-cleaner')
            result['samples_kib'].append({'phase': 'initial', **sample(vm)})
            vm.run('sleep 5')
            result['samples_kib'].append({'phase': 'idle_5s', **sample(vm)})
            for batch in range(args.batches):
                vm.run(f'i=0; while [ "$i" -lt {args.refreshes} ]; do ubus call dvram-cleaner status_summary >/dev/null || exit 1; i=$((i+1)); done', timeout=max(40, args.refreshes // 5))
                result['samples_kib'].append({'phase': f'after_{(batch+1)*args.refreshes}_refreshes', **sample(vm)})
            vm.run('sleep 5')
            result['samples_kib'].append({'phase': 'settled_5s', **sample(vm)})
            vm.run('sleep 30', timeout=40)
            result['samples_kib'].append({'phase': 'settled_35s', **sample(vm)})
            vm.run('test -z "$(pidof dvram-cleaner 2>/dev/null)"')
            result['resident_worker'] = False
        finally:
            vm.close()
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
