// SPDX-License-Identifier: GPL-2.0-only
// Linux LP64 only. Use target UAPI constants and structures from musl headers.
// No dynamic loader or writable global pointers. No runtime relocations.
#include <sys/syscall.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <errno.h>
#include <unistd.h>
#if defined(__x86_64__)
#ifndef CHECK_LOOP
__asm__(".text\n.global _start\n_start:\nmov %rsp,%rdi\ncall enter\nud2");
#endif
static long kernel(long nr,long a,long b,long c,long d){
 register long fourth __asm__("r10")=d;
 __asm__ volatile("syscall":"+a"(nr):"D"(a),"S"(b),"d"(c),"r"(fourth):"rcx","r11","memory","cc");
 return nr;
}
#elif defined(__aarch64__)
#ifndef CHECK_LOOP
__asm__(".text\n.global _start\n_start:\nmov x0,sp\nbl enter\nbrk #0");
#endif
static long kernel(long nr,long a,long b,long c,long d){
 register long n __asm__("x8")=nr;
 register long r __asm__("x0")=a;
 register long s __asm__("x1")=b;
 register long t __asm__("x2")=c;
 register long u __asm__("x3")=d;
 __asm__ volatile("svc 0":"+r"(r):"r"(n),"r"(s),"r"(t),"r"(u):"memory","cc");
 return r;
}
#else
#error Unsupported target ABI
#endif
#define K(fn,a,b,c,d) kernel(SYS_##fn,(long)(a),(long)(b),(long)(c),(long)(d))
static int file(const char *path,int flags){return K(openat,AT_FDCWD,path,flags,0600);}
static int finish(int fd){return K(close,fd,0,0,0);}
#ifndef CHECK_LOOP
static void defer(void){
 long p=K(getpriority,0,0,0,0);
 if(p>0)K(setpriority,0,0,p>10?30-p:19,0);
}

#endif
