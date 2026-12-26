// SPDX-License-Identifier: GPL-2.0-only
// Lite and Resources only. The Full worker lives in full.c.
#define _GNU_SOURCE
#include <stdio.h>
#include <fcntl.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/statvfs.h>
#include <limits.h>
#include <ctype.h>
typedef unsigned long long U;
#define COUNT(a) (sizeof(a)/sizeof((a)[0]))
static const char *const mem[]={"MemTotal","MemAvailable"
#ifndef RESOURCES
 ,"MemFree","Cached","Buffers","SReclaimable","Dirty","SwapTotal","SwapFree","Shmem"
#endif
};
static int read_fields(const char *file,const char *const *keys,size_t n,U *v){
 FILE *f=fopen(file,"r");
 if(!f)return 0;
 char line[256];int found=0;
 while(found!=(1<<n)-1 && fgets_unlocked(line,sizeof line,f)){
  // vmstat has many unrelated fields. Only oom_kill and pswp* are requested.
#ifndef RESOURCES
  if(n==3 && *line!='o' && *line!='p')continue;
#endif
  char *p=strchr(line,n==3?' ':':');
  if(!p)continue;
  *p++=0;
  for(size_t i=0;i<n;i++)if(*keys[i]==*line && !strcmp(keys[i],line)){
   while(*p==' '||*p=='\t')p++;
   if(*p>='0' && *p<='9'){
    U value=0;
    do value=value*10+(*p++-'0'); while(*p>='0' && *p<='9');
    v[i]=value;found|=1<<i;
   }
   break;
  }
 }
 fclose(f);
 return found;
}
#ifndef LITE
static void psi(const char *key,const char *path){
 FILE *f=fopen(path,"r");
 unsigned whole,frac;
 printf(",\"%s\":",key);
 if(f && fscanf(f,"some avg10=%3u.%2u",&whole,&frac)==2 && whole<=100)
  printf("%u.%02u",whole,frac);
 else printf("null");
 if(f)fclose(f);
}
#endif
#ifndef RESOURCES
static void fields(const char *key,const char *const *keys,size_t n,U *v,int mask){
 printf("\"%s\":{",key);
 const char *sep="";
 for(size_t i=0;i<n;i++)if(mask&(1<<i)){
  printf("%s\"%s\":%llu",sep,keys[i],v[i]);sep=",";
 }
 putchar('}');
}
static int memory(int check){
 U v[COUNT(mem)];
 static const char *const vm[]={"oom_kill","pswpin","pswpout"};
 int m=read_fields("/proc/meminfo",mem,COUNT(mem),v);
 if((m&3)!=3||!v[0]){puts("{\"ok\":false,\"code\":\"proc_unavailable\"}");return 0;}
 printf("{\"ok\":true,");
 fields("memory",mem,COUNT(mem),v,m);
 putchar(',');
 m=read_fields("/proc/vmstat",vm,COUNT(vm),v);
 fields("counters",vm,COUNT(vm),v,m);
 (void)check;
 puts("}");return 0;
}
#else
struct volume {char type[40];unsigned major,minor;int ro;};
static const char *const paths[]={"/","/overlay","/tmp","/rom"};
static int ro(char *s){
 for(char *p=strtok(s,",");p;p=strtok(NULL,","))if(!strcmp(p,"ro"))return 1;
 return 0;
}
static int mounts(struct volume *a){
 FILE *f=fopen("/proc/self/mountinfo","r");
 if(!f)return 0;
 char s[4096];size_t bytes=0;
 while(fgets_unlocked(s,sizeof s,f)){
  bytes+=strlen(s);
  if(bytes>32768||!strchr(s,'\n'))goto fail;
  char *save,*tok=strtok_r(s," ",&save),*dev=NULL;
  for(int i=0;i<4&&tok;i++){if(i==2)dev=tok;tok=strtok_r(NULL," ",&save);}
  if(!tok||!dev)continue;
  size_t i=0;
  while(i<COUNT(paths)&&strcmp(tok,paths[i]))i++;
  if(i==COUNT(paths))continue;
  char *opts=strtok_r(NULL," ",&save);
  while((tok=strtok_r(NULL," ",&save))&&strcmp(tok,"-")){}
  char *type=strtok_r(NULL," ",&save);
  char *source=strtok_r(NULL," ",&save);
  char *super=strtok_r(NULL," \n",&save);
  if(!opts||!type||!source||!super||strlen(type)>=sizeof a[i].type ||
     type[strspn(type,"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-")])goto fail;
  strcpy(a[i].type,type);
  if(sscanf(dev,"%u:%u",&a[i].major,&a[i].minor)!=2)goto fail;
  a[i].ro=ro(opts)||ro(super);
 }
 if(ferror(f)||!bytes)goto fail;
 fclose(f);return 1;
fail:
 fclose(f);return 0;
}
static int local(const char *type){
 static const char *const ok[]={"overlay","tmpfs","ramfs","squashfs","erofs","ext2","ext3","ext4","f2fs","jffs2","ubifs","btrfs","vfat","exfat","ntfs3","xfs"};
 for(size_t i=0;i<COUNT(ok);i++)if(!strcmp(type,ok[i]))return 1;
 return 0;
}
static int resources(int sizes){
 struct volume a[4]={0};
 if(!mounts(a)||(!a[0].type[0]&&!a[1].type[0])){
  puts("{\"ok\":false,\"code\":\"mount_snapshot_unavailable\"}");return 0;
 }
 int w=a[1].type[0]?1:0;
 static const char *const role[]={"writable","writable","temporary","firmware"};
 printf("{\"ok\":true,\"volumes\":{");
 for(int i=w;i<4;i++){
  if((i==1&&!w)||!a[i].type[0])continue;
  printf("%s\"%s\":{\"path\":\"%s\",\"type\":\"%s\",\"readonly\":%s",i==w?"":",",role[i],paths[i],a[i].type,a[i].ro?"true":"false");
  struct statvfs st;
  if(sizes&&local(a[i].type)&&!statvfs(paths[i],&st)){
   U b=st.f_frsize?st.f_frsize:st.f_bsize;
   printf(",\"totalKiB\":%llu,\"usedKiB\":%llu,\"availableKiB\":%llu",st.f_blocks*b/1024,(st.f_blocks-st.f_bfree)*b/1024,st.f_bavail*b/1024);
  }
  putchar('}');
 }
 printf("},\"io\":");
 char path[80];U r,t;
 snprintf(path,sizeof path,"/sys/dev/block/%u:%u/stat",a[w].major,a[w].minor);
 FILE *f=a[w].major?fopen(path,"r"):NULL;
 if(f&&fscanf(f,"%*s%*s%llu%*s%*s%*s%llu",&r,&t)==2)
  printf("{\"readKiB\":%llu.%u,\"writtenKiB\":%llu.%u}",r/2,(unsigned)(r%2)*5,t/2,(unsigned)(t%2)*5);
 else printf("null");
 if(f)fclose(f);
 U v[2];
 printf(",\"memoryAvailableKiB\":");
 if(read_fields("/proc/meminfo",mem,2,v)&2)printf("%llu",v[1]);else printf("null");
 psi("memoryPressure","/proc/pressure/memory");
 psi("ioPressure","/proc/pressure/io");
 puts("}");return 0;
}
#endif
int main(int argc,char **argv){
 if(argc==2&&!strcmp(argv[1],"list")){
#ifdef RESOURCES
  puts("{\"status\":{},\"status_quick\":{}}");
#else
  puts("{\"status\":{},\"reclaim\":{\"mode\":\"\"}}");
#endif
  return 0;
 }
 if(argc!=3||strcmp(argv[1],"call"))return 1;

 const char *m=argv[2];
#ifdef RESOURCES
 if(!strcmp(m,"status")||!strcmp(m,"status_quick"))return resources(!strcmp(m,"status"));
#else
 if(!strcmp(m,"status"))return memory(0);
 if(strcmp(m,"reclaim"))return 1;
#define UC "/usr/libexec/dvram-cleaner-lite.uc"
 if(strcmp(m,"status"))(void)nice(10);
 execl("/usr/bin/ucode","ucode","-S",UC,"call",m,(char*)NULL);
#endif
 return 1;
}
