# Didactic Guide (English) — perf-reporter

This guide explains step by step how to use `perf-reporter` to send system performance reports by email (Gmail/Hotmail) on Linux, macOS, FreeBSD, and Windows.

## 1. What does the program do?

1. Collects system metrics (uptime, load, CPU, memory, disks, processes).
2. Builds a plain-text report.
3. Sends it by email via SMTP.
4. (Optional) Schedules itself automatically at the frequency you choose.

## 2. Requirements

- Python 3.8 or newer.
- Access to an SMTP server (Gmail, Outlook/Hotmail, etc.).
- For the GUI: Tkinter.
  - Debian/Ubuntu: `sudo apt install python3-tk`
  - Fedora: `sudo dnf install python3-tkinter`
  - macOS/Windows: usually included.

## 3. First use (easy mode)

### 3.1 View a report without sending email

```bash
python3 src/perf_reporter.py --report-only
```

This confirms the program can read metrics on your system.

### 3.2 Open the graphical interface

```bash
python3 src/perf_reporter.py --gui
```

In the window you can:
- Enter SMTP settings.
- Set recipients (comma-separated).
- Choose frequency and time.
- Save configuration.
- Send a test.
- Install/remove the schedule.

## 4. Configure Gmail

Gmail usually does not accept your normal account password for external apps. You must use an **App Password**:

1. Enable 2-Step Verification on your Google account.
2. Create an "App Password".
3. Use these settings:

- SMTP host: `smtp.gmail.com`
- Port: `587`
- TLS: enabled
- Username: `your_account@gmail.com`
- Password: the app password

Example (CLI):

```bash
python3 src/perf_reporter.py \
  --set smtp_host smtp.gmail.com \
  --set smtp_port 587 \
  --set smtp_user your_account@gmail.com \
  --set smtp_password "YOUR_APP_PASSWORD" \
  --set from_addr your_account@gmail.com \
  --set to_addrs "your_account@gmail.com,other@hotmail.com" \
  --set use_tls true
```

## 5. Configure Hotmail / Outlook

Typical settings:

- SMTP host: `smtp.office365.com`
- Port: `587`
- TLS: enabled
- Username: your full email address
- Password: your password (or app password if your account requires it)

```bash
python3 src/perf_reporter.py \
  --set smtp_host smtp.office365.com \
  --set smtp_port 587 \
  --set smtp_user your_account@hotmail.com \
  --set smtp_password "YOUR_PASSWORD" \
  --set from_addr your_account@hotmail.com \
  --set to_addrs "dest@gmail.com" \
  --set use_tls true
```

## 6. Send a test

```bash
python3 src/perf_reporter.py --send-test
```

If it works, you will see a confirmation message. If it fails, check:
- App password.
- Port (587 with TLS, 465 with SSL).
- Whether the provider allows SMTP.

## 7. Schedule automatic reports

### 7.1 Example: every day at 08:30

```bash
python3 src/perf_reporter.py --set schedule.enabled true --set schedule.frequency daily --set schedule.time 08:30
python3 src/perf_reporter.py --install-schedule
```

### 7.2 Example: every 15 minutes

```bash
python3 src/perf_reporter.py --set schedule.frequency every_n_minutes --set schedule.every_n_minutes 15
python3 src/perf_reporter.py --install-schedule
```

### 7.3 Example: weekly (Monday 07:00)

```bash
python3 src/perf_reporter.py --set schedule.frequency weekly --set schedule.weekday mon --set schedule.time 07:00
python3 src/perf_reporter.py --install-schedule
```

### 7.4 Remove the schedule

```bash
python3 src/perf_reporter.py --remove-schedule
```

## 8. Where is configuration stored?

- Config file: `~/.config/perf-reporter/config.json`
- Log: `~/.config/perf-reporter/perf-reporter.log`

The password is stored in that local file (restricted permissions on POSIX systems). Do not share it or commit it to Git.

## 9. Windows usage

In PowerShell:

```powershell
python .\src\perf_reporter.py --gui
python .\src\perf_reporter.py --run
```

To install the scheduled task, run `--install-schedule` (uses Windows Task Scheduler).

## 10. macOS and FreeBSD usage

- macOS: scheduling is installed with `launchd` (user LaunchAgent).
- FreeBSD: scheduling is installed with `crontab` (make sure `cron` is enabled).

## 11. Troubleshooting

- **SMTP auth error**: use an app password (Gmail) or review account security settings.
- **Schedule not installed**: ensure `crontab` exists (Linux/FreeBSD) or Task Scheduler permissions (Windows).
- **GUI does not open**: install Tkinter.
- **Email not received**: check spam and the `perf-reporter.log` file.
