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
mkdir "$work/keys"
openssl pkey -in "$key" -pubout -out "$work/keys/dvram-cleaner-release.pem"
cp -R "$app/root/." "$work/app/"
cp -R "$app/htdocs/." "$work/app/www/"

cp -R "$luci_src" "$work/luci-tools"
make -s -C "$work/luci-tools" jsmin po2lmo
minify_js() {
	if [ -n "${DVRAM_TERSER:-}" ]; then
		node "$DVRAM_TERSER" "$1" --parse bare_returns=true \
			--compress directives=false,toplevel=true,passes=3 --mangle toplevel=true \
			--mangle-props 'regex=/^dashboard[A-Z]/' --output "$2"
	else
		"$work/luci-tools/jsmin" < "$1" > "$2"
	fi
}

strip_backend() (
	source="$1"
	if [ -n "${DVRAM_TERSER:-}" ]; then
		# The expanded format emits semicolons required by ucode. Do not apply JS rewrites.
		source="$work/renamed.uc"
		node "$DVRAM_TERSER" "$1" --mangle toplevel=true \
			--format beautify=true,indent_level=0 --output "$source"
		{
			head -n 2 "$1"
			sed '1d' "$source" | "$work/luci-tools/jsmin"
			printf '\n'
		} > "$2"
		return
	fi
	awk '{
		sub(/^[ \t]+/, "");
		if (length($0) && ($0 !~ /^\/\// || $0 ~ /SPDX-License-Identifier/))
			print;
	}' "$source" > "$2"
)

view="$work/app/www/luci-static/resources/view/dvram-cleaner.js"
minify_js "$view" "$work/minified.js"
mv "$work/minified.js" "$view"
backend="$work/app/usr/libexec/rpcd/dvram-cleaner"
strip_backend "$backend" "$work/native.uc"
mv "$work/native.uc" "$backend"
"$work/luci-tools/po2lmo" "$app/po/fa/dvram-cleaner.po" "$work/fa/usr/lib/lua/luci/i18n/dvram-cleaner.fa.lmo"
for descriptor in "$work/app"/usr/share/*/*/*.json; do
	tr -d '\n\t' < "$descriptor" > "$work/descriptor.json"
	mv "$work/descriptor.json" "$descriptor"
done

pack() (
	stage="$1" package="$2" description="$3" deps="$4"
	license=${5:-GPL-2.0-only}
	find "$stage" -type d -exec chmod 0755 {} +
	find "$stage" -type f -exec chmod 0644 {} +
	if [ -d "$stage/usr/libexec/rpcd" ]; then
		chmod 0755 "$stage/usr/libexec/rpcd/"*
	fi
	unshare -r "$apk" mkpkg --compression deflate:9 --sign-key "$key" \
		-F "$stage" -o "$work/$package-$version.apk" \
		-I "name:$package" -I "version:$version" -I 'arch:noarch' \
		-I "license:$license" -I "origin:$name" \
		-I "description:$description" -I "depends:$deps"
	if [ -n "${DVRAM_ZOPFLI:-}" ]; then
		python3 "$root/tools/recompress-apk.py" "$DVRAM_ZOPFLI" "$work/$package-$version.apk"
	fi
	"$apk" --keys-dir "$work/keys" verify "$work/$package-$version.apk"
)

pack "$work/app" "$name" "Dvram Cleaner for OpenWrt LuCI" "luci-base rpcd ucode ucode-mod-fs ucode-mod-uci uci" \
	"GPL-2.0-only AND OFL-1.1"
pack "$work/fa" "$translations" "Persian translation for Dvram Cleaner" "$name=$version"
lite="$work/lite"
lite_name="$name-lite"
lite_i18n='luci-i18n-dvram-cleaner-lite-fa'
mkdir -p "$lite/usr/libexec/rpcd" "$lite/usr/share/luci/menu.d" \
	"$lite/usr/share/rpcd/acl.d" "$lite/www/luci-static/resources/view"
awk '
	$0 ~ /^[ \t]*\/\/ FULL$/ { full=1; next }
	$0 ~ /^[ \t]*\/\/ END FULL$/ { full=0; next }
	!full { print }
' "$app/root/usr/libexec/rpcd/dvram-cleaner" > "$work/lite-source.uc"
strip_backend "$work/lite-source.uc" "$lite/usr/libexec/rpcd/dvram-cleaner-lite"
cat > "$lite/usr/share/luci/menu.d/$lite_name.json" <<'JSON'
{"admin/status/dvram-cleaner-lite":{"title":"Dvram Cleaner Lite","order":36,"action":{"type":"view","path":"dvram-cleaner-lite"},"depends":{"acl":["luci-app-dvram-cleaner-lite"]}}}
JSON
cat > "$lite/usr/share/rpcd/acl.d/$lite_name.json" <<'JSON'
{"luci-app-dvram-cleaner-lite":{"description":"Read memory and reclaim kernel cache","read":{"ubus":{"dvram-cleaner-lite":["status"]}},"write":{"ubus":{"dvram-cleaner-lite":["reclaim"]}}}}
JSON
minify_js "$root/profiles/lite.js" "$lite/www/luci-static/resources/view/dvram-cleaner-lite.js"
pack "$lite" "$lite_name" "Dvram Cleaner Lite for OpenWrt LuCI" "luci-base rpcd ucode ucode-mod-fs"

mkdir -p "$work/lite-fa/usr/lib/lua/luci/i18n"
"$work/luci-tools/po2lmo" "$root/profiles/lite.fa.po" "$work/lite-fa/usr/lib/lua/luci/i18n/dvram-cleaner-lite.fa.lmo"
pack "$work/lite-fa" "$lite_i18n" "Persian translation for Dvram Cleaner Lite" "$lite_name=$version"

resource_name='luci-app-dvram-resources'
resource_i18n='luci-i18n-dvram-resources-fa'
resource_source="$root/profiles/resources"
resource="$work/resources"
mkdir -p "$resource/www" "$work/resources-fa/usr/lib/lua/luci/i18n"
cp -R "$resource_source/root/." "$resource/"
cp -R "$resource_source/htdocs/." "$resource/www/"
resource_view="$resource/www/luci-static/resources/view/dvram-resources.js"
minify_js "$resource_view" "$work/minified.js"
mv "$work/minified.js" "$resource_view"
resource_backend="$resource/usr/libexec/rpcd/dvram-resources"
strip_backend "$resource_backend" "$work/native.uc"
mv "$work/native.uc" "$resource_backend"
pack "$resource" "$resource_name" "Read-only Dvram resource snapshot for LuCI" "luci-base rpcd ucode ucode-mod-fs"
"$work/luci-tools/po2lmo" "$root/profiles/resources.fa.po" "$work/resources-fa/usr/lib/lua/luci/i18n/dvram-resources.fa.lmo"
pack "$work/resources-fa" "$resource_i18n" "Persian translation for Dvram Resources" "$resource_name=$version"

cp "$work/keys/dvram-cleaner-release.pem" "$work/"
(
	cd "$work"
	sha256sum "$name-$version.apk" "$translations-$version.apk" \
		"$lite_name-$version.apk" "$lite_i18n-$version.apk" \
		"$resource_name-$version.apk" "$resource_i18n-$version.apk" dvram-cleaner-release.pem > SHA256SUMS
	sha256sum --quiet -c SHA256SUMS
)
mv "$work/"*.apk "$work/dvram-cleaner-release.pem" "$dist/"
mv "$work/SHA256SUMS" "$dist/"
