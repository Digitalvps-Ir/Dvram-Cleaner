// SPDX-License-Identifier: GPL-2.0-only
#include "linux64.h"
typedef unsigned long U;
_Static_assert(sizeof(U)==8,"LP64 required");
// All output names are fixed and numeric fields are bounded by 20 digits.
// Leave room for the canary, counter and alignment in one 4 KiB page.
static char json[4064];
static unsigned used;
static void emit(const char *p){
 while(*p){
  if(used==sizeof json)K(exit,1,0,0,0);
  json[used++]=*p++;
 }
}
static void number(U v){
 char s[21],*p=s+20;
 *p=0;
 do *--p='0'+v%10;while((v/=10));
 emit(p);
}
static int same(const char *s,const char *t){
 while(*s && *s==*t){s++;t++;}
 return *s==*t;
}
static int digit(char c){return (unsigned)(c-'0')<10;}
static char *space(char *s){while(*s==' '||*s=='\t')s++;return s;}
static int decimal(char **pos,U *v){
 char *p=space(*pos);
 if(!digit(*p))return 0;
 U n=0;
 do n=n*10+(*p++-'0');while(digit(*p));
 *pos=p;*v=n;
 return 1;
}
// Reuse one line reader. Reject truncation and incomplete records.
struct input {int fd,lo,hi;char buf[1024];};
static int line(struct input *f,char *out,int cap){
 int n=0;
 for(;;){
  if(f->lo==f->hi){
   f->hi=K(read,f->fd,f->buf,sizeof f->buf,0);
   if(f->hi<=0)return f->hi||n?-1:0;
   f->lo=0;
  }
  char c=f->buf[f->lo++];
  if(c=='\n'){out[n]=0;return n+1;}
  if(n>=cap-1||!c)return -1;
  out[n++]=c;
 }
}
static int fields(int vm){
 const char *names=vm?"oom_kill\0pswpin\0pswpout\0allocstall_movable\0pgscan_direct\0":
  "MemTotal\0MemAvailable\0MemFree\0Cached\0Buffers\0SReclaimable\0Dirty\0SwapTotal\0SwapFree\0Shmem\0";
 struct input f;f.lo=f.hi=0;f.fd=file(vm?"/proc/vmstat":"/proc/meminfo",O_RDONLY);
 if(f.fd<0)return vm;
 char s[256];unsigned mask=0;
 while(mask!=(vm?31u:1023u)&&line(&f,s,sizeof s)>0){
  if(vm && *s!='o' && *s!='a' && !(*s=='p' && (s[1]=='s'||(s[1]=='g' && s[2]=='s'))))continue;
  if(!vm && *s!='M' && *s!='C' && *s!='B' && *s!='S' && *s!='D')continue;
  char *p=s;
  while(*p && *p!=(vm?' ':':'))p++;
  if(!*p)continue;
  *p++=0;
  unsigned bit=1;
  for(const char *k=names;*k;bit<<=1){
   if(*k==*s&&same(k,s)){
    U v;
    if(!(bit&mask)&&decimal(&p,&v)&&(vm||bit!=1||v)){
     emit(mask?",\"":"\"");emit(k);emit("\":");number(v);
     mask|=bit;
    }
    break;
   }
   while(*k++){}
  }
 }
 finish(f.fd);
 return vm||(mask&3)==3;
}
// Return hundredths, -1 if PSI is unavailable, -2 for malformed or unreadable.
static int pressure(const char *path){
 int fd=file(path,O_RDONLY);
 if(fd<0)return fd==-ENOENT?-1:-2;
 char buf[64];long len=K(read,fd,buf,sizeof buf-1,0);finish(fd);
 if(len<15)return -2;
 buf[len]=0;
 char *p=buf;
 for(const char *q="some avg10=";*q;q++)if(*p++!=*q)return -2;
 U a;
 if(!decimal(&p,&a)||a>100||*p++!='.'||!digit(*p)||!digit(p[1])||
    (p[2] && p[2]!=' '&&p[2]!='\n'))return -2;
 return a*100+10*(p[0]-'0')+p[1]-'0';
}
static void psi(int x){
 if(x<0){emit("null");return;}
 number(x/100);emit(".");if(x%100<10)emit("0");number(x%100);
}
static U traffic(int all){
 U wan=0,lan=0;unsigned seen=0;
 struct input f;f.lo=f.hi=0;f.fd=file("/proc/net/dev",O_RDONLY);
 if(f.fd<0)return ~0UL;
 char s[512];int n,rows=0,bytes=0;U total=0;
 while((n=line(&f,s,sizeof s))>0){
  if((bytes+=n)>16384)goto done;
  char *p=0;
  for(char *q=s;*q;q++)if(*q==':')p=q;
  if(!p)continue;
  *p++=0;
  rows++;
  int scope=all?0:same(space(s),"ccmni1")?1:same(space(s),"br-lan")?2:0;
  if(!all&&!scope)continue;
  if(scope&seen)goto done;
  seen|=scope;
  for(int i=0;i<(all?16:9);i++){
   U v;
   if(!decimal(&p,&v))goto done;
   if(i==0||i==8){
    if(scope==1)wan+=v;else if(scope==2)lan+=v;else total+=v;
   }
  }
 }
 if(!n&&rows){
  if(seen&1){emit(",\"wan\":");number(wan);}
  if(seen&2){emit(",\"lan\":");number(lan);}
  finish(f.fd);return total;
 }
done:
 finish(f.fd);return ~0UL;
}
#if !defined(LITE) && !defined(RESOURCES)
#include "native-zram.h"
#endif
static int snapshot(int check,int detailed,int events){
 used=0;emit("{\"ok\":true,\"memory\":{");
 if(!fields(0)){used=0;emit("{\"ok\":false,\"code\":\"proc_unavailable\"}");return 0;}
 emit("}");
 if(events){emit(",\"counters\":{");fields(1);emit("}");}
 if(check){
  emit(",\"memoryPSI\":");psi(pressure("/proc/pressure/memory"));
  emit(",\"ioPSI\":");psi(pressure("/proc/pressure/io"));
  if(check==2)traffic(0);
 }
 if(detailed){
#if !defined(LITE) && !defined(RESOURCES)
  if(!zram_snapshot())return 1;
#endif
 }
 emit("}");return 0;
}
static int memory(int check,int detailed){return snapshot(check,detailed,1);}
#ifndef CHECK_LOOP
#include <time.h>
// Include loopback for local proxies. Sample only on explicit requests.
static int quiet(void){
 U a=traffic(1);
 struct timespec delay={0,500000000};
 if(a==~0UL||K(nanosleep,&delay,0,0,0))return 0;
 U b=traffic(1);
 return b!=~0UL&&b>=a&&b-a<=512;
}
#ifdef RESOURCES
#include "native-resources.h"
#else
#include "native-compact.h"
static int dispatch(long argc,char **argv){
#ifdef LITE
 if(argc==2&&same(argv[1],"list")){
  emit("{\"status\":{},\"reclaim\":{\"mode\":\"\"}}");return 0;
 }
 if(argc!=3||!same(argv[1],"call"))return 1;
 char *m=argv[2];
 if(same(m,"status"))return memory(0,0);
 if(!same(m,"reclaim"))return 1;
 defer();
#define HELPER "/usr/libexec/dvram-cleaner-lite.uc"
#else
#define HELPER "/usr/libexec/dvram-cleaner.uc"
 if(argc==2&&same(argv[1],"list")){
  emit("{\"status\":{},\"status_devices\":{},\"status_summary\":{},\"status_overview\":{},\"check\":{},\"traffic\":{},\"status_settings\":{},\"reclaim\":{\"mode\":\"\"},\"compact\":{},\"zram_action\":{\"action\":\"\"},\"zram_settings\":{\"size\":\"\",\"algorithm\":\"\",\"priority\":\"\"}}");
  return 0;
 }
 if(argc!=3||!same(argv[1],"call"))return 1;
 char *m=argv[2];
 if(same(m,"traffic")){defer();return memory(2,0); }
 if(same(m,"status_overview"))return snapshot(0,0,0);
 if(same(m,"status_summary")||same(m,"check"))return memory(*m=='c',0);
 if(same(m,"status_devices")){
  if(!memory(0,1))return 0;
  used=0;
 }
 if(same(m,"reclaim")||same(m,"compact")||same(m,"zram_action")||same(m,"zram_settings"))defer();
 if(same(m,"compact")){
  const char *err=compact();
  if(err){emit("{\"ok\":false,\"code\":\"");emit(err);emit("\"}");}
  else emit("{\"ok\":true,\"code\":\"zram_compact\"}");
  return 0;
 }
 if(!same(m,"status")&&!same(m,"status_devices")&&!same(m,"status_settings")&&!same(m,"reclaim")&&!same(m,"zram_action")&&!same(m,"zram_settings"))return 1;
#endif
 char *args[]={"ucode","-S",HELPER,"call",m,0};
 K(execve,"/usr/bin/ucode",args,argv+argc+1,0);
 return 1;
}
#endif
// Seed the stack protector from the kernel-provided AT_RANDOM auxiliary entry.
U __stack_chk_guard;
__attribute__((noreturn)) void __stack_chk_fail(void){
 K(exit,127,0,0,0);__builtin_unreachable();
}
__attribute__((no_stack_protector)) void enter(long *stack){
 long *p=stack+*stack+2;
 while(*p)p++;
 for(p++;*p;p+=2)if(*p==25){
  const unsigned char *seed=(const unsigned char*)p[1];
  for(int i=0;i<8;i++)__stack_chk_guard=(__stack_chk_guard<<8)|seed[i];
 }
 if(!__stack_chk_guard)__stack_chk_fail();
 int rc=dispatch(*stack,(char **)(stack+1));
 if(!rc){
  emit("\n");
  rc=K(write,1,json,used,0)!=used;
 }
 K(exit,rc,0,0,0);
}
#endif
