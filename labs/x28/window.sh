#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# Run through an existing SSH session. No persistent installation or raw logs.
set -eu
[ "$(cat /tmp/sysinfo/board_name)" = Tozed,X28P ] || exit 2
duration=${1:-60}
case "$duration" in ''|*[!0-9]*|????*) exit 2;; esac
[ "$duration" -ge 5 ] && [ "$duration" -le 900 ] || exit 2
command -v timeout >/dev/null
command -v logread >/dev/null
snapshot() {
    printf 'uptime='
    cut -d' ' -f1 /proc/uptime
    for service in ql_ril_service atcid; do
        for pid in $(pidof "$service" || true); do
            awk '{print $2,"pid=" $1,"start_ticks=" $22}' "/proc/$pid/stat" || true
        done
    done
    awk '$1=="ccmni1:" || $1=="ra0:" {print $1,"RX=" $2,"TX=" $10,"rx_errors=" $4,"rx_drops=" $5}' /proc/net/dev
}
snapshot
timeout "$duration" logread -f -l 1 | awk '
/read_total_len invalided: -1/ {ril++}
/FATAL Error in serail read:9/ {serial++}
/invalide fd set/ {invalid++}
/ql_ril_service|atcid/ && /crash loop|segfault|exited|terminated|respawn/ {exits++; print $4,"possible_service_event"}
END {
 print "lines=" NR,"ril=" ril+0,"serial=" serial+0,"invalid_fd=" invalid+0,"possible_exits=" exits+0
 if (!NR) exit 3
}'
snapshot
