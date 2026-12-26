// Run a fixed number of local read RPCs without serial console traffic.
#include <time.h>
#include <stdio.h>
static long long us(void){
 struct timespec t;
 clock_gettime(CLOCK_MONOTONIC,&t);
 return 1000000LL*t.tv_sec+t.tv_nsec/1000;
}
#include <sys/wait.h>
#include <unistd.h>
#include <fcntl.h>
#include <stdlib.h>
static void call(const char *obj,const char *method){
 pid_t p=fork();
 if(!p){
  execlp("ubus","ubus","call",obj,method,(char *)0);
  _exit(127);
 }
 int rc;
 if(p<0||waitpid(p,&rc,0)!=p||rc)exit(1);
}
int main(int argc,char **argv){
 int null=open("/dev/null",O_RDWR);
 if(null<0||dup2(null,1)<0)return 1;
 long long stamp[4][3];
 struct timespec next;
 clock_gettime(CLOCK_MONOTONIC,&next);
 for(int i=0;i<(argc>1?4:80);i++){
  if(argc>1)stamp[i][0]=us();
  call("dvram-cleaner",argc>1 && argv[1][0]=='c'?"check":argc>1 && argv[1][0]=='d'?
       (argc>2?argv[2]:"status"):"status_summary");
  if(argc>1)stamp[i][1]=us();
  if(argc==1||argv[1][0]=='n')call("dvram-resources","status");
  if(argc>1)stamp[i][2]=us();
  if(argc>1)next.tv_sec++;else next.tv_nsec+=50000000;
  if(next.tv_nsec>=1000000000){next.tv_nsec-=1000000000;next.tv_sec++;}
  clock_nanosleep(CLOCK_MONOTONIC,TIMER_ABSTIME,&next,0);
 }
 if(argc>1){
  FILE *f=fopen("/tmp/intervals","w");
  if(!f)return 1;
  for(int i=0;i<4;i++)fprintf(f,"%lld %lld %lld\n",stamp[i][0],stamp[i][1],stamp[i][2]);
  return fclose(f)!=0;
 }
}
