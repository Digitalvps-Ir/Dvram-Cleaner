// ICMP to the private destination across the lab router. No physical NIC or external hosts.
#include <arpa/inet.h>
#include <netinet/ip_icmp.h>
#include <time.h>
#include <unistd.h>
#include <stdio.h>
#include <string.h>
static long long us(void){
 struct timespec t;
 clock_gettime(CLOCK_MONOTONIC,&t);
 return 1000000LL*t.tv_sec+t.tv_nsec/1000;
}
int main(int argc,char **argv){
 int fd=socket(AF_INET,SOCK_RAW,IPPROTO_ICMP);
 struct sockaddr_in dst={.sin_family=AF_INET,.sin_addr.s_addr=htonl(0xc6120102)};
 struct timeval tv={0,50000};
 if(fd<0||setsockopt(fd,SOL_SOCKET,SO_RCVTIMEO,&tv,sizeof tv))return 1;
 long long end=us()+4000000;
 unsigned short id=getpid();
 for(unsigned short seq=1;us()<end;seq++){
  unsigned short pkt[32]={htons(ICMP_ECHO<<8),0,id,seq};
  unsigned sum=pkt[0]+id+seq;
  sum=(sum&65535)+(sum>>16);
  pkt[1]=~(sum+(sum>>16));
  long long start=us(),rtt=0;
  if(sendto(fd,pkt,sizeof pkt,0,(void*)&dst,sizeof dst)!=sizeof pkt)return 2;
  unsigned short buf[128];
  while(us()-start<50000){
   int n=recv(fd,buf,sizeof buf,0);
   if(n<0)break;
   if(n==84&&buf[10]==0&&buf[12]==id&&buf[13]==seq){rtt=us()-start+1;break;}
  }
  if(argc>1)printf("%lld ",start);
  printf("%lld\n",rtt);
  usleep(10000);
 }
 puts("END");
}
