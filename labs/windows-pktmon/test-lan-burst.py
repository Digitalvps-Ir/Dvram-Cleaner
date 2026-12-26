"""Local WSL fixtures; no router or physical LAN access."""
import concurrent.futures,re,socket,subprocess,time
binary='/tmp/dvram-lan-burst-local'
def launch(mode):
 p=subprocess.Popen([binary,mode],stdout=subprocess.PIPE,text=True)
 line=p.stdout.readline();assert re.fullmatch(r'PORT=\d+\n',line),line
 return p,int(line.split('=')[1])
def down():
 p,port=launch('download');total=0
 with socket.create_connection(('127.0.0.1',port),timeout=10) as s:
  while block:=s.recv(65536):
   assert not any(block);total+=len(block)
 text=p.communicate(timeout=5)[0];assert p.returncode==0 and total==64*1024*1024 and 'BYTES='+str(total) in text
 return 'download: exact bounded zero payload PASS'
def up():
 p,port=launch('upload');total=64*1024*1024;block=bytes(65536)
 with socket.create_connection(('127.0.0.1',port),timeout=10) as s:
  for _ in range(total//len(block)):s.sendall(block)
  s.shutdown(socket.SHUT_WR)
 text=p.communicate(timeout=5)[0];assert p.returncode==0 and 'BYTES='+str(total) in text
 return 'upload: exact received byte count PASS'
def reject():
 p,port=launch('download')
 with socket.socket() as s:
  s.bind(('127.0.0.2',0));s.connect(('127.0.0.1',port));assert not s.recv(16)
 p.wait(timeout=5);assert p.returncode==7
 return 'unexpected peer rejected PASS'
def expiry():
 p,_=launch('download');begin=time.monotonic();p.wait(timeout=18);elapsed=time.monotonic()-begin
 assert p.returncode==-14 and 13<elapsed<18
 return 'independent 15-second lifetime limit PASS'
with concurrent.futures.ThreadPoolExecutor(4) as pool:
 for result in pool.map(lambda fn:fn(),[down,up,reject,expiry]):print(result)
