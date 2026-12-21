#!/usr/bin/env bash
# Print a short report on how the light box is running, to paste when
# something looks wrong (flicker, a dark panel, the wrong pattern).
# It only reads; it changes nothing. No passwords or network names are shown.
#
# Usage (on the Pi):
#   bash ~/LB3C/ledctl/hub75/diagnose.sh

set -u
say() { printf '\n== %s\n' "$*"; }
have() { command -v "$1" >/dev/null 2>&1; }

# The player itself, not the "sudo" that may have launched it by hand.
players() { pgrep -af play_animation.py | awk '$2 != "sudo"'; }

say "Players running (there must be exactly one)"
players | grep . || echo "none"

say "Service"
if have systemctl; then
  systemctl show lightbox -p ActiveState -p SubState -p NRestarts \
    -p ExecMainStartTimestamp 2>/dev/null || echo "no lightbox service"
fi
grep '^LIGHTBOX_ARGS=' /etc/default/lightbox 2>/dev/null || echo "no /etc/default/lightbox"

say "Player threads (CLS FF = real-time priority; PSR = CPU core, the panel thread should be on 3)"
for pid in $(players | awk '{print $1}'); do
  ps -L -o pid,tid,cls,rtprio,ni,psr,pcpu,comm -p "$pid"
done

say "Busiest programs"
ps -eo pid,psr,pcpu,comm --sort=-pcpu | head -8

say "Power and heat (throttled should be 0x0; over about 60 C a Pi 3B+ slows itself down)"
if have vcgencmd; then
  vcgencmd get_throttled
  vcgencmd measure_temp
  vcgencmd measure_clock arm
else
  echo "vcgencmd not found"
fi
for f in scaling_governor scaling_cur_freq; do
  p=/sys/devices/system/cpu/cpu0/cpufreq/$f
  [ -r "$p" ] && echo "$f: $(cat "$p")"
done
uptime

say "Boot settings"
tr ' ' '\n' < /proc/cmdline | grep -E '^(isolcpus|nohz_full|rcu_nocbs|irqaffinity|overlayroot)' \
  || echo "none of isolcpus / nohz_full / overlayroot set"
[ -r /proc/sys/kernel/sched_rt_runtime_us ] && echo "sched_rt_runtime_us: $(cat /proc/sys/kernel/sched_rt_runtime_us)"
uname -r

say "Wi-Fi"
if have iw; then iw dev wlan0 get power_save 2>/dev/null || echo "no wlan0"; fi
if have nmcli; then nmcli -t -f DEVICE,STATE dev 2>/dev/null | head -4; fi
if have systemctl; then echo "comitup: $(systemctl is-active comitup 2>/dev/null)"; fi

say "Light box log (frames and fps every 5 seconds; fps should hold at the --fps value)"
if have journalctl; then
  journalctl -u lightbox -n 14 --no-pager -o cat 2>/dev/null || echo "no log"
fi
echo
