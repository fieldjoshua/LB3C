#!/usr/bin/env python3
"""Measure how steadily the light box drives its HUB75 panel.

Run it through measure.sh (it needs root). It reports, as numbers:

  * how the lightbox service has behaved since boot (restarts, frame rate
    every 5 seconds from its log, how its panel thread is scheduled);
  * what the kernel does on the CPU core reserved for the panel thread
    (interrupts landing there, other tasks running there);
  * the length of every single panel refresh during short test runs, read
    from the matrix library's own --led-show-refresh output. A refresh
    that takes longer than the others is a dimmer one; that is what
    flicker from the Pi's side consists of;
  * the refresh rate this Pi reaches at full colour depth.

It changes no settings. It stops the lightbox service while the test runs
play (about three minutes, the picture changes) and starts it again
afterwards, also when interrupted. No passwords, network names or
addresses are printed.
"""

from __future__ import annotations

import argparse
import glob
import gzip
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time

HUB = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HUB))
PLAYER = os.path.join(REPO, "ledctl", "play_animation.py")
VENV_PY = os.path.join(REPO, "venv", "bin", "python")
CONF = "/etc/default/lightbox"
WORK = "/run/lightbox-measure"
LATER_UNIT = "lightbox-measure-later"
LATER_AT_S = 30 * 60          # second pass when the box has been on this long

DEFAULT_NAMES = ["nebula_montage"]
DEFAULT_FLAGS = shlex.split(
    "--device hub75 --fps 30 --matrix-brightness 100 "
    "--hardware-mapping adafruit-hat-pwm --gpio-slowdown 3 --pwm-bits 11 "
    "--pwm-lsb-ns 65 --limit-refresh 125")


# --- small helpers ---------------------------------------------------------

def out(*parts):
    """print() that never raises (the terminal may have gone away)."""
    try:
        print(*parts, flush=True)
    except Exception:
        pass


def say(title):
    out("\n== " + title)


def read(path, limit=400000):
    try:
        with open(path, "r", errors="replace") as f:
            return f.read(limit)
    except Exception:
        return ""


def sh(cmd, timeout=25):
    """Output of a command ('' when it fails or is missing)."""
    try:
        r = subprocess.run(cmd, stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, timeout=timeout)
        return r.stdout.decode("utf-8", "replace")
    except Exception:
        return ""


def have(prog):
    return shutil.which(prog) is not None


def uptime_s():
    try:
        return float(read("/proc/uptime").split()[0])
    except Exception:
        return 0.0


def pct(values, q):
    s = sorted(values)
    return s[min(len(s) - 1, int(q * len(s)))]


# --- /proc readers ---------------------------------------------------------

def read_table(path):
    """/proc/interrupts or /proc/softirqs -> (ncpu, {name: (counts, text)})."""
    lines = read(path).splitlines()
    if not lines:
        return 0, {}
    ncpu = len(lines[0].split())
    rows = {}
    for ln in lines[1:]:
        parts = ln.split()
        if not parts:
            continue
        counts = []
        for x in parts[1:1 + ncpu]:
            if not x.isdigit():
                break
            counts.append(int(x))
        text = " ".join(parts[1 + len(counts):])
        counts += [0] * (ncpu - len(counts))
        rows[parts[0].rstrip(":")] = (counts, text)
    return ncpu, rows


def irq_label(name, text):
    """A short readable name for an /proc/interrupts row."""
    text = re.sub(r"^(ARMCTRL-level|bcm2836-\S+|GICv\d|arch_timer|\S+-gpio)\s+", "", text)
    text = re.sub(r"^\d+\s+(Edge|Level)\s+", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return name
    return ("%s %s" % (name, text))[:44]


def cpu_jiffies():
    """{cpuN: [user, nice, system, idle, iowait, irq, softirq, steal]}"""
    res = {}
    for ln in read("/proc/stat").splitlines():
        m = re.match(r"cpu(\d+)\s+(.*)", ln)
        if m:
            res[int(m.group(1))] = [int(x) for x in m.group(2).split()[:8]]
    return res


def stat_fields(text):
    """(comm, fields after the name) of a /proc/.../stat line."""
    a, b = text.find("("), text.rfind(")")
    if a < 0 or b < 0:
        return "", []
    return text[a + 1:b], text[b + 2:].split()


POLICY = {0: "normal", 1: "FIFO", 2: "RR", 3: "batch", 5: "idle", 6: "deadline"}


def threads(pid):
    """Per-thread scheduling facts of a process."""
    res = {}
    for tdir in glob.glob("/proc/%d/task/*" % pid):
        try:
            tid = int(os.path.basename(tdir))
        except ValueError:
            continue
        comm, f = stat_fields(read(tdir + "/stat"))
        if len(f) < 39:
            continue
        status = read(tdir + "/status")

        def field(key, text=status):
            m = re.search(r"^%s:\s*(.+)$" % key, text, re.M)
            return m.group(1).strip() if m else "?"
        ss = (read(tdir + "/schedstat").split() + ["0", "0", "0"])[:3]
        hz = os.sysconf("SC_CLK_TCK") or 100
        res[tid] = {
            "comm": comm,
            "cpu_s": (int(f[11]) + int(f[12])) / hz,
            "minflt": int(f[7]), "majflt": int(f[9]),
            "last_cpu": int(f[36]), "rtprio": int(f[37]), "policy": int(f[38]),
            "allowed": field("Cpus_allowed_list"),
            "vol": int(field("voluntary_ctxt_switches").replace("?", "0")),
            "nonvol": int(field("nonvoluntary_ctxt_switches").replace("?", "0")),
            "ran_ns": int(ss[0]), "waited_ns": int(ss[1]),
        }
    return res


def refresh_tid(th):
    """The matrix library's panel thread: the real-time one, else the one
    that last ran on core 3 with the most CPU time."""
    rt = [t for t, v in th.items() if v["policy"] in (1, 2)]
    if rt:
        return max(rt, key=lambda t: th[t]["cpu_s"])
    on3 = [t for t, v in th.items() if v["last_cpu"] == 3]
    return max(on3, key=lambda t: th[t]["cpu_s"]) if on3 else None


def all_tasks():
    """{pid: (comm, cpu seconds, last cpu)} for every process."""
    res = {}
    hz = os.sysconf("SC_CLK_TCK") or 100
    for p in glob.glob("/proc/[0-9]*/stat"):
        comm, f = stat_fields(read(p))
        if len(f) < 39:
            continue
        try:
            res[int(p.split("/")[2])] = (comm, (int(f[11]) + int(f[12])) / hz,
                                         int(f[36]))
        except ValueError:
            pass
    return res


def players():
    """[(pid, argv)] of running play_animation.py processes (not the sudo
    that may have launched one by hand, and not this script)."""
    res = []
    for p in glob.glob("/proc/[0-9]*/cmdline"):
        try:
            pid = int(p.split("/")[2])
        except ValueError:
            continue
        if pid == os.getpid():
            continue
        argv = [a for a in read(p).split("\0") if a]
        if not any(a.endswith("play_animation.py") for a in argv):
            continue
        if not os.path.basename(argv[0]).startswith("python"):
            continue                        # sudo, an editor, a shell...
        res.append((pid, argv))
    return sorted(res)


# --- saved settings --------------------------------------------------------

def saved_args():
    """(animation names, option flags) from /etc/default/lightbox."""
    m = re.search(r'^LIGHTBOX_ARGS="(.*)"\s*$', read(CONF), re.M)
    if not m:
        return DEFAULT_NAMES, DEFAULT_FLAGS, False
    try:
        args = shlex.split(m.group(1))
    except ValueError:
        return DEFAULT_NAMES, DEFAULT_FLAGS, False
    cut = next((i for i, a in enumerate(args) if a.startswith("--")), len(args))
    return (args[:cut] or DEFAULT_NAMES), args[cut:], True


def flag(flags, name, default):
    """Value of the last `--name value` in flags (the player uses the last)."""
    val = default
    for i, a in enumerate(flags):
        if a == name and i + 1 < len(flags):
            val = flags[i + 1]
        elif a.startswith(name + "="):
            val = a.split("=", 1)[1]
    return val


# --- section: the service as found -----------------------------------------

def journal_report():
    """What the lightbox service logged since boot."""
    if not have("journalctl"):
        out("no journalctl")
        return
    text = sh(["journalctl", "-u", "lightbox", "-b", "-o", "short-monotonic",
               "--no-pager"], timeout=40)
    starts, fps_pts, other = [], [], []
    shown = []                              # (since when, which animation)
    for ln in text.splitlines():
        m = re.match(r"^\[\s*([\d.]+)\]\s+\S+\s+[^:]+:\s?(.*)$", ln)
        if not m:
            continue
        t, msg = float(m.group(1)), m.group(2).strip()
        name = re.match(r"(?:now )?playing '([^']+)'", msg)
        if name:
            # The start-up line lists the whole playlist; the first is on.
            shown.append((t, name.group(1).split(", ")[0]))
        if msg.startswith("playing "):
            starts.append(t)
            fps_pts.append(None)            # frame counter restarts here
            continue
        f = re.match(r"\.\.\. (\d+) frames, ([\d.]+) fps", msg)
        if f:
            fps_pts.append((t, int(f.group(1))))
            continue
        if msg and not msg.startswith(("now playing", "colours shifted",
                                       "Started ", "Starting ", "Stopping ",
                                       "Stopped ", "stopped:")):
            other.append(msg)
    out("player started %d time(s) this boot, at seconds after power-on: %s"
        % (len(starts), " ".join("%.0f" % t for t in starts[:8]) or "-"))
    # Frame rate in each 5 second step, from the running frame counter.
    rates = []
    prev = None
    for p in fps_pts:
        if p is None or prev is None:
            prev = p
            continue
        dt, dn = p[0] - prev[0], p[1] - prev[1]
        if dt > 1.0 and dn >= 0:
            rates.append((p[0], dn / dt))
        prev = p
    if rates:
        vals = [r for _, r in rates]
        target = pct(vals, 0.5)
        low = [(t, r) for t, r in rates if r < target * 0.97]
        LOW_STEPS[:] = low
        out("frame rate per 5 s step since boot: %d steps, median %.1f, "
            "lowest %.1f; steps more than 3%% low: %d"
            % (len(vals), target, min(vals), len(low)))
        if low:
            out("  low steps (seconds after power-on: fps): "
                + " ".join("%.0f:%.1f" % (t, r) for t, r in low[:12]))
        early = [r for t, r in rates if t < 180]
        late = [r for t, r in rates if t >= 180]
        if early and late:
            out("  first 3 minutes after power-on: lowest %.1f; after that: "
                "lowest %.1f" % (min(early), min(late)))
        by_animation(rates, shown, target)
    else:
        out("no frame-rate lines in the service log")
    seen = []
    for msg in other:
        msg = msg[:170]
        if msg not in seen:
            seen.append(msg)
    if seen:
        out("other lines the service logged (first %d of %d different):"
            % (min(len(seen), 8), len(seen)))
        for msg in seen[:8]:
            out("  | " + msg)


IN_USE = []     # (animation, steps, median fps, lowest fps, low steps)
LOW_STEPS = []  # (seconds after power-on, fps) of every slow 5 s step


def by_animation(rates, shown, target):
    """The service's own frame rate, split by the animation that was on.
    This is the animations at their real length; some get heavier as they
    run, which a few seconds each cannot show."""
    del IN_USE[:]
    if len(set(n for _, n in shown)) < 2:
        return
    per, order = {}, []
    for t, r in rates:
        on = [n for since, n in shown if since <= t - 2.5]   # mid-step
        if not on:
            continue
        if on[-1] not in per:
            per[on[-1]] = []
            order.append(on[-1])
        per[on[-1]].append(r)
    floor = target * 0.97
    out("frame rate by animation in normal running since power-on (5 s "
        "steps; the last step of each includes the fade to the next, where "
        "two are drawn):")
    row = "  %-24s %11s  %6s  %6s  %s"
    out(row % ("animation", "time played", "median", "lowest",
               "steps under %.1f" % floor))
    for n in order:
        v = per[n]
        low = sum(1 for r in v if r < floor)
        IN_USE.append((n, len(v), pct(v, 0.5), min(v), low))
        out(row % (n[:24], "%.1f min" % (len(v) * 5 / 60.0),
                   "%.1f" % pct(v, 0.5), "%.1f" % min(v), low))


def in_use_result(fps):
    """One line on how the animations did in normal running."""
    if not IN_USE:
        return ("RESULT, normal running: no per-animation frame rates in "
                "the service log yet")
    slow = ["%s (lowest %.1f, %d steps low)" % (n, lo, low)
            for n, steps, med, lo, low in IN_USE if low >= 3]
    played = "%d animation(s) played so far since power-on" % len(IN_USE)
    if not slow:
        return ("RESULT, normal running: %s, each within 3%% of %g frames a "
                "second apart from the fades" % (played, fps))
    more = len(slow) - 8
    return ("RESULT, normal running: %d of the %s ran below %g frames a "
            "second for 15 s or more: %s%s"
            % (len(slow), played, fps, "; ".join(slow[:8]),
               "; and %d more in the table" % more if more > 0 else ""))


def describe_threads(pid, th):
    rt = refresh_tid(th)
    for tid in sorted(th, key=lambda t: -th[t]["cpu_s"])[:6]:
        v = th[tid]
        out("  thread %d%s: %s prio %d, last on core %d, allowed cores %s, "
            "cpu %.1fs, sleeps %d, preempted %d, waited %.0f ms, "
            "disk faults %d"
            % (tid, " (PANEL)" if tid == rt else "",
               POLICY.get(v["policy"], str(v["policy"])), v["rtprio"],
               v["last_cpu"], v["allowed"], v["cpu_s"], v["vol"], v["nonvol"],
               v["waited_ns"] / 1e6, v["majflt"]))
    if len(th) > 6:
        out("  (%d more threads with less CPU time)" % (len(th) - 6))


def sample(pid, seconds, label):
    """What happens on the cores over `seconds`, with the player running."""
    n0, irq0 = read_table("/proc/interrupts")
    _, sirq0 = read_table("/proc/softirqs")
    cpu0, tasks0 = cpu_jiffies(), all_tasks()
    th0 = threads(pid) if pid else {}
    t0 = time.monotonic()
    time.sleep(seconds)
    dt = time.monotonic() - t0
    n1, irq1 = read_table("/proc/interrupts")
    _, sirq1 = read_table("/proc/softirqs")
    cpu1, tasks1 = cpu_jiffies(), all_tasks()
    th1 = threads(pid) if pid else {}

    out("%s (%.0f s sample)" % (label, dt))
    ncpu = min(n0, n1)
    if not ncpu:
        out("  could not read /proc/interrupts")
        return
    rows, total = [], [0.0] * ncpu
    for name, (c1, text) in irq1.items():
        c0 = irq0.get(name, ([0] * ncpu, ""))[0]
        d = [(c1[i] - c0[i]) / dt for i in range(ncpu)]
        for i in range(ncpu):
            total[i] += d[i]
        if sum(d) >= 0.5:
            rows.append((d, irq_label(name, text)))
    out("  interrupts per second by core:       "
        + "  ".join("core%d %7.0f" % (i, total[i]) for i in range(ncpu)))
    rows.sort(key=lambda r: (-r[0][ncpu - 1], -sum(r[0])))
    for d, label_ in rows[:12]:
        out("    %-44s %s" % (label_, " ".join("%7.0f" % x for x in d)))
    if len(rows) > 12:
        out("    (%d quieter interrupt sources not shown)" % (len(rows) - 12))
    last = ncpu - 1
    soft = []
    for name, (c1, _) in sirq1.items():
        c0 = sirq0.get(name, ([0] * ncpu, ""))[0]
        if len(c1) > last and len(c0) > last and c1[last] - c0[last] > 0:
            soft.append("%s %.0f/s" % (name, (c1[last] - c0[last]) / dt))
    out("  kernel follow-up work (softirqs) on core %d: %s"
        % (last, ", ".join(soft) or "none"))
    if last in cpu0 and last in cpu1:
        d = [b - a for a, b in zip(cpu0[last], cpu1[last])]
        tot = float(sum(d)) or 1.0
        names = ["user", "nice", "system", "idle", "iowait", "irq", "softirq", "steal"]
        out("  core %d time: " % last + ", ".join(
            "%s %.1f%%" % (names[i], 100.0 * d[i] / tot)
            for i in range(len(d)) if d[i]))
    # Who else ran, and where.
    busy = []
    for p, (comm, cpu_s, cpu) in tasks1.items():
        d = cpu_s - tasks0.get(p, (comm, 0.0, cpu))[1]
        if d > 0 and p != pid:
            busy.append((d, comm, p, cpu))
    busy.sort(reverse=True)
    out("  busiest other programs: " + (", ".join(
        "%s %.1f%% (core %d)" % (c, 100.0 * d / dt, cpu)
        for d, c, _, cpu in busy[:6]) or "none"))
    on_last = [(d, c) for d, c, _, cpu in busy if cpu == last]
    out("  other programs that ran on core %d: %s" % (last, ", ".join(
        "%s %.2f%%" % (c, 100.0 * d / dt) for d, c in on_last[:8]) or "none"))
    rt = refresh_tid(th1)
    if rt and rt in th0:
        a, b = th0[rt], th1[rt]
        out("  PANEL thread %d: %s prio %d on core %d, used %.0f%% of the "
            "core, slept %.0f times/s, preempted %.1f times/s, kept waiting "
            "%.2f ms per second, disk faults %d"
            % (rt, POLICY.get(b["policy"], "?"), b["rtprio"], b["last_cpu"],
               100.0 * (b["ran_ns"] - a["ran_ns"]) / 1e9 / dt
               if b["ran_ns"] else 100.0 * (b["cpu_s"] - a["cpu_s"]) / dt,
               (b["vol"] - a["vol"]) / dt, (b["nonvol"] - a["nonvol"]) / dt,
               (b["waited_ns"] - a["waited_ns"]) / 1e6 / dt,
               b["majflt"] - a["majflt"]))
    elif pid:
        out("  no panel thread found in player %d" % pid)


def as_found():
    say("1. THE SERVICE AS FOUND (nothing stopped yet), %.1f minutes after "
        "power-on" % (uptime_s() / 60.0))
    pl = players()
    out("players running: %d (there must be exactly one)" % len(pl))
    for pid, argv in pl:
        out("  pid %d: %s" % (pid, " ".join(argv[2:])[:400]))
    if have("systemctl"):
        show = sh(["systemctl", "show", "lightbox", "-p", "ActiveState",
                   "-p", "SubState", "-p", "NRestarts", "-p", "Result",
                   "-p", "ExecMainStartTimestampMonotonic"])
        kv = dict(ln.split("=", 1) for ln in show.splitlines() if "=" in ln)
        try:
            started = "%.0f s after power-on" % (
                int(kv.get("ExecMainStartTimestampMonotonic", "0")) / 1e6)
        except ValueError:
            started = "?"
        out("service: %s/%s, restarts %s, result %s, started %s"
            % (kv.get("ActiveState", "?"), kv.get("SubState", "?"),
               kv.get("NRestarts", "?"), kv.get("Result", "?"), started))
        out("system start-up: %s, jobs still queued: %d"
            % (sh(["systemctl", "is-system-running"]).strip() or "?",
               len(sh(["systemctl", "list-jobs", "--no-legend"]).splitlines())))
    journal_report()
    for pid, _ in pl:
        out("player %d threads, totals since it started:" % pid)
        describe_threads(pid, threads(pid))
    for pin in ("4", "18"):
        if have("pinctrl"):
            out("GPIO%s: %s" % (pin, sh(["pinctrl", "get", pin]).strip()))
    sample(pl[0][0] if pl else None, 10,
           "the cores while the service plays" if pl
           else "the cores (no player running)")
    return pl


def voltage_drops():
    """When the kernel saw the supply sag, as (from, to) in seconds after
    power-on (it looks every 2 s; `to` is None while it lasts), or None if
    this system keeps no such record."""
    names = glob.glob("/sys/class/hwmon/hwmon*/name")
    if not any(read(n).strip() == "rpi_volt" for n in names):
        return None
    drops = []
    for ln in sh(["dmesg"]).splitlines():
        m = re.match(r"^\[\s*([\d.]+)\].*(Undervoltage detected|"
                     r"Voltage normalised)", ln)
        if not m:
            continue
        t = float(m.group(1))
        if m.group(2).startswith("Under"):
            drops.append((t, None))
        elif drops and drops[-1][1] is None:
            drops[-1] = (drops[-1][0], t)
    return drops


def power_report():
    """The supply: every voltage drop since power-on, and whether the slow
    moments in the service log fall inside them."""
    if have("vcgencmd"):
        out("now: %s" % ", ".join(
            sh(["vcgencmd"] + c.split()).strip() for c in
            ("get_throttled", "measure_clock arm", "measure_temp")))
    drops = voltage_drops()
    if drops is None:
        out("RESULT, power: this system keeps no record of voltage drops")
        return
    if not drops:
        out("RESULT, power: no voltage drop since power-on")
        return
    out("voltage drops, seconds after power-on: " + " ".join(
        "%.0f-%s" % (a, "now" if b is None else "%.0f" % b)
        for a, b in drops[-40:]))
    # A step stamped t covers the 5 seconds before it.
    hit = sum(any(a - 2.0 <= t and (b is None or b >= t - 5.0)
                  for a, b in drops) for t, _ in LOW_STEPS)
    out("RESULT, power: the voltage dropped %d time(s) since power-on, last "
        "at %.0f s; %d of the %d slow 5 s steps were during a drop"
        % (len(drops), drops[-1][0], hit, len(LOW_STEPS)))


# --- section: system facts -------------------------------------------------

def kernel_config():
    rel = os.uname().release
    text = read("/boot/config-" + rel, 2000000)
    src = "/boot/config-" + rel
    if not text:
        sh(["modprobe", "configs"])
        try:
            with gzip.open("/proc/config.gz", "rt", errors="replace") as f:
                text = f.read()
            src = "/proc/config.gz"
        except Exception:
            text = ""
    if not text:
        out("kernel build settings: not readable on this system")
        return
    keys = ("NO_HZ_FULL", "NO_HZ_IDLE", "NO_HZ_COMMON", "HZ", "RCU_NOCB_CPU",
            "CPU_ISOLATION", "PREEMPT", "PREEMPT_RT", "PREEMPT_DYNAMIC",
            "RT_GROUP_SCHED", "IRQ_TIME_ACCOUNTING", "SCHEDSTATS",
            "OSNOISE_TRACER", "FTRACE")
    found = []
    for k in keys:
        m = re.search(r"^(CONFIG_%s=.*|# CONFIG_%s is not set)$" % (k, k),
                      text, re.M)
        if not m:
            found.append("%s absent" % k)
        elif m.group(1).startswith("#"):
            found.append("%s off" % k)
        else:
            found.append("%s=%s" % (k, m.group(1).split("=", 1)[1]))
    out("kernel build settings (%s): %s" % (src, ", ".join(found)))


def facts():
    say("2. SYSTEM FACTS")
    out("model: %s" % read("/proc/device-tree/model").strip("\0\n "))
    u = os.uname()
    out("kernel: %s %s" % (u.release, u.version[:60]))
    keep = ("isolcpus", "nohz_full", "rcu_nocbs", "rcu_nocb_poll",
            "irqaffinity", "idle", "overlayroot", "threadirqs", "nohz",
            "dwc_otg", "console")
    toks = [t for t in read("/proc/cmdline").split()
            if t.split("=")[0].split(".")[0] in keep]
    out("boot options in use: %s" % (" ".join(toks) or "none of them"))
    out("cores isolated: [%s]   cores without timer ticks (nohz_full): [%s]"
        % (read("/sys/devices/system/cpu/isolated").strip(),
           read("/sys/devices/system/cpu/nohz_full").strip()
           or "none: file absent or empty"))
    kernel_config()
    fs = "/sys/kernel/debug/sched/fair_server/cpu3/"
    if os.path.exists(fs + "runtime"):
        out("fair server on core 3: runtime %s ns per period %s ns (ordinary "
            "tasks may interrupt real-time ones for this long)"
            % (read(fs + "runtime").strip(), read(fs + "period").strip()))
    out("sched_rt_runtime_us: %s" % read("/proc/sys/kernel/sched_rt_runtime_us").strip())
    pat = re.compile(
        r"Kernel command line|Unknown kernel command line|isolcpus|nohz|NO_HZ"
        r"|rcu:.*(ffload|nocb|No-CB|stall)|RT throttling|sched: |[Uu]nder-?volt"
        r"|[Vv]oltage normalised|Out of memory|oom-kill|mmc\d: (error|timeout)"
        r"|brcmf.*(error|fail|timeout)|dwc_otg.*(FIQ|fiq)")
    lines = [ln for ln in sh(["dmesg"]).splitlines() if pat.search(ln)]
    out("kernel log lines that matter (%d):" % len(lines))
    for ln in lines[:8] + (["  ..."] if len(lines) > 14 else []) + lines[8:][-6:]:
        out("  | " + ln[:230])
    for boot in ("/boot/firmware/config.txt", "/boot/config.txt"):
        text = read(boot)
        if text:
            cfg = [ln.strip() for ln in text.splitlines()
                   if ln.strip() and not ln.strip().startswith("#")]
            out("%s: %s" % (boot, " ; ".join(cfg)[:700]))
            break
    if have("vcgencmd"):
        out("power and heat: %s" % ", ".join(
            sh(["vcgencmd"] + c.split()).strip() for c in
            ("get_throttled", "measure_temp", "measure_volts core",
             "measure_clock arm")))
    pol = "/sys/devices/system/cpu/cpu0/cpufreq/"
    out("cpu speed: governor %s, now %s kHz, range %s-%s kHz"
        % tuple(read(pol + f).strip() or "?" for f in
                ("scaling_governor", "scaling_cur_freq", "scaling_min_freq",
                 "scaling_max_freq")))
    mem = dict(re.findall(r"^(\w+):\s+(\d+)", read("/proc/meminfo"), re.M))
    mb = lambda k: int(mem.get(k, 0)) // 1024
    out("memory: %d MB total, %d MB available, swap used %d MB"
        % (mb("MemTotal"), mb("MemAvailable"), mb("SwapTotal") - mb("SwapFree")))
    out("read-only (appliance) mode: %s"
        % ("ON" if "overlayroot=tmpfs" in read("/proc/cmdline") else "off"))
    for mnt in ("/", "/media/root-rw", "/run"):
        if os.path.ismount(mnt):
            try:
                st = os.statvfs(mnt)
                out("  %s: %d MB used of %d MB" % (
                    mnt, (st.f_blocks - st.f_bfree) * st.f_frsize // 2**20,
                    st.f_blocks * st.f_frsize // 2**20))
            except OSError:
                pass
    mods = read("/proc/modules")
    out("sound module loaded: %s   1-wire module loaded: %s"
        % ("YES" if re.search(r"^snd_bcm2835\s", mods, re.M) else "no",
           "YES" if re.search(r"^w1_gpio\s", mods, re.M) else "no"))
    if have("systemctl"):
        units = ["comitup", "NetworkManager", "wpa_supplicant", "bluetooth",
                 "hciuart", "ModemManager", "avahi-daemon", "triggerhappy",
                 "cron", "systemd-timesyncd", "cloud-init", "cloud-final",
                 "unattended-upgrades", "rpi-connect"]
        state = sh(["systemctl", "is-active"] + units).split()
        out("background services running: %s" % (" ".join(
            u for u, s in zip(units, state) if s == "active") or "none of the usual ones"))
        out("scheduled timers: %s" % (" ".join(sorted(
            ln.split()[-2] for ln in sh(["systemctl", "list-timers",
                                         "--no-legend"]).splitlines()
            if len(ln.split()) >= 2))[:300] or "none"))
    if have("iw"):
        out("wifi power save: %s" % (sh(["iw", "dev", "wlan0", "get",
                                         "power_save"]).strip() or "?"))
    lib = os.path.join(os.path.dirname(REPO), "rpi-rgb-led-matrix")
    for name, d in (("matrix library", lib), ("LB3C", REPO)):
        if os.path.isdir(os.path.join(d, ".git")):
            out("%s version: %s" % (name, sh(
                ["git", "-c", "safe.directory=*", "-C", d, "log", "-1",
                 "--format=%h %cs"]).strip() or "?"))
    demo = os.path.join(lib, "examples-api-use", "demo")
    out("library's own C++ demo built: %s" % ("yes" if os.path.exists(demo) else "no"))


# --- section: timed test runs ----------------------------------------------

# The library prints one of these per refresh with --led-show-refresh:
# 8 backspaces, the rate as %6.1f, "Hz". Requiring exactly that shape drops
# a sample whose text was cut in two by another write, instead of misreading it.
TOKEN = re.compile(rb"\x08{8}([ 0-9]{4}\.[0-9])Hz")


def refresh_times(path):
    """Length of each refresh in microseconds, from --show-refresh output."""
    try:
        with open(path, "rb") as f:
            data = f.read()
    except Exception:
        return []
    res = []
    for m in TOKEN.findall(data):
        hz = float(m)
        if hz > 1.0:
            res.append(1e6 / hz)
    return res


def refresh_summary(us, skip_s=1.5):
    """Lines describing a list of refresh lengths (microseconds)."""
    t, kept, when = 0.0, [], []
    for u in us:
        t += u
        if t >= skip_s * 1e6:           # the first moments are start-up
            kept.append(u)
            when.append(t / 1e6)
    if len(kept) < 50:
        return ["  too few refreshes captured (%d): no result" % len(kept)]
    med = pct(kept, 0.5)
    span = sum(kept) / 1e6
    over = [u - med for u in kept]

    def count(frac):
        return sum(1 for o in over if o > frac * med)
    worst = sorted(range(len(kept)), key=lambda i: -kept[i])[:5]
    lines = [
        "  refreshes %d over %.0f s; typical %.1f Hz (%.0f us each); "
        "fastest %.0f us; slowest %.0f us = %.1f Hz"
        % (len(kept), span, 1e6 / med, med, min(kept), max(kept),
           1e6 / max(kept)),
        "  longer than typical by: 99%% of refreshes under +%.0f us, 99.9%% "
        "under +%.0f us, worst +%.0f us (that refresh is %.1f%% dimmer)"
        % (pct(over, 0.99), pct(over, 0.999), max(over),
           100.0 * max(over) / max(kept)),
        "  refreshes more than 2%% long: %d (%.1f per minute); more than "
        "10%%: %d; more than 50%%: %d"
        % (count(0.02), 60.0 * count(0.02) / span, count(0.10), count(0.50)),
        "  slowest refreshes (extra time @ seconds into the run): "
        + (" ".join("+%.0fus@%.1fs" % (over[i], when[i]) for i in worst
                    if over[i] > 0.01 * med) or "none more than 1% long"),
    ]
    big = [when[i] for i in range(len(kept)) if over[i] > 0.10 * med]
    if len(big) >= 4:
        gaps = [b - a for a, b in zip(big, big[1:])]
        lines.append("  time between refreshes more than 10%% long: median "
                     "%.2f s, shortest %.2f s" % (pct(gaps, 0.5), min(gaps)))
    return lines


def text_lines(path, limit=6, width=260):
    """Readable lines of a captured output, without the refresh ticker."""
    try:
        with open(path, "rb") as f:
            data = f.read()
    except Exception:
        return []
    data = re.sub(rb"\x08+[ 0-9.]*Hz( \(lowest: [0-9.]+Hz\))?", b"", data)
    data = data.replace(b"\x08", b"")
    res = []
    for ln in data.decode("utf-8", "replace").splitlines():
        ln = ln.strip()
        if ln and ln not in res:
            res.append(ln[:width])
    return res[:limit]


class Runner:
    """Stops the service, plays test runs, always puts the service back."""

    def __init__(self):
        self.was_active = False
        self.stopped = False
        self.child = None

    def stop_service(self):
        if have("systemctl"):
            self.was_active = sh(["systemctl", "is-active", "lightbox"]).strip() \
                in ("active", "activating")
            if self.was_active:
                self.stopped = True
                sh(["systemctl", "stop", "lightbox"], timeout=40)
        deadline = time.monotonic() + 8
        while players() and time.monotonic() < deadline:
            time.sleep(0.3)
        for pid, argv in players():
            # Two players at once make the panel flicker by themselves, and
            # would spoil every number below.
            out("NOTE: a player was running outside the service (pid %d: %s); "
                "stopping it for the measurement" % (pid, " ".join(argv[2:])[:120]))
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
        deadline = time.monotonic() + 6
        while players() and time.monotonic() < deadline:
            time.sleep(0.3)
        for pid, _ in players():
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        time.sleep(0.5)
        return not players()

    def restore(self):
        if self.child and self.child.poll() is None:
            try:
                self.child.terminate()
                self.child.wait(timeout=8)
            except Exception:
                try:
                    self.child.kill()
                except Exception:
                    pass
        if self.stopped:
            sh(["systemctl", "start", "lightbox"], timeout=40)
            self.stopped = False

    def play(self, label, argv, seconds, watch=False):
        """One test run. Returns (stdout path, stderr path, exit code)."""
        o, e = "%s/%s.out" % (WORK, label), "%s/%s.err" % (WORK, label)
        py = VENV_PY if os.access(VENV_PY, os.X_OK) else sys.executable
        env = dict(os.environ)
        env.pop("PYTHONUNBUFFERED", None)
        code = None
        with open(o, "wb") as fo, open(e, "wb") as fe:
            self.child = subprocess.Popen([py, PLAYER] + argv, stdout=fo,
                                          stderr=fe, env=env)
            try:
                if watch:
                    # Let it start, then watch the cores for most of the run.
                    time.sleep(min(6.0, seconds / 3.0))
                    if self.child.poll() is None:
                        sample(self.child.pid, max(5.0, seconds - 12.0),
                               "  the cores during this run")
                code = self.child.wait(timeout=seconds + 90)
            except subprocess.TimeoutExpired:
                self.child.terminate()
                try:
                    code = self.child.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    self.child.kill()
                    code = -9
        self.child = None
        return o, e, code


def report_run(o, e, code, timing=False):
    us = refresh_times(o)
    for ln in refresh_summary(us):
        out(ln)
    if timing:
        t = re.findall(r"timing: frames=.*", "\n".join(text_lines(o, 400)))
        out("  player " + (t[-1] if t else "timing: not reported"))
    err = text_lines(e)
    if code not in (0, None) or err:
        out("  exit code %s%s" % (code, "; messages:" if err else ""))
        for ln in err:
            out("    | " + ln)
        if code not in (0, None) and not us:
            for ln in text_lines(o, 4):
                out("    | " + ln)


def timed_runs(runner, brief):
    names, flags, from_conf = saved_args()
    say("3. TEST RUNS (service stopped; every panel refresh is timed)")
    out("settings %s: %s %s"
        % ("saved in " + CONF if from_conf else "NOT FOUND in " + CONF
           + ", using the usual ones", " ".join(names)[:160], " ".join(flags)))
    if flag(flags, "--device", "arduino") != "hub75":
        out("the saved settings are not for the HUB75 panel: no test runs")
        return
    if not runner.stop_service():
        out("could not stop every player: no test runs")
        return
    os.makedirs(WORK, exist_ok=True)
    cap = flag(flags, "--limit-refresh", "0")
    bits = flag(flags, "--pwm-bits", "11")
    lsb = flag(flags, "--pwm-lsb-ns", "130")
    slow = flag(flags, "--gpio-slowdown", "2")
    common = ["--show-refresh"]

    out("A. exactly the saved settings (%s-bit, %s ns, slowdown %s, cap %s "
        "Hz), 30 s" % (bits, lsb, slow, cap))
    o, e, c = runner.play("a_saved", names + flags + common
                          + ["--timing-report", "--duration", "30"], 30,
                          watch=True)
    report_run(o, e, c, timing=True)

    out("B. the same with the refresh cap off and a crossfade from 8 s "
        "(shows the natural length of each refresh), 34 s")
    o, e, c = runner.play(
        "b_nocap", names + flags + common
        + ["--limit-refresh", "0", "--timing-report", "--duration", "34",
           "--param", "hold=8", "--param", "fade=12", "--each", "12",
           "--fade", "6"], 34, watch=True)
    report_run(o, e, c, timing=True)

    # Still picture, the Python side idle (one frame a second): what the
    # library and the kernel do by themselves, at several colour depths.
    still = ["panel_test"] + flags + common + ["--limit-refresh", "0",
                                               "--fps", "1", "--duration", "8"]
    sweep = [("c_still", "C. still picture, saved depth (%s-bit, %s ns, "
              "slowdown %s), cap off" % (bits, lsb, slow), [])]
    if not brief:
        sweep.append(("d_11", "D. still picture, full depth: 11-bit, %s ns, "
                      "slowdown %s" % (lsb, slow),
                      ["--pwm-bits", "11", "--pwm-dither-bits", "0"]))
        if slow not in ("1", "2"):
            sweep.append(("e_11_s2", "E. still picture, 11-bit, %s ns, "
                          "slowdown 2" % lsb,
                          ["--pwm-bits", "11", "--pwm-dither-bits", "0",
                           "--gpio-slowdown", "2"]))
        sweep += [
            ("f_11_130", "F. still picture, 11-bit, 130 ns (library defaults)",
             ["--pwm-bits", "11", "--pwm-lsb-ns", "130", "--pwm-dither-bits", "0"]),
            ("g_11_130_d1", "G. still picture, 11-bit, 130 ns, dither bits 1",
             ["--pwm-bits", "11", "--pwm-lsb-ns", "130", "--pwm-dither-bits", "1"]),
            ("h_11_130_d2", "H. still picture, 11-bit, 130 ns, dither bits 2",
             ["--pwm-bits", "11", "--pwm-lsb-ns", "130", "--pwm-dither-bits", "2"]),
        ]
    for label, title, extra in sweep:
        out(title)
        o, e, c = runner.play(label, still + extra, 8)
        report_run(o, e, c)


# --- every animation of the playlist ---------------------------------------

EACH_S, FADE_S = 6.0, 2.0   # seconds per animation, and of that the crossfade


def playlist_check(runner, number):
    """Play every animation of the saved playlist for a few seconds with the
    saved settings, and say for each whether the refresh stayed steady and
    the frames came on time."""
    names, flags, from_conf = saved_args()
    say("%d. EVERY ANIMATION IN THE PLAYLIST (service stopped; every panel "
        "refresh is timed)" % number)
    if not from_conf:
        out("no settings found in %s, using the usual ones" % CONF)
    if flag(flags, "--device", "arduino") != "hub75":
        out("the saved settings are not for the HUB75 panel: nothing to check")
        return
    if not runner.stop_service():
        out("could not stop every player: nothing checked")
        return
    os.makedirs(WORK, exist_ok=True)
    n = len(names)
    try:
        fps = float(flag(flags, "--fps", "60"))
    except ValueError:
        fps = 60.0
    try:
        turned = float(flag(flags, "--hue-shift", "0")) != 0.0
    except ValueError:
        turned = False
    # After one pass through the list the player turns the colours, which is
    # more work per frame: play the first few again to cover that.
    again = min(3, n) if (turned and n > 1) else 0
    rows = (n + again) if n > 1 else 5
    seconds = int(rows * EACH_S)
    out("settings: %s-bit, %s ns, slowdown %s, cap %s Hz, %s frames a second; "
        "%d animation(s), %g s each, about %.1f minutes"
        % (flag(flags, "--pwm-bits", "11"), flag(flags, "--pwm-lsb-ns", "130"),
           flag(flags, "--gpio-slowdown", "2"),
           flag(flags, "--limit-refresh", "0"), ("%g" % fps), n, EACH_S,
           seconds / 60.0))
    o, e, code = runner.play(
        "p_playlist", names + flags
        + ["--show-refresh", "--timing-report", "--timing-every",
           "%g" % EACH_S, "--each", "%g" % EACH_S, "--fade", "%g" % FADE_S,
           "--duration", str(seconds)], seconds)

    # Refreshes, by the row (animation) they fell in.
    us = refresh_times(o)
    t, kept = 0.0, []
    for u in us:
        t += u
        if t >= 1.5e6:                  # the first moments are start-up
            # Anything after the last row counts in the last row, so the
            # result below covers every refresh of the run.
            kept.append((min(rows - 1, int(t / 1e6 // EACH_S)), u))
    if len(kept) < 50:
        out("  too few refreshes captured (%d): no result" % len(kept))
        report_run(o, e, code, timing=True)
        return
    med = pct([u for _, u in kept], 0.5)
    per = {}
    for k, u in kept:
        r = per.setdefault(k, [0, 0, 0.0])
        r[0] += 1
        if u - med > 0.02 * med:
            r[1] += 1
        r[2] = max(r[2], u - med)

    # Frames, by row, from the player's own report.
    text = "\n".join(text_lines(o, 4000, width=100000))
    m = re.search(r"timing_every: seconds=\S+ \S+ (.*)", text)
    frames = []
    if m:
        for item in m.group(1).split():
            try:
                a, b, c, d = item.split(",")
                frames.append((int(a), int(b), float(c), float(d)))
            except ValueError:
                frames.append(None)

    if n > 1:
        out("In the first %g s of each row the animation before it is still "
            "fading out, so two are being drawn. One late frame at the start "
            "of a row is that animation being set up." % FADE_S)
    row = "  %-34s  %6s  %4s  %-17s  %9s  %7s  %s"
    out(row % ("animation", "frames", "late", "work per frame ms", "refreshes",
               "over 2%", "longest"))
    out(row % ("", "", "", "median / longest", "", "long", "over"))
    want = fps * EACH_S
    unsteady, slow = [], []
    for k in range(rows):
        if n > 1:
            label = names[k % n] + (" (colours turned)" if k >= n else "")
        else:
            label = "%s, %d-%d s" % (names[0], k * EACH_S, (k + 1) * EACH_S)
        f = frames[k] if k < len(frames) else None
        r = per.get(k)
        out(row
            % (label[:34],
               f[0] if f else "?", f[1] if f else "?",
               ("%.1f / %.1f" % (f[2], f[3])) if f else "?",
               r[0] if r else 0, r[1] if r else "?",
               ("+%.0f us" % r[2]) if r else "?"))
        if r and r[1]:
            unsteady.append("%s (%d, longest +%.0f us)" % (label, r[1], r[2]))
        if f and (f[0] < 0.95 * want or f[1] >= 3):
            slow.append("%s (%d of %.0f frames, %d late)"
                        % (label, f[0], want, f[1]))
    out("the whole run:")
    for ln in refresh_summary(us):
        out(ln)
    t = re.findall(r"timing: frames=.*", text)
    out("  player " + (t[-1] if t else "timing: not reported"))
    err = text_lines(e)
    if code not in (0, None) or err:
        out("  exit code %s%s" % (code, "; messages:" if err else ""))
        for ln in err:
            out("    | " + ln)
    def listed(items):
        more = len(items) - 8
        return "; ".join(items[:8]) + (
            "; and %d more in the table" % more if more > 0 else "")
    out("RESULT, refresh: " + (
        "steady for every animation (no refresh more than 2%% long; typical "
        "%.1f Hz)" % (1e6 / med) if not unsteady else
        "%d of %d rows had refreshes more than 2%% long: %s"
        % (len(unsteady), rows, listed(unsteady))))
    out("RESULT, frames: " + (
        "every animation was shown at the full %g frames a second" % fps
        if not slow else
        "%d of %d rows fell short of %g frames a second or had 3 or more "
        "late frames: %s" % (len(slow), rows, fps, listed(slow))))
    out(in_use_result(fps))
    if not frames:
        out("  (the player gave no per-animation frame figures)")


# --- main ------------------------------------------------------------------

def schedule_later(out_path):
    """Run a second, shorter pass by itself once the box has been on for
    half an hour, so 'just after power-on' and 'later' can be compared."""
    wait = int(LATER_AT_S - uptime_s())
    if wait < 120 or not have("systemd-run") or not out_path:
        return None
    sh(["systemctl", "stop", LATER_UNIT + ".timer", LATER_UNIT + ".service"])
    sh(["systemctl", "reset-failed", LATER_UNIT + ".service"])
    py = sys.executable or "python3"
    cmd = "%s %s --brief >> %s 2>&1" % (
        shlex.quote(py), shlex.quote(os.path.abspath(__file__)),
        shlex.quote(out_path))
    r = subprocess.run(
        ["systemd-run", "--quiet", "--unit", LATER_UNIT,
         "--on-active=%ds" % wait, "--timer-property=AccuracySec=1s",
         "/bin/sh", "-c", cmd],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return wait if r.returncode == 0 else None


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--brief", action="store_true",
                    help="the shorter second pass (no system facts, no "
                         "colour-depth runs)")
    ap.add_argument("--playlist", action="store_true",
                    help="only check every animation of the saved playlist, "
                         "a few seconds each, with the saved settings")
    ap.add_argument("--no-runs", action="store_true",
                    help="only look; do not stop the service or play test runs")
    ap.add_argument("--no-later", action="store_true",
                    help="do not schedule the second pass")
    ap.add_argument("--out", default="",
                    help="file this report is being saved to (the second "
                         "pass appends to it)")
    args = ap.parse_args()

    if hasattr(os, "geteuid") and os.geteuid() != 0:
        out("Please start this with:  bash %s/measure.sh" % HUB)
        return 1

    def bail(signum, frame):
        raise SystemExit(130)
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, bail)

    out("LIGHT BOX %s%s, taken %.1f minutes after power-on"
        % ("PLAYLIST CHECK" if args.playlist else "MEASUREMENT",
           " (second pass)" if args.brief else "", uptime_s() / 60.0))
    if args.playlist:
        args.brief = args.no_later = True
        if have("systemctl") and sh(
                ["systemctl", "is-active", LATER_UNIT + ".timer"]).strip() \
                == "active":
            # Two players at once would spoil both measurements.
            sh(["systemctl", "stop", LATER_UNIT + ".timer"])
            out("NOTE: a second measurement pass was still waiting to run; "
                "cancelled it so the two cannot overlap")
    runner = Runner()
    try:
        as_found()
        if args.playlist:
            if not args.no_runs:
                playlist_check(runner, 2)
        else:
            if not args.brief:
                facts()
            if not args.no_runs:
                timed_runs(runner, args.brief)
    finally:
        runner.restore()
    if not args.no_runs:
        time.sleep(3)
        say("%d. AFTERWARDS" % (3 if args.playlist else 4))
        out("players running again: %d; service: %s"
            % (len(players()),
               sh(["systemctl", "is-active", "lightbox"]).strip() or "?"))
        power_report()
    wait = None
    if not (args.brief or args.no_later or args.no_runs):
        wait = schedule_later(args.out)
    out("")
    if wait:
        out("FIRST PASS DONE. Leave the box switched on. A second, shorter "
            "pass runs by itself in %d minutes (the picture changes for "
            "about a minute and a half). After that, show the whole report "
            "with:  cat %s" % (round(wait / 60.0), args.out))
    else:
        out("END OF %s" % ("PLAYLIST CHECK" if args.playlist else
                           "MEASUREMENT (second pass)" if args.brief else
                           "MEASUREMENT"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
