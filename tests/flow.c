// Fixed private test subnet. 1200 bytes per 2 ms, echo accepted only from lab NAT.
#include <arpa/inet.h>
#include <time.h>
#include <unistd.h>
#include <stdio.h>
#include <errno.h>
#include <string.h>
int main(int argc,char **argv){
 int fd=socket(AF_INET,SOCK_DGRAM,0);
 struct sockaddr_in dst={.sin_family=AF_INET,.sin_port=htons(5181)};
 inet_pton(AF_INET,"198.18.1.2",&dst.sin_addr);
 unsigned char buf[1200]={0},seen[2000]={0};
 if(argc==1){
  if(bind(fd,(void*)&dst,sizeof dst))return 1;
  struct sockaddr_in peer;
  for(;;){
   socklen_t len=sizeof peer;
   if(recvfrom(fd,buf,sizeof buf,0,(void*)&peer,&len)==sizeof buf&&ntohl(peer.sin_addr.s_addr)==0xc6120101)
    sendto(fd,buf,sizeof buf,0,(void*)&peer,len);
  }
 }
 if(connect(fd,(void*)&dst,sizeof dst))return 2;
 struct timespec next;clock_gettime(CLOCK_MONOTONIC,&next);
 unsigned count=0;
 for(unsigned i=0;i<2100;i++){
  if(i<2000){
   memcpy(buf,&i,sizeof i);
   if(send(fd,buf,sizeof buf,0)!=sizeof buf)return 3;
  }
  while(recv(fd,buf,sizeof buf,MSG_DONTWAIT)==sizeof buf){
   unsigned j;memcpy(&j,buf,sizeof j);
   if(j<2000&&!seen[j]){seen[j]=1;count++;}
  }
  next.tv_nsec+=2000000;
  if(next.tv_nsec>=1000000000){next.tv_sec++;next.tv_nsec-=1000000000;}
  clock_nanosleep(CLOCK_MONOTONIC,TIMER_ABSTIME,&next,0);
 }
 printf("RETURNED=%u\n",count);
 return !count;
}
