// SPDX-License-Identifier: GPL-2.0-only
// Bounded read-only zram snapshot. Any ambiguous input falls back to ucode.
struct swaprow { char name[16]; U used; long priority; };
struct linux_dirent64 { unsigned long long ino; long long off; unsigned short len; unsigned char type; char name[]; };
static int copy(char *dst,unsigned cap,const char *src){
 unsigned i=0;while(src[i]){if(i+1>=cap)return 0;dst[i]=src[i];i++;}dst[i]=0;return 1;
}
static int append(char *dst,unsigned cap,const char *src){
 unsigned i=0;while(i<cap&&dst[i])i++;
 if(i==cap)return 0;
 return copy(dst+i,cap-i,src);
}
static int before(const char *a,const char *b){
 while(*a&&*b&&*a==*b){a++;b++;}
 return (unsigned char)*a<(unsigned char)*b;
}
static int bounded_decimal(char **pos,U *v){
 char *p=space(*pos);if(!digit(*p))return 0;
 U value=0;unsigned digits=0;
 do {
  unsigned d=(unsigned)(*p-'0');
  if(digits==19 && (value>1844674407370955161UL ||
     (value==1844674407370955161UL && d>5)))return 0;
  if(digits++>=20)return 0;
  value=value*10+d;p++;
 } while(digit(*p));
 *pos=p;*v=value;return 1;
}
static int numeric(const char *s,U *v){
 char *p=(char*)s;if(!bounded_decimal(&p,v))return 0;
 p=space(p);return !*p||(*p=='\n'&&!p[1]);
}
static int read_value(const char *path,U *v){
 int fd=file(path,O_RDONLY);if(fd<0)return 0;
 char b[64];long n=K(read,fd,b,sizeof b-1,0);finish(fd);
 if(n<1||n>=(long)sizeof b)return 0;
 b[n]=0;return numeric(b,v);
}
static int read_numbers(const char *path,U *v,unsigned wanted){
 int fd=file(path,O_RDONLY);if(fd<0)return 0;
 char b[512];long n=K(read,fd,b,sizeof b-1,0);finish(fd);
 if(n<1||n>=(long)sizeof b)return 0;
 b[n]=0;
 char *p=b;
 for(unsigned i=0;i<wanted;i++)if(!bounded_decimal(&p,v+i))return 0;
 return 1;
}
static int algorithm(const char *path,char *out,unsigned cap,char *active,unsigned activecap){
 int fd=file(path,O_RDONLY);if(fd<0)return 0;
 long n=K(read,fd,out,cap-1,0);finish(fd);
 if(n<1||n>=cap-1)return 0;
 while(n&&(out[n-1]=='\n'||out[n-1]==' '))n--;
 out[n]=0;active[0]=0;
 unsigned j=0;int selected=0;
 for(long i=0;i<n;i++){
  char c=out[i];
  if(c=='['){if(selected)return 0;selected=1;j=0;continue;}
  if(c==']'){
   if(!selected||!j)return 0;
   active[j]=0;selected=2;continue;
  }
  if(!((c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||c=='_'||c=='-'||c==' '))return 0;
  if(selected==1){if(j+1>=activecap)return 0;active[j++]=c;}
 }
 return selected!=1;
}
static char *word(char **pos){
 char *p=space(*pos);if(!*p)return 0;
 char *start=p;while(*p&&*p!=' '&&*p!='\t')p++;
 if(*p)*p++=0;
 *pos=p;return start;
}
static int swaps_snapshot(struct swaprow *rows,unsigned *count){
 int fd=file("/proc/swaps",O_RDONLY);if(fd<0)return 0;
 struct input f;f.fd=fd;f.lo=f.hi=0;char b[256];int n=line(&f,b,sizeof b);
 if(n<10){finish(fd);return 0;}
 char *header=b,*h0=word(&header),*h1=word(&header),*h2=word(&header),*h3=word(&header),*h4=word(&header);
 if(!h0||!h1||!h2||!h3||!h4||word(&header)||!same(h0,"Filename")||
    !same(h1,"Type")||!same(h2,"Size")||!same(h3,"Used")||!same(h4,"Priority")){
  finish(fd);return 0;
 }
 *count=0;
 while((n=line(&f,b,sizeof b))>0){
  char *p=b,*name=word(&p),*kind=word(&p),*size=word(&p),*used=word(&p),*priority=word(&p);
  if(!name||!kind||!size||!used||!priority||word(&p)){finish(fd);return 0;}
  if(!(name[0]=='/'&&name[1]=='d'&&name[2]=='e'&&name[3]=='v'&&name[4]=='/'&&
       name[5]=='z'&&name[6]=='r'&&name[7]=='a'&&name[8]=='m'))continue;
  const char *suffix=name+9;if(!digit(*suffix)){finish(fd);return 0;}
  while(digit(*suffix))suffix++;
  if(*suffix){finish(fd);return 0;}
  if(!same(kind,"partition")||*count>=16){finish(fd);return 0;}
  U unused,v;char *q=priority;int neg=*q=='-';if(neg)q++;
  if(!numeric(size,&unused)||!numeric(used,&v)||!numeric(q,&unused)||unused>(~(U)0>>1)){finish(fd);return 0;}
  struct swaprow *row=&rows[(*count)++];
  if(!copy(row->name,sizeof row->name,name+5)){finish(fd);return 0;}
  row->used=v;row->priority=neg?-(long)unused:(long)unused;
 }
 finish(fd);return n==0;
}
static int boot_enabled(int *boot){
 int fd=file("/etc/init.d/zram",O_RDONLY);if(fd<0)return 0;
 struct input f;f.fd=fd;f.lo=f.hi=0;char b[256],start[8];start[0]=0;int n;
 while((n=line(&f,b,sizeof b))>0){
  if(b[0]=='S'&&b[1]=='T'&&b[2]=='O'&&b[3]=='P'&&b[4]=='='){finish(fd);return 0;}
  if(b[0]=='S'&&b[1]=='T'&&b[2]=='A'&&b[3]=='R'&&b[4]=='T'&&b[5]=='='){
   U value;if(!numeric(b+6,&value)||value>999||!copy(start,sizeof start,b+6)){finish(fd);return 0;}
  }
 }
 finish(fd);if(n<0||!start[0])return 0;
 char path[40];if(!copy(path,sizeof path,"/etc/rc.d/S")||!append(path,sizeof path,start)||!append(path,sizeof path,"zram"))return 0;
 char target[256];*boot=K(readlinkat,AT_FDCWD,path,target,sizeof target)>=0;
 return 1;
}
static void stat_field(const char *name,int available,U value){
 emit(",\"");emit(name);emit("\":");
 if(available)number(value);else emit("null");
}
static int device_snapshot(const char *name,struct swaprow *rows,unsigned count){
 char path[96];if(!copy(path,sizeof path,"/sys/block/")||!append(path,sizeof path,name)||!append(path,sizeof path,"/disksize"))return 0;
 U capacity;if(!read_value(path,&capacity))return 0;
 path[0]=0;if(!copy(path,sizeof path,"/sys/block/")||!append(path,sizeof path,name)||!append(path,sizeof path,"/mm_stat"))return 0;
 U mm[7],io[4];int have_mm=read_numbers(path,mm,7);
 path[0]=0;if(!copy(path,sizeof path,"/sys/block/")||!append(path,sizeof path,name)||!append(path,sizeof path,"/io_stat"))return 0;
 int have_io=read_numbers(path,io,4);
 path[0]=0;if(!copy(path,sizeof path,"/sys/block/")||!append(path,sizeof path,name)||!append(path,sizeof path,"/comp_algorithm"))return 0;
 char algs[256],selected[64];int have_alg=algorithm(path,algs,sizeof algs,selected,sizeof selected);
 if(!have_mm||!have_io||!have_alg)return 0;
 struct swaprow *swap=0;for(unsigned i=0;i<count;i++)if(same(rows[i].name,name)){swap=&rows[i];break;}
 emit("{\"name\":\"");emit(name);emit("\",\"active\":");emit(swap?"true":"false");
 emit(",\"swapUsedKiB\":");number(swap?swap->used:0);
 emit(",\"priority\":");if(swap&&swap->priority<0){emit("-");number((U)-swap->priority);}else number(swap?(U)swap->priority:0);
 emit(",\"capacity\":");number(capacity);
 stat_field("original",have_mm,mm[0]);stat_field("compressed",have_mm,mm[1]);
 stat_field("allocated",have_mm,mm[2]);stat_field("limit",have_mm,mm[3]);
 stat_field("peak",have_mm,mm[4]);stat_field("samePages",have_mm,mm[5]);
 stat_field("compactedPages",have_mm,mm[6]);stat_field("freedPages",have_io,io[3]);
 emit(",\"algorithm\":\"");if(have_alg)emit(selected);emit("\",\"algorithms\":\"");if(have_alg)emit(algs);emit("\"}");
 return 1;
}
static int zram_snapshot(void){
 int installed=K(faccessat,AT_FDCWD,"/etc/init.d/zram",X_OK,0)==0;
 int boot=0;if(installed&&!boot_enabled(&boot))return 0;
 struct swaprow swaps[16];unsigned swap_count=0;
 if(!swaps_snapshot(swaps,&swap_count))return 0;
 int fd=file("/sys/block",O_RDONLY|O_DIRECTORY);if(fd<0)return 0;
 char b[4096];char names[16][16];unsigned count=0;long n;
 while((n=K(getdents64,fd,b,sizeof b,0))>0){
  for(long pos=0;pos<n;){
   struct linux_dirent64 *d=(void*)(b+pos);
   if(d->len<24||pos+d->len>n){finish(fd);return 0;}
   pos+=d->len;
   if(d->name[0]!='z'||d->name[1]!='r'||d->name[2]!='a'||d->name[3]!='m'||!digit(d->name[4]))continue;
   const char *p=d->name+4;while(digit(*p))p++;if(*p||count>=16||!copy(names[count],sizeof names[count],d->name)){finish(fd);return 0;}
   count++;
  }
 }
 finish(fd);if(n<0||count>6)return 0;
 for(unsigned i=1;i<count;i++)for(unsigned j=i;j&&before(names[j],names[j-1]);j--){
  char tmp[16];copy(tmp,sizeof tmp,names[j]);copy(names[j],sizeof names[j],names[j-1]);copy(names[j-1],sizeof names[j-1],tmp);
 }
 emit(",\"zram\":{\"installed\":");emit(installed?"true":"false");
 if(installed){emit(",\"boot\":");emit(boot?"true":"false");}
 emit(",\"devices\":[");
 for(unsigned i=0;i<count;i++){
  if(i)emit(",");
  if(!device_snapshot(names[i],swaps,swap_count))return 0;
 }
 emit("]}");return 1;
}
