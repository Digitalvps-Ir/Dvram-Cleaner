"""Summarize paired batches and median window metrics without pooling quantiles."""
from pathlib import Path
import json,sys,statistics as st
out=Path(sys.argv[1])
def read(k):return json.loads((out/(k+'.json')).read_text())
result={}
for key,rows in read('paired').items():
 result[key]={}
 for version,batches in rows.items():
  cpu,wall,peak=zip(*batches)
  result[key][version]=dict(cpu_us=st.median(cpu),wall_us=st.median(wall),peak_kib=max(peak),median_peak_kib=st.median(peak))
summary=dict(worker=result,network={})
allrows=read('alternating')
if (out/'repeat-normal.json').exists():
 for key,rows in read('repeat-normal').items():
  allrows['first-'+key]=allrows[key]
  allrows['repeat-'+key]=rows
  allrows[key]=allrows[key]+rows
for key,windows in allrows.items():
 m={k:round(st.median(w[k] for w in windows),5) for k in ('p50_ms','p99_ms','jitter_ms','echo_Mbps','udp_p99_ms','icmp_p99','icmp_jitter')}
 m.update({k:sum(w[k] for w in windows) for k in ('icmp_count','icmp_lost','udp_count','udp_lost','samples')})
 m.update(windows=len(windows),worst_ms=max(w['max_ms'] for w in windows))
 summary['network'][key]=m
summary['manual_slab']={k:v['slab'] for k,v in read('network').items()}
for name in ['check-repeat','compact-loaded','compact-repeat']:
 summary[name]={}
 for n in ('162','163'):
  data=[]
  for suff in ['-first','']:
   rows=read(name+suff)
   vals=[(x[0],x[2]) for x in rows[n]] if isinstance(rows,dict) else [(x['cpu_us'],x['rss_kib']) for x in rows if x['version']==n]
   data.extend(vals)
  summary[name][n]=dict(batches=len(data),cpu_us=st.median(x for x,y in data),peak_kib=max(y for x,y in data))
(out/'summary.json').write_text(json.dumps(summary,indent=2))
