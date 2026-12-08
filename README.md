<p align="center">
  <img src="./assets/readme/hero.svg" width="100%" alt="EdgeLink: push the Mac pointer past the screen edge and keep working on the Android phone next to it">
</p>

<p align="center"><b>English</b> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.de.md">Deutsch</a></p>

Put an Android phone next to your Mac and push the pointer past the screen edge: it carries on as
Android's own pointer, and your Mac keyboard and clipboard come with it. Push against the far edge of the
phone screen to come back. There is no screen mirroring and nothing to install on the phone.

EdgeLink is a fork of [DualGlide](https://github.com/faddies/dualglide) that never opens an unencrypted
Wi-Fi port on the phone. Built and tested with a Samsung Galaxy S25 Edge (Android 17) and macOS.

## What comes across

- **Pointer.** Android draws its own pointer; scrolling works, and the scroll speed is adjustable.
- **Keyboard.** Type on the phone with the Mac keyboard. Command acts as Ctrl there, so ⌘C / ⌘V copy and paste.
- **Clipboard (text), both ways.** Copy on the Mac, cross over, paste on the phone, and the other way round.
- **Files.** Drag files to the phone edge to send them to the phone's `Download/EdgeLink` folder.
- **Position.** Put the phone on any side of the Mac and against part of the edge (top half, middle,
  bottom half, …), the way you arrange an iPad in Displays settings.

| Shortcut | Action |
| --- | --- |
| <kbd>Ctrl</kbd> <kbd>Opt</kbd> <kbd>Cmd</kbd> <kbd>B</kbd> | Jump to the phone or back to the Mac |
| <kbd>Ctrl</kbd> <kbd>Opt</kbd> <kbd>Cmd</kbd> <kbd>S</kbd> | Send the files selected in Finder to the phone |
| <kbd>Ctrl</kbd> <kbd>Opt</kbd> <kbd>Cmd</kbd> <kbd>G</kbd> | Get the newest file from the phone's Downloads to `~/Downloads/FromPhone` |

## How it works

<p align="center">
  <img src="./assets/readme/how-it-works.svg" width="100%" alt="The EdgeLink menu-bar app on the Mac talks to scrcpy's server on the phone over adb; mouse and keyboard go to the phone as virtual USB devices, clipboard text and files go both ways">
</p>

A menu-bar app on the Mac watches the pointer. When it crosses the edge, EdgeLink drives scrcpy's small
server on the phone (video and audio off) and sends the mouse and keyboard as virtual USB devices, so the
phone treats them like real hardware. The link is USB when the cable is plugged in, otherwise paired
Wireless debugging (TLS). It reconnects by itself when the link drops.

## Quick start

1. On the Mac: install [Homebrew](https://brew.sh), then `brew install scrcpy`. You also need adb
   (platform-tools) 37 or newer. EdgeLink was written for scrcpy 5.0.1; after a scrcpy upgrade it checks at
   start that the phone still accepts its virtual mouse and tells you if it needs an update.
2. On the phone: turn on Developer options with USB debugging and/or Wireless debugging. Pair Wireless
   debugging once: `adb pair <ip:port> <code>`.
3. **Samsung:** Auto Blocker blocks both USB and wireless debugging. Turn it off *and* turn off its
   "Turn on automatically" option, or it switches itself back on after 30 minutes and cuts the link.
4. Run `Install EdgeLink.command` once. A mouse icon appears in the menu bar; grant **Accessibility** when
   asked (Input Monitoring was not needed in testing), then choose **Start**.

`Test Phone Pointer.command` only draws squares with the phone pointer and needs no Mac permissions, so you
can check the phone link on its own.

## Changes from DualGlide

Based on DualGlide (MIT, upstream commit `eb1f4b5`; original README in [`README.upstream.md`](README.upstream.md)).

- **No unencrypted Wi-Fi port.** DualGlide switches the phone to legacy `adb tcpip 5555`, which is
  unencrypted and stays open on every network until reboot. EdgeLink uses USB when plugged in (smoothest),
  otherwise paired Wireless debugging (TLS). On Android 17, Wireless debugging switches itself off on
  networks you have not allowed, so the phone is only reachable on your home Wi-Fi.
- **Phone screen without DeX.** Uses the phone's own screen size (DualGlide assumed a 1000x562 landscape
  area), so the return edge and entry height are right on a portrait phone.
- **Phone position along the edge**, set from the menu.
- **Reconnects by itself** when the phone link drops.
- **Runs from an internal copy** (`~/Library/Application Support/EdgeLink`), so the source folder can live on
  an external disk. Every git commit / merge / checkout in this repo reinstalls that copy (`.githooks`,
  enabled by the installer); the app bundle is rebuilt only when it really changes, so the macOS
  permission is kept.
- Clipboard (text) sync is on by default and can be switched off in the menu.
- **English, 简体中文, Deutsch:** menu, notifications and installer follow the macOS language; it can be
  changed in the menu (Language).

## Security notes

While the pointer is on the phone, EdgeLink forwards your Mac keystrokes to it, and it needs Accessibility
to watch the mouse and keyboard. It sends nothing anywhere except to the phone over adb. Read the code
(two Python files) before installing.

## Uninstall

Quit EdgeLink, delete `~/Applications/EdgeLink.app`, `~/Library/Application Support/EdgeLink`,
`~/.edgelink-ui.json`, `~/.edgelink.lock` and (if used) `~/Library/LaunchAgents/com.zengtao.edgelink.plist`,
and remove EdgeLink from Accessibility.

## License

MIT, see [`LICENSE`](LICENSE) (original DualGlide copyright retained).
