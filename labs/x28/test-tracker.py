# SPDX-License-Identifier: GPL-2.0-only
from tracker import parse, summary
def sample(t, free):
    return parse(f"{t}\nMemTotal: 1024\nMemFree: {free}\nMemAvailable: 600\nrpcd 12\nrpcd 4")
a=sample(100,50)
assert a['rpcd']==16
assert summary([a,sample(200,40),sample(10,55)])['readings']['MemFree']==[55]*4
assert summary([a,sample(200,40)])['readings']['MemFree']==[50,40,50,40]
try:
    sample(50,650)
except ValueError:
    pass
else:
    raise AssertionError('invalid sample accepted')
print('PASS tracker')

a.update(boot=1,ticks=200,idle=150)
b=dict(a,uptime=200,ticks=300,idle=245)
assert summary([a,b])['cpu_busy_percent']==5
assert summary([a,dict(b,boot=2)])['latest_segment']==1
assert summary([a,dict(b,ticks=100)])['cpu_busy_percent'] is None
import tempfile, subprocess, sys, pathlib, json
with tempfile.TemporaryDirectory() as out:
    cmd=[sys.executable,str(pathlib.Path(__file__).with_name('tracker.py')),out,'--once']
    reader=['--reader',sys.executable,'-c']
    fake="print('100\\nboot test\\nMemTotal: 1024\\nMemFree: 50\\nMemAvailable: 600')"
    subprocess.run(cmd+reader+[fake],check=True)
    assert subprocess.run(cmd+['--resume']+reader+['exit(75)']).returncode==1
    subprocess.run(cmd+['--resume']+reader+[fake],check=True)
    data=json.loads((pathlib.Path(out)/'summary.json').read_text())
    assert (data['attempts'],data['samples'],data['failed'])==(3,2,1)

with tempfile.TemporaryDirectory() as out:
    fake="print('100\\nboot test\\nMemTotal: 1024\\nMemFree: 20\\nMemAvailable: 400\\ntx_bytes 4294967301\\ntx_dropped 3')"
    subprocess.run([sys.executable,str(pathlib.Path(__file__).with_name('tracker.py')),out,'--once','--network']+reader+[fake],check=True)
    import csv
    with open(pathlib.Path(out)/'samples.csv') as f:
        r=next(csv.DictReader(f))
    assert r['tx_bytes']=='4294967301' and r['tx_dropped']=='3'
