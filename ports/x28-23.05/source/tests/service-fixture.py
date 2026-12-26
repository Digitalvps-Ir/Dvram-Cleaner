"""Exercise the init adapter with a private stub, never a real swap device."""
import json,pathlib,subprocess,tempfile
with tempfile.TemporaryDirectory() as work:
 d=pathlib.Path(work);source=pathlib.Path('zram.init').read_text()
 stub=d/'worker';response=d/'response';log=d/'log'
 stub.write_text('#!/bin/sh\nprintf "%s\\n" "$*" > '+str(log)+'\ncat >> '+str(log)+'\ncat '+str(response)+'\n');stub.chmod(0o700)
 init=d/'zram';init.write_text(source.replace('/usr/libexec/rpcd/dvram-cleaner',str(stub)))
 for action,method,args,ok,code in [('start','zram_action',{'action':'start'},True,'already_active'),('stop','zram_action',{'action':'stop'},False,'swap_in_use'),('compact','compact',{},False,'swap_empty'),('status','status_devices',{},True,'')]:
  response.write_text(json.dumps({'ok':ok,'code':code}))
  result=subprocess.run(['/bin/sh','-c','extra_command(){ :; }; . "$1"; "$2"','fixture',str(init),action],capture_output=True,text=True)
  assert result.returncode==(0 if ok else 1),(action,result)
  lines=log.read_text().splitlines();assert lines[0]=='call '+method and json.loads(lines[1])==args
  print(action,'adapter routing and exit status passed')
