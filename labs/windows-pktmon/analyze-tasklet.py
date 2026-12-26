"""Offline analysis of bounded X28 trace; no router or network access."""
import collections,json,pathlib,re,sys
folder=pathlib.Path(sys.argv[1]);data=json.loads((folder/'result.json').read_text())
def pct(values,q):
 values=sorted(values)
 if not values:return None
 x=(len(values)-1)*q;lo=int(x);hi=min(lo+1,len(values)-1)
 return round(values[lo]+(values[hi]-values[lo])*(x-lo),6)
meta={}
for line in data.get('metadata','').splitlines():
 try:
  ident,rd,mode,probe,delta,rx,tx,clock=map(int,line.split())
 except ValueError:continue
 meta[ident]={'kernel_ms':delta/1e6,'rx_mono':(rx-clock)/1e9,'tx_mono':(tx-clock)/1e9}
groups=collections.defaultdict(list);outliers=[];durations=collections.defaultdict(list);long=[];overflows=[]
for win in data['windows']:
 trace=folder/f"window-{win['window']:02d}-{win['mode']}.trace"
 events=[];active={}
 trace_text=trace.read_text()
 count=re.search(r'entries-in-buffer/entries-written:\s*(\d+)/(\d+)',trace_text)
 if count and count[1]!=count[2]:overflows.append({'window':win['window'],'mode':win['mode'],'in_buffer':int(count[1]),'written':int(count[2])})
 for line in trace_text.splitlines():
  match=re.search(r'\[(\d+)\].*?\s(\d+\.\d+): (\w+): (.*)',line)
  if not match:continue
  cpu,stamp,event,body=match.groups();cpu=int(cpu);stamp=float(stamp)
  events.append((stamp,event,body,cpu))
  if event in ('softirq_entry','softirq_exit'):
   v=int(re.search(r'vec=(\d+)',body)[1]);key=(cpu,v)
   if event=='softirq_entry':active[key]=stamp
   elif key in active:
    begin=active.pop(key);ms=(stamp-begin)*1000
    durations[str(v)].append(ms)
    if ms>1:long.append({'window':win['window'],'mode':win['mode'],'cpu':cpu,'vec':v,'start':begin,'ms':round(ms,6)})
 for probe in win['probes']:
  row={**probe,**meta.get(probe['id'],{})};groups[win['mode']].append(row)
  if row.get('kernel_ms',0)>.8 or row.get('call_ms',0)>20:
   item={'window':win['window'],'mode':win['mode'],**row}
   if 'rx_mono' in row:
    item['nearby_events']=[{'t':t,'event':e,'body':b,'cpu':c} for t,e,b,c in events if row['rx_mono']-.0001<=t<=row['tx_mono']+.0001 and (e!='sched_switch' or c==0)]
   outliers.append(item)
summary={}
for mode,rows in groups.items():
 summary[mode]={'n':len(rows),'errors':sum(not r['reply_count'] or r['status']!=0 for r in rows),'deadline_misses':sum(r.get('deadline_miss',False) for r in rows),'metadata_matched':sum('kernel_ms' in r for r in rows)}
 for metric in ('call_ms','api_rtt_ms','kernel_ms'):
  vals=[r[metric] for r in rows if r.get(metric) is not None]
  summary[mode][metric]={'p95':pct(vals,.95),'p99':pct(vals,.99),'max':max(vals) if vals else None}
result={'complete':data.get('complete',False),'cleanup':data.get('temporary_trace_removed',False),'trace_overflows':overflows,'modes':summary,'softirq_durations':{v:{'n':len(a),'p99_ms':pct(a,.99),'max_ms':max(a)} for v,a in durations.items()},'long_softirq':long,'outliers':outliers,'limits':'Receive timestamps may precede NET_RX; proximity is not packet identity. Trace adds temporary overhead in every condition. No saturation or nonempty swap/cache-reclaim acceptance.'}
(folder/'tasklet-analysis.json').write_text(json.dumps(result,indent=2))
print(json.dumps({k:v for k,v in result.items() if k!='outliers'},indent=2))
print('outlier count:',len(outliers))
