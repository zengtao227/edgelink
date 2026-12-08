# EdgeLink

**English** | [简体中文](README.zh-CN.md) | [Deutsch](README.de.md)

Use your Mac's mouse and keyboard on an Android phone that sits next to the Mac: push the pointer past a
screen edge and it continues on the phone as Android's own pointer, push back to return. No screen
mirroring, no app to install on the phone.

EdgeLink is a fork of [DualGlide](https://github.com/faddies/dualglide) (MIT, upstream commit `eb1f4b5`;
original README in `README.upstream.md`). Built and tested with a Samsung Galaxy S25 Edge (Android 17) and
macOS.

## Changes from DualGlide

- **No unencrypted Wi-Fi port.** DualGlide switches the phone to legacy `adb tcpip 5555`, which is
  unencrypted and stays open on every network until reboot. EdgeLink uses USB when plugged in (smoothest),
  otherwise paired **Wireless debugging** (TLS). On Android 17, Wireless debugging switches itself off on
  networks you have not allowed, so the phone is only reachable on your home Wi-Fi.
- **Phone screen without DeX.** Uses the phone's own screen size (DualGlide assumed a 1000x562 landscape
  area), so the return edge and entry height are right on a portrait phone.
- **Phone position along the edge.** Menu option to put the phone against part of the Mac edge (top half,
  middle, bottom half, ...), like arranging an iPad in Displays settings.
- **Reconnects by itself** when the phone link drops.
- **Runs from an internal copy** (`~/Library/Application Support/EdgeLink`), so the source folder can live on
  an external disk. Every git commit / merge / checkout in this repo reinstalls that copy (`.githooks`,
  enabled by the installer); the app bundle is rebuilt only when it really changes, so the macOS
  permission is kept.
- Clipboard (text) sync is on by default and can be switched off in the menu.
- **English, 简体中文, Deutsch:** menu, notifications and installer follow the macOS language; it can be
  changed in the menu (Language).

## Requirements

- macOS with Homebrew, `brew install scrcpy` (EdgeLink starts scrcpy's server on the phone; written for
  scrcpy 5.0.1. After a scrcpy upgrade EdgeLink checks at start that the phone accepted its virtual mouse
  and tells you if it needs an update), adb (platform-tools) 37 or newer.
- On the phone: Developer options with USB debugging and/or Wireless debugging (pair once:
  `adb pair <ip:port> <code>`).
- **Samsung:** Auto Blocker blocks both USB and wireless debugging. Turn it off *and* turn off its
  "Turn on automatically" option, or it switches itself back on after 30 minutes and cuts the link.
- macOS permission: **Accessibility** for EdgeLink (Input Monitoring was not needed in testing).

## Install

Run `Install EdgeLink.command` once. A mouse icon appears in the menu bar; grant Accessibility when asked,
then choose Start. `Test Phone Pointer.command` only draws squares with the phone pointer (no Mac
permissions needed).

## Uninstall

Quit EdgeLink, delete `~/Applications/EdgeLink.app`, `~/Library/Application Support/EdgeLink`,
`~/.edgelink-ui.json`, `~/.edgelink.lock` and (if used) `~/Library/LaunchAgents/com.zengtao.edgelink.plist`,
and remove EdgeLink from Accessibility.

## Security notes

While the pointer is on the phone, EdgeLink forwards your Mac keystrokes to it, and it needs Accessibility
to watch the mouse and keyboard. It sends nothing anywhere except to the phone over adb. Read the code
(two Python files) before installing.

## License

MIT, see `LICENSE` (original DualGlide copyright retained).
