#include <sys/socket.h>
#include <netinet/in.h>
#include <time.h>
#include <unistd.h>
#include <stdio.h>
#include <string.h>
static long long now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return 1000000LL*t.tv_sec+t.tv_nsec/1000;}
int main(void){
 int s=socket(AF_INET,SOCK_DGRAM,0);
 struct sockaddr_in a={.sin_family=AF_INET,.sin_port=htons(9876),.sin_addr.s_addr=htonl(0xc0a80101)};
 struct timeval timeout={0,50000};
 if(connect(s,(void*)&a,sizeof a)||setsockopt(s,SOL_SOCKET,SO_RCVTIMEO,&timeout,sizeof timeout))return 1;
 long long end=now()+4000000;
 while(now()<end){
  long long b[8]={now()},r[8];
  int ok=send(s,b,64,0)==64&&recv(s,r,64,0)==64&&!memcmp(b,r,64);
  printf("%lld\n",ok?now()-b[0]+1:0LL);
  usleep(10000);
 }
 puts("END");
}
