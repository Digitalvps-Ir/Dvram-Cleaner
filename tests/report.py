"""Generate the comparison report and verify all three ZIPs after the VM runs."""
from pathlib import Path
import sys,json,statistics as st,zipfile
out=Path(sys.argv[1])
def read(k):return json.loads((out/(k+'.json')).read_text())
s=read('summary')
assert s['network']['normal163']['windows']==12
with (out/'Benchmark.md').open('w') as f:
 def w(*args):print(*args,file=f)
 w('# Dvram Cleaner 1.6.2 vs 1.6.3 experimental\n')
 w('OpenWrt 25.12.6, QEMU x86_64 in WSL. 320 MiB, two virtual CPUs for paired tests. No physical device or Internet access. The ARM64 firmware copy had no NIC and was used for package installation and read RPC smoke tests only.\n')
 w('## Worker cost\n')
 w('Median CPU per call from wait4, maximum child peak RSS including startup. Read benchmarks have six batches of 25 calls per version. Additional Check runs have 40 batches of 25 per version with zram enabled. Compact measurements are individual calls, 80 per version empty and 40 per version loaded. Both use the dedicated compact RPC. UI refresh, kernel background work and rpcd are outside these CPU figures.\n')
 w('|Path|CPU µs 162|CPU µs 163|Peak KiB 162|Peak KiB 163|')
 w('|---|---:|---:|---:|---:|')
 for key,rows in {**s['worker'],**{k:s[k] for k in ['check-repeat','compact-repeat','compact-loaded']}}.items():
  w('|'+key+'|'+'|'.join(str(rows[n][k]) for k in ('cpu_us','peak_kib') for n in ('162','163'))+'|')
 w('\nWSL reader-only test, median ns/call excluding startup, ten batches of 200 calls.\n')
 for k in ('162','163'):
  w('-',k,st.median(int(l.split()[1]) for l in (out/'check-loop-ns.txt').read_text().splitlines() if l.startswith(k)))
 w('\nStop responses after terminating the pageout fixture. The guard keeps a swap device active if residual pages are in use.\n')
 w(read('compact-stop-first'),read('compact-stop'))
 w('\n## Network\n')
 w('Medians of 4-second windows. Normal means one dashboard summary plus one full Resources request per second. Stress (reads) means 20 such pairs per second. An idle open page does not emit this stream. Rows prefixed first and repeat break down the combined rows. ICMP and UDP target the guest itself. TCP is a 64-byte echo over QEMU localhost forwarding interleaved with 64 KiB echoes. Jitter is mean absolute adjacent RTT change. Times in ms.\n')
 w('|Phase|Windows|ICMP p99|ICMP jitter|ICMP loss|UDP p99|UDP loss|TCP p99|TCP jitter|TCP worst RTT|Echo Mb/s|')
 w('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
 for k,v in s['network'].items():
  w('|'+k+'|{windows}|{icmp_p99}|{icmp_jitter}|{icmp_lost}/{icmp_count}|{udp_p99_ms}|{udp_lost}/{udp_count}|{p99_ms}|{jitter_ms}|{worst_ms:.3f}|{echo_Mbps}|'.format(**v))
 w('\nThe first stress run included a 22.60 ms TCP p99 window for 1.6.3. All windows retained. Temporal overlap includes both ubus commands, and cannot establish causality. Host scheduling, guest networking and virtualization remain potential confounders. No inference about real WAN or guaranteed latency.\n')
 for k,v in read('overlap').items():
  w('-',k,'during normal RPC pairs',v['overlap'],'outside',v['outside'])
  w('  Pooled ICMP p99 and adjacent jitter (µs)',v['pooled_icmp_p99_us'],v['pooled_icmp_jitter_us'])
 w('\n## Storage\n')
 w('Fresh x86_64 Full overlay including 146 KiB package database growth per independent installation. Prior 1.6.2 record and fresh 1.6.3 measurement, 204 → 201 KiB. Architecture, filename, APK and extracted bytes follow.\n')
 w('~~~')
 w((out.parent/'Dvram-Cleaner-1.6.2/sizes.txt').read_text().strip())
 w((out/'sizes.txt').read_text().strip())
 w('~~~')
for arch in ('x86_64','aarch64_cortex-a53','Reports'):
 files=(list(out.glob('*.json'))+list(out.glob('*.txt'))+[out/'Benchmark.md',out/'aarch64_cortex-a53/arm64-replica-test.json']) if arch=='Reports' else [p for p in (out/arch).iterdir() if p.suffix in ('.apk','.pem') or p.name=='SHA256SUMS']
 name=out/('Dvram-Cleaner-1.6.3-'+arch+'.zip')
 with zipfile.ZipFile(name,'w',zipfile.ZIP_DEFLATED) as z:
  for p in files:z.write(p,p.name)
 with zipfile.ZipFile(name) as z:assert z.testzip()==None
