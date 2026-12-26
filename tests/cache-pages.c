/* SPDX-License-Identifier: GPL-2.0-only */
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

int main(int argc, char **argv)
{
	struct stat info;
	long page_size = sysconf(_SC_PAGESIZE);
	size_t pages, resident = 0;
	unsigned char *map, *state;
	int fd;

	if (argc != 2 || page_size <= 0)
		return 2;
	fd = open(argv[1], O_RDONLY);
	if (fd < 0 || fstat(fd, &info) || info.st_size <= 0)
		return 1;
	pages = (info.st_size + page_size - 1) / page_size;
	state = calloc(pages, sizeof(*state));
	map = mmap(NULL, info.st_size, PROT_READ, MAP_SHARED, fd, 0);
	if (!state || map == MAP_FAILED || mincore(map, info.st_size, state))
		return 1;
	for (size_t i = 0; i < pages; i++)
		resident += !!(state[i] & 1);
	printf("PAGES=%zu\nRESIDENT=%zu\n", pages, resident);
	return 0;
}
