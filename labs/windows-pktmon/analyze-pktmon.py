"""Join captured ICMP appearances by identifier/sequence and synthetic probe ID.
Missing capture records are not treated as actual packet loss.
"""
import collections,datetime,json,pathlib,re,struct,sys
folder=pathlib.Path(sys.argv[1]);trace=pathlib.Path(sys.argv[2])
encoded=(folder/'x28-icmp-hex.txt').read_bytes()
text=encoded.decode('utf-16' if encoded[:2] in (b'\xff\xfe',b'\xfe\xff') else 'utf-8-sig',errors='replace')
events=[];current=None;raw=bytearray()
def finish():
 if current is None:return
 i=raw.find(b'DVAC0001')
 if i>=0 and i+12<=len(raw):current['probe_id']=struct.unpack_from('<I',raw,i+8)[0]
 if 'seq' in current:events.append(dict(current))
for line in text.splitlines():
 if line.startswith('['):
  finish();current=None;raw=bytearray()
  m=re.search(r'::\d{4}-\d\d-\d\d (\d\d):(\d\d):(\d\d)\.(\d+).*?Direction (Tx|Rx) .*?Component (\d+), Edge (\d+)',line)
  if m:
   h,mi,s,f,di,co,ed=m.groups()
   date=re.search(r'::(\d{4}-\d\d-\d\d)',line)[1]
   midnight=int(datetime.datetime.fromisoformat(date+'T00:00:00+03:30').timestamp())*10**9
   current={'ns':midnight+(int(h)*3600+int(mi)*60+int(s))*10**9+int(f.ljust(9,'0')),'direction':di,'component':int(co),'edge':int(ed)}
 elif current is not None:
  m=re.search(r'ICMP echo (request|reply), id (\d+), seq (\d+)',line)
  if m:current.update(kind=m[1],identifier=int(m[2]),seq=int(m[3]))
  m=re.search(r'0x[0-9a-f]+:\s+(.+)',line)
  if m:raw.extend(bytes.fromhex(''.join(re.findall(r'\b[0-9a-fA-F]{4}\b',m[1]))))
finish()
seqmap={}
for e in events:
 if 'probe_id' in e:
  key=(e['identifier'],e['seq'])
  assert key not in seqmap or seqmap[key]==e['probe_id']
  seqmap[key]=e['probe_id']
groups=collections.defaultdict(list)
for e in events:
 if 'probe_id' not in e:e['probe_id']=seqmap.get((e['identifier'],e['seq']))
 if e['probe_id'] is not None:groups[e['probe_id']].append(e)
data=json.loads((trace/'result.json').read_text());root={};root_real={}
for line in data.get('metadata','').splitlines():
 try:
  a=list(map(int,line.split()));root[a[0]]=a[4]/1e6
  if len(a)>=7:root_real[a[0]]=(a[5],a[6])
 except ValueError:pass
probes={p['id']:{**p,'mode':w['mode']} for w in data['windows'] for p in w['probes']}
joined=[]
for ident,appearances in groups.items():
 tx=[e['ns'] for e in appearances if e['direction']=='Tx' and e['component']==15]
 rx=[e['ns'] for e in appearances if e['direction']=='Rx' and e['component']==15]
 if not tx or not rx:continue
 a=min(tx);b=min(rx)
 if b<a:continue
 txall=[e['ns'] for e in appearances if e['direction']=='Tx']
 rxall=[e['ns'] for e in appearances if e['direction']=='Rx']
 joined.append({'id':ident,'nic_ms':(b-a)/1e6,'tx_stack_ms':(a-min(txall))/1e6,'rx_stack_ms':(max(rxall)-b)/1e6,'kernel_ms':root.get(ident),'api_rtt_ms':probes.get(ident,{}).get('api_rtt_ms'),'call_ms':probes.get(ident,{}).get('call_ms'),'mode':probes.get(ident,{}).get('mode'),'win_tx_ns':a,'win_rx_ns':b})
valid=[r for r in joined if r['id'] in root_real]
clock_bounds=None
if valid:
 lo=max(r['win_tx_ns']-root_real[r['id']][0] for r in valid)
 hi=min(r['win_rx_ns']-root_real[r['id']][1] for r in valid)
 clock_bounds={'windows_minus_root_ns_lower':lo,'windows_minus_root_ns_upper':hi,'width_ms':(hi-lo)/1e6,'coherent':lo<=hi,'assumption':'Constant relative realtime clock offset during this short capture; no clock step. Bounds use nonnegative transit time, not assumed symmetric links.'}
 if lo<=hi:
  for r in valid:
   rx,tx=root_real[r['id']]
   r['uplink_ms_bounds']=[(rx+lo-r['win_tx_ns'])/1e6,(rx+hi-r['win_tx_ns'])/1e6]
   r['downlink_ms_bounds']=[(r['win_rx_ns']-tx-hi)/1e6,(r['win_rx_ns']-tx-lo)/1e6]
 # Avoid assigning a direction from a globally drifting clock. Report local
 # bounds only when a nearby constant-offset model is coherent; this remains
 # explicitly conditional, not a hardware timestamp or RF measurement.
 for r in valid:
  neighbors=[v for v in valid if abs(v['win_tx_ns']-r['win_tx_ns'])<=2_000_000_000]
  lower=max(v['win_tx_ns']-root_real[v['id']][0] for v in neighbors)
  upper=min(v['win_rx_ns']-root_real[v['id']][1] for v in neighbors)
  if lower<=upper:
   rx,tx=root_real[r['id']]
   r['local_conditional_direction']={'neighbors':len(neighbors),'clock_bound_width_ms':(upper-lower)/1e6,'uplink_ms_bounds':[(rx+lower-r['win_tx_ns'])/1e6,(rx+upper-r['win_tx_ns'])/1e6],'downlink_ms_bounds':[(r['win_rx_ns']-tx-upper)/1e6,(r['win_rx_ns']-tx-lower)/1e6],'assumption':'Relative clock offset constant within +/-2 seconds; physical delay and driver queues not separable'}
result={'captured_appearances':len(events),'synthetic_ids_mapped':len(groups),'probes_in_test':len(probes),'complete_nic_pairs':len(joined),'clock_bounds':clock_bounds,'components':dict(collections.Counter(e['component'] for e in events)),'largest_nic_pairs':sorted(joined,key=lambda r:r['nic_ms'],reverse=True)[:30],'all_pairs':joined,'unobserved_nic_pairs_not_packet_loss':True,'limits':'PktMon timestamps bound the Windows stack/NIC handoff, not RF transmit/ACK. Missing appearances are capture incompleteness, not proof of network loss. Incomplete pairs excluded from RTT calculations and counted explicitly.'}
(folder/'correlation.json').write_text(json.dumps(result,indent=2))
print(json.dumps({k:v for k,v in result.items() if k!='all_pairs'},indent=2))
