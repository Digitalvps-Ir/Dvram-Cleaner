#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# Only run in the disposable OpenWrt VM. The copied backend uses fake cache files.
set -eu
work=$(mktemp -d /tmp/dvram-fault.XXXXXX)
trap 'umount "$work/readonly" 2>/dev/null || true; rm -rf "$work"' EXIT
backend="/usr/libexec/${1:-dvram-cleaner}.uc"

printf ' lo: 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0\n' > "$work/net"
sed -e "s|/proc/net/dev|$work/net|g" -e "s|/proc/pressure/cpu|$work/cpu|g" -e "s|/proc/pressure/memory|$work/memory|g" -e "s|/proc/pressure/io|$work/io|g" -e "s|/proc/sys/vm/drop_caches|$work/cache|g" \
    -e "s|/proc/uptime|$work/uptime|g" \
    -e "s|/var/run/dvram-cleaner.last|$work/last|g" \
    -e "s|/var/lock/dvram-cleaner.lock|$work/lock|g" \
    "$backend" > "$work/backend"

! grep -Fq /bin/sync "$backend"

reclaim() {
	printf '{"mode":"%s"}\n' "$1" | ucode -S "$work/backend" call reclaim
}

printf '100.00 50.00\n' > "$work/uptime"

printf 'pending' > "$work/cache"
echo 'some avg10=0.15 avg60=0.01' > "$work/io"
reclaim all | grep -q '"io_busy"'
test ! -e "$work/last" && test "$(cat "$work/cache")" = pending
echo 'some avg10=0.00' > "$work/io"
for name in cpu memory; do
 echo 'some avg10=12.00' > "$work/$name"
 reclaim all | grep -q '"system_busy"'
 test ! -e "$work/last" && test "$(cat "$work/cache")" = pending
 echo 'some avg10=0.00' > "$work/$name"
done
for pair in files:1 slab:2 all:3; do
	rm -f "$work/last"
	printf 'pending' > "$work/cache"
	reclaim "${pair%:*}" | grep -q '"reclaimed"'
	test "$(cat "$work/cache")" = "${pair##*:}"
done

reclaim all | grep -q '"cooldown"'
printf 'pending' > "$work/cache"
printf 'corrupt\n' > "$work/last"
reclaim all | grep -q '"cooldown_unavailable"'
test "$(cat "$work/cache")" = pending
for invalid in 101 0000000000000000000000000; do
	printf '%s\n' "$invalid" > "$work/last"
	reclaim all | grep -q '"cooldown_unavailable"'
	test "$(cat "$work/cache")" = pending
done
rm "$work/last"
printf '123\n' > "$work/unrelated"
ln -s "$work/unrelated" "$work/last"
reclaim all | grep -q '"cooldown_unavailable"'
rm "$work/last"
ln "$work/unrelated" "$work/last"
reclaim all | grep -q '"cooldown_unavailable"'
test "$(cat "$work/unrelated")" = 123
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
reclaim all | grep -q '"cooldown"'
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
	mkdir -p "$work/sys/block/zram0"
	printf ' lo: 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0\n' > "$work/net"
sed -e "s|/proc/net/dev|$work/net|g" -e "s|/proc/pressure/cpu|$work/cpu|g" -e "s|/proc/pressure/memory|$work/memory|g" -e "s|/proc/pressure/io|$work/io|g" -e "s|/proc/swaps|$work/swaps|g" -e "s|/etc/init.d/zram|$work/zram|g" \
	    -e "s|/sys/block/|$work/sys/block/|g" \
	    "$work/backend" > "$work/zram-backend"
	printf '#!/bin/sh\ntouch "%s"\n' "$work/init-called" > "$work/zram"
	chmod 0755 "$work/zram"
	header='Filename Type Size Used Priority'
	printf '%s\n/dev/zram0\tpartition\t4096\t?\t100\n' "$header" > "$work/swaps"
	printf '%s\n' '{"action":"stop"}' | ucode -S "$work/zram-backend" call zram_action | grep -q '"proc_unavailable"'
	printf '%s\n/dev/zram1\tpartition\t4096\t0\t100\n/overlay/other-zram.swap\tfile\t4096\t0\t5\n' "$header" > "$work/swaps"
	printf '%s\n' '{"action":"stop"}' | ucode -S "$work/zram-backend" call zram_action | grep -q '"already_stopped"'
	printf '%s\n' '{"action":"compact"}' | ucode -S "$work/zram-backend" call zram_action | grep -q '"zram_inactive"'
	printf '%s\n' '{"action":"start"}' | ucode -S "$work/zram-backend" call zram_action | grep -q '"zram_other_active"'
	test ! -e "$work/init-called"
	printf 'Filename Type Size Used Priority\n' > "$work/swaps"
	printf '8388608\n' > "$work/sys/block/zram0/disksize"
	printf '%s\n' '{"action":"start"}' | ucode -S "$work/zram-backend" call zram_action | grep -q '"zram_device_in_use"'
	test "$(cat "$work/sys/block/zram0/disksize")" = 8388608
	printf '?\n' > "$work/sys/block/zram0/disksize"
	printf '%s\n' '{"action":"start"}' | ucode -S "$work/zram-backend" call zram_action | grep -q '"zram_state_unavailable"'
	test ! -e "$work/init-called"
	printf '8388608\n' > "$work/sys/block/zram0/disksize"
	printf '0 ?\n' > "$work/sys/block/zram0/mm_stat"
	stats=$(ucode -S "$work/zram-backend" call status)
	printf '%s\n' "$stats" | grep -Eq '"original"[[:space:]]*:[[:space:]]*0'
	printf '%s\n' "$stats" | grep -Eq '"compressed"[[:space:]]*:[[:space:]]*null'
	printf '%s\n' "$stats" | grep -Eq '"limit"[[:space:]]*:[[:space:]]*null'
	printf '%s\n' "$stats" | grep -Eq '"freedPages"[[:space:]]*:[[:space:]]*null'

	printf '[lzo]\n' > "$work/sys/block/zram0/comp_algorithm"
	sed "s|/etc/config/.dvram-XXXXXX|$work/readonly/.dvram-XXXXXX|g" "$work/zram-backend" > "$work/readonly-zram"
	sha256sum /etc/config/system > "$work/system.sha"
	printf '%s\n' '{"size":"32","priority":"99","algorithm":"lzo"}' |
		ucode -S "$work/readonly-zram" call zram_settings | grep -q '"settings_failed"'
	sed 's/\.rename(/.unavailable_rename(/g' "$work/zram-backend" > "$work/rename-fails"
	printf '%s\n' '{"size":"32","priority":"99","algorithm":"lzo"}' |
		ucode -S "$work/rename-fails" call zram_settings | grep -q '"settings_failed"'
	sha256sum -c "$work/system.sha"
	test -z "$(ls -d /etc/config/.dvram-* 2>/dev/null)"
fi
printf '%s\n' DV_FAULT_OK
