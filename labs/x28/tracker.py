# SPDX-License-Identifier: GPL-2.0-only
"""Host-only X28 sampler. The reader accepts a single remote command."""
import argparse, csv, datetime, fcntl, json, os, pathlib, subprocess, time

QUERY = """test "$(cat /tmp/sysinfo/board_name)" = Tozed,X28P || exit 42
cut -d. -f1 /proc/uptime
awk '/^(MemTotal|MemFree|MemAvailable|Buffers|Cached|Shmem|AnonPages|Slab|SReclaimable|SUnreclaim|KernelStack|PageTables|SwapFree|CmaFree|VmallocUsed):|^(pswpin|pswpout|oom_kill|pgfree|pgalloc_dma32|allocstall_movable|pgscan_direct|pgmajfault|workingset_refault|nr_ion_heap) /{print $1,$2} /^Ip: [0-9]/{print "forwarded",$7}' /proc/meminfo /proc/vmstat /proc/net/snmp
for n in rpcd uhttpd ql_ril_service atcid;do
 for pid in $(pidof "$n");do awk -v n=$n '/^VmRSS:/{print n,$2}' /proc/$pid/status;done
done
for i in ra0 rai0;do echo $i $(cat /sys/class/net/$i/carrier);done
echo temp $(cat /sys/class/thermal/thermal_zone0/temp)"""
DEEP = """
awk '/pages=/ && /AdapterBlockAllocateMemory|wed_rx_bm_init|load_module/{split($3,k,"+");for(i=3;i<=NF;i++)if($i~/^pages=/){split($i,v,"=");a[k[1]]+=v[2]*4}}END{for(k in a) print k,a[k]}' /proc/vmallocinfo
awk '/^(inode_cache|dentry|skbuff_head_cache|kmalloc-2k|nf_conntrack) /{print $1,$15*$6*4}' /proc/slabinfo"""
FIELDS = ('uptime MemTotal MemFree MemAvailable Buffers Cached Shmem AnonPages Slab SReclaimable SUnreclaim KernelStack PageTables SwapFree CmaFree VmallocUsed pswpin pswpout oom_kill pgfree pgalloc_dma32 allocstall_movable pgscan_direct pgmajfault workingset_refault nr_ion_heap forwarded rpcd uhttpd ql_ril_service atcid ra0 rai0 temp AdapterBlockAllocateMemory wed_rx_bm_init load_module inode_cache dentry skbuff_head_cache kmalloc-2k nf_conntrack').split()

def parse(text):
    lines = text.splitlines()
    d = dict(uptime=int(lines[0]))
    for line in lines[1:]:
        pair = line.split()
        if len(pair)!=2 or not pair[1].isdigit(): continue
        key = pair[0].rstrip(':')
        if key in FIELDS: d[key] = d.get(key,0)+int(pair[1])
    if not 0 <= d['MemFree'] <= d['MemAvailable'] <= d['MemTotal']: raise ValueError()
    return d

def summary(rows):
    if not rows: return {}
    # Do not combine counters across boots.
    start=0
    for i in range(1,len(rows)):
        if rows[i]['uptime'] <= rows[i-1]['uptime']: start=i
    a=rows[start:]
    return dict(samples=len(rows),latest_segment=len(a),seconds=a[-1]['uptime']-a[0]['uptime'],
                readings={k:[v[0],min(v),max(v),v[-1]] for k in FIELDS
                          if (v:=[x[k] for x in a if k in x])})

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('output',type=pathlib.Path)
    parser.add_argument('--hours',type=int,choices=range(1,73),default=72)
    parser.add_argument('--once',action='store_true')
    parser.add_argument('--reader',nargs=argparse.REMAINDER,required=True)
    opt=parser.parse_args()
    if not opt.reader: parser.error("reader required")
    os.umask(0o077)
    opt.output.mkdir(parents=True,exist_ok=True)
    with (opt.output/'samples.csv').open('x') as out:
        fcntl.flock(out,fcntl.LOCK_EX|fcntl.LOCK_NB)
        writer=csv.DictWriter(out,fieldnames=['UTC','status']+FIELDS)
        writer.writeheader()
        rows=[]
        end=time.time()+3600*opt.hours
        i=0
        while time.time()<end:
            now=time.time()
            row=dict(UTC=datetime.datetime.fromtimestamp(now,datetime.timezone.utc).isoformat())
            try:
                cp=subprocess.run(opt.reader+[QUERY+(DEEP if i%15==0 else '')],text=True,
                                  stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=40)
                if cp.returncode==75: raise ValueError()
                if cp.returncode: raise SystemExit('Reader failed. Check identity and transport.')
                d=parse(cp.stdout)
                rows.append(d)
                row.update(d,status='ok')
            except (ValueError,KeyError,IndexError,subprocess.TimeoutExpired):
                row.update(status='missing')
            finally:
                row.setdefault('status','stopped')
                writer.writerow(row)
                out.flush()
            tmp=opt.output/'summary.tmp'
            tmp.write_text(json.dumps(summary(rows),indent=2))
            tmp.replace(opt.output/'summary.json')
            if opt.once: return 0 if rows else 1
            i+=1
            time.sleep(max(0,min(now+120,end)-time.time()))

if __name__=='__main__': raise SystemExit(main())
