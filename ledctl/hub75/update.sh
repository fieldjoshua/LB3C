#!/usr/bin/env bash
# One-command light box update, safe in read-only (appliance) mode.
#
# Pulls the latest LB3C code and, optionally, changes the playlist, then
# applies it. In read-only mode it writes straight to the protected SD card
# (overlayroot's lower filesystem) and reboots once, so you never have to
# turn read-only mode off and on again. In normal mode it just restarts the
# light box.
#
# Usage (on the Pi), always as one line:
#   git -C ~/LB3C pull origin main && bash ~/LB3C/ledctl/hub75/update.sh
#   ... update.sh --add rain_ripples starfield     add patterns to the playlist
#   ... update.sh --remove ambient_spiral           take patterns out
#   ... update.sh --set "a b --device hub75 ..."    replace the whole line
#   ... update.sh --standard    the standard playlist with the measured panel
#                               settings (the line in lightbox.default)
#   ... update.sh --undo        put back the settings from before the last
#                               change (run it twice to redo)
#
# Every run that changes the settings file keeps the file as it was next to
# it, as lightbox.bak; that is what --undo restores. Every run also brings
# the explanation at the top of the settings file up to date from
# lightbox.default, without touching the playlist line.
#
# The leading git pull (into RAM when read-only) makes sure this script is
# itself the latest version before it runs.
#
# Every run also makes sure network time sync is on (an earlier
# reduce_flicker.sh switched it off, which lets the clock drift until
# HTTPS stops working). The display does not use the wall clock.

set -euo pipefail

REPO_REL="${HOME#/}/LB3C"
CONF_REL=etc/default/lightbox
LOWER=/media/root-ro
MODE=""
NAMES=()
SET_LINE=""

while (( $# )); do
  case "$1" in
    --add|--remove) MODE="${1#--}"; shift
                    while (( $# )) && [[ "$1" != --* ]]; do NAMES+=("$1"); shift; done ;;
    --set) MODE=set; SET_LINE="${2:?--set needs the full argument line}"; shift 2 ;;
    --standard|--undo) MODE="${1#--}"; shift ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

# Check names against the player's list before touching anything.
if [[ "$MODE" == add ]]; then
  KNOWN="$("$HOME/LB3C/venv/bin/python" "$HOME/LB3C/ledctl/play_animation.py" --list 2>/dev/null | awk 'NR>1{print $1}')"
  for n in "${NAMES[@]}"; do
    grep -qx "$n" <<<"$KNOWN" || { echo "unknown animation: $n" >&2; exit 2; }
  done
fi

edit_conf() {   # $1 = the lightbox settings file, $2 = lightbox.default
  sudo python3 - "$1" "$2" "$MODE" "$SET_LINE" "${NAMES[@]}" <<'PY'
import os, re, shlex, sys
path, tmpl_path, mode, set_line, names = (sys.argv[1], sys.argv[2],
                                          sys.argv[3], sys.argv[4], sys.argv[5:])
PAT = r'^LIGHTBOX_ARGS="(.*)"[ \t]*$'
text = open(path).read()
m = re.search(PAT, text, re.M)
if not m:
    sys.exit("no LIGHTBOX_ARGS line in " + path)
bak = path + ".bak"


def write(p, content):
    # Rewrite the file where it is. Writing a new file and renaming it over
    # the old one looks safer, but in read-only mode the running system
    # still holds the old file through its overlay, and the card then
    # refuses to go read-only again ("mount point is busy").
    with open(p, "w") as f:
        f.write(content)
        f.flush()
        os.fsync(f.fileno())


def save(new):
    """Write the settings file, keeping the previous one as the way back."""
    if new == text:
        return False
    write(bak, text)
    write(path, new)
    return True


if mode == "undo":
    try:
        old = open(bak).read()
    except OSError:
        sys.exit("nothing to undo: there is no " + bak)
    om = re.search(PAT, old, re.M)
    if not om:
        sys.exit("cannot undo: no LIGHTBOX_ARGS line in " + bak)
    save(old)
    print("playlist now:", om.group(0).strip())
    sys.exit(0)

try:
    tmpl = open(tmpl_path).read()
    tm = re.search(PAT, tmpl, re.M)
except OSError:
    tmpl, tm = "", None
args = shlex.split(m.group(1))
if mode == "set":
    args = shlex.split(set_line)
elif mode == "standard":
    if not tm:
        sys.exit("no standard playlist found in " + tmpl_path)
    args = shlex.split(tm.group(1))
elif mode in ("add", "remove"):
    first_flag = next((i for i, a in enumerate(args) if a.startswith("--")), len(args))
    anims, rest = args[:first_flag], args[first_flag:]
    if mode == "add":
        anims += [n for n in names if n not in anims]
    else:
        anims = [a for a in anims if a not in names]
    if not anims:
        sys.exit("that would leave the playlist empty")
    args = anims + rest
line = 'LIGHTBOX_ARGS="' + " ".join(args) + '"'
if tm:
    # The explanation above the line comes from the project's copy; any
    # other setting lines the file has are kept.
    other = [l for l in text.splitlines()
             if l.strip() and not l.lstrip().startswith("#")
             and not re.match(PAT, l)]
    new = tmpl[:tm.start()] + "".join(l + "\n" for l in other) + line + "\n"
else:
    new = text[:m.start()] + line + text[m.end():]
changed = save(new)
if mode:
    print("playlist now:", line)
elif changed:
    print("settings file: explanation brought up to date, playlist unchanged")
PY
}

# Turn time sync on for the running system and, in read-only mode, on the
# protected card as well ($1) so that it stays on after a reboot.
time_sync_on() {
  sudo timedatectl set-ntp true >/dev/null 2>&1 || true
  if [[ -n "${1:-}" ]]; then
    sudo systemctl --root="$1" enable systemd-timesyncd.service >/dev/null 2>&1 || true
  fi
}

if grep -q "overlayroot=tmpfs" /proc/cmdline; then
  echo "==> Read-only mode is on: updating the protected SD card directly"
  sudo mount -o remount,rw "$LOWER"
  trap 'sync; sudo mount -o remount,ro "$LOWER" 2>/dev/null || true' EXIT
  time_sync_on "$LOWER"
  git -C "$LOWER/$REPO_REL" pull --ff-only origin main
  edit_conf "$LOWER/$CONF_REL" "$LOWER/$REPO_REL/ledctl/hub75/lightbox.default"
  sync
  # Everything is on the card now. If it will not go read-only again, the
  # restart below still loads the change and comes up read-only as usual.
  sudo mount -o remount,ro "$LOWER" 2>/dev/null \
    || echo "==> (the card stays writable until the restart; everything is saved)"
  trap - EXIT
  echo "==> Saved. Rebooting to load it (about a minute)."
  sudo reboot
else
  echo "==> Normal mode: updating in place"
  time_sync_on
  git -C "$HOME/LB3C" pull --ff-only origin main
  edit_conf "/$CONF_REL" "$HOME/LB3C/ledctl/hub75/lightbox.default"
  sudo systemctl restart lightbox
  echo "==> Done - the light box restarted with the update."
fi
