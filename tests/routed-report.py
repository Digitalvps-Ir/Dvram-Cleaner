from pathlib import Path
import statistics as st,sys,json
out=Path(sys.argv[1])
r=json.loads((out/'routed.json').read_text())
assert r['complete']
print('# Dvram Cleaner 1.6.5 experimental — routed lab')
print('OpenWrt 25.12.6 on WSL, three disposable QEMU guests. ICMP traverses an OpenWrt NAT router alongside 2,000 echoed UDP datagrams of 1,200 bytes per four-second window. Destination accepts only the translated source address. No physical device, real WAN, throughput saturation or PassWall2 in this test. Each missed ICMP response is a timeout at a nominal 50 ms, not proof of a physical drop. Jitter is mean absolute adjacent successful RTT difference. Reported p99 and jitter are medians of window values. The uninstalled measurement is a single window. See routed.json for each sample.\n')
print('|Mode|Build|Windows|p99 ms|Jitter ms|Max ms|ICMP timeout/total|UDP missing|')
print('|---|---|---:|---:|---:|---:|---:|---:|')
for mode in ['idle','normal','check','stress','compact','slab']:
 for n in ('none','164','165'):
  a=[t for t in r['windows'] if t['version']==n and t['mode']==mode]
  if a: print(f"|{mode}|{n}|{len(a)}|{st.median(t['p99'] for t in a):.3f}|{st.median(t['jitter'] for t in a):.3f}|{max(t['peak'] for t in a):.3f}|{sum(t['lost'] for t in a)}/{sum(t['icmp'] for t in a)}|{sum(t['udp_lost'] for t in a)}|")
print('\nNormal means one summary and one Resources read per second. Stress means 40 read RPCs/s. Check means one call per second. Compact and Slab were invoked once per build. Small sample sizes and host load variation preclude attribution of individual spikes. Idle means no Dvram activity with network probes still running.\n')
print('|Worker|Build|CPU µs|Elapsed µs|Peak KiB|')
print('|---|---|---:|---:|---:|')
for mode in sorted(set(x['policy'] for x in r['cpu'])):
 for n in ['164','165']:
  rows=[t for t in r['cpu'] if t['policy']==mode and t['version']==n]
  if any(t['rc'] for t in rows):print('|'+mode+'|'+n+'|unsupported|||');continue
  print('|'+mode+'|'+n+'|'+str(st.median(x['CPU_US'] for x in rows))+'|'+str(st.median(x['WALL_US'] for x in rows))+'|'+str(max(x['PEAK_KIB'] for x in rows))+'|')
print('\nFour 25-call batches per configuration, direct worker including startup. No network load during this worker probe.')
