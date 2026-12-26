/* SPDX-License-Identifier: GPL-2.0-only */
/* Measure the status worker and its children inside the disposable VM. */
#define _GNU_SOURCE
#include <errno.h>
#include <sched.h>
#include <stdlib.h>
#include <fcntl.h>
#include <stdio.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static long long micros(struct timeval value)
{
	return (long long)value.tv_sec * 1000000 + value.tv_usec;
}

int main(int argc, char **argv)
{
	enum { calls = 25 };
	struct timespec start, finish;
	long long cpu = 0;
	long maxrss = 0;

	if (argc < 2 || argc > 4 || clock_gettime(CLOCK_MONOTONIC, &start))
		return 1;

	for (int i = 0; i < calls; i++) {
		struct rusage usage;
		int status;
		pid_t child = fork();
		if (child < 0)
			return 2;
		if (child == 0) {
			if(argc==4){
                int mode=atoi(argv[3]);
                if(mode==10){if(nice(10)<0)_exit(6);}
                else if(sched_setscheduler(0,mode,&(struct sched_param){0}))_exit(6);
            }
            int null = open("/dev/null", O_RDWR);
			if (null < 0 || dup2(null, STDIN_FILENO) < 0 ||
			    dup2(null, STDOUT_FILENO) < 0 || dup2(null, STDERR_FILENO) < 0)
				_exit(3);
			if (null > STDERR_FILENO)
				close(null);
			execl(argv[1], argv[1], "call", argc >= 3 ? argv[2] : "status", (char *)NULL);
			_exit(4);
		}
		pid_t done;
		do {
			done = wait4(child, &status, 0, &usage);
		} while (done < 0 && errno == EINTR);
		if (done != child || !WIFEXITED(status) || WEXITSTATUS(status))
			return 5;

		cpu += micros(usage.ru_utime) + micros(usage.ru_stime);
		if (usage.ru_maxrss > maxrss)
			maxrss = usage.ru_maxrss;
	}
	if (clock_gettime(CLOCK_MONOTONIC, &finish))
		return 6;

	long long wall = (long long)(finish.tv_sec - start.tv_sec) * 1000000
			 + (finish.tv_nsec - start.tv_nsec) / 1000;
	printf("CPU_US=%lld\nWALL_US=%lld\nPEAK_KIB=%ld\n", cpu / calls, wall / calls, maxrss);
	return 0;
}
