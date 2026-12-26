#!/bin/bash
set -eu
# Inputs are a musl build directory, previous source tree and report directory.
export LAB="$1" DVRAM_ARCH=x86_64
for n in 162 163; do
 root=.;opt=-DCHECK_LOOP
 if [ "$n" = 162 ]; then root=$2; opt=; fi
 tools/lab-cc.sh $opt -Os -fPIE -pie -I"$root/tools" tests/check-loop.c -o "$LAB/loop$n"
done
for i in {1..5}; do
 for n in 162 163 163 162; do
  printf '%s ' "$n"
  "$LAB/lib/x86_64-linux-musl/libc.so" "$LAB/loop$n" 2>&1
 done
done > "$3/check-loop-ns.txt"
