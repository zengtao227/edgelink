# EdgeLink

Owner's private fork of [DualGlide](https://github.com/faddies/dualglide) (MIT, upstream commit `eb1f4b5`,
original text in `README.upstream.md`). Push the MacBook Pro pointer past a screen edge and it continues on
the Samsung Galaxy S25 Edge as a real Android pointer; Mac keyboard and (optionally) text clipboard follow.

Local changes:
- Connects over USB when plugged in (smoothest), otherwise paired Wireless debugging (TLS; Android 17 turns it off on networks not allowed).
  The upstream `adb tcpip 5555` path (unencrypted, open on every network until reboot) is removed.
- Uses the phone's own screen size when there is no DeX display (upstream assumed 1000x562 landscape).
- Phone side follows Deskflow: HP connected (ESTABLISHED on :24800) -> left, otherwise right.
- Runs from an internal-disk copy (`~/Library/Application Support/EdgeLink`), so the external SSD is not needed.
- Every commit / merge / checkout reinstalls that copy automatically (`.githooks`, set by the installer).

Needs: scrcpy 5.0.1 (`brew pin scrcpy`: the control-message numbers in `bridge.py` are version-specific), adb >= 37.
Permissions: EdgeLink under Accessibility and Input Monitoring.
- Menu "Phone position along the edge": the phone covers only part of the Mac edge (like arranging an iPad); entry and return heights map onto that part.
