"""Measure manual operations only inside a fresh disposable QEMU guest."""
import json,sys,tempfile,time
from pathlib import Path
from live import Guest,parse_measure,wait_for_rpc_registration
base,old,out,probe,zpkgs=map(Path,sys.argv[1:6])
compact_only=sys.argv[6:]==['--compact']
def measure(v):
 v.boot()
 v.put(probe.read_bytes(),'/tmp/action')
 v.run('chmod +x /tmp/action; mkdir /tmp/k /tmp/z; cp /etc/apk/keys/* /tmp/k/')
 v.put((old/'dvram-cleaner-release.pem').read_bytes(),'/tmp/k/test.pem')
 for package in zpkgs.glob('*.apk'):v.put(package.read_bytes(),'/tmp/z/'+package.name)
 v.run('apk --no-network --allow-untrusted add --no-scripts /tmp/z/*.apk && modprobe zram',timeout=50)
 for n,p in [('162',old),('163',out/'x86_64')]:
  apk=next(p.glob('luci-app-dvram-cleaner-1.*.apk'))
  v.put(apk.read_bytes(),'/tmp/'+apk.name)
  v.run('apk --no-network --keys-dir /tmp/k add /tmp/'+apk.name,timeout=60)
  wait_for_rpc_registration(v,'dvram-cleaner')
  v.run(f'cp /usr/libexec/rpcd/dvram-cleaner /tmp/bin{n}; cp /usr/libexec/dvram-cleaner.uc /tmp/uc{n}')
 assert v.rpc('zram_settings',dict(size='32',priority='90',algorithm='lzo'))['ok']
 assert v.rpc('zram_action',dict(action='start'))['ok']
 report=[]
 repeat={'162':[],'163':[]}
 v.put((probe.parent/'probe').read_bytes(),'/tmp/probe')
 v.run('chmod +x /tmp/probe')
 if compact_only:
  for n in ('162','163','163','162','163','162','162','163')*10:
   v.run(f'cp /tmp/bin{n} /usr/libexec/rpcd/dvram-cleaner && cp /tmp/uc{n} /usr/libexec/dvram-cleaner.uc')
   actual='compact'
   line,_=v.run("echo '"+json.dumps(dict(action='compact'))+"' | /tmp/action "+actual)
   response=json.loads(next(l for l in line.splitlines() if l.startswith('{')))
   assert response['ok'] and response['code']=='zram_compact'
   report.append(dict(version=n,cpu_us=parse_measure(line,'CPU_US'),rss_kib=parse_measure(line,'PEAK_KIB')))
  (out/'compact-repeat.json').write_text(json.dumps(report,indent=2))
  for version in ('162','163','163','162','163','162','162','163')*5:
   line,_=v.run(f'/tmp/probe /tmp/bin{version} check')
   repeat[version].append([parse_measure(line,k) for k in ['CPU_US','WALL_US','PEAK_KIB']])
  (out/'check-repeat.json').write_text(json.dumps(repeat,indent=2))
  v.put((probe.parent/'pageout-long').read_bytes(),'/tmp/load')
  v.run('chmod +x /tmp/load; /tmp/load >/tmp/loadlog 2>&1 & testpid=$!')
  time.sleep(1)
  report=[]
  for n in ('162','163','163','162','163','162','162','163')*5:
   v.run(f'cp /tmp/bin{n} /usr/libexec/rpcd/dvram-cleaner && cp /tmp/uc{n} /usr/libexec/dvram-cleaner.uc')
   actual='compact'
   line,_=v.run("echo '"+json.dumps(dict(action='compact'))+"' | /tmp/action "+actual)
   response=json.loads(next(l for l in line.splitlines() if l.startswith('{')))
   assert response['ok'] and response['code']=='zram_compact'
   snap=v.rpc('status')['zram']['devices']
   used=next(d['swapUsedKiB'] for d in snap if d['active'])
   assert used>0
   report.append(dict(version=n,cpu_us=parse_measure(line,'CPU_US'),rss_kib=parse_measure(line,'PEAK_KIB'),swap_kib=used))
  (out/'compact-loaded.json').write_text(json.dumps(report,indent=2))
  v.run('kill "$testpid" 2>/dev/null || true; wait "$testpid" 2>/dev/null || true')
  # A page may still be swapped out after the load exits. Never bypass the guard.
  state=v.rpc('status')
  used=sum(d['swapUsedKiB'] for d in state['zram']['devices'] if d['active'])
  stop=v.rpc('zram_action',dict(action='stop'))
  assert stop['code'] in ('zram_stop','swap_in_use'),stop
  if stop['code']=='swap_in_use':
   assert not stop['ok']
   assert any(d['active'] for d in v.rpc('status')['zram']['devices'])
  else:
   assert stop['ok']
  (out/'compact-stop.json').write_text(json.dumps(dict(pre_stop_kib=used,result=stop)))
  return
 for n in ('162','163','163','162','163','162'):
  v.run(f'cp /tmp/bin{n} /usr/libexec/rpcd/dvram-cleaner && cp /tmp/uc{n} /usr/libexec/dvram-cleaner.uc')
  for method,arg,code in [('zram_action',dict(action='compact'),'zram_compact'),('reclaim',dict(mode='slab'),'reclaimed')]:
   actual='compact' if code=='zram_compact' else method
   line,_=v.run("echo '"+json.dumps(arg)+"' | /tmp/action "+actual)
   response=json.loads(next(l for l in line.splitlines() if l.startswith('{')))
   assert response['ok'] and response['code']==code,response
   report.append(dict(version=n,method=method,cpu_us=parse_measure(line,'CPU_US'),rss_kib=parse_measure(line,'PEAK_KIB')))
   print(report[-1],flush=True)
  if len(report)<12:
   deadline=time.monotonic()+16
   for version in ('162','163','163','162','163','162','162','163'):
    line,_=v.run(f'/tmp/probe /tmp/bin{version} check')
    repeat[version].append([parse_measure(line,k) for k in ['CPU_US','WALL_US','PEAK_KIB']])
   time.sleep(max(0,deadline-time.monotonic()))
 (out/'check-repeat.json').write_text(json.dumps(repeat,indent=2))
 assert v.rpc('zram_action',dict(action='stop'))['ok']
 (out/'actions.json').write_text(json.dumps(report,indent=2))
with tempfile.TemporaryDirectory() as tmp:
 v=Guest(base,Path(tmp),320,'qemu-system-x86_64',None)
 try:measure(v)
 finally:v.close()
