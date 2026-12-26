import json,sys,tempfile,socket,time,statistics as st,threading,hashlib
from pathlib import Path
from live import Guest,parse_measure,output_snapshot,wait_for_rpc_registration
base,old,out,probe,echo=map(Path,sys.argv[1:])
def benchmark(v,action):
 times=[];rates=[];errors=[];frames=[bytes(range(64)),bytes(range(256))*256]
 s=socket.create_connection(('127.0.0.1',v.echo_port),timeout=4)
 s.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
 stop=threading.Event()
 def run():
  try:
   while not stop.is_set():
    for frame,series in zip(frames,[times,rates]):
     start=time.perf_counter()
     s.sendall(frame)
     data=s.recv(len(frame),socket.MSG_WAITALL)
     while len(data)<len(frame):
      more=s.recv(len(frame)-len(data))
      if not more:raise EOFError()
      data+=more
     duration=time.perf_counter()-start
     assert data==frame
     series.append(duration*1000 if len(frame)==64 else len(frame)*8/1e6/duration)
    time.sleep(.005)
  except Exception as e:errors.append(str(e))
 v.run("/tmp/udp-test >/tmp/udpout 2>&1 & echo started")
 t=threading.Thread(target=run);t.start()
 try:
  if action=='idle':time.sleep(4)
  elif action=='reads':
   start=time.perf_counter()
   for i in range(80):
    v.run('ubus call dvram-cleaner status_summary >/dev/null && ubus call dvram-resources status >/dev/null')
    time.sleep(max(0,start+(i+1)*.05-time.perf_counter()))
  else:
   time.sleep(1)
   t0=time.perf_counter()
   assert v.rpc('reclaim',{'mode':'slab'})['code']=='reclaimed'
   elapsed=(time.perf_counter()-t0)*1000
   time.sleep(3)
 finally:stop.set();t.join();s.close()
 assert not errors and len(times)>50,(errors,len(times))
 line,_=v.run("i=0; while ! grep -q END /tmp/udpout; do sleep 1; i=$((i+1)); [ $i -lt 6 ] || break; done; cat /tmp/udpout")
 udp=[int(x)/1000 if int(x)>0 else None for x in line.splitlines() if x.strip().isdigit()]
 ok=[x for x in udp if x is not None]
 assert len(ok)>50,(len(udp),len(ok))
 return dict(udp_count=len(udp),udp_lost=udp.count(None),udp_p99_ms=st.quantiles(ok,n=100,method='inclusive')[98],samples=len(times),errors=errors,p50_ms=st.median(times),p99_ms=st.quantiles(times,n=100,method='inclusive')[98],max_ms=max(times),jitter_ms=st.mean(abs(a-b) for a,b in zip(times,times[1:])),echo_Mbps=st.median(rates),action_ms=locals().get('elapsed'))
def main(v):
 v.boot()
 v.put(probe.read_bytes(),'/tmp/probe')
 v.put((echo.parent/'udp-test').read_bytes(),'/tmp/udp-test')
 v.run('chmod +x /tmp/udp-test')
 v.put(echo.read_bytes(),'/tmp/echo-server')
 v.run("chmod +x /tmp/probe /tmp/echo-server; /tmp/echo-server </dev/null >/tmp/echo-log 2>&1 & echo started")
 v.run("mkdir /tmp/k && cp /etc/apk/keys/* /tmp/k/")
 v.put((old/'dvram-cleaner-release.pem').read_bytes(),'/tmp/k/test.pem')
 state=output_snapshot(v)
 report={}
 for label,folder in [('150',old),('160',out/'x86_64')]:
  v.run('mkdir /tmp/p'+label)
  files=list(folder.glob('*.apk'));assert len(files)==3
  for p in files:v.put(p.read_bytes(),'/tmp/p'+label+'/'+p.name)
  v.run('apk --no-network --keys-dir /tmp/k add /tmp/p'+label+'/*.apk',timeout=60)
  for n in ('cleaner','cleaner-lite','resources'):
   wait_for_rpc_registration(v,'dvram-'+n)
   v.run(f'cp /usr/libexec/rpcd/dvram-{n} /tmp/{n}-{label}')
  assert state==output_snapshot(v)
  v.run('apk list --installed | grep -c "luci-app-dvram-.*-'+('1.5.0' if label=='150' else '1.6.0')+'-r1" | grep -qx 3')
  time.sleep(3 if label=='150' else 12)
  report[label]={}
  for action in ['idle','reads','slab']:
   report[label][action]=benchmark(v,action)
   print(label,action,report[label][action],flush=True)
  assert output_snapshot(v)==state
  (out/'network.json').write_text(json.dumps(report,indent=2))
 data={}
 for name,method in [('cleaner','status_summary'),('cleaner','check'),('cleaner','status'),('cleaner-lite','status'),('resources','status_quick'),('resources','status')]:
  r={'150':[],'160':[]}
  for n in ['150','160','160','150']*3:
   line,_=v.run(f'/tmp/probe /tmp/{name}-{n} {method}',timeout=45)
   r[n].append([parse_measure(line,k) for k in ['CPU_US','WALL_US','PEAK_KIB']])
  data[name+'_'+method]=r
  print(name,method,[[st.median(col) for col in zip(*rows)] for rows in r.values()],flush=True)
 (out/'paired.json').write_text(json.dumps(data,indent=2))
with tempfile.TemporaryDirectory() as tmp:
 v=Guest(base,Path(tmp),320,'qemu-system-x86_64',None,echo=True)
 try:main(v)
 finally:v.close()
