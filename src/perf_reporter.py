#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
perf_reporter.py - Cross-platform performance report mailer.
Supports: Linux, macOS, FreeBSD, Windows.
Modes: CLI and GUI (tkinter).

Collects system performance metrics and sends them by email via SMTP.
Can install/remove scheduled tasks at a user-defined interval.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import getpass
import json
import os
import platform
import shutil
import smtplib
import socket
import ssl
import subprocess
import sys
import traceback
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

APP_NAME = "perf-reporter"
CONFIG_DIR = Path.home() / ".config" / "perf-reporter"
CONFIG_FILE = CONFIG_DIR / "config.json"
LOG_FILE = CONFIG_DIR / "perf-reporter.log"

DEFAULT_CONFIG: Dict[str, Any] = {
    "smtp_host": "smtp.gmail.com",
    "smtp_port": 587,
    "smtp_user": "",
    "smtp_password": "",
    "use_tls": True,
    "from_addr": "",
    "to_addrs": [],
    "subject_prefix": "[PerfReport]",
    "schedule": {
        "enabled": False,
        "frequency": "daily",  # hourly, daily, weekly, every_n_minutes
        "every_n_minutes": 60,
        "time": "08:00",  # HH:MM for daily/weekly
        "weekday": "mon",  # for weekly: mon..sun
    },
    "report": {
        "include_cpu": True,
        "include_memory": True,
        "include_disk": True,
        "include_uptime": True,
        "include_load": True,
        "include_processes": True,
        "process_count": 10,
    },
}


# ------------------------- utilities -------------------------

def ensure_config_dir() -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)


def log(msg: str) -> None:
    ensure_config_dir()
    ts = _dt.datetime.now().isoformat(timespec="seconds")
    line = f"[{ts}] {msg}"
    try:
        with LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def load_config() -> Dict[str, Any]:
    if not CONFIG_FILE.exists():
        return json.loads(json.dumps(DEFAULT_CONFIG))
    try:
        with CONFIG_FILE.open("r", encoding="utf-8") as f:
            data = json.load(f)
        # merge defaults
        cfg = json.loads(json.dumps(DEFAULT_CONFIG))
        deep_update(cfg, data)
        return cfg
    except Exception as e:
        log(f"Error loading config: {e}")
        return json.loads(json.dumps(DEFAULT_CONFIG))


def deep_update(base: Dict[str, Any], extra: Dict[str, Any]) -> Dict[str, Any]:
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            deep_update(base[k], v)
        else:
            base[k] = v
    return base


def save_config(cfg: Dict[str, Any]) -> None:
    ensure_config_dir()
    with CONFIG_FILE.open("w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    # tighten permissions on POSIX
    try:
        if os.name != "nt":
            os.chmod(CONFIG_FILE, 0o600)
    except Exception:
        pass
    log("Configuration saved.")


def which(cmd: str) -> Optional[str]:
    return shutil.which(cmd)


def run_cmd(cmd: List[str], timeout: int = 10) -> Tuple[int, str, str]:
    try:
        p = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
            check=False,
        )
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except Exception as e:
        return 1, "", str(e)


def human_bytes(n: float) -> str:
    units = ["B", "KB", "MB", "GB", "TB", "PB"]
    i = 0
    v = float(n)
    while v >= 1024 and i < len(units) - 1:
        v /= 1024.0
        i += 1
    if i == 0:
        return f"{int(v)} {units[i]}"
    return f"{v:.2f} {units[i]}"


# ------------------------- metrics collection -------------------------

def get_hostname() -> str:
    return socket.gethostname()


def collect_uptime() -> str:
    system = platform.system().lower()
    try:
        if system == "windows":
            rc, out, _ = run_cmd(["powershell", "-NoProfile", "-Command",
                                  "(get-date) - (gcim Win32_OperatingSystem).LastBootUpTime | "
                                  "ForEach-Object { $_.ToString() }"])
            if rc == 0 and out:
                return out
            rc, out, _ = run_cmd(["net", "stats", "workstation"])
            for line in out.splitlines():
                if "since" in line.lower() or "desde" in line.lower():
                    return line.strip()
            return "N/A"
        # Linux / macOS / FreeBSD
        if Path("/proc/uptime").exists():
            seconds = float(Path("/proc/uptime").read_text().split()[0])
            return str(_dt.timedelta(seconds=int(seconds)))
        # macOS / BSD fallback
        rc, out, _ = run_cmd(["uptime"])
        return out if out else "N/A"
    except Exception as e:
        return f"error: {e}"


def collect_load() -> str:
    try:
        if hasattr(os, "getloadavg"):
            a1, a5, a15 = os.getloadavg()
            return f"1m={a1:.2f}, 5m={a5:.2f}, 15m={a15:.2f}"
        # Windows
        rc, out, _ = run_cmd(["powershell", "-NoProfile", "-Command",
                              "(Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average).Average"])
        if rc == 0 and out:
            return f"CPU load avg: {out}%"
        return "N/A"
    except Exception as e:
        return f"error: {e}"


def collect_memory() -> str:
    system = platform.system().lower()
    try:
        if system == "linux" and Path("/proc/meminfo").exists():
            info: Dict[str, int] = {}
            for line in Path("/proc/meminfo").read_text().splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    parts = v.strip().split()
                    if parts:
                        # kB
                        info[k.strip()] = int(parts[0]) * 1024
            total = info.get("MemTotal", 0)
            avail = info.get("MemAvailable", info.get("MemFree", 0))
            used = total - avail if total >= avail else 0
            pct = (used / total * 100) if total else 0
            return f"total={human_bytes(total)}, used={human_bytes(used)}, available={human_bytes(avail)} ({pct:.1f}% used)"
        if system in ("darwin", "freebsd"):
            rc, out, _ = run_cmd(["sysctl", "-n", "hw.memsize"])
            total = int(out) if rc == 0 and out.isdigit() else 0
            # vm_stat on mac
            if system == "darwin":
                rc2, vm, _ = run_cmd(["vm_stat"])
                if rc2 == 0 and vm:
                    page_size = 4096
                    for line in vm.splitlines():
                        if "page size of" in line.lower():
                            try:
                                page_size = int("".join(ch for ch in line if ch.isdigit())[-4:] or "4096")
                            except Exception:
                                pass
                    pages = {}
                    for line in vm.splitlines():
                        if ":" in line:
                            k, v = line.split(":", 1)
                            v = v.strip().strip(".")
                            if v.isdigit():
                                pages[k.strip()] = int(v)
                    free = (pages.get("Pages free", 0) + pages.get("Pages inactive", 0) + pages.get("Pages speculative", 0)) * page_size
                    used = total - free if total > free else 0
                    pct = (used / total * 100) if total else 0
                    return f"total={human_bytes(total)}, used~={human_bytes(used)}, free~={human_bytes(free)} ({pct:.1f}% used)"
            # freebsd
            if system == "freebsd":
                rc2, out2, _ = run_cmd(["sysctl", "-n", "vm.stats.vm.v_free_count"])
                rc3, out3, _ = run_cmd(["sysctl", "-n", "hw.pagesize"])
                if rc2 == 0 and rc3 == 0 and out2.isdigit() and out3.isdigit():
                    free = int(out2) * int(out3)
                    used = total - free if total > free else 0
                    pct = (used / total * 100) if total else 0
                    return f"total={human_bytes(total)}, used~={human_bytes(used)}, free~={human_bytes(free)} ({pct:.1f}% used)"
            return f"total={human_bytes(total)}" if total else "N/A"
        if system == "windows":
            ps = ("$os=Get-CimInstance Win32_OperatingSystem;"
                  "$t=$os.TotalVisibleMemorySize*1KB;$f=$os.FreePhysicalMemory*1KB;"
                  "$u=$t-$f; '{0}|{1}|{2}' -f $t,$u,$f")
            rc, out, _ = run_cmd(["powershell", "-NoProfile", "-Command", ps])
            if rc == 0 and "|" in out:
                t, u, f = [float(x) for x in out.strip().split("|")]
                pct = (u / t * 100) if t else 0
                return f"total={human_bytes(t)}, used={human_bytes(u)}, free={human_bytes(f)} ({pct:.1f}% used)"
        return "N/A"
    except Exception as e:
        return f"error: {e}"


def collect_cpu() -> str:
    system = platform.system().lower()
    try:
        if system == "linux":
            # read /proc/stat for a quick sample
            def snap():
                parts = Path("/proc/stat").read_text().splitlines()[0].split()
                vals = list(map(int, parts[1:]))
                idle = vals[3] + (vals[4] if len(vals) > 4 else 0)
                total = sum(vals)
                return idle, total
            import time
            i1, t1 = snap()
            time.sleep(0.3)
            i2, t2 = snap()
            dt = t2 - t1
            di = i2 - i1
            usage = (1 - (di / dt)) * 100 if dt else 0
            cpus = os.cpu_count() or 1
            model = ""
            try:
                for line in Path("/proc/cpuinfo").read_text().splitlines():
                    if line.lower().startswith("model name"):
                        model = line.split(":", 1)[1].strip()
                        break
            except Exception:
                pass
            extra = f", model={model}" if model else ""
            return f"usage~={usage:.1f}% over 0.3s, logical_cpus={cpus}{extra}"
        if system == "darwin":
            rc, out, _ = run_cmd(["top", "-l", "1", "-n", "0"])
            for line in out.splitlines():
                if "CPU usage" in line:
                    return line.strip()
            cpus = os.cpu_count() or 1
            return f"logical_cpus={cpus}"
        if system == "freebsd":
            rc, out, _ = run_cmd(["top", "-b", "-d", "1"])
            for line in out.splitlines():
                if "CPU:" in line:
                    return line.strip()
            return f"logical_cpus={os.cpu_count() or 1}"
        if system == "windows":
            rc, out, _ = run_cmd(["powershell", "-NoProfile", "-Command",
                                  "(Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average).Average"])
            cpus = os.cpu_count() or 1
            if rc == 0 and out:
                return f"usage={out.strip()}%, logical_cpus={cpus}"
            return f"logical_cpus={cpus}"
        return f"logical_cpus={os.cpu_count() or 1}"
    except Exception as e:
        return f"error: {e}"


def collect_disks() -> str:
    system = platform.system().lower()
    lines: List[str] = []
    try:
        if system == "windows":
            ps = ("Get-CimInstance Win32_LogicalDisk -Filter \"DriveType=3\" | "
                  "ForEach-Object { '{0}|{1}|{2}' -f $_.DeviceID,$_.Size,$_.FreeSpace }")
            rc, out, _ = run_cmd(["powershell", "-NoProfile", "-Command", ps], timeout=15)
            if rc == 0 and out:
                for line in out.splitlines():
                    line = line.strip()
                    if "|" not in line:
                        continue
                    dev, size, free = line.split("|")
                    try:
                        size_i = int(float(size))
                        free_i = int(float(free))
                        used = size_i - free_i
                        pct = (used / size_i * 100) if size_i else 0
                        lines.append(f"{dev} total={human_bytes(size_i)} used={human_bytes(used)} free={human_bytes(free_i)} ({pct:.1f}%)")
                    except Exception:
                        lines.append(line)
            return "\n".join(lines) if lines else "N/A"
        # POSIX: use df
        rc, out, _ = run_cmd(["df", "-kP"], timeout=15)
        if rc == 0 and out:
            rows = out.splitlines()
            for row in rows[1:]:
                parts = row.split()
                if len(parts) < 6:
                    continue
                fs, blocks, used, avail, pct, mount = parts[0], parts[1], parts[2], parts[3], parts[4], parts[5]
                # skip pseudo fs
                if fs.startswith("tmpfs") or fs.startswith("devtmpfs") or fs == "overlay":
                    continue
                try:
                    total_b = int(blocks) * 1024
                    used_b = int(used) * 1024
                    avail_b = int(avail) * 1024
                    lines.append(f"{mount} ({fs}) total={human_bytes(total_b)} used={human_bytes(used_b)} free={human_bytes(avail_b)} ({pct})")
                except Exception:
                    lines.append(row)
        return "\n".join(lines) if lines else "N/A"
    except Exception as e:
        return f"error: {e}"


def collect_top_processes(n: int = 10) -> str:
    system = platform.system().lower()
    try:
        if system == "windows":
            ps = (f"Get-Process | Sort-Object CPU -Descending | Select-Object -First {n} "
                  "Id,ProcessName,@{Name='CPU';Expression={[math]::Round($_.CPU,2)}},"
                  "@{Name='MemMB';Expression={[math]::Round($_.WorkingSet64/1MB,1)}} | "
                  "Format-Table -HideTableHeaders | Out-String -Width 200")
            rc, out, _ = run_cmd(["powershell", "-NoProfile", "-Command", ps], timeout=20)
            return out.strip() if rc == 0 and out.strip() else "N/A"
        # POSIX
        # try ps with portable-ish flags
        rc, out, _ = run_cmd(["ps", "-eo", "pid,pcpu,pmem,comm"], timeout=15)
        if rc == 0 and out:
            rows = out.splitlines()
            header = rows[0] if rows else ""
            body = rows[1:]
            # sort by cpu desc
            def key(r):
                parts = r.split(None, 3)
                if len(parts) < 2:
                    return 0.0
                try:
                    return float(parts[1])
                except Exception:
                    return 0.0
            body.sort(key=key, reverse=True)
            top = body[:n]
            return "\n".join([header] + top)
        # mac/bsd fallback
        rc, out, _ = run_cmd(["ps", "aux"], timeout=15)
        if rc == 0 and out:
            return "\n".join(out.splitlines()[: n + 1])
        return "N/A"
    except Exception as e:
        return f"error: {e}"


def build_report(cfg: Dict[str, Any]) -> str:
    report_cfg = cfg.get("report", {})
    now = _dt.datetime.now().astimezone().isoformat(timespec="seconds")
    host = get_hostname()
    system = platform.platform()
    py = platform.python_version()

    sections: List[str] = []
    sections.append(f"Performance Report - {host}")
    sections.append("=" * 60)
    sections.append(f"Generated: {now}")
    sections.append(f"Host: {host}")
    sections.append(f"System: {system}")
    sections.append(f"Python: {py}")
    sections.append("")

    if report_cfg.get("include_uptime", True):
        sections.append("[Uptime]")
        sections.append(collect_uptime())
        sections.append("")

    if report_cfg.get("include_load", True):
        sections.append("[Load]")
        sections.append(collect_load())
        sections.append("")

    if report_cfg.get("include_cpu", True):
        sections.append("[CPU]")
        sections.append(collect_cpu())
        sections.append("")

    if report_cfg.get("include_memory", True):
        sections.append("[Memory]")
        sections.append(collect_memory())
        sections.append("")

    if report_cfg.get("include_disk", True):
        sections.append("[Disk]")
        sections.append(collect_disks())
        sections.append("")

    if report_cfg.get("include_processes", True):
        n = int(report_cfg.get("process_count", 10) or 10)
        sections.append(f"[Top Processes by CPU] (top {n})")
        sections.append(collect_top_processes(n))
        sections.append("")

    sections.append("--")
    sections.append(f"Generated by {APP_NAME}")
    return "\n".join(sections)


# ------------------------- email sending -------------------------

def validate_email_config(cfg: Dict[str, Any]) -> List[str]:
    errors = []
    if not cfg.get("smtp_host"):
        errors.append("smtp_host is required")
    if not cfg.get("smtp_port"):
        errors.append("smtp_port is required")
    if not cfg.get("smtp_user"):
        errors.append("smtp_user is required")
    if not cfg.get("smtp_password"):
        errors.append("smtp_password is required (for Gmail use an App Password)")
    from_addr = cfg.get("from_addr") or cfg.get("smtp_user")
    if not from_addr:
        errors.append("from_addr or smtp_user is required")
    to_addrs = cfg.get("to_addrs") or []
    if not to_addrs:
        errors.append("at least one recipient (to_addrs) is required")
    return errors


def send_report(cfg: Dict[str, Any], report_text: Optional[str] = None) -> Tuple[bool, str]:
    errors = validate_email_config(cfg)
    if errors:
        return False, "Config errors: " + "; ".join(errors)

    if report_text is None:
        report_text = build_report(cfg)

    host = cfg["smtp_host"]
    port = int(cfg["smtp_port"])
    user = cfg["smtp_user"]
    password = cfg["smtp_password"]
    use_tls = bool(cfg.get("use_tls", True))
    from_addr = cfg.get("from_addr") or user
    to_addrs = cfg.get("to_addrs") or []
    if isinstance(to_addrs, str):
        to_addrs = [x.strip() for x in to_addrs.replace(";", ",").split(",") if x.strip()]

    subject_prefix = cfg.get("subject_prefix", "[PerfReport]")
    subject = f"{subject_prefix} {get_hostname()} { _dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S') }"

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = from_addr
    msg["To"] = ", ".join(to_addrs)
    msg.set_content(report_text)

    try:
        log(f"Connecting to SMTP {host}:{port} tls={use_tls}")
        if port == 465:
            context = ssl.create_default_context()
            with smtplib.SMTP_SSL(host, port, context=context, timeout=30) as server:
                server.ehlo()
                if user:
                    server.login(user, password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=30) as server:
                server.ehlo()
                if use_tls:
                    context = ssl.create_default_context()
                    server.starttls(context=context)
                    server.ehlo()
                if user:
                    server.login(user, password)
                server.send_message(msg)
        log(f"Report sent to {to_addrs}")
        return True, f"Report sent to: {', '.join(to_addrs)}"
    except Exception as e:
        tb = traceback.format_exc(limit=3)
        log(f"Send failed: {e}\n{tb}")
        return False, f"Send failed: {e}"


# ------------------------- scheduling -------------------------

def _script_command() -> List[str]:
    # Prefer the frozen executable if packaged, else python + script
    if getattr(sys, "frozen", False):
        return [sys.executable, "--run"]
    script = Path(__file__).resolve()
    py = sys.executable or "python3"
    return [py, str(script), "--run"]


def _cron_line(cfg: Dict[str, Any]) -> str:
    sched = cfg.get("schedule", {})
    freq = sched.get("frequency", "daily")
    time_str = sched.get("time", "08:00") or "08:00"
    try:
        hour, minute = [int(x) for x in time_str.split(":", 1)]
    except Exception:
        hour, minute = 8, 0
    cmd = " ".join(_quote_arg(x) for x in _script_command())
    # redirect output to log
    redir = f">> {_quote_arg(str(LOG_FILE))} 2>&1"
    marker = "# perf-reporter"
    if freq == "hourly":
        return f"{minute} * * * * {cmd} {redir} {marker}"
    if freq == "every_n_minutes":
        n = int(sched.get("every_n_minutes", 60) or 60)
        if n <= 0:
            n = 60
        if 60 % n == 0:
            return f"*/{n} * * * * {cmd} {redir} {marker}"
        # fallback: run every minute but guarded by script is not implemented; use hourly
        return f"0 * * * * {cmd} {redir} {marker}"
    if freq == "weekly":
        dow_map = {"sun": 0, "mon": 1, "tue": 2, "wed": 3, "thu": 4, "fri": 5, "sat": 6}
        dow = dow_map.get(str(sched.get("weekday", "mon")).lower()[:3], 1)
        return f"{minute} {hour} * * {dow} {cmd} {redir} {marker}"
    # daily default
    return f"{minute} {hour} * * * {cmd} {redir} {marker}"


def _quote_arg(s: str) -> str:
    if os.name == "nt":
        if " " in s or '"' in s:
            return '"' + s.replace('"', '\\"') + '"'
        return s
    import shlex
    return shlex.quote(s)


def install_schedule(cfg: Dict[str, Any]) -> Tuple[bool, str]:
    system = platform.system().lower()
    try:
        if system == "windows":
            return _install_schedule_windows(cfg)
        if system == "darwin":
            return _install_schedule_launchd(cfg)
        # linux / freebsd: cron
        return _install_schedule_cron(cfg)
    except Exception as e:
        return False, f"Failed to install schedule: {e}"


def remove_schedule() -> Tuple[bool, str]:
    system = platform.system().lower()
    try:
        if system == "windows":
            return _remove_schedule_windows()
        if system == "darwin":
            return _remove_schedule_launchd()
        return _remove_schedule_cron()
    except Exception as e:
        return False, f"Failed to remove schedule: {e}"


def _install_schedule_cron(cfg: Dict[str, Any]) -> Tuple[bool, str]:
    cron = which("crontab")
    if not cron:
        return False, "crontab not found. On Linux/FreeBSD install cron (cronie/vixie-cron) or use systemd timers manually."
    rc, out, _ = run_cmd([cron, "-l"])
    existing = out.splitlines() if rc == 0 else []
    # remove old lines
    existing = [l for l in existing if "perf-reporter" not in l and "# perf-reporter" not in l]
    line = _cron_line(cfg)
    existing.append(line)
    new_content = "\n".join(existing).strip() + "\n"
    p = subprocess.run([cron, "-"], input=new_content, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode != 0:
        return False, f"crontab install failed: {p.stderr.strip()}"
    log(f"Cron installed: {line}")
    return True, f"Cron schedule installed: {line}"


def _remove_schedule_cron() -> Tuple[bool, str]:
    cron = which("crontab")
    if not cron:
        return False, "crontab not found."
    rc, out, _ = run_cmd([cron, "-l"])
    if rc != 0:
        return True, "No crontab to clean."
    existing = [l for l in out.splitlines() if "perf-reporter" not in l and "# perf-reporter" not in l]
    new_content = "\n".join(existing).strip()
    new_content = (new_content + "\n") if new_content else ""
    p = subprocess.run([cron, "-"], input=new_content, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode != 0:
        return False, f"crontab removal failed: {p.stderr.strip()}"
    log("Cron schedule removed.")
    return True, "Cron schedule removed."


def _launchd_plist_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / "com.perf-reporter.agent.plist"


def _install_schedule_launchd(cfg: Dict[str, Any]) -> Tuple[bool, str]:
    sched = cfg.get("schedule", {})
    freq = sched.get("frequency", "daily")
    time_str = sched.get("time", "08:00") or "08:00"
    try:
        hour, minute = [int(x) for x in time_str.split(":", 1)]
    except Exception:
        hour, minute = 8, 0

    cmd = _script_command()
    program_args = "".join(f"        <string>{_xml_escape(x)}</string>\n" for x in cmd)

    interval_block = ""
    if freq == "hourly":
        interval_block = f"""    <key>StartCalendarInterval</key>
    <dict>
        <key>Minute</key>
        <integer>{minute}</integer>
    </dict>"""
    elif freq == "every_n_minutes":
        n = int(sched.get("every_n_minutes", 60) or 60) * 60
        interval_block = f"""    <key>StartInterval</key>
    <integer>{n}</integer>"""
    elif freq == "weekly":
        dow_map = {"sun": 0, "mon": 1, "tue": 2, "wed": 3, "thu": 4, "fri": 5, "sat": 6}
        dow = dow_map.get(str(sched.get("weekday", "mon")).lower()[:3], 1)
        interval_block = f"""    <key>StartCalendarInterval</key>
    <dict>
        <key>Weekday</key>
        <integer>{dow}</integer>
        <key>Hour</key>
        <integer>{hour}</integer>
        <key>Minute</key>
        <integer>{minute}</integer>
    </dict>"""
    else:  # daily
        interval_block = f"""    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key>
        <integer>{hour}</integer>
        <key>Minute</key>
        <integer>{minute}</integer>
    </dict>"""

    plist = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.perf-reporter.agent</string>
    <key>ProgramArguments</key>
    <array>
{program_args}    </array>
{interval_block}
    <key>StandardOutPath</key>
    <string>{_xml_escape(str(LOG_FILE))}</string>
    <key>StandardErrorPath</key>
    <string>{_xml_escape(str(LOG_FILE))}</string>
    <key>RunAtLoad</key>
    <false/>
</dict>
</plist>
"""
    path = _launchd_plist_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(plist, encoding="utf-8")
    # reload
    uid = os.getuid()
    run_cmd(["launchctl", "bootout", f"gui/{uid}", str(path)])
    rc, out, err = run_cmd(["launchctl", "bootstrap", f"gui/{uid}", str(path)])
    if rc != 0:
        # fallback to legacy load
        run_cmd(["launchctl", "unload", str(path)])
        rc2, out2, err2 = run_cmd(["launchctl", "load", str(path)])
        if rc2 != 0:
            return False, f"launchctl load failed: {err2 or err}"
    log(f"launchd installed: {path}")
    return True, f"launchd schedule installed: {path}"


def _remove_schedule_launchd() -> Tuple[bool, str]:
    path = _launchd_plist_path()
    if not path.exists():
        return True, "No launchd agent found."
    uid = os.getuid()
    run_cmd(["launchctl", "bootout", f"gui/{uid}", str(path)])
    run_cmd(["launchctl", "unload", str(path)])
    try:
        path.unlink()
    except Exception:
        pass
    log("launchd schedule removed.")
    return True, "launchd schedule removed."


def _xml_escape(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&apos;")


def _install_schedule_windows(cfg: Dict[str, Any]) -> Tuple[bool, str]:
    sched = cfg.get("schedule", {})
    freq = sched.get("frequency", "daily")
    time_str = sched.get("time", "08:00") or "08:00"
    try:
        hour, minute = [int(x) for x in time_str.split(":", 1)]
    except Exception:
        hour, minute = 8, 0
    st = f"{hour:02d}:{minute:02d}"
    task_name = "PerfReporter"

    cmd = _script_command()
    # schtasks /TR needs a single command string
    tr = " ".join(_quote_arg(x) for x in cmd)

    # build args
    base = ["schtasks", "/Create", "/F", "/TN", task_name, "/TR", tr]
    if freq == "hourly":
        base += ["/SC", "HOURLY", "/MO", "1", "/ST", st]
    elif freq == "every_n_minutes":
        n = int(sched.get("every_n_minutes", 60) or 60)
        base += ["/SC", "MINUTE", "/MO", str(n)]
    elif freq == "weekly":
        day_map = {"mon": "MON", "tue": "TUE", "wed": "WED", "thu": "THU", "fri": "FRI", "sat": "SAT", "sun": "SUN"}
        dow = day_map.get(str(sched.get("weekday", "mon")).lower()[:3], "MON")
        base += ["/SC", "WEEKLY", "/D", dow, "/ST", st]
    else:
        base += ["/SC", "DAILY", "/ST", st]

    rc, out, err = run_cmd(base, timeout=20)
    if rc != 0:
        return False, f"schtasks failed: {err or out}"
    log(f"Windows task installed: {task_name}")
    return True, f"Windows scheduled task installed: {task_name} ({freq} at {st})"


def _remove_schedule_windows() -> Tuple[bool, str]:
    rc, out, err = run_cmd(["schtasks", "/Delete", "/TN", "PerfReporter", "/F"], timeout=20)
    if rc != 0:
        # not fatal if not exists
        if "cannot find" in (err + out).lower() or "no se" in (err + out).lower():
            return True, "No Windows scheduled task found."
        return False, f"schtasks delete failed: {err or out}"
    log("Windows task removed.")
    return True, "Windows scheduled task removed."


# ------------------------- CLI -------------------------

def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="perf-reporter",
        description="Collect system performance metrics and email them on a schedule (Linux/macOS/FreeBSD/Windows)."
    )
    p.add_argument("--run", action="store_true", help="Collect and send a report now (uses saved config).")
    p.add_argument("--report-only", action="store_true", help="Print report to stdout, do not send email.")
    p.add_argument("--send-test", action="store_true", help="Send a small test email using saved config.")
    p.add_argument("--show-config", action="store_true", help="Show current config (password masked).")
    p.add_argument("--config-path", action="store_true", help="Print config file path.")
    p.add_argument("--set", nargs=2, metavar=("KEY", "VALUE"), action="append",
                   help="Set a config value (dot notation). Examples: --set smtp_host smtp.gmail.com --set smtp_port 587 --set to_addrs a@gmail.com,b@hotmail.com")
    p.add_argument("--install-schedule", action="store_true", help="Install/update the OS schedule from config.")
    p.add_argument("--remove-schedule", action="store_true", help="Remove the OS schedule.")
    p.add_argument("--gui", action="store_true", help="Launch the graphical interface.")
    p.add_argument("--dry-run-schedule", action="store_true", help="Show the schedule command/entry that would be installed.")
    return p.parse_args(argv)


def mask_config(cfg: Dict[str, Any]) -> Dict[str, Any]:
    c = json.loads(json.dumps(cfg))
    if c.get("smtp_password"):
        c["smtp_password"] = "***masked***"
    return c


def set_config_value(cfg: Dict[str, Any], key: str, value: str) -> None:
    # handle some typed fields
    if key == "to_addrs":
        v: Any = [x.strip() for x in value.replace(";", ",").split(",") if x.strip()]
    elif key == "smtp_port":
        v = int(value)
    elif key in ("use_tls", "schedule.enabled"):
        v = value.strip().lower() in ("1", "true", "yes", "y", "on")
    elif key == "schedule.every_n_minutes" or key == "report.process_count":
        v = int(value)
    elif key.startswith("report.include_"):
        v = value.strip().lower() in ("1", "true", "yes", "y", "on")
    else:
        v = value

    parts = key.split(".")
    ref = cfg
    for p in parts[:-1]:
        if p not in ref or not isinstance(ref[p], dict):
            ref[p] = {}
        ref = ref[p]
    ref[parts[-1]] = v


def dry_run_schedule(cfg: Dict[str, Any]) -> str:
    system = platform.system().lower()
    if system == "windows":
        return "Windows: schtasks task 'PerfReporter' will be created. Use --install-schedule to apply."
    if system == "darwin":
        return f"macOS launchd plist: {_launchd_plist_path()}\nCommand: {' '.join(_quote_arg(x) for x in _script_command())}"
    return f"Cron line: {_cron_line(cfg)}"


def cli_main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    cfg = load_config()

    if args.config_path:
        print(str(CONFIG_FILE))
        return 0

    if args.set:
        for k, v in args.set:
            set_config_value(cfg, k, v)
        save_config(cfg)
        print("Config updated.")
        # continue to other actions if any

    if args.show_config:
        print(json.dumps(mask_config(cfg), indent=2, ensure_ascii=False))
        return 0

    if args.dry_run_schedule:
        print(dry_run_schedule(cfg))
        return 0

    if args.remove_schedule:
        ok, msg = remove_schedule()
        print(msg)
        return 0 if ok else 2

    if args.install_schedule:
        ok, msg = install_schedule(cfg)
        print(msg)
        return 0 if ok else 2

    if args.report_only:
        print(build_report(cfg))
        return 0

    if args.send_test:
        test_cfg = json.loads(json.dumps(cfg))
        ok, msg = send_report(test_cfg, report_text=f"Perf Reporter test email\nHost: {get_hostname()}\nTime: {_dt.datetime.now().isoformat(timespec='seconds')}\n\nThis is a test message from perf-reporter.")
        print(msg)
        return 0 if ok else 2

    if args.run:
        ok, msg = send_report(cfg)
        print(msg)
        return 0 if ok else 2

    if args.gui:
        return gui_main(cfg)

    # default: show help + hint
    parse_args(["-h"])
    return 0


# ------------------------- GUI -------------------------

def gui_main(cfg: Dict[str, Any]) -> int:
    try:
        import tkinter as tk
        from tkinter import ttk, messagebox, scrolledtext
    except Exception as e:
        print("GUI unavailable (tkinter not installed). Use CLI mode. Error:", e)
        return 3

    cfg_local = json.loads(json.dumps(cfg))

    root = tk.Tk()
    root.title("Perf Reporter - Performance Report Mailer")
    root.geometry("860x720")

    notebook = ttk.Notebook(root)
    notebook.pack(fill="both", expand=True, padx=8, pady=8)

    tab_cfg = ttk.Frame(notebook)
    tab_sched = ttk.Frame(notebook)
    tab_report = ttk.Frame(notebook)
    tab_run = ttk.Frame(notebook)
    notebook.add(tab_cfg, text="Email / SMTP")
    notebook.add(tab_sched, text="Schedule")
    notebook.add(tab_report, text="Report Options")
    notebook.add(tab_run, text="Run / Preview")

    # --- Email tab
    frm = ttk.Frame(tab_cfg, padding=10)
    frm.pack(fill="both", expand=True)

    vars_map = {}

    def add_row(row, label, key, show=None, width=50):
        ttk.Label(frm, text=label).grid(row=row, column=0, sticky="w", pady=4)
        var = tk.StringVar(value=str(cfg_local.get(key, "")))
        ent = ttk.Entry(frm, textvariable=var, width=width, show=show)
        ent.grid(row=row, column=1, sticky="we", pady=4)
        vars_map[key] = var
        return var

    frm.columnconfigure(1, weight=1)
    add_row(0, "SMTP Host", "smtp_host")
    add_row(1, "SMTP Port", "smtp_port")
    add_row(2, "SMTP User (email)", "smtp_user")
    add_row(3, "SMTP Password / App Password", "smtp_password", show="*")
    add_row(4, "From Address", "from_addr")
    add_row(5, "To Addresses (comma separated)", "to_addrs")
    add_row(6, "Subject Prefix", "subject_prefix")

    use_tls_var = tk.BooleanVar(value=bool(cfg_local.get("use_tls", True)))
    ttk.Checkbutton(frm, text="Use STARTTLS (recommended for port 587)", variable=use_tls_var).grid(row=7, column=1, sticky="w", pady=4)

    ttk.Label(frm, text="Tip: For Gmail, enable 2FA and use an App Password. For Hotmail/Outlook use smtp.office365.com:587.", foreground="#444").grid(row=8, column=0, columnspan=2, sticky="w", pady=(10,4))

    # --- Schedule tab
    frm2 = ttk.Frame(tab_sched, padding=10)
    frm2.pack(fill="both", expand=True)
    sched = cfg_local.get("schedule", {})

    enabled_var = tk.BooleanVar(value=bool(sched.get("enabled", False)))
    ttk.Checkbutton(frm2, text="Enable schedule (install in OS scheduler)", variable=enabled_var).grid(row=0, column=0, columnspan=2, sticky="w", pady=4)

    ttk.Label(frm2, text="Frequency").grid(row=1, column=0, sticky="w", pady=4)
    freq_var = tk.StringVar(value=sched.get("frequency", "daily"))
    freq_combo = ttk.Combobox(frm2, textvariable=freq_var, values=["every_n_minutes", "hourly", "daily", "weekly"], state="readonly", width=30)
    freq_combo.grid(row=1, column=1, sticky="w", pady=4)

    ttk.Label(frm2, text="Every N minutes (for every_n_minutes)").grid(row=2, column=0, sticky="w", pady=4)
    nmin_var = tk.StringVar(value=str(sched.get("every_n_minutes", 60)))
    ttk.Entry(frm2, textvariable=nmin_var, width=10).grid(row=2, column=1, sticky="w", pady=4)

    ttk.Label(frm2, text="Time HH:MM (daily/weekly/hourly minute)").grid(row=3, column=0, sticky="w", pady=4)
    time_var = tk.StringVar(value=sched.get("time", "08:00"))
    ttk.Entry(frm2, textvariable=time_var, width=10).grid(row=3, column=1, sticky="w", pady=4)

    ttk.Label(frm2, text="Weekday (weekly)").grid(row=4, column=0, sticky="w", pady=4)
    weekday_var = tk.StringVar(value=sched.get("weekday", "mon"))
    ttk.Combobox(frm2, textvariable=weekday_var, values=["mon","tue","wed","thu","fri","sat","sun"], state="readonly", width=10).grid(row=4, column=1, sticky="w", pady=4)

    ttk.Label(frm2, text="Note: On Linux/FreeBSD uses cron; on macOS uses launchd; on Windows uses Task Scheduler.", foreground="#444").grid(row=5, column=0, columnspan=2, sticky="w", pady=(10,4))

    # --- Report tab
    frm3 = ttk.Frame(tab_report, padding=10)
    frm3.pack(fill="both", expand=True)
    rep = cfg_local.get("report", {})
    report_vars = {}
    opts = [
        ("include_uptime", "Include uptime"),
        ("include_load", "Include load average"),
        ("include_cpu", "Include CPU"),
        ("include_memory", "Include memory"),
        ("include_disk", "Include disk usage"),
        ("include_processes", "Include top processes"),
    ]
    for i, (k, label) in enumerate(opts):
        v = tk.BooleanVar(value=bool(rep.get(k, True)))
        ttk.Checkbutton(frm3, text=label, variable=v).grid(row=i, column=0, sticky="w", pady=3)
        report_vars[k] = v
    ttk.Label(frm3, text="Top processes count").grid(row=len(opts), column=0, sticky="w", pady=4)
    proc_count_var = tk.StringVar(value=str(rep.get("process_count", 10)))
    ttk.Entry(frm3, textvariable=proc_count_var, width=10).grid(row=len(opts), column=1, sticky="w", pady=4)

    # --- Run tab
    frm4 = ttk.Frame(tab_run, padding=10)
    frm4.pack(fill="both", expand=True)

    output = scrolledtext.ScrolledText(frm4, height=28)
    output.pack(fill="both", expand=True, pady=(0,8))

    status_var = tk.StringVar(value="Ready.")
    ttk.Label(frm4, textvariable=status_var).pack(anchor="w")

    def collect_ui_config() -> Dict[str, Any]:
        c = json.loads(json.dumps(cfg_local))
        for k, var in vars_map.items():
            val = var.get().strip()
            if k == "smtp_port":
                try:
                    c[k] = int(val)
                except Exception:
                    c[k] = val
            elif k == "to_addrs":
                c[k] = [x.strip() for x in val.replace(";", ",").split(",") if x.strip()]
            else:
                c[k] = val
        c["use_tls"] = bool(use_tls_var.get())
        c.setdefault("schedule", {})
        c["schedule"]["enabled"] = bool(enabled_var.get())
        c["schedule"]["frequency"] = freq_var.get()
        c["schedule"]["time"] = time_var.get().strip()
        c["schedule"]["weekday"] = weekday_var.get()
        try:
            c["schedule"]["every_n_minutes"] = int(nmin_var.get().strip() or "60")
        except Exception:
            c["schedule"]["every_n_minutes"] = 60
        c.setdefault("report", {})
        for k, v in report_vars.items():
            c["report"][k] = bool(v.get())
        try:
            c["report"]["process_count"] = int(proc_count_var.get().strip() or "10")
        except Exception:
            c["report"]["process_count"] = 10
        return c

    def do_save():
        c = collect_ui_config()
        save_config(c)
        status_var.set(f"Saved: {CONFIG_FILE}")
        messagebox.showinfo("Saved", f"Configuration saved to:\n{CONFIG_FILE}")

    def do_preview():
        c = collect_ui_config()
        output.delete("1.0", "end")
        output.insert("end", build_report(c))
        status_var.set("Report preview generated.")

    def do_send():
        c = collect_ui_config()
        save_config(c)
        status_var.set("Sending report...")
        root.update_idletasks()
        ok, msg = send_report(c)
        status_var.set(msg)
        if ok:
            messagebox.showinfo("Sent", msg)
        else:
            messagebox.showerror("Error", msg)

    def do_test():
        c = collect_ui_config()
        save_config(c)
        status_var.set("Sending test email...")
        root.update_idletasks()
        ok, msg = send_report(c, report_text=f"Perf Reporter test email\nHost: {get_hostname()}\nTime: {_dt.datetime.now().isoformat(timespec='seconds')}\n\nThis is a test message from perf-reporter.")
        status_var.set(msg)
        if ok:
            messagebox.showinfo("Test sent", msg)
        else:
            messagebox.showerror("Error", msg)

    def do_install_schedule():
        c = collect_ui_config()
        save_config(c)
        ok, msg = install_schedule(c)
        status_var.set(msg)
        if ok:
            messagebox.showinfo("Schedule installed", msg)
        else:
            messagebox.showerror("Error", msg)

    def do_remove_schedule():
        ok, msg = remove_schedule()
        status_var.set(msg)
        if ok:
            messagebox.showinfo("Schedule removed", msg)
        else:
            messagebox.showerror("Error", msg)

    btns = ttk.Frame(frm4)
    btns.pack(fill="x")
    ttk.Button(btns, text="Save Config", command=do_save).pack(side="left", padx=4)
    ttk.Button(btns, text="Preview Report", command=do_preview).pack(side="left", padx=4)
    ttk.Button(btns, text="Send Test", command=do_test).pack(side="left", padx=4)
    ttk.Button(btns, text="Send Report Now", command=do_send).pack(side="left", padx=4)
    ttk.Button(btns, text="Install Schedule", command=do_install_schedule).pack(side="left", padx=4)
    ttk.Button(btns, text="Remove Schedule", command=do_remove_schedule).pack(side="left", padx=4)

    # initial preview
    try:
        output.insert("end", build_report(cfg_local))
    except Exception:
        pass

    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(cli_main())
