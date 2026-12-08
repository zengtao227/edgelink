<p align="center">
  <img src="./assets/readme/hero.de.svg" width="100%" alt="EdgeLink: den Mac-Zeiger über den Bildschirmrand schieben und direkt am Android-Handy daneben weiterarbeiten">
</p>

<p align="center"><a href="README.md">English</a> · <a href="README.zh-CN.md">简体中文</a> · <b>Deutsch</b></p>

Leg ein Android-Handy neben den Mac und schieb den Zeiger über den Bildschirmrand: Er läuft als Androids
eigener Zeiger weiter, und Tastatur und Zwischenablage des Mac kommen mit. Schieb ihn gegen den
gegenüberliegenden Rand des Handybildschirms, und er ist wieder auf dem Mac. Keine Bildschirmspiegelung,
keine App auf dem Handy.

EdgeLink ist ein Fork von [DualGlide](https://github.com/faddies/dualglide), der auf dem Handy nie einen
unverschlüsselten WLAN-Port öffnet. Entwickelt und getestet mit einem Samsung Galaxy S25 Edge (Android 17)
und macOS.

## Was mit hinüber geht

- **Zeiger.** Android zeigt seinen eigenen Zeiger; Scrollen funktioniert, die Scrollgeschwindigkeit ist einstellbar.
- **Tastatur.** Mit der Mac-Tastatur auf dem Handy tippen. Die Befehlstaste wirkt dort als Ctrl, also
  kopieren und einfügen ⌘C / ⌘V wie gewohnt.
- **Zwischenablage (Text), in beide Richtungen.** Am Mac kopieren, hinüberwechseln, am Handy einfügen – und umgekehrt.
- **Dateien.** Dateien zum Handy-Rand ziehen, um sie in den Ordner `Download/EdgeLink` auf dem Handy zu senden.
- **Position.** Das Handy kann an jeder Seite des Mac liegen und nur einen Teil des Randes belegen (obere
  Hälfte, Mitte, untere Hälfte …), so wie man ein iPad in den Display-Einstellungen anordnet.

| Kurzbefehl | Wirkung |
| --- | --- |
| <kbd>Ctrl</kbd> <kbd>Opt</kbd> <kbd>Cmd</kbd> <kbd>B</kbd> | Zum Handy springen oder zurück zum Mac |
| <kbd>Ctrl</kbd> <kbd>Opt</kbd> <kbd>Cmd</kbd> <kbd>S</kbd> | Die im Finder ausgewählten Dateien ans Handy senden |
| <kbd>Ctrl</kbd> <kbd>Opt</kbd> <kbd>Cmd</kbd> <kbd>G</kbd> | Die neueste Datei aus dem Download-Ordner des Handys nach `~/Downloads/FromPhone` holen |

## So funktioniert es

<p align="center">
  <img src="./assets/readme/how-it-works.de.svg" width="100%" alt="Die EdgeLink-Menüleisten-App auf dem Mac spricht per adb mit dem scrcpy-Server auf dem Handy; Maus und Tastatur gehen als virtuelle USB-Geräte ans Handy, Text und Dateien in beide Richtungen">
</p>

Eine Menüleisten-App auf dem Mac beobachtet den Zeiger. Überquert er den Rand, steuert EdgeLink den kleinen
scrcpy-Server auf dem Handy (ohne Bild und Ton) und sendet Maus und Tastatur als virtuelle USB-Geräte, die
das Handy wie echte Hardware behandelt. Mit Kabel läuft die Verbindung über USB, sonst über gekoppeltes
Wireless Debugging (TLS). Reißt sie ab, verbindet sich EdgeLink selbst neu.

## Schnellstart

1. Auf dem Mac: [Homebrew](https://brew.sh) installieren, dann `brew install scrcpy`. Außerdem nötig: adb
   (platform-tools) 37 oder neuer. EdgeLink ist für scrcpy 5.0.1 geschrieben; nach einem scrcpy-Update prüft
   es bei jedem Start, ob das Handy seine virtuelle Maus noch annimmt, und meldet, wenn ein Update nötig ist.
2. Auf dem Handy: Entwickleroptionen mit USB-Debugging und/oder Wireless Debugging einschalten. Wireless
   Debugging einmal koppeln: `adb pair <ip:port> <code>`.
3. **Samsung:** Der Auto Blocker sperrt sowohl USB- als auch Wireless Debugging. Ihn ausschalten *und* seine
   Option „Automatisch einschalten“ (Turn on automatically) ausschalten – sonst schaltet er sich nach
   30 Minuten wieder ein und trennt die Verbindung.
4. `Install EdgeLink.command` einmal ausführen. In der Menüleiste erscheint ein Maussymbol; die Berechtigung
   für **Bedienungshilfen** erteilen, wenn danach gefragt wird („Eingabeüberwachung“ war im Test nicht
   nötig), dann **Start** wählen.

`Test Phone Pointer.command` lässt den Handyzeiger nur ein paar Quadrate zeichnen und braucht keine
Mac-Berechtigungen – damit lässt sich die Verbindung zum Handy allein prüfen.

## Änderungen gegenüber DualGlide

Basiert auf DualGlide (MIT, Upstream-Commit `eb1f4b5`; die ursprüngliche Anleitung steht in
[`README.upstream.md`](README.upstream.md)).

- **Kein unverschlüsselter WLAN-Port.** DualGlide schaltet das Handy auf das alte `adb tcpip 5555` um; dieser
  Port ist unverschlüsselt und bleibt in jedem Netz offen, bis das Handy neu startet. EdgeLink nutzt USB,
  wenn das Kabel steckt (am flüssigsten), sonst nur gekoppeltes Wireless Debugging (TLS-verschlüsselt).
  Unter Android 17 schaltet sich Wireless Debugging in Netzen, die du nicht erlaubt hast, selbst ab – das
  Handy ist also nur in deinem Heim-WLAN erreichbar.
- **Handybildschirm ohne DeX.** Verwendet die echte Bildschirmgröße des Handys (DualGlide ging von einer
  1000×562-Querformatfläche aus), damit Rückkehrkante und Eintrittshöhe auf einem Handy im Hochformat stimmen.
- **Position des Handys am Rand**, im Menü einstellbar.
- **Verbindet sich selbst neu**, wenn die Verbindung zum Handy abreißt.
- **Läuft aus einer Kopie auf der internen Festplatte** (`~/Library/Application Support/EdgeLink`), der
  Quellordner darf also auf einer externen Platte liegen. Jeder git-Commit, -Merge oder -Checkout in diesem
  Repository installiert diese Kopie automatisch neu (`.githooks`, vom Installer aktiviert); das App-Bundle
  wird nur neu gebaut, wenn es sich wirklich ändert, damit die macOS-Berechtigung erhalten bleibt.
- Zwischenablage-Abgleich (Text) ist standardmäßig an und lässt sich im Menü ausschalten.
- **English, 简体中文, Deutsch:** Menü, Mitteilungen und Installer folgen der macOS-Sprache; im Menü
  (Sprache) umstellbar.

## Sicherheitshinweise

Solange der Zeiger auf dem Handy ist, leitet EdgeLink deine Tastatureingaben am Mac an das Handy weiter, und
es braucht die Berechtigung für Bedienungshilfen, um Maus und Tastatur zu beobachten. Es sendet nichts
irgendwohin außer über adb an das Handy. Lies den Code (zwei Python-Dateien), bevor du es installierst.

## Deinstallation

EdgeLink beenden, `~/Applications/EdgeLink.app`, `~/Library/Application Support/EdgeLink`,
`~/.edgelink-ui.json`, `~/.edgelink.lock` und (falls verwendet)
`~/Library/LaunchAgents/com.zengtao.edgelink.plist` löschen und EdgeLink aus den Bedienungshilfen entfernen.

## Lizenz

MIT, siehe [`LICENSE`](LICENSE) (das ursprüngliche DualGlide-Copyright bleibt erhalten).
