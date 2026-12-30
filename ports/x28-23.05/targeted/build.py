# SPDX-License-Identifier: GPL-2.0-only
import gzip, io, os, subprocess, tarfile
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)
binary = Path("dvram-cache")
subprocess.run(["aarch64-linux-gnu-gcc","-Wall","-Werror","-Os","-fno-unwind-tables","-fno-asynchronous-unwind-tables","-I../source/tools",
                "-nostdlib","-static-pie","-fPIE","-ffreestanding","-fno-stack-protector",
                "-Wl,--build-id=none,-z,noexecstack,-z,max-page-size=4096","-s","cache.c","-o",binary],check=True)
payload = binary.read_bytes()
control = f"""Package: dvram-targeted-cache
Version: 1.0.1-1
Architecture: aarch64_generic
Maintainer: Dvram Cleaner
Section: utils
Priority: optional
License: GPL-2.0-only
Installed-Size: {len(payload)}
Description: Manual X28P 4.19.205 module file cache tool
"""

def archive(*items):
    out = io.BytesIO()
    with tarfile.open(fileobj=out,mode="w") as tar:
        for name,data,mode in items:
            info=tarfile.TarInfo("./"+name)
            info.size,info.mode=len(data),mode
            tar.addfile(info,io.BytesIO(data))
    return gzip.compress(out.getvalue(),mtime=0)

ipk=Path("dvram-targeted-cache_1.0.1-1_aarch64_generic.ipk")
ipk.write_bytes(archive(("debian-binary",b"2.0\n",0o644),
    ("control.tar.gz",archive(("control",control.encode(),0o644)),0o644),
    ("data.tar.gz",archive(("usr/sbin/dvram-cache",payload,0o700)),0o644)))
print(ipk,ipk.stat().st_size,len(payload))
