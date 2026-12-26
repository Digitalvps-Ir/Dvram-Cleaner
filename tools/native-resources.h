// SPDX-License-Identifier: GPL-2.0-only
#include <sys/statfs.h>
struct volume {char type[40];U major,minor;int ro;};
static const char *path(int i){return i==0?"/":i==1?"/overlay":i==2?"/tmp":"/rom";}
static char *token(char **src,char sep){
 char *p=*src,*start=p;
 while(*p&&*p!=sep)p++;
 if(*p)*p++=0;
 *src=p;return start;
}
static int ro(char *p){
 while(*p)if(same(token(&p,','),"ro"))return 1;
 return 0;
}
static int mounts(struct volume *a){
 struct input f;f.lo=f.hi=0;f.fd=file("/proc/self/mountinfo",O_RDONLY);
 if(f.fd<0)return 0;
 char s[4096];int bytes=0,n;
 while((n=line(&f,s,sizeof s))>0){
  if((bytes+=n)>32768)break;
  char *p=s;
  token(&p,' ');token(&p,' ');
  char *dev=token(&p,' ');
  token(&p,' ');
  char *mount=token(&p,' ');
  int i=0;
  while(i<4&&!same(mount,path(i)))i++;
  if(i==4)continue;
  char *opts=token(&p,' ');
  while(*p&&!same(token(&p,' '),"-")){}
  char *type=token(&p,' ');
  char *source=token(&p,' ');
  struct volume *v=a+i;
  if(!*opts||!*type||!*source||!*p||!decimal(&dev,&v->major)||*dev++!=':'||
     !decimal(&dev,&v->minor)||*dev||v->major>0xffffffff||v->minor>0xffffffff)break;
  v->ro=ro(opts)||ro(p);
  for(unsigned j=0;;j++){
   char c=type[j];
   if(j>=sizeof v->type)return 0;
   v->type[j]=c;
   if(!c)break;
   if(!digit(c)&&(unsigned)((c|32)-'a')>=26&&c!='-'&&c!='_'&&c!='.')return 0;
  }
 }
 finish(f.fd);return !n&&(a[0].type[0]||a[1].type[0]);
}
static int local(const char *type){
 const char *p="overlay\0tmpfs\0ramfs\0squashfs\0erofs\0ext2\0ext3\0ext4\0f2fs\0jffs2\0ubifs\0btrfs\0vfat\0exfat\0ntfs3\0xfs\0";
 while(*p){
  if(same(type,p))return 1;
  while(*p++){}
 }
 return 0;
}
static void sectors(U v){number(v/2);if(v&1)emit(".5");}
static void counters(struct volume *v){
 struct input f;char s[512],*p=s;
 unsigned mark=used;
 emit("/sys/dev/block/");number(v->major);emit(":");number(v->minor);emit("/stat");
 json[used]=0;f.fd=v->major?file(json+mark,O_RDONLY):-1;used=mark;
 if(f.fd>=0){
  f.lo=f.hi=0;
  int n=line(&f,s,sizeof s);finish(f.fd);
  U a[7];int i=0;
  while(n>0&&i<7&&decimal(&p,a+i))i++;
  if(i==7){
   emit("{\"readKiB\":");sectors(a[2]);emit(",\"writtenKiB\":");sectors(a[6]);emit("}");return;
  }
 }
 emit("null");
}
static void available(void){
 struct input f;f.lo=f.hi=0;f.fd=file("/proc/meminfo",O_RDONLY);
 char s[256];U v;
 if(f.fd>=0){
  while(line(&f,s,sizeof s)>0){
   char *p=s;
   if(same(token(&p,':'),"MemAvailable")&&decimal(&p,&v)){
    finish(f.fd);number(v);return;
   }
  }
  finish(f.fd);
 }
 emit("null");
}
static int dispatch(long argc,char **argv){
 if(argc==2&&same(argv[1],"list")){emit("{\"status\":{},\"status_quick\":{}}");return 0;}
 if(argc!=3||!same(argv[1],"call"))return 1;
 int sizes=same(argv[2],"status");
 if(!sizes&&!same(argv[2],"status_quick"))return 1;
 struct volume a[4];
 for(int i=0;i<4;i++)a[i].type[0]=0;
 if(!mounts(a)){emit("{\"ok\":false,\"code\":\"mount_snapshot_unavailable\"}");return 0;}
 int w=!!a[1].type[0];
 emit("{\"ok\":true,\"volumes\":{");
 for(int i=w;i<4;i++){
  if((i==1&&!w)||!a[i].type[0])continue;
  emit(i==w?"\"writable":i==2?",\"temporary":",\"firmware");
  emit("\":{\"path\":\"");emit(path(i));emit("\",\"type\":\"");emit(a[i].type);
  emit("\",\"readonly\":");emit(a[i].ro?"true":"false");
  struct statfs st;
  if(sizes&&local(a[i].type)&&!K(statfs,path(i),&st,0,0)){
   U b=st.f_frsize?st.f_frsize:st.f_bsize;
   emit(",\"totalKiB\":");number(st.f_blocks*b/1024);
   emit(",\"usedKiB\":");number((st.f_blocks-st.f_bfree)*b/1024);
   emit(",\"availableKiB\":");number(st.f_bavail*b/1024);
  }
  emit("}");
 }
 emit("},\"io\":");counters(&a[w]);
 emit(",\"memoryAvailableKiB\":");available();
 emit(",\"memoryPressure\":");psi(pressure("/proc/pressure/memory"));
 emit(",\"ioPressure\":");psi(pressure("/proc/pressure/io"));emit("}");return 0;
}
