#!/bin/bash
# Double-click to start DualGlide (Mac mouse -> Android phone / Samsung DeX).
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

pause() { echo; read -n 1 -s -r -p "Press any key to close."; echo; }
fail()  { echo; echo "ERROR: $1"; pause; exit 1; }

command -v adb    >/dev/null 2>&1 || fail "adb is missing. In Terminal run: brew install --cask android-platform-tools"
command -v scrcpy >/dev/null 2>&1 || fail "scrcpy is missing. In Terminal run: brew install scrcpy"
command -v python3 >/dev/null 2>&1 || fail "python3 is missing. Run: xcode-select --install"

VENV="$(pwd)/.venv"
if [ ! -x "$VENV/bin/python" ]; then
  echo "First run: one-time setup..."
  python3 -m venv "$VENV" || fail "could not create the Python environment."
  "$VENV/bin/pip" install --quiet pyobjc-framework-Quartz || fail "could not install pyobjc-framework-Quartz (needs internet)."
fi

EXTRA=""
[ -f settings.txt ] && EXTRA=$(grep -v "^#" settings.txt | tr "\n" " ")
"$VENV/bin/python" bridge.py $EXTRA "$@"
pause
