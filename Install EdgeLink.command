#!/bin/bash
# Installs or updates the EdgeLink menu-bar app (~/Applications/EdgeLink.app).
# Runs automatically after every git commit/merge/checkout in this repo (.githooks), with
# EDGELINK_NONINTERACTIVE=1, so the internal-disk copy never lags behind the code.
cd "$(dirname "$0")" || exit 1
HERE="$(pwd)"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
NONINTERACTIVE="${EDGELINK_NONINTERACTIVE:-0}"
pause() { [ "$NONINTERACTIVE" = 1 ] && return; echo; read -n 1 -s -r -p "Press any key to close."; echo; }
fail()  { echo; echo "ERROR: $1"; pause; exit 1; }

command -v adb    >/dev/null 2>&1 || fail "adb is missing. In Terminal run: brew install --cask android-platform-tools"
command -v scrcpy >/dev/null 2>&1 || fail "scrcpy is missing. In Terminal run: brew install scrcpy"
command -v python3 >/dev/null 2>&1 || fail "python3 is missing. Run: xcode-select --install"

# Runtime copy on the internal disk, so the app works without the external SSD that holds this repo.
RUNTIME="$HOME/Library/Application Support/EdgeLink"
APP="$HOME/Applications/EdgeLink.app"
VENV="$RUNTIME/venv"
git -C "$HERE" config core.hooksPath .githooks 2>/dev/null

WAS_RUNNING=0
pgrep -f "$RUNTIME/menubar.py" >/dev/null 2>&1 && WAS_RUNNING=1
# Stop the bridge first (SIGTERM lets it restore the phone's pointer setting), then the menu-bar app.
pkill -TERM -f "$RUNTIME/bridge.py" 2>/dev/null
pkill -TERM -f "$RUNTIME/menubar.py" 2>/dev/null
sleep 1

mkdir -p "$RUNTIME" || fail "could not create $RUNTIME"
cp "$HERE/bridge.py" "$HERE/menubar.py" "$RUNTIME/" || fail "could not copy the program files."
git -C "$HERE" rev-parse --short HEAD > "$RUNTIME/installed-commit" 2>/dev/null
if [ ! -x "$VENV/bin/python" ] || ! "$VENV/bin/python" -c "import Quartz, AppKit, rumps" 2>/dev/null; then
  python3 -m venv "$VENV" || fail "could not create the Python environment."
  echo "Installing the Python parts (one time)..."
  "$VENV/bin/pip" install --quiet --upgrade pyobjc-framework-Quartz pyobjc-framework-Cocoa rumps || fail "could not install the Python packages (needs internet)."
fi

# The app bundle is rebuilt only when its contents would change: re-signing a changed bundle can
# make macOS drop the Accessibility / Input Monitoring grants.
STAGE="$(mktemp -d)"
mkdir -p "$STAGE/Contents/MacOS" "$STAGE/Contents/Resources"

cat > "$STAGE/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>EdgeLink</string>
<key>CFBundleDisplayName</key><string>EdgeLink</string>
<key>CFBundleIdentifier</key><string>com.zengtao.edgelink</string>
<key>CFBundleExecutable</key><string>EdgeLink</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleVersion</key><string>1</string>
<key>LSUIElement</key><true/>
<key>NSAppleEventsUsageDescription</key><string>EdgeLink sends files you select in Finder to your phone.</string>
</dict></plist>
PLIST

cat > "$STAGE/Contents/Resources/run.sh" <<RUN
#!/bin/bash
export PATH="/opt/homebrew/bin:/usr/local/bin:\$PATH"
export EDGELINK_APP="$APP"
cd "$RUNTIME" || exit 1
exec "$VENV/bin/python" "$RUNTIME/menubar.py"
RUN
chmod +x "$STAGE/Contents/Resources/run.sh"

if [ -x "$APP/Contents/MacOS/EdgeLink" ] \
   && cmp -s "$STAGE/Contents/Info.plist" "$APP/Contents/Info.plist" \
   && cmp -s "$STAGE/Contents/Resources/run.sh" "$APP/Contents/Resources/run.sh"; then
  echo "EdgeLink: app unchanged; program files updated to $(cat "$RUNTIME/installed-commit" 2>/dev/null)."
  rm -rf "$STAGE"
  if [ "$WAS_RUNNING" = 1 ] || [ "$NONINTERACTIVE" != 1 ]; then open "$APP"; fi
  exit 0
fi
rm -rf "$APP"
mv "$STAGE" "$APP"

# A tiny launcher program, so macOS shows the permissions under the name "EdgeLink".
cat > /tmp/edgelink-launcher.c <<'C'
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
if command -v clang >/dev/null 2>&1 && clang -O1 -o "$APP/Contents/MacOS/EdgeLink" /tmp/edgelink-launcher.c 2>/dev/null; then
  echo "Built the launcher."
else
  cp "$APP/Contents/Resources/run.sh" "$APP/Contents/MacOS/EdgeLink"
  chmod +x "$APP/Contents/MacOS/EdgeLink"
  echo "Note: no compiler found; using a script launcher."
fi
codesign --force --deep --sign - "$APP" >/dev/null 2>&1 || echo "(could not sign the app; that is usually fine)"

echo
echo "Installed: $APP"
echo "EdgeLink: installed $(cat "$RUNTIME/installed-commit" 2>/dev/null)."
if [ "$WAS_RUNNING" = 1 ] || [ "$NONINTERACTIVE" != 1 ]; then open "$APP"; fi
[ "$NONINTERACTIVE" = 1 ] && exit 0
# Open the exact settings list so the user only has to flip the EdgeLink switch.
open "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"
UI_LANG="$(defaults read -g AppleLanguages 2>/dev/null | sed -n 2p | tr -d ' ",')"
case "$UI_LANG" in
zh*) cat <<'MSG'

完成。屏幕右上角的菜单栏里会出现一个鼠标图标。

只需做一次：刚打开的"辅助功能"列表里，把 EdgeLink 的开关打开
（如果列表里没有，点 + 号，选择 个人文件夹/应用程序/EdgeLink.app），
然后点菜单栏的鼠标图标 → 启动。
如果 macOS 询问是否允许 EdgeLink 控制"访达"（用于拖文件到手机），点"好"。

提示：图标菜单里勾选"登录时自动启动"，以后就不用再管它了。菜单里还可以切换语言。
MSG
;;
de*) cat <<'MSG'

FERTIG. Oben rechts in der Menüleiste erscheint ein Maussymbol.

Nur einmal nötig: In der eben geöffneten Liste „Bedienungshilfen“ EdgeLink einschalten
(fehlt es, mit + hinzufügen und ~/Applications/EdgeLink.app wählen),
dann Maussymbol > Starten.
Fragt macOS, ob EdgeLink den Finder steuern darf (für Dateien zum Handy ziehen), „OK“ klicken.

Tipp: Im Menü „Beim Anmelden starten“ anhaken, dann läuft es von selbst. Die Sprache lässt sich im Menü ändern.
MSG
;;
*) cat <<'MSG'

DONE. Look for the mouse icon at the top right of your screen (menu bar).

One time only: in the Accessibility list that just opened, turn ON EdgeLink
(if it is not listed, use + and pick ~/Applications/EdgeLink.app),
then click the mouse icon > Start.
If macOS asks to let EdgeLink control Finder (for dragging files to the phone), click OK.

Tip: tick "Start when I log in" in the icon's menu and it runs by itself. The language can be changed in the menu.
MSG
;;
esac
pause
