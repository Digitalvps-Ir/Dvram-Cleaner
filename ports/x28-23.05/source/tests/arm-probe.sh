#!/bin/sh
set -eu
dest=$1
mkdir -p "$dest"
cp tools/full.c tools/linux64.h "$dest/"
sed 's@/etc/init.d/zram@/tmp/init@g;s@/proc/swaps@/tmp/swaps@g;s@AT_FDCWD,"/dev/zram0"@AT_FDCWD,"/tmp/zram0"@;s@S_ISBLK@S_ISREG@;s@/sys/block/zram0/compact@/tmp/target@g' tools/native-compact.h > "$dest/native-compact.h"
DVRAM_ARCH=aarch64_cortex-a53 "$DVRAM_CC" -nostdlib -Oz -fvisibility=hidden -fPIE -pie -ffreestanding -fstack-protector-strong -mstack-protector-guard=global -Wl,--no-dynamic-linker,--build-id=none,-T,tools/full.ld "$dest/full.c" -o "$dest/probe165"
