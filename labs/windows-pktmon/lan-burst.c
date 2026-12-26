/* Test-only bounded LAN TCP transfer, one peer, zeros/discard, no disk payload.
 * It is never installed. 64 KiB static buffer; exits after 4 s or 64 MiB.
 * A 15 s alarm bounds accept/stalled clients independently of the SSH owner.
 */
#include "../source/tools/linux64.h"
#include <sys/socket.h>
#include <sys/time.h>
#include <netinet/in.h>
#include <time.h>
#ifndef TEST_LOCAL
#define LOCAL_ADDRESS 0x0146a8c0U
#define PEER_ADDRESS 0xde46a8c0U
#else
#define LOCAL_ADDRESS 0x0100007fU
#define PEER_ADDRESS 0x0100007fU
#endif
static char buffer[65536],output[96];static unsigned used;
static void emit(const char *s){while(*s)output[used++]=*s++;}
static void number(unsigned long long n){char b[24];unsigned i=0;do b[i++]='0'+n%10;while((n/=10));while(i)output[used++]=b[--i];}
static void flush(void){K(write,1,output,used,0);used=0;}
static unsigned long long ns(void){struct timespec t;if(K(clock_gettime,CLOCK_MONOTONIC,&t,0,0))K(exit,9,0,0,0);return (unsigned long long)t.tv_sec*1000000000+t.tv_nsec;}
void enter(long *stack){
 long argc=stack[0];char **argv=(void*)(stack+1);if(argc!=2)K(exit,2,0,0,0);
 int upload=argv[1][0]=='u';
 K(setpriority,0,0,19,0);
 struct itimerval limit={.it_value={15,0}};if(K(setitimer,ITIMER_REAL,&limit,0,0))K(exit,3,0,0,0);
 int fd=K(socket,AF_INET,SOCK_STREAM,0,0);if(fd<0)K(exit,4,0,0,0);
 struct sockaddr_in local={.sin_family=AF_INET,.sin_port=0,.sin_addr={LOCAL_ADDRESS}};
 if(K(bind,fd,&local,sizeof local,0)||K(listen,fd,1,0,0))K(exit,5,0,0,0);
 unsigned length=sizeof local;if(K(getsockname,fd,&local,&length,0))K(exit,6,0,0,0);
 emit("PORT=");number((local.sin_port>>8)|(local.sin_port<<8 & 65535));emit("\n");flush();
 struct sockaddr_in peer;length=sizeof peer;int conn=K(accept4,fd,&peer,&length,0);finish(fd);
 if(conn<0||peer.sin_addr.s_addr!=PEER_ADDRESS)K(exit,7,0,0,0);
 unsigned long long total=0,start=ns();
 while(total<64*1024*1024ULL&&ns()-start<4000000000ULL){
  unsigned long left=64*1024*1024ULL-total,size=left<sizeof buffer?left:sizeof buffer;
  long n=upload?K(read,conn,buffer,size,0):K(write,conn,buffer,size,0);
  if(n<=0)break;
  total+=n;
 }
 finish(conn);emit("BYTES=");number(total);emit(" NS=");number(ns()-start);emit("\n");flush();K(exit,0,0,0,0);
}
