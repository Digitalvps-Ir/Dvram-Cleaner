# SPDX-License-Identifier: GPL-2.0-only
"""Host-only X28 sampler. The reader accepts a single remote command."""
import hashlib, argparse, csv, datetime, fcntl, json, os, pathlib, subprocess, time

QUERY = """test "$(cat /tmp/sysinfo/board_name)" = Tozed,X28P || exit 42
cut -d. -f1 /proc/uptime
echo boot $(cat /proc/sys/kernel/random/boot_id)
awk '/^cpu /{print "ticks",$2+$3+$4+$5+$6+$7+$8+$9;print "idle",$5+$6}' /proc/stat
awk '/^(MemTotal|MemFree|MemAvailable|Buffers|Cached|Shmem|AnonPages|Slab|SReclaimable|SUnreclaim|KernelStack|PageTables|SwapFree|CmaFree|VmallocUsed):|^(pswpin|pswpout|oom_kill|pgfree|pgalloc_dma32|allocstall_movable|pgscan_direct|pgmajfault|workingset_refault|nr_ion_heap) /{print $1,$2} /^Ip: [0-9]/{print "forwarded",$7}' /proc/meminfo /proc/vmstat /proc/net/snmp
for n in rpcd uhttpd ql_ril_service atcid;do
 for pid in $(pidof "$n");do awk -v n=$n '/^VmRSS:/{print n,$2}' /proc/$pid/status;done
done
for i in ra0 rai0;do echo $i $(cat /sys/class/net/$i/carrier);done
echo temp $(cat /sys/class/thermal/thermal_zone0/temp)"""
NETWORK = """
for counter in tx_bytes tx_dropped; do
 if read -r value < /sys/class/net/ccmni1/statistics/$counter; then echo "$counter $value"; fi
done"""
NET_FIELDS = ["tx_bytes","tx_dropped"]
DEEP = """
awk '/pages=/ && /AdapterBlockAllocateMemory|wed_rx_bm_init|load_module/{split($3,k,"+");for(i=3;i<=NF;i++)if($i~/^pages=/){split($i,v,"=");a[k[1]]+=v[2]*4}}END{for(k in a) print k,a[k]}' /proc/vmallocinfo
awk '/^(inode_cache|dentry|skbuff_head_cache|kmalloc-2k|nf_conntrack) /{print $1,$15*$6*4}' /proc/slabinfo"""
FIELDS = ('uptime boot ticks idle MemTotal MemFree MemAvailable Buffers Cached Shmem AnonPages Slab SReclaimable SUnreclaim KernelStack PageTables SwapFree CmaFree VmallocUsed pswpin pswpout oom_kill pgfree pgalloc_dma32 allocstall_movable pgscan_direct pgmajfault workingset_refault nr_ion_heap forwarded rpcd uhttpd ql_ril_service atcid ra0 rai0 temp AdapterBlockAllocateMemory wed_rx_bm_init load_module inode_cache dentry skbuff_head_cache kmalloc-2k nf_conntrack').split()

def parse(text):
    lines = text.splitlines()
    d = dict(uptime=int(lines[0]))
    for line in lines[1:]:
        pair = line.split()
        if len(pair)==2 and pair[0]=="boot":
            d["boot"]=int(hashlib.sha256(pair[1].encode()).hexdigest()[:12],16)
            continue
        if len(pair)!=2 or not pair[1].isdigit(): continue
        key = pair[0].rstrip(':')
        if key in FIELDS or key in NET_FIELDS: d[key] = d.get(key,0)+int(pair[1])
    if not 0 <= d['MemFree'] <= d['MemAvailable'] <= d['MemTotal']: raise ValueError()
    return d

def summary(rows):
    if not rows: return {}
    # Do not combine counters across boots.
    start=0
    for i in range(1,len(rows)):
        if (rows[i]['uptime'] <= rows[i-1]['uptime'] or
            rows[i].get('boot') != rows[i-1].get('boot')): start=i
    a=rows[start:]
    cpu=None
    if all('ticks' in x and 'idle' in x for x in (a[0],a[-1])):
        ticks=a[-1]['ticks']-a[0]['ticks']
        idle=a[-1]['idle']-a[0]['idle']
        if ticks>0 and 0<=idle<=ticks: cpu=round(100*(1-idle/ticks),3)
    return dict(cpu_busy_percent=cpu,samples=len(rows),latest_segment=len(a),seconds=a[-1]['uptime']-a[0]['uptime'],
                readings={k:[v[0],min(v),max(v),v[-1]] for k in FIELDS
                          if (v:=[x[k] for x in a if k in x])})

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('output',type=pathlib.Path)
    parser.add_argument('--hours',type=int,choices=range(1,73),default=72)
    parser.add_argument('--resume',action='store_true')
    parser.add_argument('--once',action='store_true')
    parser.add_argument('--network',action='store_true',help='Include optional X28 cellular upload counters')
    parser.add_argument('--reader',nargs=argparse.REMAINDER,required=True)
    opt=parser.parse_args()
    if not opt.reader: parser.error("reader required")
    os.umask(0o077)
    opt.output.mkdir(parents=True,exist_ok=True)
    with (opt.output/'samples.csv').open('r+' if opt.resume else 'x+',newline='') as out:
        fcntl.flock(out,fcntl.LOCK_EX|fcntl.LOCK_NB)
        fields=['UTC','status']+FIELDS+(NET_FIELDS if opt.network else [])
        writer=csv.DictWriter(out,fieldnames=fields)
        rows=[]
        i=0
        start=time.time()
        if opt.resume:
            old=csv.DictReader(out)
            if old.fieldnames!=fields: parser.error('incompatible CSV header')
            for item in old:
                if None in item or None in item.values(): parser.error('incomplete CSV')
                if not i: start=datetime.datetime.fromisoformat(item['UTC']).timestamp()
                if item['status']=='ok':
                    rows.append({k:int(item[k]) for k in FIELDS if item[k]})
                i+=1
            if not i: parser.error('no existing samples')
            out.seek(0,2)
        else:
            writer.writeheader()
        end=start+3600*opt.hours
        while time.time()<end:
            now=time.time()
            row=dict(UTC=datetime.datetime.fromtimestamp(now,datetime.timezone.utc).isoformat())
            try:
                cp=subprocess.run(opt.reader+[QUERY+(NETWORK if opt.network else '')+(DEEP if i%15==0 else '')],text=True,
                                  stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=40)
                if cp.returncode==75: raise ValueError()
                if cp.returncode: raise SystemExit('Reader failed. Check identity and transport.')
                d=parse(cp.stdout)
                if 'boot' not in d: raise ValueError()
                rows.append(d)
                row.update(d,status='ok')
            except (ValueError,KeyError,IndexError,subprocess.TimeoutExpired):
                row.update(status='missing')
            finally:
                row.setdefault('status','stopped')
                writer.writerow(row)
                out.flush()
                i+=1
                tmp=opt.output/'summary.tmp'
                result=summary(rows)
                result.update(attempts=i,failed=i-len(rows),last_status=row['status'],last_utc=row['UTC'])
                tmp.write_text(json.dumps(result,indent=2))
                tmp.replace(opt.output/'summary.json')
            if opt.once: return 0 if row['status']=='ok' else 1
            time.sleep(max(0,min(now+120,end)-time.time()))

if __name__=='__main__': raise SystemExit(main())
