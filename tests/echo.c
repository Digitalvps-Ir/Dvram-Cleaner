// Isolated test guest only. Echo fixed frames on a loopback-forwarded port.
#include <sys/socket.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <unistd.h>
#include <signal.h>
int main(void){
 int l=socket(AF_INET,SOCK_STREAM,0),one=1;
 struct sockaddr_in a={.sin_family=AF_INET,.sin_port=htons(9876),.sin_addr.s_addr=htonl(0xc0a80101)};
 if(bind(l,(void*)&a,sizeof a)||listen(l,2))return 1;
 if(fork()==0){
  close(l);
  int u=socket(AF_INET,SOCK_DGRAM,0);
  if(bind(u,(void*)&a,sizeof a))return 3;
  for(;;){
   char data[64];struct sockaddr_in peer;socklen_t len=sizeof peer;
   int n=recvfrom(u,data,sizeof data,0,(void*)&peer,&len);
   if(n==64)sendto(u,data,n,0,(void*)&peer,len);
  }
 }
 signal(SIGPIPE,SIG_IGN);
 for(;;){
  int c=accept(l,0,0);if(c<0)return 2;
  setsockopt(c,IPPROTO_TCP,TCP_NODELAY,&one,sizeof one);
  char b[8192];int n;
  while((n=read(c,b,sizeof b))>0){
   int i=0;
   while(i<n){int j=write(c,b+i,n-i);if(j<=0)goto end;i+=j;}
  }
  end: close(c);
 }
}
