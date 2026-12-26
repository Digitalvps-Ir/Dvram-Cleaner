#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
exec clang --target=aarch64-linux-gnu --gcc-toolchain=/usr -fuse-ld=bfd -mcmodel=tiny "$@"
