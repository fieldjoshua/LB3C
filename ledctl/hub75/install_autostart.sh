#!/usr/bin/env bash
# Make the light box plug-and-play: start playing animations on the HUB75
# panel as soon as the Pi boots, with no login or SSH needed.
#
# Installs a systemd service, "lightbox", that runs play_animation.py with the
# arguments in /etc/default/lightbox. Edit that file to change what plays,
# then: sudo systemctl restart lightbox
#
# Usage (on the Pi, after setup_pi_hub75.sh):
#   bash ~/LB3C/ledctl/hub75/install_autostart.sh
#
# Safe to re-run; an existing /etc/default/lightbox is kept.

set -euo pipefail

REPO_DIR="${REPO_DIR:-$HOME/LB3C}"
VENV="$REPO_DIR/venv"
CONF=/etc/default/lightbox
UNIT=/etc/systemd/system/lightbox.service

if [[ ! -x "$VENV/bin/python" ]]; then
  echo "No venv at $VENV - run setup_pi_hub75.sh first" >&2
  exit 1
fi

if [[ ! -f "$CONF" ]]; then
  sudo tee "$CONF" >/dev/null <<'EOF'
# What the light box plays at boot. After editing:
#   sudo systemctl restart lightbox
#
# Several names cycle with a crossfade; --each is seconds per animation.
# --hue-shift turns the colours this many degrees after each full cycle.
#
# The panel settings assume this box's Bonnet as modified: E jumper bridged
# to 8 (64x64 panel) and GPIO4 wired to GPIO18 (adafruit-hat-pwm). They are
# the combination measured steady on its Pi 3B+ (measure.sh, December 2026):
#   --pwm-lsb-ns 65      how long each row is lit per refresh. At the default
#                        130 the panel cannot refresh faster than about
#                        110 Hz; at 65 it reaches about 198.
#   --pwm-bits 11        full colour depth. With 7 bits the dim half of the
#                        range has only 24 levels, so slow fades on dark
#                        pictures move in visible jumps.
#   --limit-refresh 125  every new frame from the player makes one or two
#                        refreshes up to 2.7 ms longer, and a longer refresh
#                        is dimmer. The cap leaves 2.9 ms spare, so every
#                        refresh takes the same time. Above about 129 Hz
#                        that no longer holds at this depth.
# Measured with nebula_montage. After changing what plays or these numbers,
# bash ~/LB3C/ledctl/hub75/measure.sh times every refresh and shows whether
# the cap still holds.
# On an unmodified Bonnet use --hardware-mapping adafruit-hat, and add
# --no-e if the E jumper is not soldered.
LIGHTBOX_ARGS="ambient_sweep rain_ripples ambient_caustics ambient_flowing_lava starfield ambient_marble ambient_field slow_tide aurora ambient_nebula diagonal_rain ambient_smoke ambient_lava pin_drops ambient_plasma_noise ambient_wood ripple_storm ambient_ripples ambient_clouds ambient_blobs ambient_spiral ambient_aurora ambient_cosmic plasma_flow ambient_ink ambient_bloom --device hub75 --each 180 --fps 30 --hue-shift 72 --matrix-brightness 100 --hardware-mapping adafruit-hat-pwm --gpio-slowdown 3 --pwm-bits 11 --pwm-lsb-ns 65 --limit-refresh 125"
EOF
  echo "Wrote $CONF"
else
  echo "Keeping existing $CONF"
fi

sudo tee "$UNIT" >/dev/null <<EOF
[Unit]
Description=Light box HUB75 animations
After=local-fs.target

[Service]
Type=simple
EnvironmentFile=$CONF
Environment=PYTHONUNBUFFERED=1
# Full CPU speed while playing: frequency changes shift the panel timing.
# (\$\$ is a literal \$ for systemd; the leading - ignores failure.)
ExecStartPre=-/bin/sh -c 'for g in /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor; do echo performance > \$\$g; done'
ExecStart=$VENV/bin/python $REPO_DIR/ledctl/play_animation.py \$LIGHTBOX_ARGS
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable lightbox
sudo systemctl restart lightbox

cat <<EOF

Autostart installed and running. It will start by itself on every boot.

Change what plays:  sudo nano $CONF
Apply the change:   sudo systemctl restart lightbox
Stop it:            sudo systemctl stop lightbox
Turn autostart off: sudo systemctl disable --now lightbox
See its log:        journalctl -u lightbox -f
EOF
