#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# Only run in the disposable OpenWrt VM. The copied backend uses fake cache files.
set -eu
work=$(mktemp -d /tmp/dvram-fault.XXXXXX)
trap 'umount "$work/readonly" 2>/dev/null || true; rm -rf "$work"' EXIT
backend="/usr/libexec/rpcd/${1:-dvram-cleaner}"

mkdir "$work/bin"
sed -e "s|/bin/sync|$work/bin/sync|g" \
    -e "s|/proc/sys/vm/drop_caches|$work/cache|g" \
    -e "s|/proc/uptime|$work/uptime|g" \
    -e "s|/var/run/dvram-cleaner.last|$work/last|g" \
    -e "s|/var/lock/dvram-cleaner.lock|$work/lock|g" \
    "$backend" > "$work/backend"

cat > "$work/bin/sync" <<EOF
#!/bin/sh
for fd in /proc/self/fd/*; do
	[ "\$(readlink "\$fd")" != "$work/lock" ] || exit 1
done
head -c 16 "$work/cache" > "$work/cache-at-sync"
test -e "$work/success"
EOF
chmod 0755 "$work/bin/sync"

reclaim() {
	printf '{"mode":"%s"}\n' "$1" | ucode -S "$work/backend" call reclaim
}

printf 'untouched' > "$work/cache"
printf '100.00 50.00\n' > "$work/uptime"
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
printf 'pending' > "$work/cache"
printf 'corrupt\n' > "$work/last"
reclaim all | grep -q '"cooldown_unavailable"'
test "$(cat "$work/cache")" = pending
rm "$work/last" "$work/uptime"
reclaim all | grep -q '"cooldown_unavailable"'
test "$(cat "$work/cache")" = pending
printf '100.00 50.00\n' > "$work/uptime"
mkdir "$work/readonly"
mount -t tmpfs -o ro tmpfs "$work/readonly"
sed "s|$work/last|$work/readonly/last|g" "$work/backend" > "$work/readonly-backend"
printf '%s\n' '{"mode":"all"}' | ucode -S "$work/readonly-backend" call reclaim | grep -q '"cooldown_unavailable"'
test "$(cat "$work/cache")" = pending
rm -f "$work/last" "$work/cache"
ln -s /dev/full "$work/cache"
reclaim all | grep -q '"reclaim_failed"'
test ! -e "$work/last"
rm "$work/cache"
printf 'pending' > "$work/cache"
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

if [ "${1:-dvram-cleaner}" = dvram-cleaner ]; then
	sed -e "s|/proc/swaps|$work/swaps|g" -e "s|/etc/init.d/zram|$work/zram|g" \
	    "$work/backend" > "$work/zram-backend"
	printf '#!/bin/sh\nexit 0\n' > "$work/zram"
	chmod 0755 "$work/zram"
	printf '/dev/zram0\tpartition\t4096\t?\t100\n' > "$work/swaps"
	printf '%s\n' '{"action":"stop"}' | ucode -S "$work/zram-backend" call zram_action | grep -q '"proc_unavailable"'
fi
printf '%s\n' DV_FAULT_OK
