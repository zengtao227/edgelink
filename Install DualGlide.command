#!/bin/bash
# Double-click ONCE. It installs the DualGlide menu-bar app into ~/Applications.
cd "$(dirname "$0")" || exit 1
HERE="$(pwd)"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
pause() { echo; read -n 1 -s -r -p "Press any key to close."; echo; }
fail()  { echo; echo "ERROR: $1"; pause; exit 1; }

command -v adb    >/dev/null 2>&1 || fail "adb is missing. In Terminal run: brew install --cask android-platform-tools"
command -v scrcpy >/dev/null 2>&1 || fail "scrcpy is missing. In Terminal run: brew install scrcpy"
command -v python3 >/dev/null 2>&1 || fail "python3 is missing. Run: xcode-select --install"

# Runtime copy on the internal disk, so the app works without the external SSD that holds this repo.
# Re-run this installer after changing the code here; the copy is not updated otherwise.
RUNTIME="$HOME/Library/Application Support/DualGlide"
mkdir -p "$RUNTIME" || fail "could not create $RUNTIME"
cp "$HERE/bridge.py" "$HERE/menubar.py" "$RUNTIME/" || fail "could not copy the program files."
VENV="$RUNTIME/venv"
if [ ! -x "$VENV/bin/python" ]; then
  python3 -m venv "$VENV" || fail "could not create the Python environment."
fi
echo "Installing the Python parts (one time)..."
"$VENV/bin/pip" install --quiet --upgrade pyobjc-framework-Quartz pyobjc-framework-Cocoa rumps || fail "could not install the Python packages (needs internet)."

APP="$HOME/Applications/DualGlide.app"
pkill -f "$RUNTIME/menubar.py" 2>/dev/null
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"

cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>DualGlide</string>
<key>CFBundleDisplayName</key><string>DualGlide</string>
<key>CFBundleIdentifier</key><string>com.dualglide.app</string>
<key>CFBundleExecutable</key><string>DualGlide</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleVersion</key><string>1</string>
<key>LSUIElement</key><true/>
<key>NSAppleEventsUsageDescription</key><string>DualGlide sends files you select in Finder to your phone.</string>
</dict></plist>
PLIST

cat > "$APP/Contents/Resources/run.sh" <<RUN
#!/bin/bash
export PATH="/opt/homebrew/bin:/usr/local/bin:\$PATH"
export DUALGLIDE_APP="$APP"
cd "$RUNTIME" || exit 1
exec "$VENV/bin/python" "$RUNTIME/menubar.py"
RUN
chmod +x "$APP/Contents/Resources/run.sh"

# A tiny launcher program, so macOS shows the permissions under the name "DualGlide".
cat > /tmp/dualglide-launcher.c <<'C'
#include <spawn.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <sys/wait.h>
#include <libgen.h>
#include <mach-o/dyld.h>
#include <limits.h>
extern char **environ;
int main(void) {
    char exe[PATH_MAX]; uint32_t n = sizeof(exe);
    if (_NSGetExecutablePath(exe, &n) != 0) return 1;
    char *dir = dirname(exe);
    char script[PATH_MAX];
    snprintf(script, sizeof(script), "%s/../Resources/run.sh", dir);
    char *argv[] = {"/bin/bash", script, NULL};
    pid_t pid;
    if (posix_spawn(&pid, "/bin/bash", NULL, NULL, argv, environ) != 0) return 1;
    int st; waitpid(pid, &st, 0);
    return 0;
}
C
if command -v clang >/dev/null 2>&1 && clang -O1 -o "$APP/Contents/MacOS/DualGlide" /tmp/dualglide-launcher.c 2>/dev/null; then
  echo "Built the launcher."
else
  cp "$APP/Contents/Resources/run.sh" "$APP/Contents/MacOS/DualGlide"
  chmod +x "$APP/Contents/MacOS/DualGlide"
  echo "Note: no compiler found; using a script launcher."
fi
codesign --force --deep --sign - "$APP" >/dev/null 2>&1 || echo "(could not sign the app; that is usually fine)"

echo
echo "Installed: $APP"
open "$APP"
cat <<MSG

DONE. Look for the mouse icon at the top right of your screen (menu bar).

ONE-TIME PERMISSIONS (macOS asks, or do it yourself):
  System Settings > Privacy & Security >
    - Accessibility      : turn ON  DualGlide   (use the + button and pick ~/Applications/DualGlide.app if it is not listed)
    - Input Monitoring   : turn ON  DualGlide
  Then click the mouse icon > Stop, then Start.
  If macOS asks to let DualGlide control Finder (for file drag), click OK.

Tip: click the icon > "Start when I log in" and you never have to do anything again.
MSG
pause
