// SPDX-License-Identifier: GPL-2.0-only
#include "linux64.h"
#include <sys/mman.h>
#include <time.h>
static long mapro(int fd,long size){
 register long n __asm__("x8")=SYS_mmap;
 register long r __asm__("x0")=0;
 register long s __asm__("x1")=size;
 register long t __asm__("x2")=PROT_NONE;
 register long u __asm__("x3")=MAP_PRIVATE;
 register long v __asm__("x4")=fd;
 register long w __asm__("x5")=0;
 __asm__ volatile("svc 0":"+r"(r):"r"(n),"r"(s),"r"(t),"r"(u),"r"(v),"r"(w):"memory","cc");
 return r;
}
static void num(long x,char sep){
 char b[32];int n=31;b[n]=sep;
 if(x<0)b[--n]='-';else do{b[--n]='0'+x%10;x/=10;}while(x);
 K(write,1,b+n,32-n,0);
}
static int count(int fd,long size){
 unsigned char bits[4096];long m=mapro(fd,size);
 if(m<0)return -1;
 long rc=K(mincore,m,size,bits,0);K(munmap,m,size,0,0);
 if(rc)return -1;
 int k=0;
 for(int i=0;i<(size+4095)/4096;i++)k+=bits[i]&1;
 return k;
}

static int same(const char *a,const char *b){
 while(*a && *a==*b){a++;b++;}
 return *a==*b;
}
static char *append(char *p,const char *s){
 while(*s)*p++=*s++;
 *p=0;return p;
}
static int readval(const char *path,char *buf,int cap){
 int fd=file(path,O_RDONLY|O_NOFOLLOW);
 if(fd<0)return 0;
 long n=K(read,fd,buf,cap,0);finish(fd);
 if(n<=0||n>=cap)return 0;
 if(buf[n-1]=='\n')n--;
 buf[n]=0;return 1;
}
static int match(const char *path,const char *s){
 char buf[64];return readval(path,buf,sizeof buf)&&same(buf,s);
}
static long decimal(char *s){
 long x=0;
 if(!*s)return -1;
 for(;*s;s++){
  if(*s<'0'||*s>'9'||x>900000000000000000L)return -1;
  x=x*10+*s-'0';
 }
 return x;
}
static long forwarded(void){
 char b[4097];
 if(!readval("/proc/net/snmp",b,sizeof b))return -1;
 char *p=b;
 while(*p && *p!='\n')p++;
 if(!*p++)return -1;
 char *prefix=p;
 for(int i=0;i<6;i++){
  while(*p && *p!=' ' && *p!='\n')p++;
  if(*p!=' ')return -1;
  *p++=0;
  if(!i&&!same(prefix,"Ip:"))return -1;
 }
 char *s=p;
 while(*p && *p!=' ')p++;
 *p=0;return decimal(s);
}
struct traffic { long packets,rx,tx; };
static long counter(const char *path){
 char buf[32];
 return readval(path,buf,sizeof buf)?decimal(buf):-1;
}
static struct traffic snapshot(void){
 return (struct traffic){forwarded(),
  counter("/sys/class/net/ccmni1/statistics/rx_bytes"),
  counter("/sys/class/net/ccmni1/statistics/tx_bytes")};
}
static int busy(struct traffic a,struct traffic b,long packets,long bytes){
 return a.packets<0||a.rx<0||a.tx<0||b.packets<a.packets||b.rx<a.rx||b.tx<a.tx||
  b.packets-a.packets>packets||b.rx-a.rx>bytes||b.tx-a.tx>bytes;
}
static int ready(void){
 char b[32];
 if(!match("/sys/class/net/ccmni1/carrier","1")||
    !match("/sys/class/net/ra0/carrier","1")||
    !match("/sys/class/net/rai0/carrier","1")||
    !match("/sys/class/thermal/thermal_zone0/type","soc_max")||
    !readval("/sys/class/thermal/thermal_zone0/temp",b,sizeof b))return 0;
 long t=decimal(b);return t>0&&t<84000;
}
static void stop(int rc){K(exit,rc,0,0,0);__builtin_unreachable();}
static void pause_ms(long ms){
 struct timespec delay={0,ms*1000000};
 if(K(nanosleep,&delay,0,0,0))stop(4);
}
void enter(long *stack){
 defer();
 char **argv=(char **)(stack+1);
 int apply=*stack==3 && same(argv[1],"reclaim") && same(argv[2],"--confirm");
 if(!apply && !(*stack==2 && same(argv[1],"scan")))stop(2);
 if(!match("/tmp/sysinfo/board_name","Tozed,X28P")||
    !match("/proc/sys/kernel/osrelease","4.19.205"))stop(3);
 struct traffic last={0};
 if(apply){
  int lock=file("/var/lock/dvram-cleaner.lock",O_CREAT|O_RDWR|O_NOFOLLOW|O_NONBLOCK);
  if(lock<0||K(flock,lock,LOCK_EX|LOCK_NB,0,0)||!ready())stop(4);
  last=snapshot();pause_ms(500);
  struct traffic now=snapshot();
  if(busy(last,now,10,16384))stop(4);
  last=now;
 }
 static const char names[]="mt_wifi\0mtk_warp\0bluetooth\0gps_drv\0hw_nat\0conninfra\0nf_conntrack\0btmtk_uart\0mapfilter\0cryptodev\0";
 int seen=0;
 for(const char *name=names;*name;){
  char path[96];
  const char *cur=name;
  while(*name)name++;
  name++;
  append(append(append(path,"/sys/module/"),cur),"/initstate");
  if(!match(path,"live"))continue;
  append(append(append(path,"/lib/modules/4.19.205/"),cur),".ko");
  int fd=file(path,O_RDONLY|O_NOFOLLOW|O_NONBLOCK);
  if(fd<0)continue;
  struct stat st;
  if(K(fstat,fd,&st,0,0)||!S_ISREG(st.st_mode)||st.st_nlink!=1||
     st.st_size<=0||st.st_size>16777216){finish(fd);continue;}
  int k=count(fd,st.st_size);
  if(k<0)stop(5);
  seen++;
  if(k && apply){
   if(!ready())stop(4);
   for(long pos=0;pos<st.st_size;pos+=262144){
    struct traffic now=snapshot();
    if(busy(last,now,2,4096))stop(4);
    last=now;
    if(K(fadvise64,fd,pos,262144,POSIX_FADV_DONTNEED))stop(5);
    pause_ms(50);
   }
  }
  int after=apply?count(fd,st.st_size):k;
  finish(fd);
  if(after<0)stop(5);
  K(write,1,cur,name-cur-1,0);K(write,1," ",1,0);
  num(k*4,' ');num(after*4,10);
 }
 stop(seen?0:3);
}
