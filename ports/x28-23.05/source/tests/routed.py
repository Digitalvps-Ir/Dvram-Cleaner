"""Three disposable guests. Restricted host management networks, NAT through the middle guest."""
from live import Guest,wait_for_rpc_registration
import sys,tempfile,socket,concurrent.futures as cf,time,json,statistics as st
from pathlib import Path
base,old,out,tools=map(Path,sys.argv[1:5])
def setup(c,r,s):
 for v in (c,s):
  v.run('ifdown wan; ifdown wan6 2>/dev/null || true; /etc/init.d/firewall stop; ip link set eth1 up')
 c.run('ip addr add 198.18.0.2/24 dev eth1 && ip route add 198.18.1.0/24 via 198.18.0.1')
 s.run('ip addr add 198.18.1.2/24 dev eth1')
 r.run('uci set network.wan=interface; uci set network.wan.device=eth1; uci set network.wan.proto=static; uci set network.wan.ipaddr=198.18.1.1; uci set network.wan.netmask=255.255.255.0; uci commit network; /etc/init.d/network reload; ifup wan')
 time.sleep(4)
 r.run('ip link set eth2 up; brctl addif br-lan eth2 || true; ip addr add 198.18.0.1/24 dev br-lan; /etc/init.d/firewall restart')
 time.sleep(2)
 print(r.run('ifstatus wan; ip route; brctl show; ping -c1 -W1 198.18.1.2; ping -c1 -W1 198.18.0.2',check=False)[0],flush=True)
 assert c.run('ping -c 3 -W 2 198.18.1.2')[1]==0
 # Verify SNAT using a UDP echo responder which only accepts the WAN IP.
def run(c,r,s):
 import re
 from live import parse_measure
 report={'windows':[],'cpu':[]}
 def save():
  (out/'routed.json').write_text(json.dumps(report,indent=2))
 def put(v,name):
  v.put((tools/name).read_bytes(),'/tmp/'+name)
  v.run('chmod +x /tmp/'+name)
 put(s,'flow');put(c,'flow');put(c,'route-ping')
 s.run('/tmp/flow </dev/null >/tmp/echo-log 2>&1 & echo ready')
 put(r,'load164');put(r,'cost164')
 def test(label,mode):
  cmd='/tmp/route-ping >/tmp/icmp & pp=$!; /tmp/flow send; rc=$?; wait $pp; cat /tmp/icmp; exitcode=$rc; test "$exitcode" = 0'
  task=pool.submit(c.run,cmd)
  result=None
  if mode in ('normal','check','stress','detail'):
   r.run('/tmp/load164'+('' if mode=='stress' else ' '+mode+(' status_devices' if mode=='detail' and label=='167' else '')),timeout=30)
  elif mode in ('compact','slab'):
   time.sleep(1)
   result=r.rpc('compact') if mode=='compact' else r.rpc('reclaim',{'mode':'slab'})
  raw,_=task.result()
  returned=int(re.search(r'RETURNED=(\d+)',raw)[1])
  samples=[int(x)/1000 for x in raw.splitlines() if x.strip().isdigit()]
  good=[x for x in samples if x]
  assert len(good)>50 and returned>0
  row=dict(version=label,mode=mode,icmp=len(samples),lost=samples.count(0),udp_lost=2000-returned,p99=st.quantiles(good,n=100,method='inclusive')[98],jitter=st.mean(abs(a-b) for a,b in zip(good,good[1:])),peak=max(good),action=result and result['code'])
  print(row,flush=True)
  report['windows'].append(dict(row,icmp_ms=samples));save()
 test('none','idle')
 r.run('mkdir /tmp/k && cp /etc/apk/keys/* /tmp/k/')
 r.put((old/'dvram-cleaner-release.pem').read_bytes(),'/tmp/k/test.pem')
 for n,folder in [('166',old),('167',out/'x86_64')]:
  r.run('mkdir /tmp/p'+n)
  for apk in folder.glob('*.apk'):r.put(apk.read_bytes(),'/tmp/p'+n+'/'+apk.name)
  r.run('apk --no-network --keys-dir /tmp/k add /tmp/p'+n+'/*.apk',timeout=50)
  for obj in ['cleaner','cleaner-lite','resources']:
   wait_for_rpc_registration(r,'dvram-'+obj)
   r.run(f'cp /usr/libexec/rpcd/dvram-{obj} /tmp/{obj}{n}')
  r.run(f'cp /usr/libexec/dvram-cleaner.uc /tmp/helper{n}')
  time.sleep(4)
  test(n,'idle')
 if len(sys.argv)>5 and sys.argv[5] in ('--detail-only','--normal-only'):
  mode='detail' if sys.argv[5]=='--detail-only' else 'normal'
  for _ in range(2):
   for n in ('166','167','167','166'):
    r.run(f'cp /tmp/cleaner{n} /usr/libexec/rpcd/dvram-cleaner && cp /tmp/helper{n} /usr/libexec/dvram-cleaner.uc')
    test(n,mode)
  report['complete']=True;save();return
 for mode in ('normal','check','normal','stress'):
  for n in ('166','167','167','166'):
   r.run(f'cp /tmp/cleaner{n} /usr/libexec/rpcd/dvram-cleaner && cp /tmp/resources{n} /usr/libexec/rpcd/dvram-resources')
   test(n,mode)
 for seq in range(4):
  for obj,method in [('cleaner','check'),('cleaner-lite','status'),('resources','status_quick'),('resources','status')]:
   for n in (['166','167'] if seq%2==0 else ['167','166']):
    raw,rc=r.run(f'/tmp/cost164 /tmp/{obj}{n} {method}')
    report['cpu'].append(dict(version=n,policy=obj+'-'+method,rc=rc,**{k:parse_measure(raw,k) for k in ('CPU_US','WALL_US','PEAK_KIB')}))
  save()
 r.run('mkdir /tmp/z')
 for apk in (base.parent/'zram-pkgs').glob('*.apk'):r.put(apk.read_bytes(),'/tmp/z/'+apk.name)
 r.run('apk --no-network --allow-untrusted add --no-scripts /tmp/z/*.apk && modprobe zram',timeout=60)
 for n in ('166','167'):
  r.run(f'cp /tmp/cleaner{n} /usr/libexec/rpcd/dvram-cleaner && cp /tmp/helper{n} /usr/libexec/dvram-cleaner.uc')
  if n=='166':
   assert r.rpc('zram_settings',dict(size='32',priority='90',algorithm='lzo'))['ok']
   assert r.rpc('zram_action',dict(action='start'))['ok']
  test(n,'compact')
  if n=="167":time.sleep(16)
  test(n,'slab')
 assert r.rpc('zram_action',dict(action='stop'))['ok']
 report['complete']=True;save()

with tempfile.TemporaryDirectory() as work,cf.ThreadPoolExecutor(3) as pool:
 a,b=socket.socketpair();d,e=socket.socketpair()
 vs=[]
 try:
  for i,links in enumerate([[(a,1)],[(d,2),(b,3)],[(e,4)]]):
   path=Path(work)/str(i);path.mkdir()
   vs.append(Guest(base,path,320 if i==1 else 160,'qemu-system-x86_64',None,links=links))
  for sock in (a,b,d,e):sock.close()
  list(pool.map(lambda v:v.boot(),vs))
  setup(*vs)
  run(*vs)
 finally:
  for v in vs:v.close()
