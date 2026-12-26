"""Pair timer callback trace events by CPU and timer identity."""
import collections,json,pathlib,re,sys
p=pathlib.Path(sys.argv[1]);active={};group=collections.defaultdict(list);long=[]
for path in sorted(p.glob('window-*.trace')):
 active={}
 for line in path.read_text().splitlines():
  m=re.search(r'\[(\d+)\].*?\s(\d+\.\d+): timer_expire_(entry|exit): timer=(\S+)(.*)',line)
  if not m:continue
  cpu,stamp,kind,timer,tail=m.groups();stamp=float(stamp);key=(cpu,timer)
  if kind=='entry':
   fn=re.search(r'function=(.*?) now=',tail)
   active[key]=(stamp,fn[1] if fn else tail)
  elif key in active:
   begin,fn=active.pop(key);ms=(stamp-begin)*1000;group[fn].append(ms)
   if ms>1:long.append({'file':path.name,'cpu':int(cpu),'function':fn,'start':begin,'end':stamp,'ms':round(ms,6)})
result={'callbacks':{k:{'n':len(v),'max_ms':round(max(v),6),'total_ms':round(sum(v),6)} for k,v in sorted(group.items(),key=lambda x:max(x[1]),reverse=True)},'long_callbacks':long,'limits':'Callback elapsed time includes any nested IRQs and preemption. It is not exclusive CPU time.'}
(p/'timer-analysis.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
