"""Build the native Full worker against private files. No real device access."""
import fcntl,json,pathlib,subprocess,tempfile
P=pathlib.Path
with tempfile.TemporaryDirectory() as work:
 d=P(work)
 for name in ('native-compact.h','native-zram.h','linux64.h','full.c'):
  text=(P('tools')/name).read_text()
  for prefix in ('/proc/','/dev/','/etc/','/sys/','/var/','/usr/'):
   text=text.replace('"'+prefix,'"'+work+prefix)
  if name=='native-compact.h':
   # Keep the logical device name for /proc/swaps. Simulate a block device with a regular file.
   text=text.replace('same(buf,"'+work,'same(buf,"').replace('S_ISBLK','S_ISREG')
  (d/name).write_text(text)
 subprocess.run(['gcc','-Os','-Wall','-Werror','-fvisibility=hidden','-nostdlib','-fPIE','-pie','-ffreestanding','-fstack-protector-strong','-mstack-protector-guard=global','-Wl,--no-dynamic-linker,--build-id=none,-T,tools/full.ld',str(d/'full.c'),'-o',str(d/'worker')],check=True)
 for name in ('var/lock','var/run','etc/init.d','dev','proc/pressure','sys/block/zram0'):(d/name).mkdir(parents=True)
 zone=d/'sys/class/thermal/thermal_zone0'
 zone.mkdir(parents=True)
 (zone/'type').write_text('soc_max\n')
 temp=zone/'temp';temp.write_text('80000\n')
 target=d/'sys/block/zram0/compact'
 def call(code):
  target.write_text('xx')
  obj=json.loads(subprocess.check_output([str(d/'worker'),'call','compact']))
  assert obj==dict(ok=code=='zram_compact',code=code),obj
  assert target.read_text()==('1\n' if obj['ok'] else 'xx')
  print(code,'passed')
 call('zram_missing')
 lock=d/'var/lock/dvram-cleaner.lock'
 lock.unlink()
 lock.symlink_to(target)
 call('lock_failed')
 lock.unlink()
 lock.hardlink_to(target)
 call('lock_failed')
 lock.unlink()
 init=d/'etc/init.d/zram'
 init.touch();init.chmod(0o700)
 call('proc_unavailable')
 swaps=d/'proc/swaps'
 swaps.write_text('Filename Type Size Used Priority\n/dev/zram1 partition 123 12 90\n')
 call('zram_inactive')
 swaps.write_text('Filename Type Size Used Priority\n/dev/zram0 partition 123 12 90\n')
 call('zram_state_unavailable')
 (d/'dev/zram0').touch()
 psi=d/'proc/pressure/io'
 for v in ['malformed','some avg10=0.01','some avg10=1.00']:
  psi.write_text(v)
  call('io_busy')
 psi.write_text('some avg10=0.00')
 for name,threshold in [('cpu','10.00'),('memory','1.00')]:
  sensor=psi.parent/name
  sensor.write_text('some avg10='+threshold)
  call('system_busy')
  sensor.unlink()
 with (d/'var/lock/dvram-cleaner.lock').open() as lock:
  fcntl.flock(lock,fcntl.LOCK_EX)
  call('busy')
 call('traffic_busy')
 (d/'proc/net').mkdir()
 (d/'proc/net/dev').write_text(' lo:'+' 0'*16+'\n')
 call('zram_compact')
 psi.unlink()
 (d/'var/run/dvram-cleaner.compact.last').unlink()
 call('zram_compact')

 for bad in ['bad data','/dev/zram0 partition xyz 99 90','/dev/zram0 partition 200 1 -2 wrong','a'*350]:
  swaps.write_text('Filename Type Size Used Priority\n'+bad+'\n')
  call('zram_inactive' if bad=='bad data' else 'proc_unavailable')
 # Variant of check with controlled meminfo, vmstat, traffic and PSI.
 mem=d/'proc/meminfo'
 mem.write_text('MemTotal: 100 kB\nMemAvailable: 45 kB\nDirty: 11 kB\n')
 (d/'proc/vmstat').write_text('pgpgin 111\noom_kill 4\npswpin 1\npswpout 2\n')
 (d/'proc/net/dev').write_text(' lo: 90 2 3 4 5 6 7 8 80\n br-lan: 12 0 0 0 0 0 0 0 37\n')
 psi.write_text('some avg10=0.01 avg60=2.5\n')
 def check():
  return json.loads(subprocess.check_output([str(d/'worker'),'call','check']))
 assert check()==dict(ok=True,memory=dict(MemTotal=100,MemAvailable=45,Dirty=11),counters=dict(oom_kill=4,pswpin=1,pswpout=2),ioPSI=0.01,memoryPSI=None),check()
 vmfile=d/'proc/vmstat'
 vmfile.write_text('pswpin 1\npswpout 2\nallocstall_movable 7\npgscan_direct_throttle 8\npgscan_direct 11\noom_kill 4\n')
 assert check()['counters']==dict(oom_kill=4,pswpin=1,pswpout=2,allocstall_movable=7,pgscan_direct=11)
 (d/'proc/net/dev').write_text(' eth0: 1 2\n')
 def network():
  return json.loads(subprocess.check_output([str(d/'worker'),'call','traffic'],timeout=3))
 assert 'lan' not in network() and 'wan' not in network()
 net=d/'proc/net/dev'
 net.write_text('lo: 25 0 0 0 0 0 0 0 30\n br-lan: 12 0 0 0 0 0 0 0 37\nccmni1: 72 0 0 0 0 0 0 0 13\nra0: 40 0 0 0 0 0 0 0 56\n')
 assert network()==dict(check(),wan=85,lan=49)
 net.write_text('ccmni1: 1 2\n')
 assert 'wan' not in network()
 import os
 net.unlink();os.mkfifo(net)
 assert json.loads(subprocess.check_output([str(d/'worker'),'call','check'],timeout=2))['ok']
 net.unlink()
 mem.write_text('MemTotal: 0 kB\nMemAvailable: 23 kB\n')
 assert check()==dict(ok=False,code='proc_unavailable')
 print('check fixture passed')

 # No accepted command may be selected from a prefix or from excess arguments.
 for args in [[],['call','check_more'],['call','compact','extra'],['call','compac'],['call','unknown']]:
  target.write_text('xx')
  result=subprocess.run([str(d/'worker'),*args],capture_output=True)
  assert result.returncode==1 and not result.stdout and target.read_text()=='xx'
 methods=json.loads(subprocess.check_output([str(d/'worker'),'list']))
 assert set(methods)=={'check','traffic','status_summary','status','status_devices','status_settings','status_overview','compact','reclaim','zram_action','zram_settings'}
 print('dispatch allowlist passed')

 # Regression: empty swap, throttling and sensor errors must fail closed.
 swaps.write_text('Filename Type Size Used Priority\n/dev/zram0 partition 123 0 90\n')
 (d/'proc/net/dev').write_text(' lo:'+' 0'*16+'\n')
 psi.write_text('some avg10=0.00')
 call('swap_empty')
 swaps.write_text('Filename Type Size Used Priority\n/dev/zram0 partition 123 1 90\n')
 stamp=d/'var/run/dvram-cleaner.compact.last'
 stamp.unlink()
 call('zram_compact')
 call('compact_cooldown')
 stamp.write_text('bad')
 call('cooldown_unavailable')
 stamp.unlink()
 stamp.symlink_to(target)
 call('cooldown_unavailable')
 stamp.unlink()
 for sensor in ['cpu','memory']:
  path=d/('proc/pressure/'+sensor)
  path.write_text('malformed')
  call('system_busy')
  path.unlink()
 temp.unlink()
 call('thermal_busy')
 for raw in ('85000\n','90000\n','-274000\n','0\n','81000x\n','80000','8\x00\n','18446744073709551617\n'):
  temp.write_text(raw);call('thermal_busy')
 temp.write_text('84999\n')
 (zone/'type').write_text('md_4g\n');call('thermal_busy')
 (zone/'type').write_text('soc_max\n')
 assert not stamp.exists()
 call('zram_compact')
 temp.unlink()
 print('compact guard regressions passed')
 # A blocked vmstat source must never be touched by the lightweight overview.
 import os
 vmstat=d/'proc/vmstat'
 vmstat.unlink();os.mkfifo(vmstat)
 mem.write_text('MemTotal: 100 kB\nMemAvailable: 45 kB\n')
 overview=json.loads(subprocess.check_output([str(d/'worker'),'call','status_overview'],timeout=2))
 assert overview==dict(ok=True,memory=dict(MemTotal=100,MemAvailable=45)),overview
 print('overview skips vmstat, PSI and interface sampling passed')
