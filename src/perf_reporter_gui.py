#!/usr/bin/env python3
"""GUI launcher for perf-reporter (works on Windows/macOS/Linux/FreeBSD with tkinter)."""
from perf_reporter import cli_main
import sys

if __name__ == "__main__":
    raise SystemExit(cli_main(["--gui"]))
