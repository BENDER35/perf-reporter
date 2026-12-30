# perf-reporter

Cross-platform tool (CLI + GUI) to collect system performance reports and send them by email on a schedule chosen by the user.

Works on:
- Linux
- macOS
- FreeBSD
- Windows

It can send reports to common mailbox providers such as **Gmail** and **Hotmail/Outlook** using SMTP (with app passwords where required).

## Features

- Collects performance metrics: uptime, load, CPU, memory, disk, top processes.
- Sends reports by email via SMTP (STARTTLS/SSL).
- User-defined schedule: every N minutes, hourly, daily, weekly.
- Installs/removes schedule using the native OS scheduler:
  - Linux/FreeBSD: `cron` (`crontab`)
  - macOS: `launchd` (LaunchAgent)
  - Windows: Task Scheduler (`schtasks`)
- GUI (Tkinter) and CLI.
- Config stored locally in `~/.config/perf-reporter/config.json` (password masked in `--show-config`).

## Repository layout

- `src/perf_reporter.py` - main cross-platform script (CLI + GUI)
- `src/perf_reporter_gui.py` - GUI launcher
- `scripts/perf-reporter.sh` - Linux/macOS/FreeBSD launcher
- `scripts/perf-reporter.ps1` - Windows PowerShell launcher
- `scripts/perf-reporter.bat` - Windows CMD launcher
- `scripts/install_linux.sh` - user-local install for Linux/FreeBSD
- `docs/` - guides (ES/EN/AST)

## Requirements

- Python 3.8+ (standard library only; no pip packages required)
- For GUI: Tkinter (`python3-tk` on some Linux distros)
- For scheduling:
  - Linux/FreeBSD: `crontab` available
  - macOS: `launchctl` (built-in)
  - Windows: `schtasks` (built-in)

## Quick start (CLI)

Show a report locally (no email):

```bash
python3 src/perf_reporter.py --report-only
```

Configure SMTP (example Gmail):

```bash
python3 src/perf_reporter.py \
  --set smtp_host smtp.gmail.com \
  --set smtp_port 587 \
  --set smtp_user you@gmail.com \
  --set smtp_password "YOUR_APP_PASSWORD" \
  --set from_addr you@gmail.com \
  --set to_addrs "you@gmail.com,other@hotmail.com" \
  --set use_tls true
```

Send a test email:

```bash
python3 src/perf_reporter.py --send-test
```

Send a real report now:

```bash
python3 src/perf_reporter.py --run
```

## Scheduling

Configure schedule (example: daily at 08:30):

```bash
python3 src/perf_reporter.py --set schedule.enabled true --set schedule.frequency daily --set schedule.time 08:30
python3 src/perf_reporter.py --install-schedule
```

Other examples:

```bash
# Every 15 minutes
python3 src/perf_reporter.py --set schedule.frequency every_n_minutes --set schedule.every_n_minutes 15 --install-schedule

# Weekly (Monday 07:00)
python3 src/perf_reporter.py --set schedule.frequency weekly --set schedule.weekday mon --set schedule.time 07:00 --install-schedule
```

Remove schedule:

```bash
python3 src/perf_reporter.py --remove-schedule
```

Dry-run (show what will be installed):

```bash
python3 src/perf_reporter.py --dry-run-schedule
```

## GUI

```bash
python3 src/perf_reporter.py --gui
```

The GUI lets you set SMTP details, recipients, frequency/time, preview the report, send a test, and install/remove the OS schedule.

## SMTP settings (common providers)

### Gmail
- Host: `smtp.gmail.com`
- Port: `587`
- TLS: `true` (STARTTLS)
- Username: your Gmail address
- Password: **App Password** (requires 2-Step Verification). Normal account password usually will not work.

### Hotmail / Outlook.com / Office 365 personal
- Host: `smtp.office365.com`
- Port: `587`
- TLS: `true` (STARTTLS)
- Username: your Outlook/Hotmail address
- Password: your account password or app password depending on your account security settings.

> Note: Providers may require app passwords or SMTP AUTH to be enabled. If sending fails, check the provider's SMTP/security settings.

## Windows usage

PowerShell:

```powershell
python .\src\perf_reporter.py --gui
# or
.\scripts\perf-reporter.ps1 --run
```

CMD:

```bat
scripts\perf-reporter.bat --report-only
```

## macOS usage

```bash
python3 src/perf_reporter.py --gui
# or
./scripts/perf-reporter.sh --install-schedule
```

## FreeBSD usage

```bash
python3 src/perf_reporter.py --report-only
./scripts/perf-reporter.sh --run
```

Make sure `cron` is enabled (e.g. `service cron enable && service cron start` depending on your setup).

## Security notes

- The config file is stored at `~/.config/perf-reporter/config.json` with permissions `0600` on POSIX systems.
- Prefer app passwords over your main account password.
- Do not commit your real config/password to git.

## Testing performed

- `python3 -m py_compile src/perf_reporter.py` (syntax check)
- `python3 src/perf_reporter.py --report-only` (report generation on Linux)
- Local SMTP send test using a dummy localhost SMTP server (verifies message composition and delivery path)

## License

MIT (see `LICENSE`).
