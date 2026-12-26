// SPDX-License-Identifier: GPL-2.0-only
// The same nonblocking exclusive lock as the ucode mutators, held through exit.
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
  U v;
  for(int i=0;i<3;i++){
   if(*p!=' '&&*p!='\t')return "proc_unavailable";
   p=space(p);if(i==2&&*p=='-')p++;
   if(!decimal(&p,&v))return "proc_unavailable";
  }
  if(*space(p))return "proc_unavailable";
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
 if(pressure("/proc/pressure/cpu")>=1000||pressure("/proc/pressure/memory")>=100)
  return "system_busy";
 if(!quiet())return "traffic_busy";
 int fd=file("/sys/block/zram0/compact",O_WRONLY|O_NOFOLLOW);
 if(fd<0||K(write,fd,"1\n",2,0)!=2||finish(fd))return "zram_action_failed";
 return 0;
}
