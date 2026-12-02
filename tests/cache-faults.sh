#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# Only run in the disposable OpenWrt VM. The copied backend uses fake cache files.
set -eu
work=$(mktemp -d /tmp/dvram-fault.XXXXXX)
trap 'rm -rf "$work"' EXIT
backend=/usr/libexec/rpcd/dvram-cleaner

mkdir "$work/bin"
sed -e "s|^PATH=|PATH=$work/bin:|" \
    -e "s|/proc/sys/vm/drop_caches|$work/cache|g" \
    -e "s|/var/run/dvram-cleaner.last|$work/last|g" \
    -e "s|/var/lock/dvram-cleaner.lock|$work/lock|g" \
    "$backend" > "$work/backend"

cat > "$work/bin/sync" <<EOF
#!/bin/sh
cat "$work/cache" > "$work/cache-at-sync"
test -e "$work/success"
EOF
chmod 0755 "$work/bin/sync"

reclaim() {
	printf '{"mode":"%s"}\n' "$1" | sh "$work/backend" call reclaim
}

printf 'untouched' > "$work/cache"
reclaim all | grep -q '"sync_failed"'
test "$(cat "$work/cache")" = untouched
test "$(cat "$work/cache-at-sync")" = untouched

touch "$work/success"
for pair in files:1 slab:2 all:3; do
	rm -f "$work/last"
	printf 'pending' > "$work/cache"
	reclaim "${pair%:*}" | grep -q '"reclaimed"'
	test "$(cat "$work/cache-at-sync")" = pending
	test "$(cat "$work/cache")" = "${pair##*:}"
done

reclaim all | grep -q '"cooldown"'
(
	flock -x 9
	touch "$work/locked"
	sleep 5
) 9>"$work/lock" &
locker=$!
i=0
while [ ! -e "$work/locked" ] && [ "$i" -lt 4 ]; do
	i=$((i + 1))
	sleep 1
done
test -e "$work/locked"
reclaim all | grep -q '"busy"'
wait "$locker"
printf '%s\n' DV_FAULT_OK
