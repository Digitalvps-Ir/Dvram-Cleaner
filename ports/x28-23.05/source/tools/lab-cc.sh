#!/bin/bash
set -eu
if [ "$DVRAM_ARCH" = x86_64 ]; then
 root=$LAB; target=x86_64-linux-musl
 cc=(gcc)
else
 if [ "${1:-}" = -nostdlib ]; then set -- -nostdlib -mcmodel=tiny "${@:2}"; fi
 root=$LAB/arm; target=aarch64-linux-musl
 export LD_LIBRARY_PATH=$LAB/usr/lib/x86_64-linux-gnu
 cc=(clang --target=aarch64-linux-musl "--ld-path=$LAB/usr/bin/aarch64-linux-gnu-ld")
fi
if [ "${1:-}" = -nostdlib ]; then shift; exec "${cc[@]}" -nostdlib -nostdinc -isystem "$root/usr/include/$target" -isystem "$(clang -print-resource-dir)/include" "$@"; fi
lib=$root/usr/lib/$target
"${cc[@]}" -nostdlib -nostdinc -isystem "$root/usr/include/$target" -isystem "$(clang -print-resource-dir)/include" -Wl,--dynamic-linker=/lib/ld-musl-${target%%-*}.so.1 "$lib/Scrt1.o" "$lib/crti.o" "$@" -L"$root/lib/$target" -lc "$lib/crtn.o"
