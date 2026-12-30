"""Build X28 IPKs from readable sources. Run in Ubuntu-Dev, never on a router."""
import gzip,hashlib,io,json,os,pathlib,shutil,struct,subprocess,tarfile
r=pathlib.Path(__file__).resolve().parent
s=r/'source'; stage=r/'stage'
modules=os.environ.get('DVRAM_JS_MODULES')
jsmin=os.environ.get('DVRAM_JSMIN')
if not modules or not jsmin:
 raise SystemExit('Set DVRAM_JS_MODULES to node_modules containing terser/esbuild and DVRAM_JSMIN to the LuCI jsmin executable. See README.md.')
def run(args,**kw): return subprocess.run(list(map(str,args)),check=True,**kw)
# Build in a new empty directory. Refuse symlinks and preserve unrelated files.
import tempfile
stage=pathlib.Path(tempfile.mkdtemp(prefix=".dvram-build-",dir=r))
shutil.copytree(s/'luci-app-dvram-cleaner/root',stage,dirs_exist_ok=True)
shutil.copytree(s/'luci-app-dvram-cleaner/htdocs',stage/'www',dirs_exist_ok=True)
helper=(stage/'usr/libexec/rpcd/dvram-cleaner').read_text()
# Retain standalone readable source; remove read dispatch handled by C in this package.
helper=helper.replace("const methods = { status: {}, reclaim: { mode: '' } };",'')
helper='\n'.join(line for line in helper.splitlines() if not line.startswith('methods.'))
helper=helper.replace("if (ARGV[0] == 'list')\n\tresult = methods;\nelse if (ARGV[0] == 'call')", "if (ARGV[0] == 'call')")
start=helper.index('// Sample on explicit request only.')
end=helper.index('// END FULL',start)
helper=helper[:start]+helper[end:]
for line in ["\tcase 'compact': result = mutate(function(args) { return zram_action({ action: 'compact' }); }); break;", "\tcase 'check': result = check(); break;", "\tcase 'traffic': result = check(true); break;", "\tcase 'status_summary': result = status(false); break;", "\tcase 'status_overview': result = status(false); break;"]:
 assert helper.count(line)==1;helper=helper.replace(line,'')
(r/'helper-input.uc').write_text(helper.split('\n',1)[1])
run(['node',r/'minify.cjs',modules,'ucode',r/'helper-input.uc',r/'helper-renamed.uc'])
with open(r/'helper-renamed.uc','rb') as src,open(stage/'usr/libexec/dvram-cleaner.uc','wb') as dst:run([jsmin],stdin=src,stdout=dst)
uc=stage/'usr/libexec/dvram-cleaner.uc'
uc.write_bytes(b'#!/usr/bin/ucode -S\n// SPDX-License-Identifier: GPL-2.0-only\n'+uc.read_bytes())
css=stage/'www/luci-static/resources/dvram-cleaner/layout.css'
run([pathlib.Path(modules)/'esbuild/bin/esbuild','--minify','--target=chrome105,firefox102,safari16','--legal-comments=inline','--loader=css'],input=css.read_bytes(),stdout=open(r/'layout.min.css','wb'))
css.write_bytes((r/'layout.min.css').read_bytes())
run(['python3',s/'tools/bundle.py',stage/'www/luci-static/resources'])
view=stage/'www/luci-static/resources/view/dvram-cleaner.js'
run(['node',r/'minify.cjs',modules,'view',view,r/'view.min.js']);view.write_bytes((r/'view.min.js').read_bytes())
# Keep the public route and name; version only this package's asset URL so
# ordinary reloads cannot reuse an old LuCI view from the browser disk cache.
view.rename(view.with_name('dvram-cleaner-16711.js'))
menu=stage/'usr/share/luci/menu.d/luci-app-dvram-cleaner.json'
descriptor=json.loads(menu.read_text())
descriptor['admin/services/dvram-cleaner']['action']['path']='dvram-cleaner-16711'
menu.write_text(json.dumps(descriptor,separators=(',',':')))
acl=stage/'usr/share/rpcd/acl.d/luci-app-dvram-cleaner.json'
acl.write_text(json.dumps(json.loads(acl.read_text()),separators=(',',':')))
worker=stage/'usr/libexec/rpcd/dvram-cleaner'
run(['clang','--target=aarch64-linux-gnu','--gcc-toolchain=/usr','-fuse-ld=bfd','-mcmodel=tiny','-nostdlib','-Oz','-fvisibility=hidden','-fPIE','-pie','-ffreestanding','-fstack-protector-strong','-mstack-protector-guard=global','-fno-unwind-tables','-fno-asynchronous-unwind-tables','-Wall','-Wextra','-Werror','-Wno-unused-function','-Wl,--no-dynamic-linker,--build-id=none,-z,noexecstack,-z,noseparate-code,-z,relro,-z,now,-z,max-page-size=4096,-T,'+str(s/'tools/full.ld'),s/'tools/full.c','-o',worker])
assert ' R_' not in subprocess.check_output(['readelf','-rW',str(worker)]).decode()
run(['aarch64-linux-gnu-strip','--strip-all',worker])
# Section tables are build metadata, unused by the Linux executable loader.
# Keep every file-backed program segment, then clear the ELF section references.
elf=bytearray(worker.read_bytes());assert elf[:6]==b'\x7fELF\x02\x01'
phoff=struct.unpack_from('<Q',elf,32)[0];entsize,count=struct.unpack_from('<HH',elf,54)
end=max(64,phoff+entsize*count)
for i in range(count):
 off=phoff+entsize*i;pos=struct.unpack_from('<Q',elf,off+8)[0];size=struct.unpack_from('<Q',elf,off+32)[0]
 if size:end=max(end,pos+size)
assert end<=len(elf)
struct.pack_into('<Q',elf,40,0);struct.pack_into('<HHH',elf,58,0,0,0)
worker.write_bytes(elf[:end])
def archive(entries, dense=False):
 b=io.BytesIO()
 with tarfile.open(fileobj=b,mode='w') as t:
  for name,data,mode in entries:
   i=tarfile.TarInfo('./'+name);i.size=len(data);i.mode=mode;i.mtime=0;t.addfile(i,io.BytesIO(data))
 if dense:
  # More encoder work on the build host, same gzip decoder on OpenWrt.
  import tempfile
  with tempfile.NamedTemporaryFile() as tmp:
   tmp.write(b.getvalue());tmp.flush()
   data=subprocess.check_output(['zopfli','--gzip','--i40','-c',tmp.name])
   assert gzip.decompress(data)==b.getvalue()
   return data
 return gzip.compress(b.getvalue(),compresslevel=9,mtime=0)
def package(name,version,arch,files,extra=''):
 control=f'Package: {name}\nVersion: {version}\nArchitecture: {arch}\nMaintainer: Dvram Cleaner\nSection: utils\nPriority: optional\nLicense: GPL-2.0-only\n'+extra
 hook=b'#!/bin/sh\nif [ -z "$IPKG_INSTROOT" ]; then\n rm -f /tmp/luci-indexcache /tmp/luci-indexcache.*.json\n /etc/init.d/rpcd reload\nfi\nexit 0\n'
 entries=[('control',control.encode(),0o644)]
 if name.startswith('luci-'):entries.append(('postinst',hook,0o755))
 raw=archive([('debian-binary',b'2.0\n',0o644),('control.tar.gz',archive(entries),0o644),('data.tar.gz',archive(files,name.startswith('luci-')),0o644)])
 out=r/f'{name}_{version}_{arch}.ipk';out.write_bytes(raw);return out
files=[]
for p in sorted(stage.rglob('*')):
 if p.is_file():
  n=p.relative_to(stage).as_posix();files.append((n,p.read_bytes(),0o755 if n.startswith('usr/libexec/rpcd/') else 0o644))
expected={'usr/libexec/dvram-cleaner.uc': '67da25e50553ad57da74a0f44e4cadbac2a01307a6210724829e22697b1eb60f', 'usr/libexec/rpcd/dvram-cleaner': '1b28c536ec07e6a02a1cf5962485d674498d52a2ea190285f082a6696b91ee54', 'usr/share/luci/menu.d/luci-app-dvram-cleaner.json': '842ffe2267db4929e843155de958eeaac66e2b019fe160464ab9c292d39e8389', 'usr/share/rpcd/acl.d/luci-app-dvram-cleaner.json': '83ab7711bda1713979610e5ee11cac7dc01e82f880bf98deb17382121034e1fb', 'www/luci-static/resources/view/dvram-cleaner-16711.js': '38e72f1eed0e15a9b33d87d427ad4e0405816e86964d8bfc9d18c64de5376929'}
if {n:hashlib.sha256(v).hexdigest() for n,v,m in files} != expected:
 raise SystemExit("Unexpected payload for frozen X28 release")
published=r/'stage'
if published.is_symlink(): raise SystemExit("Refusing stage symlink")
if published.exists():
 if any(f.is_symlink() or (f.is_file() and f.relative_to(published).as_posix() not in expected) for f in published.rglob('*')):
  raise SystemExit("Preserve existing stage separately before building")
 shutil.rmtree(published)
stage.rename(published)
app=package('luci-app-dvram-cleaner','1.7.0-1','aarch64_generic',files,'Depends: luci-base, rpcd, ucode, ucode-mod-fs, ucode-mod-uci, uci\nDescription: On-demand Dvram Cleaner with shared zram guards\n')
init=package('zram-swap-x28','32-2','all',[('etc/init.d/zram',(s/'zram.init').read_text().encode(),0o755)],'Depends: luci-app-dvram-cleaner (>= 1.6.7-6), busybox\nProvides: zram-swap\nConflicts: zram-swap\nDescription: X28 boot adapter using shared Dvram zram controls\n')
(r/'SHA256SUMS').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name+'\n' for p in [app,init]))
print(json.dumps({p.name:p.stat().st_size for p in [app,init]}))
