#!/usr/bin/env python3
"""Check signed Dvram packages in a separate, NIC-free copy of the router firmware."""
from pathlib import Path
import re, os
import hashlib
import json
import shlex
import subprocess
import sys
import tarfile
import tempfile
import time

root=Path(sys.argv[1])
sys.path.insert(0,str(root/'tests'))
from live import Guest, output_snapshot

lab=Path('/home/star/.local/share/dvram-cleaner/router-replica/mx4200v1-patch949')
qemu=Path('/home/star/.local/share/dvram-cleaner/size-146-BrMZSA/host-tools/arm64-test/usr/bin/qemu-system-aarch64')
private=Path(tempfile.mkdtemp(prefix='dvram165-arm-',dir='/home/star/.local/share/dvram-cleaner/size-146-BrMZSA'))
disk=private/'mx4200v1-dvram-165-test.qcow2'
assert not disk.exists()
subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',str(lab/'mx4200v1-qemu.qcow2'),str(disk)],check=True)
dist=Path(sys.argv[2])
files=sorted(dist.glob('luci-*-1.6.5-r2.apk'))
assert len(files)==3
key=dist/'dvram-cleaner-release.pem'
manifest={name:sha for sha,name in (row.split() for row in (dist/'SHA256SUMS').read_text().splitlines())}
assert all(hashlib.sha256(p.read_bytes()).hexdigest()==manifest[p.name] for p in [*files,key])

with tempfile.TemporaryDirectory(prefix='dvram-install-media-',dir=private) as work:
    media=Path(work)/'packages.tar'
    with tarfile.open(media,'w') as archive:
        for path in [*files,key,Path(sys.argv[3])]:
            archive.add(path,arcname=path.name)
    size=media.stat().st_size
    vm=Guest.__new__(Guest)
    vm.proc=subprocess.Popen(
        [qemu,'-machine','virt','-cpu','cortex-a57','-m','512','-smp','2',
         '-display','none','-serial','stdio','-monitor','none','-nic','none','-kernel',lab/'qemu-kernel.img',
         '-append','root=/dev/vda rw rootwait rootfstype=ext4 console=ttyAMA0 earlycon init=/bin/sh',
         '-drive',f'file={disk},format=qcow2,if=none,id=root','-device','virtio-blk-pci,drive=root',
         '-drive',f'file={media},format=raw,if=none,id=payload,readonly=on','-device','virtio-blk-pci,drive=payload'],
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,bufsize=0)
    vm.tail=bytearray()
    vm.command_id=0
    try:
        vm.await_match(rb'# ',120)
        print(vm.run('export PATH=/usr/sbin:/usr/bin:/sbin:/bin; mount -t proc proc /proc; mount -t sysfs sys /sys; mount -t tmpfs tmpfs /dev; mknod /dev/null c 1 3; chmod 666 /dev/null; mknod /dev/zero c 1 5; mknod /dev/urandom c 1 9; mknod /dev/random c 1 8; mknod /dev/console c 5 1',timeout=90,check=False))
        print(vm.run('mknod /dev/vdb b $(cut -d: -f1 /sys/block/vdb/dev) $(cut -d: -f2 /sys/block/vdb/dev); mount -t tmpfs tmpfs /tmp; mkdir -p /tmp/run /tmp/lock /tmp/state /tmp/etc /tmp/log /tmp/uci /tmp/lock /tmp/resolv.conf.d /var/run/ubus',timeout=90,check=False))
        print(vm.run('dmesg -n 1; ubusd >/tmp/u 2>&1 & sleep 1; rpcd >/tmp/r 2>&1 & sleep 2; ubus list | head; cat /tmp/r',timeout=90,check=False))
        vm.run('test -z "$(ls /sys/class/net | grep -xv lo)" && test -b /dev/vdb')
        vm.run("uname -m | grep -qx aarch64 && grep -q '25.12.6' /etc/openwrt_release")
        vm.run('mkdir /tmp/dvram-offline-apks /tmp/dvram-offline-keys && cp /etc/apk/keys/* /tmp/dvram-offline-keys/')
        vm.run(f'head -c {size} /dev/vdb | tar -xf - -C /tmp/dvram-offline-apks')
        vm.run('cp /tmp/dvram-offline-apks/dvram-cleaner-release.pem /tmp/dvram-offline-keys/')
        vm.run('apk --no-network --keys-dir /tmp/dvram-offline-keys add --no-scripts /tmp/dvram-offline-apks/*.apk',timeout=240)
        vm.run('killall rpcd; rpcd >/tmp/r 2>&1 & sleep 2; i=0; until ubus list dvram-cleaner | grep -Fxq dvram-cleaner; do i=$((i+1)); [ "$i" -lt 12 ] || break; sleep 1; done')
        def run(cmd):
            print(vm.run(cmd,timeout=200,check=False),flush=True)
        run('ip link set lo up; which xray curl uhttpd; xray version | head -1; apk info -v luci-app-passwall2; cat /proc/swaps')
        run('mkdir /tmp/wwwlab; dd if=/dev/zero of=/tmp/wwwlab/test bs=1024 count=512; uhttpd -h /tmp/wwwlab -p 127.0.0.2:8080')
        run('cp /usr/share/passwall2/0_default_config /etc/config/passwall2; uci set passwall2.lab=nodes; uci set passwall2.lab.type=Xray; uci set passwall2.lab.remarks=lab; uci set passwall2.lab.protocol=_iface; uci set passwall2.lab.iface=lo; uci commit passwall2')
        run('mkdir -p /tmp/etc/passwall2/bin; sh /usr/share/passwall2/app.sh run_socks flag=lab node=lab bind=127.0.0.1 socks_port=10990 config_file=lab.json http_port=0 log_file=lab.log')
        run('sleep 2; netstat -lntp | grep 10990; tail -c 300 /tmp/etc/passwall2/lab.log')
        curl="curl --noproxy '' --proxy socks5://127.0.0.1:10990 --max-time 15 http://127.0.0.2:8080/test -w 'time=%{time_total} code=%{response_code} size=%{size_download}' -o /dev/null -sS"
        ref=vm.run(curl,timeout=80)[0]
        assert 'code=200 size=524288' in ref,ref
        report={'proxy':'PassWall2 app.sh run_socks, Xray, NIC-free SOCKS5','baseline':ref.splitlines()[-1],'actions':[]}
        def log():
            (dist.parent/'passwall-r2.json').write_text(json.dumps(report,indent=2))
        log()
        for obj in ['dvram-cleaner-lite','dvram-resources','dvram-cleaner']:
            print(obj,vm.rpc('status',target=obj).get('ok'))
        print('check',vm.rpc('check'))
        print('compact',vm.rpc('compact'))
        # No zram package in this firmware. The probe substitutes the device
        # and /proc/swaps only, leaving the actual traffic and pressure sensors.
        vm.run("cd /tmp; touch init zram0; chmod +x init; echo 'Filename Type Size Used Priority' > swaps; echo '/dev/zram0 partition 200 1 -2' >> swaps; echo xx > target; cp dvram-offline-apks/probe165 /tmp/test165; chmod +x test165")
        run("cat /proc/net/dev; cat /proc/pressure/io; ucode -e 'sleep(120); print(123)'")
        run('/tmp/test165 call compact; echo xx > /tmp/target')
        # Continuous repeated requests from the same curl process.
        vm.run("touch /tmp/go; (while test -e /tmp/go; do "+curl.replace('/test ', '/test?[1-6] ').replace("size_download}","size_download}\\n")+"; done) >/tmp/transfers 2>&1 & echo $! >/tmp/cpid")
        for i in range(2):
            for obj in ('dvram-cleaner','dvram-cleaner-lite','compact_fixture'):
                try:
                    if obj=='compact_fixture':
                        raw=vm.run('/tmp/test165 call compact')[0]
                        result=json.JSONDecoder().raw_decode(raw[raw.index('\n{')+1:])[0]
                    else:
                        result=vm.rpc('reclaim',{'mode':'slab'},target=obj)
                except Exception as e:
                    result={'error':str(e)[:280]}
                report['actions'].append([obj,result.get('code',result)])
                print(report['actions'][-1]);log()
        run('rm /tmp/go; wait $(cat /tmp/cpid); cat /tmp/target; ls -l /var/run/dvram-cleaner.last')
        raw=vm.run('cat /tmp/transfers',timeout=120)[0]
        report['transfers']=re.findall(r'time=([0-9.]+) code=(\d+) size=(\d+)',raw)
        report['errors']=raw.count('curl:')
        report['no_write']=not vm.run('grep -q xx /tmp/target && test ! -f /var/run/dvram-cleaner.last',check=False)[1]
        print(report);log()
        assert report['transfers'] and all(x[1:]==('200','524288') for x in report['transfers'])
        assert all(x[1]=='traffic_busy' for x in report['actions']) and report['no_write']

    finally:
        vm.proc.terminate()
        vm.proc.wait(10)
        disk.unlink()
