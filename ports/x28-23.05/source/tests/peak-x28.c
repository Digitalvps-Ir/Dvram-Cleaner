/* AArch64 Linux only. Minimal parent avoids inheriting a shell's peak RSS.
 * Run as ./peak /absolute/path/to/worker call status_overview
 * Emits wait4 rusage to stderr in native binary form. Lab use only. */
#include <sys/resource.h>
#include <sys/syscall.h>
#include <signal.h>
#include "linux64.h"
void enter(long *stack){
 char **argv=(char **)(stack+1);
 if(*stack==1){K(exit,0,0,0,0);__builtin_unreachable();}
 long pid=K(clone,SIGCHLD,0,0,0);
 if(!pid){
  K(execve,argv[1],argv+1,argv+*stack+1,0);
  K(exit,127,0,0,0);
 }
 int status=0;
 struct rusage ru; /* wait4 populates the record on success. */
 int ok=pid>0&&K(wait4,pid,&status,0,&ru)==pid&&status==0;
 if(ok)ok=K(write,2,&ru,sizeof ru,0)==sizeof ru;
 K(exit,!ok,0,0,0);__builtin_unreachable();
}
