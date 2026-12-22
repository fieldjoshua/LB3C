#!/usr/bin/env bash
# Software-side flicker fixes for a HUB75 panel on an Adafruit Bonnet/HAT,
# following rpi-rgb-led-matrix's README (Troubleshooting, CPU use) and its
# optimized-kernel notes:
#
#  1. Reserve CPU core 3 for the panel refresh thread properly: not just
#     isolcpus=3, but also keep interrupts, timer ticks and RCU callbacks
#     off it. Interrupts landing on that core are the classic cause of
#     random rows flashing.
#  2. Stop the scheduled maintenance jobs (apt, man-db...) that the README
#     names as flicker sources. In read-only mode they can't save anything
#     anyway. Time sync is left ON: see the note where it is set.
#  3. Turn off Wi-Fi power saving (its wake-ups cause interrupt bursts).
#  4. Pin the CPU at full speed while the light box runs (the autostart
#     service does this), so frequency changes don't shift the timing.
#
# The remaining fix is hardware: a wire between GPIO4 and GPIO18 on the
# Bonnet, then --hardware-mapping adafruit-hat-pwm. The library's author
# "strongly suggests" it; without it the Bonnet can't use the Pi's PWM
# hardware and shows random brightness glitches.
#
# Usage (on the Pi, with read-only mode OFF):
#   bash ~/LB3C/ledctl/hub75/reduce_flicker.sh
# then reboot.

set -euo pipefail

HUB="$(cd "$(dirname "$0")" && pwd)"

if grep -q "overlayroot=tmpfs" /proc/cmdline; then
  echo "Read-only mode is on, so these settings wouldn't stick." >&2
  echo "Run: bash $HUB/appliance.sh off   then reboot and run this again." >&2
  exit 1
fi

if [[ -f /boot/firmware/cmdline.txt ]]; then BOOT=/boot/firmware; else BOOT=/boot; fi

say() { printf '\n==> %s\n' "$*"; }

say "Reserve CPU 3 for the panel (kernel command line)"
sudo cp -n "$BOOT/cmdline.txt" "$BOOT/cmdline.txt.before-flicker-fix"
# Drop any earlier versions of these settings, then add the full set.
sudo sed -i -E 's/ ?(isolcpus|nohz_full|rcu_nocbs|irqaffinity)=[^ ]*//g' "$BOOT/cmdline.txt"
sudo sed -i -E 's/[[:space:]]*$/ isolcpus=domain,managed_irq,3 nohz_full=3 rcu_nocbs=3 irqaffinity=0,1,2/' "$BOOT/cmdline.txt"
cat "$BOOT/cmdline.txt"

say "Make sure nothing else uses the panel's GPIO pins"
if grep -qE '^\s*dtoverlay=w1-gpio' "$BOOT/config.txt"; then
  sudo sed -i -E 's/^\s*(dtoverlay=w1-gpio.*)/#\1/' "$BOOT/config.txt"
  echo "Disabled the 1-wire overlay"
else
  echo "1-wire is off"
fi
grep -qE '^\s*dtparam=audio=off' "$BOOT/config.txt" && echo "Onboard audio is off"

say "Stop periodic background jobs"
# Time sync stays on. An earlier version of this script turned it off, but a
# Pi has no clock chip: it restarts from a saved time at every boot, and in
# read-only mode that saved time never moves on, so the clock drifts away
# from the real time until HTTPS (git pull) starts rejecting certificates.
# Syncing is a packet every few minutes, and neither the player nor the
# matrix library's refresh timing reads the wall clock, so it cannot
# disturb the picture.
sudo timedatectl set-ntp true || true
for t in apt-daily.timer apt-daily-upgrade.timer man-db.timer \
         dpkg-db-backup.timer e2scrub_all.timer fstrim.timer; do
  if systemctl list-unit-files "$t" >/dev/null 2>&1; then
    sudo systemctl disable --now "$t" >/dev/null 2>&1 && echo "disabled $t" || true
  fi
done

say "Turn off Wi-Fi power saving"
sudo mkdir -p /etc/NetworkManager/conf.d
printf '[connection]\nwifi.powersave = 2\n' |
  sudo tee /etc/NetworkManager/conf.d/lightbox-wifi-powersave-off.conf >/dev/null
echo "done (takes effect after reboot)"

say "Refresh the autostart (it now pins the CPU at full speed)"
bash "$HUB/install_autostart.sh" >/dev/null
echo "done"

say "Power check"
if command -v vcgencmd >/dev/null; then
  T="$(vcgencmd get_throttled)"
  echo "$T"
  [[ "$T" == "throttled=0x0" ]] || echo "Not 0x0: the Pi has seen low voltage or overheating - a weak supply also causes flicker."
fi

cat <<EOF

Done. Reboot to apply:  sudo reboot
Then lock it again:     bash $HUB/appliance.sh on   and reboot

To undo the CPU change:  sudo cp $BOOT/cmdline.txt.before-flicker-fix $BOOT/cmdline.txt
EOF
