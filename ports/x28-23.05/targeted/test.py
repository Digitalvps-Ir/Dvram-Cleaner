# SPDX-License-Identifier: GPL-2.0-only
import fcntl, hashlib, os, subprocess, tempfile
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
with tempfile.TemporaryDirectory() as root:
    def put(path,data):
        p=Path(root)/path
        p.parent.mkdir(parents=True,exist_ok=True)
        with p.open('wb') as f:
            f.write(data if isinstance(data,bytes) else (data+'\n').encode())
            os.fsync(f.fileno())
        return p
    def run(args,code):
        r=subprocess.run(['qemu-aarch64','-strace','-L',root,'./dvram-cache',*args.split()],capture_output=True)
        assert r.returncode==code,(args,r)
        if args=="reclaim --confirm" and code==0:
            assert r.stderr.count(b"fadvise64(")==2, r.stderr[-500:]
        else:
            assert b"fadvise64(" not in r.stderr
        return r.stdout.split()
    apply='reclaim --confirm'
    run('reclaim',2)
    run('scan /etc/passwd',2)
    put('tmp/sysinfo/board_name','wrong')
    run('scan',3)
    put('tmp/sysinfo/board_name','Tozed,X28P')
    put('proc/sys/kernel/osrelease','4.19.205')
    put('sys/module/mt_wifi/initstate','live')
    p=put('lib/modules/4.19.205/mt_wifi.ko',os.urandom(524288))
    digest=lambda: hashlib.sha256(p.read_bytes()).digest()
    original=digest()
    assert run('scan',0)==[b'mt_wifi',b'512',b'512']
    lock=put('var/lock/dvram-cleaner.lock','')
    for nic in ('ra0','rai0','ccmni1'): put('sys/class/net/'+nic+'/carrier','1')
    zone='sys/class/thermal/thermal_zone0/'
    put(zone+'type','soc_max')
    put(zone+'temp','84000')
    put('proc/net/snmp','Ip: header\nIp: 1 64 100 0 0 30 0')
    run(apply,4)
    put(zone+'temp','71000')
    with lock.open() as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        run(apply,4)
    put('sys/class/net/ra0/carrier','0')
    run(apply,4)
    put('sys/class/net/ra0/carrier','1')
    stats='sys/class/net/ccmni1/statistics/'
    put(stats+'rx_bytes','0')
    put(stats+'tx_bytes','invalid')
    run(apply,4)
    put(stats+'tx_bytes','0')
    import threading
    for field in ('rx_bytes','tx_bytes'):
        change=threading.Timer(0.25,put,args=(stats+field,'24000'))
        change.start()
        run(apply,4)
        change.join()
    result=run(apply,0)
    assert result[:2]==[b'mt_wifi',b'512']
    assert 0<=int(result[2])<=512
    print("Resident KiB",result)
    assert digest()==original
    p.unlink()
    p.symlink_to(lock)
    run('scan',3)
    print('PASS: CLI, platform, scan, heat, lock, carrier, reclaim, SHA256, symlink')
