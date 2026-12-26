// SPDX-License-Identifier: GPL-2.0-only
// One real invocation in a test guest. Inherit stdin and return the full JSON for validation.
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>
#include <stdio.h>
#include <errno.h>
int main(int argc,char **argv){
 if(argc!=2)return 1;
 pid_t pid=fork();
 if(!pid){
  execl("/usr/libexec/rpcd/dvram-cleaner","dvram-cleaner","call",argv[1],(char *)0);
  _exit(127);
 }
 if(pid<0)return 2;
 int status;
 struct rusage u;
 while(wait4(pid,&status,0,&u)<0)if(errno!=EINTR)return 3;
 if(!WIFEXITED(status)||WEXITSTATUS(status))return 4;
 printf("CPU_US=%ld\nPEAK_KIB=%ld\n",1000000L*(u.ru_utime.tv_sec+u.ru_stime.tv_sec)+u.ru_utime.tv_usec+u.ru_stime.tv_usec,u.ru_maxrss);
 return 0;
}
