/* SPDX-License-Identifier: GPL-2.0-only */
/* Fixture for a disposable VM. Allocate a small, compressible working set. */
#define _GNU_SOURCE
#include <stdio.h>
#include <sys/mman.h>
#include <unistd.h>

int main(void)
{
	const size_t length = 8U * 1024U * 1024U;
	volatile unsigned char *region = mmap(NULL, length, PROT_READ | PROT_WRITE,
					      MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
	if (region == MAP_FAILED)
		return 1;

	for (size_t i = 0; i < length; ++i)
		region[i] = (unsigned char)((i % 97U) ^ ((i / 4096U) % 31U));

	if (madvise((void *)region, length, MADV_PAGEOUT) != 0) {
		perror("madvise");
		return 2;
	}

	puts("pageout requested");
	fflush(stdout);
	sleep(12);
	return region[0] != 0;
}
