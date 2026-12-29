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
    for service in ql_ril_service atcid rpcd uhttpd; do
        for pid in $(pidof "$service" || true); do
            awk '{print $2,"pid=" $1,"start_ticks=" $22}' "/proc/$pid/stat" || true
        done
    done
    # Reading the cellular interface counters costs tens of milliseconds on X28.
    grep -E '^(MemAvailable|MemFree|Cached|Shmem|SReclaimable|SUnreclaim|AnonPages|SwapFree):' /proc/meminfo
    grep -E '^(pswpin|pswpout|oom_kill|pgscan_direct|allocstall_movable) ' /proc/vmstat
    if [ "$(cat /sys/class/thermal/thermal_zone0/type 2>/dev/null)" = soc_max ]; then
        printf 'soc_max_mC='
        cat /sys/class/thermal/thermal_zone0/temp
    fi
}
snapshot
timeout "$duration" logread -f -l 1 | awk '
function close_second() {
 if (serial_now && serial_now==commands) matched+=serial_now
 serial_now=commands=0
}
$4 ~ /^[0-9][0-9]:[0-9][0-9]:[0-9][0-9]$/ && $4!=last {close_second();last=$4}
/Command:AT[+]COPS[?]/ {cops++;commands++}
/Command:AT[+]CESQ/ {cesq++;commands++}
/Command:AT[+]CPMS[?]/ {cpms++;commands++}
/ril_reponse_handler.*event RIL_/ {
 if (pending) unmatched++
 pending=1
 if (/RIL_NW_LTE_THROUGHPUT_IND/) {lte++;pending=2}
 if (/RIL_NW_SIGNAL_IND/) {signal++;pending=3}
}
/read_total_len invalided: -1/ {
 ril++
 if(pending==2) after_lte++
 else if(pending==3) after_signal++
 else if(!pending) orphan++
 pending=0
}
# Match only the three periodic queries. Multiple copies of OK often appear.
# Require a matching response field before counting OK. Never discard an error.
/atcid\[/ && /Command:AT/ {
 if (waiting) unresolved++
 waiting=reply=confirmed=0
 if (/Command:AT[+]COPS[?]/) waiting=1
 if (/Command:AT[+]CESQ/) waiting=2
 if (/Command:AT[+]CPMS[?]/) waiting=3
}
/atcid\[/ && waiting {
 if ((waiting==1 && /[+]COPS:/) || (waiting==2 && /[+]CESQ:/) || (waiting==3 && /[+]CPMS:/)) reply=1
 if (/: (ERROR|[+]CM[ES] ERROR)/) {failed++;waiting=0}
 else if (reply && /: OK[[:space:]]*$/) {success++;waiting=0;confirmed=1}
}
/FATAL Error in serail read:9/ {
 serial++;serial_now++
 if (confirmed && /atcid\[/) after_ok++
 confirmed=0
}
/invalide fd set/ {invalid++}
/ql_ril_service|atcid/ && /crash loop|segfault|exited|terminated|respawn/ {exits++; print $4,"possible_service_event"}
END {
 close_second()
 print "COPS=" cops+0,"CESQ=" cesq+0,"CPMS=" cpms+0,"LTE_indications=" lte+0,"serial_same_second_as_poll=" matched+0
 print "signal_indications=" signal+0,"after_lte=" after_lte+0,"after_signal=" after_signal+0,"no_prior_indication=" orphan+0,"unpaired_events=" unmatched+(pending>0)
 print "AT_OK=" success+0,"AT_error=" failed+0,"AT_unresolved=" unresolved+(waiting>0),"serial_after_OK=" after_ok+0,"serial_without_confirmed_OK=" serial-after_ok
 print "lines=" NR,"ril=" ril+0,"serial=" serial+0,"invalid_fd=" invalid+0,"possible_exits=" exits+0
 if (!NR) exit 3
}'
snapshot
