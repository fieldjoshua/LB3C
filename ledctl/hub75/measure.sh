#!/usr/bin/env bash
# Measure how steadily the light box drives its panel, as numbers instead
# of "how does it look". Prints a report to paste back and saves it in
# ~/lightbox-measure.txt.
#
# It changes no settings. The picture changes for about three minutes while
# short test runs play, then the light box carries on as before. If the box
# was switched on less than half an hour ago, a second, shorter pass runs by
# itself at the half-hour mark and is added to the same file, so "just after
# power-on" and "later" can be compared.
#
# Usage (on the Pi), as one line:
#   git -C ~/LB3C pull origin main && bash ~/LB3C/ledctl/hub75/measure.sh
# and, after the second pass:
#   cat ~/lightbox-measure.txt
#
# To check every animation of the saved playlist instead (six seconds each,
# with the saved settings; a table says for each whether the refresh stayed
# steady and the frames came on time):
#   bash ~/LB3C/ledctl/hub75/measure.sh --playlist
#
# Options are passed on to measure.py (--no-runs only looks, --no-later
# skips the second pass).

set -u

HUB="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HUB/../.." && pwd)"
OUT="$HOME/lightbox-measure.txt"

PY="$REPO/venv/bin/python"
[[ -x "$PY" ]] || PY="$(command -v python3)"

sudo "$PY" "$HUB/measure.py" --out "$OUT" "$@" 2>&1 | tee "$OUT"
