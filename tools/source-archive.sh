#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only

set -eu

if [ "$#" -ne 1 ]; then
	printf 'Usage: %s <output.tar.xz>\n' "$0" >&2
	exit 2
fi

root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
output=$(realpath -m -- "$1")
version=$(sed -n 's/^PKG_VERSION:=//p' "$root/luci-app-dvram-cleaner/Makefile")
work=$(mktemp -d "$(dirname -- "$output")/.dvram-source-XXXXXX")
trap 'rm -rf -- "$work"' EXIT
trap 'exit 1' HUP INT TERM

tar -C "$root" --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner \
	--transform="s,^\./,Dvram-Cleaner-$version/," --exclude='./docs/screenshots' \
	--exclude='*/__pycache__' --exclude='*.pyc' --exclude='*/stage' \
	--exclude='*/helper-input.uc' --exclude='*/helper-renamed.uc' \
	--exclude='*/layout.min.css' --exclude='*/view.min.js' -cf "$work/source.tar" \
	./.gitattributes ./COPYING ./README.md ./README.fa.md ./CHANGELOG.md \
	./build.sh ./luci-app-dvram-cleaner ./profiles ./tools ./tests ./docs ./ports ./labs
xz -T1 -9e --check=crc32 --stdout "$work/source.tar" > "$work/source.tar.xz"
mv -- "$work/source.tar.xz" "$output"
