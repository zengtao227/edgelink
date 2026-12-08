# DualGlide: use your Mac mouse and keyboard on an Android phone or Samsung DeX

**Free, open-source mouse and keyboard sharing between a Mac and an Android phone, with full Samsung DeX support.**
Push your Mac pointer off the edge of the screen and it appears on your Android phone or on the DeX desktop on your
external monitor. Your Mac keyboard, clipboard and files come with it. No cables to the phone, no account, no cloud.

Think of it as "Universal Control for Android": one mouse, one keyboard, two computers.

> macOS menu-bar app · Android 8+ · works over Wi-Fi (ADB) · MIT licensed · free for personal and commercial use

---

## Why DualGlide?

Apple's Universal Control only works between Apple devices. Many Android mouse-sharing tools show the phone screen in a
window, or cannot move the cursor on a **Samsung DeX external display**. DualGlide takes a different route: it presents
your Mac mouse to the phone as a *real USB mouse* (a virtual HID device), so Android and DeX treat it like a physical
mouse that you plugged in. The result is the normal Android / DeX cursor, with the normal hover effects, right-click
menus and scrolling, controlled from the Mac mouse you already use.

Typical situations it solves:

- You work on a Mac and keep a Samsung phone in **DeX mode on a second monitor**, and want one mouse for both.
- You want to **use your Mac mouse and keyboard on an Android phone** without picking the phone up.
- You are looking for a **Synergy, Barrier, Input Leap or Mouse Without Borders alternative that works with Android**.
- You need to **copy text between Mac and Android** and **drag files to your phone** while you work.

## Features

| Feature | What it does |
| --- | --- |
| **Edge crossing** | Push the pointer past the screen edge you choose (right, left, above or below) to move onto the phone. Push back to return. |
| **Matching height** | The pointer lands at the same relative height where you left, and returns the same way, so the two screens feel side by side. |
| **Real Android / DeX cursor** | The phone sees a USB mouse, so the DeX pointer moves natively, including on an external monitor. |
| **Keyboard sharing** | Everything you type on the Mac goes to the phone while the pointer is there. Command works as Ctrl, so Cmd+C and Cmd+V copy and paste. |
| **Clipboard sharing (text)** | Copy on the Mac, cross over, paste on the phone. Copy on the phone, cross back, paste on the Mac. |
| **Drag files to the phone** | Drag a file or folder from Finder to the phone edge of the screen and it is sent to the phone. |
| **Screenshot to phone** | Take a screenshot, move to the phone, press Cmd+V: it opens straight in the app that is in front (for example WhatsApp). |
| **Menu-bar app** | A small icon at the top of the screen: start, stop, choose the phone side, switch features on or off, choose the scroll speed, start at login. |
| **Auto reconnect** | If the phone sleeps or drops off Wi-Fi, DualGlide keeps trying until it is back. |
| **Phone pointer colour** | Optional: change the Android pointer colour so it is easy to spot (Android 15 and newer). |
| **Private by design** | Everything runs on your own network. No accounts, no cloud, no tracking. |

## How it works

1. DualGlide uses **ADB** (Android Debug Bridge) over Wi-Fi to start the tiny server that ships with
   [scrcpy](https://github.com/Genymobile/scrcpy) on the phone. Video and audio are switched off, so nothing is mirrored.
2. It creates a **virtual USB mouse and keyboard (UHID)** on the phone.
3. A macOS event tap watches the pointer. When you push it past the chosen edge, the Mac cursor is hidden and parked, and
   every movement, click, scroll and key press is sent to the phone instead.
4. When the pointer reaches the opposite edge of the phone screen (or you press **Ctrl+Opt+Cmd+B**), control returns to the
   Mac at the matching height.
5. For accurate pointer placement it temporarily turns off Android's mouse acceleration while it runs, and restores your
   setting when you quit.

## Requirements

- A Mac (Apple Silicon or Intel) with a recent version of macOS (tested on macOS Sequoia-era releases; older versions may work)
- An Android phone with Developer options and **USB debugging** (Android 8 or newer; tested with Samsung DeX)
- The Mac and the phone on the same Wi-Fi network
- [Homebrew](https://brew.sh), `scrcpy` and `adb`:

```bash
brew install scrcpy
brew install --cask android-platform-tools
```

DualGlide uses the `scrcpy` you install; it is not bundled.

## Install

1. **Download** this repository (green **Code** button, then **Download ZIP**, or `git clone`).
2. **Phone, one time:** Settings → About phone → tap *Build number* 7 times → Developer options → turn on
   **USB debugging**. Connect the phone to the Mac by USB once and tap **Allow** on the phone.
   (On Samsung, if debugging commands are blocked, switch off *Auto Blocker*.)
3. **Mac:** double-click **`Install DualGlide.command`**. If macOS says it cannot verify the file, open
   *System Settings → Privacy & Security* and choose **Open Anyway**. If it says it cannot be executed, run
   `chmod +x *.command` once in the folder.
4. Give the **DualGlide** app two permissions in *System Settings → Privacy & Security*:
   **Accessibility** and **Input Monitoring**. (Use the + button and pick `~/Applications/DualGlide.app` if it is not listed.)
5. Click the mouse icon in the menu bar, choose **Stop**, then **Start**. After the first USB connection the phone
   switches itself to Wi-Fi, and you can unplug the cable.
6. Optional: tick **Start when I log in** and you never have to start it again.

Prefer Terminal? Run `Start DualGlide (Terminal).command` instead of installing the app.

## Use it

- Push the mouse against the edge of the Mac screen that faces the phone. The pointer jumps to the phone.
- Push it against the opposite edge of the phone screen to come back. Or press **Ctrl+Opt+Cmd+B** at any time.
- Type, copy and paste as normal while the pointer is on the phone.
- Drag a file from Finder to the phone edge to send it to the phone's `Downloads/DualGlide` folder.
- To send a screenshot: copy it to the clipboard (Cmd+Ctrl+Shift+4), move to the phone, press Cmd+V.
- **Ctrl+Opt+Cmd+G** fetches the newest file from the phone's Downloads folder to `~/Downloads/FromPhone`.

Icon in the menu bar: 🖱 ready · 🖱● the mouse is on the phone · 🖱✕ stopped.

### Settings (menu-bar icon)

Where the phone screen is · keyboard sharing · clipboard sharing · drag files · Command as Ctrl · phone scroll speed ·
phone pointer colour · connect automatically · start at login · open logs.

Command-line options for `bridge.py` (for advanced use):

```
--side right|left|top|bottom   where the phone screen sits next to the Mac screen
--scroll-speed 0.35            phone scroll speed relative to the Mac
--no-keyboard  --no-clipboard  --no-drag  --cmd-as meta  --pointer-color blue
--phone-ip 192.168.x.x         connect to a specific phone
--debug                        also print the log to the screen
```

## Troubleshooting

- **"Not running" or "Cannot reach the phone":** check the phone is unlocked, on the same Wi-Fi, USB debugging is on, and
  DeX is active if you use it. Connect it by USB once and approve the debugging prompt.
- **macOS blocked the mouse watcher:** turn on DualGlide under *Accessibility* and *Input Monitoring*, then Stop and Start.
- **Pointer lands at the wrong height:** DualGlide turns off Android's mouse acceleration automatically. If your phone
  refuses the setting, the log says so (see below).
- **Scrolling too fast or slow on the phone:** menu-bar icon → *Phone scroll speed*.
- **A second monitor keeps disconnecting from the phone:** some monitors need their own power supply; a phone often
  cannot power a monitor reliably.
- **Logs:** every run writes a timestamped log to the `logs` folder. Open it from the menu-bar icon. Logs stay on your
  Mac and are not sent anywhere.

## FAQ

**Can I use my Mac mouse and keyboard on an Android phone?**
Yes. That is exactly what DualGlide does, over Wi-Fi.

**Does it work with Samsung DeX on an external monitor?**
Yes, that was the main goal. The pointer moves natively on the DeX display.

**Is this like Apple Universal Control for Android?**
It gives a similar experience (one mouse and keyboard across devices) for a Mac and an Android phone.

**Do I need to root my phone or install an app on it?**
No. It uses standard USB debugging over ADB; nothing is installed on the phone.

**Does it need an internet connection or an account?**
No. Everything stays on your local network.

**Does it work on Windows or Linux?**
Not yet. The Mac side uses macOS-specific APIs. Contributions are welcome.

**Can I paste an image from the Mac clipboard into the phone?**
Not as a direct paste, because Android's clipboard channel here is text only. Use the screenshot shortcut (Cmd+V on the
phone) or drag the file to the phone edge.

## Privacy and safety

DualGlide has no analytics, no accounts and no network access other than talking to your own phone over your local
network. It needs *Accessibility* and *Input Monitoring* only to read the pointer and keyboard while it is forwarding them
to your phone. The source is a few readable Python files; please read them before you trust them.

## Credits and legal

- Built on [scrcpy](https://github.com/Genymobile/scrcpy) by Genymobile (Apache License 2.0), which you install
  separately.
- DualGlide is an independent project. It is not affiliated with or endorsed by Samsung, Google, Apple or Genymobile.
  Samsung DeX, Android, macOS and other names are trademarks of their owners.
- Released under the [MIT License](LICENSE): free to use, change and share, including commercially.

## Contributing

Bug reports and pull requests are welcome. When you report a problem, attach the newest file from the `logs` folder (look
through it first and remove anything you do not want to share). Ideas: Windows and Linux hosts, image clipboard through a
small helper app, drag from phone to Mac, a signed and notarized app.

---

*Keywords: share mouse between Mac and Android, use Mac mouse on Android, Mac keyboard on Android phone, Samsung DeX mouse
from Mac, Universal Control for Android, Synergy alternative Android, Input Leap alternative Android, Mouse Without Borders
Mac Android, software KVM Mac Android, scrcpy UHID mouse, macOS menu bar app.*
