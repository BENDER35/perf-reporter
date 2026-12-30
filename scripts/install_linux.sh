#!/usr/bin/env bash
set -euo pipefail
# Installs perf-reporter for the current user on Linux/FreeBSD.
PREFIX="${HOME}/.local/share/perf-reporter"
BIN="${HOME}/.local/bin"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

mkdir -p "$PREFIX/src" "$BIN"
cp -f "$ROOT_DIR/src/perf_reporter.py" "$PREFIX/src/perf_reporter.py"
cp -f "$ROOT_DIR/src/perf_reporter_gui.py" "$PREFIX/src/perf_reporter_gui.py"

cat > "$BIN/perf-reporter" <<EOF
#!/usr/bin/env bash
exec python3 "$PREFIX/src/perf_reporter.py" "\$@"
EOF
chmod +x "$BIN/perf-reporter"

cat > "$BIN/perf-reporter-gui" <<EOF
#!/usr/bin/env bash
exec python3 "$PREFIX/src/perf_reporter.py" --gui "\$@"
EOF
chmod +x "$BIN/perf-reporter-gui"

echo "Installed to $PREFIX"
echo "Commands: perf-reporter, perf-reporter-gui (ensure ~/.local/bin is in PATH)"
