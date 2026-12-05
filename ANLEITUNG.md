# Bard Hero – Anleitung

Rhythmusspiel für den Zynthian (Raspberry Pi 5): Du spielst die Melodie eines Liedes – mit Keytar,
Gitarren-Controller, BeatStep, Zynthian-Tasten, Tastatur oder Gamepad –, die Band spielt den Rest. Greifst du
daneben, verstummt die Melodie, bis du wieder triffst.

## Neu in Version 1.81: DIN-Buchse immer mit der richtigen Geschwindigkeit

Die MIDI-Buchse (DIN, z. B. Keytar oder Handpan) braucht 31250 Baud. Bisher stellte Bard Hero das mit `stty` ein;
ohne das Overlay `midi-uart` kennt `stty` diese Zahl aber nicht – die Buchse lief dann still auf 38400 und es kam
nur Kauderwelsch an. Jetzt:

- Ist die gemeinsame Bibliothek der Zynthian-Apps da (`zyngemeinsam`, kommt mit ZynSimple), stellt sie die Buchse
  ein – dieselbe Stelle wie bei allen anderen Programmen.
- Sonst macht Bard Hero es selbst genauso: Overlay `midi-uart` aktiv → 38400 (das ergibt 31250 an der Buchse);
  ohne Overlay echte 31250 direkt beim Treiber (termios2) und danach nachgelesen.
- Klappt das nicht, gibt es **kein stilles Ausweichen** mehr: oben erscheint „DIN-Buchse: 31250 Baud nicht
  einstellbar“, in „MIDI prüfen“ steht die Buchse rot, und der Grund steht im Protokoll (`journalctl -u bard-hero`).
- Hält schon ein anderes Programm die Buchse (ttymidi, der MIDI-Verteiler, Tekk-Maschine …), öffnet Bard Hero sie
  nicht – es gibt nie zwei Leser, die sich die Noten teilen. „MIDI prüfen“ zeigt dann „belegt von …“. Alle 10 s
  wird nachgesehen, ob sie wieder frei ist.
- Das blinde Umschalten zwischen 31250 und 38400 bei Datensalat ist weg; stattdessen steht dort
  „Datensalat – Kabel prüfen“.

## Neu in Version 1.8: Bluetooth in den Einstellungen

Die Musik geht auf Wunsch **zusätzlich** an einen Bluetooth-Lautsprecher, Kopfhörer oder die Anlage – der
Kabelausgang bleibt. Die Arbeit macht ZynSimple (ab Version 10.0); fehlt es, steht in der Zeile
„braucht ZynSimple 10.0“ und sie tut nichts.

- **Einstellungen → „🎧 Bluetooth“** (direkt unter „📶 WLAN“): die Zeile zeigt „aus“, „an · <Gerät>“ oder
  „noch nicht eingerichtet“. SEL (oder antippen) öffnet die Bluetooth-Liste.
- **Oben** der Stand („Musik auch über …“) und deutlich in Gelb: **„Zum Spielen Kabelausgang – Bluetooth verschiebt
  den Takt“**. Bluetooth hinkt etwa 0,2 s hinterher – zum Zuhören und für die Anlage gut, zum Spielen nach Gehör
  nicht: dann die Kopfhörer/Boxen am Kabelausgang nehmen.
- **Darunter:** „🔍 Geräte suchen“ (8 s), „▶ Musik auch über Bluetooth“ bzw. „■ Trennen“, „⚙ Bluetooth-Ton
  einrichten“ (nur solange es noch nicht eingerichtet ist; einmalig, braucht Internet; nicht im Auftritts-Modus),
  dann die Geräte – Lautsprecher und Kopfhörer zuerst. **Gerät antippen = verbinden** (Lautsprecher vorher in den
  Kopplungs-Modus bringen, meist Bluetooth-Taste lange drücken). **Vergessen:** auf „✕ vergessen“ tippen oder ◀,
  dann **nochmal tippen** (innerhalb von 4 s) – kein Rückfrage-Fenster.
- **Nie warten:** alles läuft im Hintergrund mit Zeitgrenze; oben steht „sucht …“ / „verbindet mit … “ und danach
  das Ergebnis (grün) oder der Grund (rot). Wird gerade gesucht, wird ein Antippen vorgemerkt und gleich danach
  erledigt. Der Ton läuft die ganze Zeit weiter.
- **Tastenlicht:** ▲▼ gold, SEL grün („verbinden“/„antippen“, auf „■ Trennen“ rot), ◀ matt orange auf gekoppelten
  Geräten („vergessen“, nach dem ersten Druck hell „nochmal = vergessen“), BACK rot. BACK = zurück in die
  Einstellungen, auf die Bluetooth-Zeile.
- Im Dauertest öffnet sich Bluetooth nicht.

## Neu in Version 1.7: LAN-Anzeige

- In der WLAN-Liste steht oben rechts „LAN: verbunden · IP … · Mbit/s“ oder „LAN: kein Kabel“ – ändert sich von selbst,
  sobald ein Netzwerkkabel steckt oder gezogen wird. Die Zeile „📶 WLAN“ in den Einstellungen zeigt dann vorn „LAN <IP>“.
  Eingerichtet wird das LAN von ZynSimple (verbindet von selbst, LAN vor WLAN, das WLAN bleibt verbunden).

## Neu in Version 1.6: WLAN in den Einstellungen

Bard Hero kann jetzt selbst mit dem WLAN verbinden – jederzeit, auch im Auftritts-Modus und ohne Bard Hero zu
beenden. Der Ton läuft dabei weiter, die Oberfläche wartet nie (alles läuft im Hintergrund).

- **Einstellungen → „📶 WLAN“**: Die Zeile zeigt das Netz und die IP-Adresse. SEL (oder antippen) öffnet die
  WLAN-Liste: oben „Verbunden mit …“ und die IP-Adresse groß, darunter „↻ Suchen“ und die Netze in der Nähe
  (verbundenes und gespeicherte zuerst, dann nach Signal; Schloss = Passwort nötig).
- **Verbinden:** gespeicherte und offene Netze verbinden sofort. Für ein neues Netz mit Passwort poppt eine
  **Bildschirm-Tastatur (QWERTZ)** auf – fingergroß zum Antippen: Buchstaben, ⇧ (einmal = ein Großbuchstabe,
  zweimal schnell = feststellen), **123** und **#+=** für Zahlen und Sonderzeichen, ⌫, Leertaste, Auge (Passwort
  zeigen/verbergen; auch Tipp aufs Passwort-Feld) und „✓ Verbinden“ (grün, sobald es 8 Zeichen sind).
- **Ohne Touch (Zusatz):** ▲▼◀▶ oder die Drehregler wählen eine Taste – der erste freie Regler (meist Regler 2)
  geht die Tasten der Reihe nach durch, der nächste (meist Regler 3) die Reihen –, SEL oder Regler drücken tippt
  sie. Der Lautstärke-Regler bleibt immer Lautstärke. BACK = zurück zur Liste, nochmal BACK = Einstellungen.
- **Sicher:** Klappt ein Netz nicht (falsches Passwort, Netz weg, keine Antwort nach 40 s), geht der Zynthian
  von selbst zurück ins vorige Netz; das Ergebnis steht oben in der Liste („Passwort falsch – zurück bei …“, bei
  falschem Passwort: ✓ = neues Passwort). Ein neu verbundenes Netz verbindet sich künftig von selbst mit
  höchster Priorität. Das gerade genutzte Netz wird nie gelöscht, Passwörter erscheinen nie im Protokoll.
- **Tastenlicht:** In Einstellungen, WLAN-Liste und Tastatur leuchten genau die Tasten, die dort etwas tun
  (Pfeile gold, SEL grün, BACK rot, ⌫ orange; während verbunden wird nur BACK).
- Im Dauertest öffnet sich das WLAN nicht.

## Installieren

Am einfachsten aus dem ZynSimple-Mischpult: ⋯ → „🎸 Bard Hero“. Beim ersten Mal lädt ZynSimple Bard Hero von
GitHub, installiert die Spiel-Bausteine (pygame, FluidSynth, Soundfont – braucht Internet, einige Minuten) und
bereitet die Lieder vor (ein paar Minuten, nur einmal).

Von Hand (per SSH, als root):

    cd /tmp && wget -O bh.zip https://codeload.github.com/gansklebrig/Bard-Hero/zip/refs/heads/stabil
    unzip -q bh.zip && bash Bard-Hero-stabil/install.sh
    bard-hero start

Installiert wird nach `/zynthian/zynthian-my-data/bard-hero`, die vorige Version bleibt als `bard-hero.vorher`.
Spielstände, Einstellungen und vorbereitete Lieder liegen getrennt in `/zynthian/zynthian-my-data/bardhero`.

## Auftritts-Modus und Dauertest (gemeinsam mit den anderen Zynthian-Programmen)

- **Auftritts-Modus** (eingeschaltet im Mischpult unter ⇄ Apps): Bard Hero sucht dann nicht nach Updates und
  installiert keine. Im Titelmenü steht „Auftritts-Modus ist an – ausschalten“ – ein Tipp schaltet ihn für alle
  Programme wieder aus.
- **Dauertest** (Mischpult → Einstellungen → System): Das Gerät probt allein und drückt auch in Bard Hero wahllos
  Tasten. Solange er läuft, öffnen sich System-Menü, Einstellungen und Updates nicht; Rekorde und Einstellungen
  werden danach zurückgespielt. **BACK lange halten** beendet den Test.

## Updates

Bard Hero sucht beim Start und alle 6 Stunden selbst nach Updates (Einstellungen → Updates → „Automatisch
suchen“). Gibt es eins, steht im Titelmenü „⬆ Update auf Version …“.

- **Kanal Stabil** (Standard): nur Versionen, deren Tests grün sind. **Test**: immer das Neueste.
- Ein Update wird geladen, installiert, und Bard Hero startet von selbst neu.
- **Abgebrochene Installation:** Liegt die neueste Version schon heruntergeladen da, aber ist nicht installiert
  (Strom weg, Neustart …), zeigt Updates „Installation fortsetzen“ – ohne neu herunterzuladen.
- **Aufräumen:** Updates zeigt, was weg kann – alte oder schon installierte Update-Dateien, abgebrochene
  Downloads, Entpack-Reste, Lieder, die es nicht mehr gibt, und den Paket-Zwischenspeicher – und wie viel Platz
  das bringt. Ein Tipp auf „Aufräumen“ löscht genau das.

## MIDI prüfen, MIDI-Kanal, Lautstärke-Drehregler

- **MIDI prüfen** (Einstellungen → MIDI prüfen …): zeigt, welche MIDI-Eingänge gefunden wurden (JACK, USB,
  DIN-Buchse) und jede ankommende Taste mit Gerät, **Kanal** und Note. „Dein Controller sendet auf Kanal X“ –
  mit ✓ (SEL/Enter) wird genau dieser Kanal fest eingestellt. Kommt gar nichts an, liegt es nicht am Kanal,
  sondern an Kabel/Buchse.
- **MIDI-Kanal (Eingang):** „alle“ (Standard) oder nur Kanal 1–16 – andere Kanäle werden dann ignoriert.
- **DIN-Buchse:** Bard Hero liest sie selbst, wenn kein anderes Programm sie hält, und stellt 31250 Baud ein
  (siehe „Neu in Version 1.81“). Geht das nicht, steht es rot da – nie still eine falsche Geschwindigkeit.
- **Lautstärke:** Drehregler 1 am Zynthian ist überall die Gesamtlautstärke (mit Anzeige), auch mitten im Lied.
  Welcher Regler: Einstellungen → Lautstärke-Drehregler. Am Computer: + / −.

## Mit jedem Gitarren-Controller

- **Controller einrichten:** Nach „drück eine Taste auf deinem Instrument“ zeigt Bard Hero den erkannten Controller
  als kleine Zeichnung. Mit ✓ auf „Controller“ wählst du die Bauform und drückst die Tasten einmal der Reihe nach:
  - *Keytar / Keyboard* – C D E F G (Standard, nichts anzulernen)
  - *5 Tasten in einer Reihe* – klassische Guitar-Hero- und Rock-Band-Gitarren
  - *6 Tasten: 3 oben, 3 unten* – wie Guitar Hero Live
  - *6 Tasten in einer Reihe*
- **3 oben + 3 unten:** Die Notenbahn hat dann 3 Bahnen; jede Note ist ein Plektrum – hell = untere Taste,
  dunkel mit Glutrand = obere Taste. Auf *Leicht* nur die untere Reihe.
- **Gitarren mit Anschlag-Leiste** (USB-Gitarren als Gamepad): Beim Einrichten einmal anschlagen – dann gilt wie im
  Original: Bund greifen und anschlagen. Ohne Anschlag-Leiste zählt jeder Tastendruck sofort.
- USB-Gitarren werden am Namen erkannt („Guitar Hero Live“ → 3 + 3) und die Bauform schon vorgeschlagen.
- Einrichten geht auch unter Einstellungen → „Controller einrichten“. Jedes Gerät merkt sich seine Belegung.

## Rhythmusspiel mit der Keytar

Die dritte App neben Mischpult und DJ-Pult: **Bard Hero**, ein Guitar-Hero-artiges Spiel. Du spielst die Melodie
eines Liedes, die Band spielt den Rest. Greifst du daneben, verstummt die Melodie, bis du wieder triffst.

- **Starten:** ⋯ → „🎸 Bard Hero“, oder Einstellungen → System → Bard Hero, oder BACK 3 s → System-Menü.
  Beim allerersten Start werden einmalig die Spiel-Bausteine installiert (braucht Internet, einige Minuten) und die
  Lieder vorbereitet (ein paar Minuten, nur einmal; man kann schon spielen, sobald das erste Lied fertig ist).
- **13 eigene Lieder** in ganz verschiedenen Stimmungen: Lagerfeuer am Isarufer (gemütlich), Zur Krummen Gans
  (Tavernen-Polka), Funkenflug (Funk/Disco), Glut des Drachen (epischer Power Metal), Neonnebel (Synthwave),
  Die Hexe vom Moor (Folk-Jig im 6/8-Takt), Galopp der Goblins (Ska-Punk), Mondwalzer (Walzer),
  Sturm über Thalgard (Speed Metal), Handpan-Traum (Ambient Techno in D-Kurd), Ritt des Kraken (Surf-Rock),
  Laut und Ehrlich (Pop-Punk) und Die Feuerinsel (Tribal-Finale). Jedes Lied hat einen eigenen bewegten Hintergrund.
- **Spielarten:** *Hero* – die Tasten deines Controllers (Keytar C D E F G, jede Oktave), *Barde* – die echten Töne auf einer Klaviatur.
  Stufen Leicht, Mittel, Schwer, Meister.
- **Zu zweit:** *Duell* (beide die Melodie, wer hat mehr Punkte?) und *Duett* (Spieler 1 Melodie, Spieler 2 Bass).
  Jeder drückt am Anfang eine Taste auf seinem Gerät: Keytar, BeatStep, ein anderes MIDI-Gerät, die Zynthian-Tasten
  (F1–F4 + PLAY), eine Tastatur (1–5) oder ein Gamepad. Andere Tasten: Einstellungen → Tasten anlernen.
- **Inspiration:** goldene Notenfolgen fehlerfrei spielen füllt die Leiste; voll zündet sie selbst (oder per C+G
  gleichzeitig, Pedal oder Modulationsrad) – doppelte Punkte und Feuer.
- **Ton & Mikrofon:** Mikro an Zynthian-Eingang 1 oder 2 – Pegel, Hall und „Musik leiser beim Sprechen“ für
  Kommentatoren. Alle Pegel mit Anzeige, im Spiel jederzeit über die Pause erreichbar.
- **Beamer:** HDMI-Beamer anstecken – das Bild kommt automatisch auf Display und Beamer
  (Einstellungen → Bild: automatisch · Zynthian-Display · Beamer · beide).
- **Grafik:** Ruhig · Mittel · Prächtig – wenn das Bild ruckelt, eine Stufe runter. Verzögerung (z. B. am Beamer)
  misst „Verzögerung messen …“ selbst.
- **Menüs mit der Keytar:** C ▲ · D ▼ · E ◀ · F ▶ · G ✓ · A zurück. Am Zynthian: Pfeile, SEL, BACK, Drehregler.
  Zurück zum Mischpult: Titel → „Zum Mischpult“ oder BACK 3 s halten.
- Kein Blau – auch nicht im Spiel.

## Bedienung

- **Menüs mit der Keytar:** C ▲ · D ▼ · E ◀ · F ▶ · G ✓ · A zurück. Am Zynthian: Pfeile, SEL, BACK.
- **Drehregler 1** = Lautstärke, überall. **BACK 3 s** = Bard Hero verlassen (zum Mischpult, Aus, Neustart). **BACK 10 s am Stück** = Notausgang direkt ins Mischpult, auch wenn das Spiel hängt.
- Hilfe bei Problemen: `bard-hero pruefen` (per SSH) zeigt Pakete, Dienste, Lieder, Bildschirme und MIDI.
  Ein Absturz landet in `/zynthian/zynthian-my-data/bardhero/absturz.log`.
