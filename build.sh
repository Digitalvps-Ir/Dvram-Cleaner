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

if [ ! -x "$apk" ] || [ ! -f "$luci_src/jsmin.c" ] || [ ! -r "$key" ]; then
	printf 'The SDK tools, LuCI source and release signing key are required.\n' >&2
	exit 1
fi

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
mkdir -p "$dist" "$work/app/www"
mkdir "$work/keys"
openssl pkey -in "$key" -pubout -out "$work/keys/dvram-cleaner-release.pem"
cp -R "$app/root/." "$work/app/"
cp -R "$app/htdocs/." "$work/app/www/"

cp -R "$luci_src" "$work/luci-tools"
make -s -C "$work/luci-tools" jsmin
minify_js() {
	if [ -n "${DVRAM_TERSER:-}" ]; then
		node "$DVRAM_TERSER" "$1" --parse bare_returns=true \
			--compress directives=false,toplevel=true,passes=3 --mangle toplevel=true \
			--mangle-props 'regex=/^dashboard[A-Z]/' --output "$2"
	else
		"$work/luci-tools/jsmin" < "$1" > "$2"
	fi
}

minify_css() {
	if [ -n "${DVRAM_ESBUILD:-}" ]; then
		"$DVRAM_ESBUILD" --minify-whitespace --legal-comments=inline --loader=css < "$1" > "$2"
	else
		cp "$1" "$2"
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
layout="$app/htdocs/luci-static/resources/dvram-cleaner/layout.css"
minify_css "$layout" "$work/app/www/luci-static/resources/dvram-cleaner/layout.css"
awk '$0 == "/* Full view only */" { exit } { print }' "$layout" > "$work/shared.css"
backend="$work/app/usr/libexec/rpcd/dvram-cleaner"
strip_backend "$backend" "$work/native.uc"
mv "$work/native.uc" "$backend"
for descriptor in "$work/app"/usr/share/*/*/*.json; do
	tr -d '\n\t' < "$descriptor" > "$work/descriptor.json"
	mv "$work/descriptor.json" "$descriptor"
done

cat > "$work/refresh-rpcd" <<'SH'
#!/bin/sh
if [ -z "${IPKG_INSTROOT:-}" ] && [ -x /etc/init.d/rpcd ] &&
	ubus -S list session 2>/dev/null | grep -qx session; then
	/etc/init.d/rpcd reload
fi
SH

pack() (
	stage="$1" package="$2" description="$3" deps="$4"
	find "$stage" -type d -exec chmod 0755 {} +
	find "$stage" -type f -exec chmod 0644 {} +
	if [ -d "$stage/usr/libexec/rpcd" ]; then
		chmod 0755 "$stage/usr/libexec/rpcd/"*
	fi
	unshare -r "$apk" mkpkg --compression deflate:9 --sign-key "$key" \
		-F "$stage" -o "$work/$package-$version.apk" \
		--script "post-install:$work/refresh-rpcd" \
		--script "post-upgrade:$work/refresh-rpcd" \
		--script "post-deinstall:$work/refresh-rpcd" \
		-I "name:$package" -I "version:$version" -I 'arch:noarch' \
		-I 'license:GPL-2.0-only' -I "origin:$name" \
		-I "description:$description" -I "depends:$deps"
	if [ -n "${DVRAM_ZOPFLI:-}" ]; then
		python3 "$root/tools/recompress-apk.py" "$DVRAM_ZOPFLI" "$work/$package-$version.apk"
	fi
	"$apk" --keys-dir "$work/keys" verify "$work/$package-$version.apk"
)

pack "$work/app" "$name" "Dvram Cleaner for OpenWrt LuCI" "luci-base rpcd ucode ucode-mod-fs ucode-mod-uci uci"
lite="$work/lite"
lite_name="$name-lite"
mkdir -p "$lite/usr/libexec/rpcd" "$lite/usr/share/luci/menu.d" \
	"$lite/usr/share/rpcd/acl.d" "$lite/www/luci-static/resources/view"
awk '
	$0 ~ /^[ \t]*\/\/ FULL$/ { full=1; next }
	$0 ~ /^[ \t]*\/\/ END FULL$/ { full=0; next }
	!full { print }
' "$app/root/usr/libexec/rpcd/dvram-cleaner" > "$work/lite-source.uc"
strip_backend "$work/lite-source.uc" "$lite/usr/libexec/rpcd/dvram-cleaner-lite"
cat > "$lite/usr/share/luci/menu.d/$lite_name.json" <<'JSON'
{"admin/services/dvram-cleaner-lite":{"title":"Dvram Cleaner Lite","order":16,"action":{"type":"view","path":"dvram-cleaner-lite"},"depends":{"acl":["luci-app-dvram-cleaner-lite"]}},"admin/status/dvram-cleaner-lite":{"action":{"type":"alias","path":"admin/services/dvram-cleaner-lite"},"depends":{"acl":["luci-app-dvram-cleaner-lite"]}}}
JSON
cat > "$lite/usr/share/rpcd/acl.d/$lite_name.json" <<'JSON'
{"luci-app-dvram-cleaner-lite":{"description":"Read memory and reclaim kernel cache","read":{"ubus":{"dvram-cleaner-lite":["status"]}},"write":{"ubus":{"dvram-cleaner-lite":["reclaim"]}}}}
JSON
minify_css "$root/profiles/lite.css" "$work/lite.css"
python3 - "$root/profiles/lite.js" "$work/lite.css" "$work/lite.js" <<'PY'
import json
from pathlib import Path
import sys

view, stylesheet, output = map(Path, sys.argv[1:])
source = view.read_text()
placeholder = "'__DVRAM_LITE_CSS__'"
if source.count(placeholder) != 1:
    sys.exit('Expected one Lite stylesheet placeholder')
output.write_text(source.replace(placeholder, json.dumps(stylesheet.read_text())))
PY
minify_js "$work/lite.js" "$lite/www/luci-static/resources/view/dvram-cleaner-lite.js"
pack "$lite" "$lite_name" "Dvram Cleaner Lite for OpenWrt LuCI" "luci-base rpcd ucode ucode-mod-fs"

resource_name='luci-app-dvram-resources'
resource_source="$root/profiles/resources"
resource="$work/resources"
mkdir -p "$resource/www"
cp -R "$resource_source/root/." "$resource/"
cp -R "$resource_source/htdocs/." "$resource/www/"
cat "$work/shared.css" "$resource_source/layout.css" > "$work/resources.css"
mkdir -p "$resource/www/luci-static/resources/dvram-resources"
minify_css "$work/resources.css" "$resource/www/luci-static/resources/dvram-resources/layout.css"
resource_view="$resource/www/luci-static/resources/view/dvram-resources.js"
minify_js "$resource_view" "$work/minified.js"
mv "$work/minified.js" "$resource_view"
resource_backend="$resource/usr/libexec/rpcd/dvram-resources"
strip_backend "$resource_backend" "$work/native.uc"
mv "$work/native.uc" "$resource_backend"
pack "$resource" "$resource_name" "Read-only Dvram resource snapshot for LuCI" "luci-base rpcd ucode ucode-mod-fs"

cp "$work/keys/dvram-cleaner-release.pem" "$work/"
(
	cd "$work"
	sha256sum "$name-$version.apk" "$lite_name-$version.apk" \
		"$resource_name-$version.apk" dvram-cleaner-release.pem > SHA256SUMS
	sha256sum --quiet -c SHA256SUMS
)
mv "$work/"*.apk "$work/dvram-cleaner-release.pem" "$dist/"
mv "$work/SHA256SUMS" "$dist/"
