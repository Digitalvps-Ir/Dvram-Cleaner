"""Measure fresh overlay changes in new QEMU guests. No real devices."""
from live import Guest,wait_for_rpc_registration
from compare import space
from pathlib import Path
import tempfile,sys,json
image,out=map(Path,sys.argv[1:])
report={}
for ver,path in [('1.6.2',out.parent/'Dvram-Cleaner-1.6.2'/'x86_64'),('1.6.3',out/'x86_64')]:
 with tempfile.TemporaryDirectory() as work:
  v=Guest(image,Path(work),192,'qemu-system-x86_64',None)
  try:
   v.boot()
   v.run('mkdir /tmp/k && cp /etc/apk/keys/* /tmp/k/')
   v.put((path/'dvram-cleaner-release.pem').read_bytes(),'/tmp/k/test.pem')
   v.put(next(path.glob('*resources*.apk')).read_bytes(),'/tmp/res.apk')
   before=space(v)
   v.run('apk --no-network --keys-dir /tmp/k add /tmp/res.apk',timeout=50)
   wait_for_rpc_registration(v,'dvram-resources')
   after=space(v)
   report[ver]=dict(overlay_KiB=after[0]-before[0],db_KiB=after[1]-before[1])
   print(ver,report[ver],flush=True)
  finally:v.close()
(out/'storage.json').write_text(json.dumps(report,indent=2))
