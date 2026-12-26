/* Test-only AF_PACKET observer. Kernel filter restricts to ICMP between
 * 192.168.70.222 and 192.168.70.1. Only tagged test-packet metadata is emitted;
 * packet bodies are never stored. SO_TIMESTAMPNS excludes observer scheduling. */
#define CHECK_LOOP
#include "../source/tools/linux64.h"
#include <sys/socket.h>
#include <sys/uio.h>
#include <linux/if_packet.h>
#include <linux/filter.h>
#include <time.h>
void *memcpy(void *dst,const void *src,unsigned long n){unsigned char *d=dst;const unsigned char *s=src;for(unsigned long i=0;i<n;i++)d[i]=s[i];return dst;}
#if defined(__aarch64__)
__asm__(".text\n.global _start\n_start:\nbl observe\nbrk #0");
static long opt(long fd,long level,long name,void *data,long size){
 register long n __asm__("x8")=SYS_setsockopt,r __asm__("x0")=fd;
 register long s __asm__("x1")=level,t __asm__("x2")=name,u __asm__("x3")=(long)data,v __asm__("x4")=size;
 __asm__ volatile("svc 0":"+r"(r):"r"(n),"r"(s),"r"(t),"r"(u),"r"(v):"memory","cc");return r;
}
#else
__asm__(".text\n.global _start\n_start:\ncall observe\nud2");
static long opt(long fd,long level,long name,void *data,long size){
 register long nr __asm__("rax")=SYS_setsockopt,u __asm__("r10")=(long)data,v __asm__("r8")=size;
 __asm__ volatile("syscall":"+a"(nr):"D"(fd),"S"(level),"d"(name),"r"(u),"r"(v):"rcx","r11","memory","cc");return nr;
}
#endif
static long now(void){struct timespec t;if(K(clock_gettime,CLOCK_MONOTONIC,&t,0,0))K(exit,2,0,0,0);return t.tv_sec;}
static unsigned long long clock_ns(int clock){struct timespec t;if(K(clock_gettime,clock,&t,0,0))K(exit,2,0,0,0);return (unsigned long long)t.tv_sec*1000000000+t.tv_nsec;}
static unsigned le32(const unsigned char *p){return (unsigned)p[0]|(unsigned)p[1]<<8|(unsigned)p[2]<<16|(unsigned)p[3]<<24;}
struct entry {unsigned id,round,mode,probe;unsigned long long ns;} pending[256];
static char output[160];static unsigned used;
static void number(unsigned long long v){char b[21],*p=b+20;*p=0;do *--p='0'+v%10;while((v/=10));while(*p)output[used++]=*p++;}
void observe(void){
 int ifd=file("/sys/class/net/br-lan/ifindex",O_RDONLY);char name[20];long n=K(read,ifd,name,sizeof name,0);finish(ifd);int idx=0;
 for(long i=0;i<n&&name[i]>='0'&&name[i]<='9';i++)idx=idx*10+name[i]-'0';
 if(!idx)K(exit,3,0,0,0);
 int fd=K(socket,AF_PACKET,SOCK_RAW,0x0300,0); /* htons(ETH_P_ALL) */
 struct sockaddr_ll addr={.sll_family=AF_PACKET,.sll_protocol=0x0300,.sll_ifindex=idx};
 if(fd<0||K(bind,fd,&addr,sizeof addr,0))K(exit,4,0,0,0);
 struct sock_filter filter[]={
  BPF_STMT(BPF_LD|BPF_H|BPF_ABS,12),BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,0x0800,0,10),
  BPF_STMT(BPF_LD|BPF_B|BPF_ABS,23),BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,1,0,8),
  BPF_STMT(BPF_LD|BPF_W|BPF_ABS,26),BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,0xc0a846de,0,3),
  BPF_STMT(BPF_LD|BPF_W|BPF_ABS,30),BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,0xc0a84601,3,4),
  BPF_STMT(BPF_RET|BPF_K,0),
  BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,0xc0a84601,0,2),
  BPF_STMT(BPF_LD|BPF_W|BPF_ABS,30),BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,0xc0a846de,1,0),
  BPF_STMT(BPF_RET|BPF_K,0),BPF_STMT(BPF_RET|BPF_K,160)
 };
 /* Accept client->router at instruction 7 and router->client at instruction 11. */
 filter[1].jf=10;filter[3].jf=8;filter[7].jt=5;filter[7].jf=4;
 struct sock_fprog prog={.len=sizeof filter/sizeof filter[0],.filter=filter};int one=1;
 struct timeval timeout={.tv_sec=0,.tv_usec=200000};
 if(opt(fd,SOL_SOCKET,SO_ATTACH_FILTER,&prog,sizeof prog)||opt(fd,SOL_SOCKET,35,&one,sizeof one)||opt(fd,SOL_SOCKET,SO_RCVTIMEO,&timeout,sizeof timeout))K(exit,5,0,0,0);
 K(setpriority,0,0,19,0);
 K(write,1,"READY\n",6,0);long end=now()+1200;
 while(now()<end){
  unsigned char packet[256],control[128];struct iovec iov={.iov_base=packet,.iov_len=sizeof packet};
  struct msghdr msg={.msg_iov=&iov,.msg_iovlen=1,.msg_control=control,.msg_controllen=sizeof control};
  long size=K(recvmsg,fd,&msg,0,0);if(size<58)continue;
  unsigned ihl=(packet[14]&15)*4,offset=14+ihl;
  if(ihl<20||offset+32>(unsigned long)size)continue;
  unsigned char *icmp=packet+offset,*payload=icmp+8;
  const char *magic="DVAC0001";int match=1;for(int i=0;i<8;i++)if(payload[i]!=(unsigned char)magic[i])match=0;
  if(!match)continue;
  unsigned long long ns=0;
  for(struct cmsghdr *cm=(void*)control;(unsigned char*)cm+sizeof *cm<=control+msg.msg_controllen;){
   if(cm->cmsg_len<sizeof *cm||(unsigned char*)cm+cm->cmsg_len>control+msg.msg_controllen)break;
   if(cm->cmsg_level==SOL_SOCKET&&cm->cmsg_type==35&&cm->cmsg_len>=sizeof *cm+sizeof(struct timespec)){
    struct timespec *t=(void*)((unsigned char*)cm+sizeof *cm);ns=(unsigned long long)t->tv_sec*1000000000+t->tv_nsec;
   }
   cm=(void*)((unsigned char*)cm+((cm->cmsg_len+7)&~7UL));
  }
  if(!ns)continue;
  unsigned id=le32(payload+8);struct entry *e=&pending[id%256];
  if(icmp[0]==8){e->id=id;e->round=le32(payload+12);e->mode=le32(payload+16);e->probe=le32(payload+20);e->ns=ns;}
  else if(icmp[0]==0&&e->id==id&&e->ns&&ns>=e->ns){
   unsigned long long real=clock_ns(CLOCK_REALTIME),mono=clock_ns(CLOCK_MONOTONIC);
   used=0;number(id);output[used++]=' ';number(e->round);output[used++]=' ';number(e->mode);output[used++]=' ';number(e->probe);output[used++]=' ';number(ns-e->ns);output[used++]=' ';number(e->ns);output[used++]=' ';number(ns);output[used++]=' ';number(real-mono);output[used++]='\n';
   K(write,1,output,used,0);e->ns=0;
  }
 }
 K(exit,0,0,0,0);
}
