// SPDX-License-Identifier: GPL-2.0-only
// The same nonblocking exclusive lock as the ucode mutators, held through exit.
static const char *compact_timer(void){
 struct timespec now;
 if(K(clock_gettime,CLOCK_MONOTONIC,&now,0,0))return "cooldown_unavailable";
 int fd=file("/var/run/dvram-cleaner.compact.last",O_RDWR|O_CREAT|O_NOFOLLOW|O_NONBLOCK);
 struct stat st;char b[32];
 if(fd<0||K(fstat,fd,&st,0,0)||!S_ISREG(st.st_mode)||st.st_nlink!=1)return "cooldown_unavailable";
 long n=K(read,fd,b,sizeof b-1,0);
 if(n<0||n>16){finish(fd);return "cooldown_unavailable";}
 if(n){
  b[n]=0;char *p=b;U last;
  if(!decimal(&p,&last)||(*p && !(*p=='\n'&&!p[1]))||last>(U)now.tv_sec){finish(fd);return "cooldown_unavailable";}
  if((U)now.tv_sec-last<15){finish(fd);return "compact_cooldown";}
 }
 char *p=b+sizeof b;*--p='\n';U value=now.tv_sec;
 do *--p='0'+value%10;while((value/=10));
 long size=b+sizeof b-p;
 int ok=!K(lseek,fd,0,SEEK_SET,0)&&K(write,fd,p,size,0)==size&&!K(ftruncate,fd,size,0,0);
 finish(fd);return ok?0:"cooldown_unavailable";
}
// X28P vendor kernel: zone 0 is soc_max, first passive trip is 85 C.
// Only inspect on mutation. A missing or malformed sensor must not allow work.
static int thermal_ok(void){
 char b[16],*p=b;U temp;
 int fd=file("/sys/class/thermal/thermal_zone0/type",O_RDONLY);
 if(fd<0)return 0;
 long n=K(read,fd,b,sizeof b,0);finish(fd);
 if(n!=8)return 0;
 b[n]=0;if(!same(b,"soc_max\n"))return 0;
 fd=file("/sys/class/thermal/thermal_zone0/temp",O_RDONLY);
 if(fd<0)return 0;
 n=K(read,fd,b,sizeof b,0);finish(fd);
 if(n<2||n>6||b[n-1]!='\n'||!digit(b[0]))return 0;
 b[n-1]=0;
 return decimal(&p,&temp)&&p==b+n-1&&temp>0&&temp<85000;
}
static const char *compact(void){
 struct stat st;
 long r=K(mkdirat,AT_FDCWD,"/var/lock",0755,0);
 if(r && r!=-EEXIST)return "lock_failed";
 int lock=file("/var/lock/dvram-cleaner.lock",O_WRONLY|O_CREAT|O_NOFOLLOW|O_NONBLOCK);
 if(lock<0||K(fstat,lock,&st,0,0)||!S_ISREG(st.st_mode)||st.st_nlink!=1)return "lock_failed";
 if(K(flock,lock,LOCK_EX|LOCK_NB,0,0))return "busy";
 if(K(faccessat,AT_FDCWD,"/etc/init.d/zram",X_OK,0))return "zram_missing";
 struct input f;f.lo=f.hi=0;f.fd=file("/proc/swaps",O_RDONLY);
 char buf[256];int n,active=0;
 if(f.fd<0||line(&f,buf,sizeof buf)<10)return "proc_unavailable";
 buf[8]=0;if(!same(buf,"Filename"))return "proc_unavailable";
 while((n=line(&f,buf,sizeof buf))>0){
  char *p=buf;
  while(*p && *p!=' ' && *p!='\t')p++;
  if(!*p)continue;
  *p++=0;
  if(!same(buf,"/dev/zram0"))continue;
  p=space(p);
  for(const char *q="partition";*q;q++)if(*q!=*p++)return "proc_unavailable";
  U v,swap_used=0;
  for(int i=0;i<3;i++){
   if(*p!=' '&&*p!='\t')return "proc_unavailable";
   p=space(p);if(i==2&&*p=='-')p++;
   if(!decimal(&p,&v))return "proc_unavailable";
   if(i==1)swap_used=v;
  }
  if(*space(p))return "proc_unavailable";
  if(!swap_used)return "swap_empty";
  active=1;
 }
 finish(f.fd);
 if(n<0)return "proc_unavailable";
 if(!active)return "zram_inactive";
 if(K(newfstatat,AT_FDCWD,"/dev/zram0",&st,AT_SYMLINK_NOFOLLOW)||!S_ISBLK(st.st_mode))
  return "zram_state_unavailable";
 int io=pressure("/proc/pressure/io");
 if(io!=0 && io!=-1)return "io_busy";
 // Optional PSI. Only check on an explicit mutation, never on a read.
 int cpu=pressure("/proc/pressure/cpu"),ram=pressure("/proc/pressure/memory");
 if(cpu==-2||ram==-2||cpu>=1000||ram>=100)
  return "system_busy";
 if(!thermal_ok())return "thermal_busy";
 if(!quiet())return "traffic_busy";
 if(!thermal_ok())return "thermal_busy";
 const char *timer=compact_timer();if(timer)return timer;
 int fd=file("/sys/block/zram0/compact",O_WRONLY|O_NOFOLLOW);
 if(fd<0||K(write,fd,"1\n",2,0)!=2||finish(fd))return "zram_action_failed";
 return 0;
}
