"""Use only guest monotonic clocks, including overlap with the whole ubus process pair."""
from pathlib import Path
import json,sys,statistics as st
out=Path(sys.argv[1])
windows=json.loads((out/'alternating.json').read_text())
if (out/'repeat-normal.json').is_file():
 for key,more in json.loads((out/'repeat-normal.json').read_text()).items():
  windows[key]+=more
summary={}
for version in ('162','163'):
 rows=windows['normal'+version]
 hits=[]; misses=[]; times=[]
 for row in rows:
  trace=row['trace']
  times.extend(end-start for start,_,end in trace['rpc_us'])
  for start,rtt in trace['ping_us']:
   if not rtt:continue
   during=any(start<=end and start+rtt>=begin for begin,_,end in trace['rpc_us'])
   (hits if during else misses).append(rtt)
 def stats(a):
  if not a:return dict(n=0)
  return dict(n=len(a),median_us=st.median(a),max_us=max(a),above_500us=sum(x>500 for x in a))
 summary[version]=dict(pairs=stats(times),overlap=stats(hits),outside=stats(misses))
print(summary)
(out/'overlap.json').write_text(json.dumps(summary,indent=2))
for version in ('162','163'):
 traces=[[r for t,r in w['trace']['ping_us'] if r] for w in windows['normal'+version]]
 summary[version]['pooled_icmp_p99_us']=st.quantiles([r for trace in traces for r in trace],n=100,method='inclusive')[98]
 summary[version]['pooled_icmp_jitter_us']=st.mean(abs(a-b) for trace in traces for a,b in zip(trace,trace[1:]))
(out/'overlap.json').write_text(json.dumps(summary,indent=2))
