#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only

set -eu

if [ "$#" -ne 3 ]; then
	printf 'Usage: %s <OpenWrt SDK directory> <LuCI source directory> <signing key PEM>\n' "$0" >&2
	exit 2
fi

sdk=$(realpath "$1")
luci=$(realpath "$2")
key=$(realpath "$3")
root=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
app="$root/luci-app-dvram-cleaner"
apk="$sdk/staging_dir/host/bin/apk"
luci_src="$luci/modules/luci-base/src"
dist="$root/dist"
version=$(awk -F ':=' '
	$1 == "PKG_VERSION" { v=$2 }
	$1 == "PKG_RELEASE" { r=$2 }
	END { if (v == "" || r == "") exit 1; print v "-r" r }
' "$app/Makefile")
name='luci-app-dvram-cleaner'
translations='luci-i18n-dvram-cleaner-fa'

if [ ! -x "$apk" ] || [ ! -f "$luci_src/jsmin.c" ] || [ ! -r "$key" ]; then
	printf 'The SDK tools, LuCI source and release signing key are required.\n' >&2
	exit 1
fi

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
mkdir -p "$dist" "$work/app/www" "$work/fa/usr/lib/lua/luci/i18n"
cp -R "$app/root/." "$work/app/"
cp -R "$app/htdocs/." "$work/app/www/"

cp -R "$luci_src" "$work/luci-tools"
make -s -C "$work/luci-tools" jsmin po2lmo
view="$work/app/www/luci-static/resources/view/dvram-cleaner.js"
"$work/luci-tools/jsmin" < "$view" > "$work/minified.js"
mv "$work/minified.js" "$view"
"$work/luci-tools/po2lmo" "$app/po/fa/dvram-cleaner.po" "$work/fa/usr/lib/lua/luci/i18n/dvram-cleaner.fa.lmo"
chmod 0755 "$work/app/usr/libexec/rpcd/dvram-cleaner"

pack() {
	local stage="$1" package="$2" description="$3" deps="$4"
	unshare -r "$apk" mkpkg --compression deflate:9 --sign-key "$key" \
		-F "$stage" -o "$work/$package-$version.apk" \
		-I "name:$package" -I "version:$version" -I 'arch:noarch' \
		-I 'license:GPL-2.0-only' -I "origin:$name" \
		-I "description:$description" -I "depends:$deps"
	mv "$work/$package-$version.apk" "$dist/"
}

pack "$work/app" "$name" "Dvram Cleaner for OpenWrt LuCI" "luci-base rpcd jshn uci"
pack "$work/fa" "$translations" "Persian translation for Dvram Cleaner" "$name=$version"
openssl pkey -in "$key" -pubout -out "$dist/dvram-cleaner-release.pem"
(
	cd "$dist"
	sha256sum "$name-$version.apk" "$translations-$version.apk" dvram-cleaner-release.pem > SHA256SUMS
)
