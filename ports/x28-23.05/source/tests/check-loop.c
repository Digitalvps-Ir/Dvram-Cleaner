// Laboratory microbenchmark only. No installation or writes outside redirected stdout.
#define main rpc_entry
#ifdef CHECK_LOOP
#include "full.c"
#else
#include "reader.c"
#endif
#undef main
#include <time.h>
#include <stdio.h>
#include <fcntl.h>
static long long nanos(void){
 struct timespec t;
 clock_gettime(CLOCK_PROCESS_CPUTIME_ID,&t);
 return 1000000000LL*t.tv_sec+t.tv_nsec;
}
int main(void){
 int fd=open("/dev/null",O_WRONLY);
 if(fd<0||dup2(fd,1)<0)return 1;
 for(int i=0;i<10;i++)memory(1);
 long long start=nanos();
 for(int i=0;i<200;i++){
  if(memory(1))return 2;
#ifdef CHECK_LOOP
  emit("\n");
  if(write(1,json,used)!=used)return 3;
#else
  fflush(stdout);
#endif
 }
 fprintf(stderr,"%lld\n",(nanos()-start)/200);
 return 0;
}
