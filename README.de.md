# EdgeLink

[English](README.md) | [简体中文](README.zh-CN.md) | **Deutsch**

Maus und Tastatur des Mac direkt auf einem Android-Handy neben dem Mac benutzen: Den Zeiger über den
Bildschirmrand hinausschieben, und er läuft auf dem Handy als Androids eigener Mauszeiger weiter;
zurückschieben, und er ist wieder auf dem Mac. Keine Bildschirmspiegelung, keine App auf dem Handy.

EdgeLink ist ein Fork von [DualGlide](https://github.com/faddies/dualglide) (MIT, Upstream-Commit `eb1f4b5`;
die ursprüngliche Anleitung steht in `README.upstream.md`). Entwickelt und getestet mit einem Samsung Galaxy
S25 Edge (Android 17) und macOS.

## Änderungen gegenüber DualGlide

- **Kein unverschlüsselter WLAN-Port.** DualGlide schaltet das Handy auf das alte `adb tcpip 5555` um; dieser
  Port ist unverschlüsselt und bleibt in jedem Netz offen, bis das Handy neu startet. EdgeLink nutzt USB,
  wenn das Kabel steckt (am flüssigsten), sonst nur gekoppeltes **Wireless Debugging** (TLS-verschlüsselt).
  Unter Android 17 schaltet sich Wireless Debugging in Netzen, die du nicht erlaubt hast, selbst ab – das
  Handy ist also nur in deinem Heim-WLAN erreichbar.
- **Handybildschirm ohne DeX.** Verwendet die echte Bildschirmgröße des Handys (DualGlide ging von einer
  1000×562-Querformatfläche aus), damit Rückkehrkante und Eintrittshöhe auf einem Handy im Hochformat stimmen.
- **Position des Handys am Rand.** Im Menü lässt sich das Handy an einen Teil des Mac-Randes legen (obere
  Hälfte, Mitte, untere Hälfte …), so wie man ein iPad in den Display-Einstellungen anordnet.
- **Verbindet sich selbst neu**, wenn die Verbindung zum Handy abreißt.
- **Läuft aus einer Kopie auf der internen Festplatte** (`~/Library/Application Support/EdgeLink`), der
  Quellordner darf also auf einer externen Platte liegen. Jeder git-Commit, -Merge oder -Checkout in diesem
  Repository installiert diese Kopie automatisch neu (`.githooks`, vom Installer aktiviert); das App-Bundle
  wird nur neu gebaut, wenn es sich wirklich ändert, damit die macOS-Berechtigung erhalten bleibt.
- Zwischenablage-Abgleich (Text) ist standardmäßig an und lässt sich im Menü ausschalten.
- **English, 简体中文, Deutsch:** Menü, Mitteilungen und Installer folgen der macOS-Sprache; im Menü
  (Sprache) umstellbar.

## Voraussetzungen

- macOS mit Homebrew, `brew install scrcpy` (EdgeLink startet den scrcpy-Server auf dem Handy; geschrieben
  für scrcpy 5.0.1. Nach einem scrcpy-Update prüft EdgeLink bei jedem Start, ob das Handy seine virtuelle Maus
  angenommen hat, und meldet, wenn ein Update nötig ist), adb (platform-tools) 37 oder neuer.
- Auf dem Handy: Entwickleroptionen mit USB-Debugging und/oder Wireless Debugging (einmal koppeln:
  `adb pair <ip:port> <code>`).
- **Samsung:** Der Auto Blocker sperrt sowohl USB- als auch Wireless Debugging. Ihn ausschalten *und* seine
  Option „Automatisch einschalten“ (Turn on automatically) ausschalten – sonst schaltet er sich nach
  30 Minuten wieder ein und trennt die Verbindung.
- macOS-Berechtigung: **Bedienungshilfen** für EdgeLink („Eingabeüberwachung“ war im Test nicht nötig).

## Installation

`Install EdgeLink.command` einmal ausführen. In der Menüleiste erscheint ein Maussymbol; die Berechtigung
für Bedienungshilfen erteilen, wenn danach gefragt wird, dann Start wählen. `Test Phone Pointer.command`
lässt den Handyzeiger nur ein paar Quadrate zeichnen (keine Mac-Berechtigungen nötig).

## Deinstallation

EdgeLink beenden, `~/Applications/EdgeLink.app`, `~/Library/Application Support/EdgeLink`,
`~/.edgelink-ui.json`, `~/.edgelink.lock` und (falls verwendet)
`~/Library/LaunchAgents/com.zengtao.edgelink.plist` löschen und EdgeLink aus den Bedienungshilfen entfernen.

## Sicherheitshinweise

Solange der Zeiger auf dem Handy ist, leitet EdgeLink deine Tastatureingaben am Mac an das Handy weiter, und
es braucht die Berechtigung für Bedienungshilfen, um Maus und Tastatur zu beobachten. Es sendet nichts
irgendwohin außer über adb an das Handy. Lies den Code (zwei Python-Dateien), bevor du es installierst.

## Lizenz

MIT, siehe `LICENSE` (das ursprüngliche DualGlide-Copyright bleibt erhalten).
