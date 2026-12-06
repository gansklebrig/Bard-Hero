# Bard Hero – Anleitung

Rhythmusspiel für den Zynthian (Raspberry Pi 5): Du spielst die Melodie eines Liedes – mit Keytar,
Gitarren-Controller, BeatStep, Zynthian-Tasten, Tastatur oder Gamepad –, die Band spielt den Rest. Greifst du
daneben, verstummt die Melodie, bis du wieder triffst.

## Neu in Version 1.85: Texte überlappen nicht mehr

- **Tastenkarte (ALT gehalten):** lange Belegungen wie „MIDI-Weg · erst Menü schließen“ ragten aus ihren Tasten – jetzt
  wird die Schrift kleiner, notfalls stehen sie auf zwei Zeilen. Die Regler-Namen daneben kürzen sich mit „…“.
- **Notenbahn:** bei wenigen, breiten Spuren rutschten die Tastennamen (F1, F2 …) unten aus dem Bild – sie bleiben jetzt
  im Bild.
- **Pause:** die Hinweiszeile unten hat einen ruhigen Grund, die Keytar-Buchstaben scheinen nicht mehr durch.
- **Ton & Mikrofon:** der Hinweis „Mikro an Zynthian-Eingang 1 oder 2 …“ lief rechts aus dem Bild – jetzt auf zwei
  Zeilen unter den Pegeln.
- `grafik.text_zeigen(..., breite=…)` passt einen Text auf eine Breite ein (erst kleiner, dann „…“).

Für Entwickler: `BH_LESBAR=bericht.json python3 tests/zufall_test.py 3000` prüft jedes Bild auf Text über Text, Text aus
dem Feld und Text aus dem Bild (mit den echten Schriften, Bildschirm 800 × 480) und besucht dazu auch Einstellungen,
System, WLAN, Bluetooth, Pegel, MIDI-Test und Anlernen.

## Neu in Version 1.84: Das Bild bleibt für immer an

Nach längerer Zeit ohne Eingabe konnte das Bild schwarz werden. Die Hauptursache lag im Mischpult (das Energiesparen des
Zynthian, ab Werk nach 10 Minuten: Bildschirm, Hintergrundlicht und Prozessor herunter) – das stellt ZynSimple ab 11.03
ab. In Bard Hero schaltet `spiel-sitzung.sh` wie bisher Bildschirmschoner und DPMS aus (`xset s off -dpms s noblank`)
und jetzt zusätzlich das **Hintergrundlicht an**, falls es aus dem Mischpult heraus aus geblieben ist. Die
ZynSimple-Wache prüft jede Minute nach und schreibt eine Zeile `BILD …` ins Protokoll, falls etwas das Bild ausgeschaltet
hatte. Bard Hero selbst schaltet das Bild nie ab (das Abdunkeln hinter Menüs ist nur ein Schleier im Bild).

Test: `tests/bild_an_test.py`.

## Neu in Version 1.83: Hotkeys und Regler gelten auch, während ein Menü offen ist

Ist ein Menü offen – das Menü (MENU), das System-Menü (BACK 3 s), WLAN, Passwort, Bluetooth oder die Pause im Spiel –,
gelten weiter die Tasten der **zuletzt benutzten Seite** (Bard Hero merkt sie sich). Dem Menü gehören nur:

| Gehört dem Menü | |
|---|---|
| ▲ ▼ ◀ ▶ · SEL | blättern, ändern, öffnen |
| BACK | kurz zurück · 3 s System-Menü · 10 s Notausgang (unverändert) |
| MENU | schließt – zurück auf die letzte Seite (vorher immer zum Titel) |
| **Regler 2** (der erste Regler, der nicht die Lautstärke ist) | blättern, drücken = öffnen |

**Alles andere wirkt wie auf der letzten Seite:** Regler 1 = Lautstärke, ALT + Regler 1–4 (Gesamt · Musik · Melodie ·
Mikrofon), STOP (Panik), TEMPO (Tap), REC (5 s halten), PLAY (z. B. Titel → Liedauswahl, Liedauswahl → Lied starten,
Ergebnis → nochmal), F1/F2 im Bühnen-Check (klingt / nicht).

- Eine Fenster-Taste (ZS3, MIXER, CTRL, PAD) nur antippen wechselt im Menü **nicht** das Fenster; sie leuchtet weiter wie
  das letzte Fenster, die Tastenkarte sagt „erst Menü schließen“.
- **Regler 3 und 4** tun im Menü nichts: auf den Seiten blättern sie nur die Seite selbst, die unter dem Menü verdeckt
  wäre. Die Passwort-Tastatur nutzt zwei Regler (Taste · Reihe).
- **Im Spiel:** Es gibt kein Menü über dem laufenden Lied. Die Pause (STOP, MENU oder BACK) ist das Menü des Spiels:
  dort sind F1–F4 und PLAY **nie Saiten**, PLAY = weiterspielen, MENU oder BACK = weiterspielen, eine Fenster-Taste
  wechselt nichts. Aus dem System-Menü (BACK 3 s im Spiel) führt PLAY zurück ins Spiel und spielt weiter.
- **Tasten-Echo (neu):** jede Taste zeigt oben kurz, was sie gerade ausgelöst hat – im Menü nur die durchgereichten
  Tasten, nicht das Blättern, im Spiel nie. Abschaltbar: Menü → Anzeige und Regler → „Tasten-Echo“.
- Licht und Tastenkarte zeigen genau diese Mischung (eine Quelle: `App.karte()` über
  `zyngemeinsam.tasten.menue_durchreichen`, sobald die Bibliothek sie hat; bis dahin derselbe Sinn in `licht.py`).
- Ersatzkopie der gemeinsamen Bibliothek auf ZynSimple 11.00 (Bühnen-Check schaltet im Dauertest den Auftritts-Modus
  nicht mehr ein).
- Geprüft bei jedem Hochladen (`tests/spiel_test.py`, Abschnitt „Menü-Hotkeys“).

## Neu in Version 1.82: gemeinsame Bibliothek – dieselben Tasten, dieselbe Leiste wie in jeder Zynthian-App

Bard Hero nutzt jetzt die gemeinsame Bibliothek aller Zynthian-Apps (`zyngemeinsam`, kommt mit ZynSimple). Bard Hero
bringt eine **Ersatzkopie** mit (Ordner `zyngemeinsam_ersatz`) und nimmt immer die neuere von beiden (installiert oder
Ersatz). Fehlen beide, läuft alles wie bisher auf dem eigenen Weg (ohne Leiste, MIDI-Weg und Bühnen-Check).
Welche gerade gilt, steht im Menü unter „Gerät → Gemeinsame Bibliothek“ und in `bard-hero pruefen`.

**Neu im Bild**
- **„Was spielt gerade“-Leiste oben** (wie in jeder App): ▶/■ · Tempo · Takt-Quelle („TR-8S · Takt kommt“ grün,
  „TR-8S? · kein Takt!“ rot) · Handpan → Streichfett mit zwei Lämpchen · Tonart des Liedes · Ton-Pegel (fällt der Ton
  aus: rot „KEIN TON“) · CPU/°C · Schloss = Auftritts-Modus. Im Spiel ist sie schmal (▶ · Tempo · Takt · Ton · Schloss).
- **MIDI-Weg (PAD):** ein Bild für alle Programme – Geräte links, Bard Hero in der Mitte, Streichfett/Zynthian rechts,
  Linien für Thru, „spielt mit“ und Takt, Lämpchen mit der letzten Note. ▲▼ (oder Regler) wählen, SEL/Tipp stellt um
  (Kanal +1, Weg an/aus, Takt-Quelle), ◀ ▶ = −1/+1. Was hier steht, gilt in jedem Programm.
- **Bühnen-Check (PAD nochmal):** prüft die ganze Kette – Handpan anschlagen, Testnote an den Streichfett
  (**F1 = klingt, F2 = nicht**), Takt 3 s zählen, Ton raus, Eingang, USB, Rechner, Speicher – mit großem Urteil oben
  und „Was tun“ unten. **PLAY = nochmal prüfen.** Am Ende schaltet er den Auftritts-Modus ein (nicht im Dauertest).
- **Tastenkarte:** ALT halten zeigt alle Tasten mit dem, was sie gerade tun – aus derselben Karte wie das Licht.
- **Update-Fortschritt** unten im Bild (die Musik spielt weiter).

**Tasten – jetzt wie in jeder App (Grund-Karte)**

| Taste | Bard Hero |
|---|---|
| PLAY | Start: Titel und Menüs → gleich zur Liedauswahl (Solo) · Liedauswahl → Lied starten · Pause → weiter · Ergebnis → dasselbe Lied nochmal |
| STOP | Panik: alles still (im Spiel = Pause, Vorschau aus, Streichfett „alle Noten aus“, wenn das Thru an ist) – schaltet nie aus |
| REC | **5 s halten** = Aufnahme starten/stoppen (siehe unten) |
| TEMPO | Tap – zeigt das getippte Tempo |
| MENU | das Menü (eine flache Liste); MENU nochmal = zu |
| BACK | kurz zurück · 3 s System-Menü · 10 s Notausgang ins Mischpult |
| ALT halten | Schnellgriffe: Regler 1–4 = Gesamt · Musik · Melodie · Mikrofon; Tastenkarte im Bild |
| ZS3 | Fenster „Spielen“ (Titel, Spielerwahl, Liedauswahl, Spiel) |
| MIXER | Fenster „Ton“ (Ton & Mikrofon) |
| CTRL | Fenster „Prüfen“ (MIDI prüfen) |
| PAD | Fenster „MIDI-Weg“ · nochmal = Bühnen-Check |
| F1–F4 | im Spiel Saiten (siehe unten), im Bühnen-Check F1 klingt / F2 nicht, sonst aus |

**Ausnahme im Spiel:** solange ein Lied läuft (und beim Anlernen / „drück eine Taste“), sind **F1–F4 + PLAY die
Saiten** – das steht beim Einzählen im Bild. Die Fenster-Tasten sind dann dunkel und tun nichts.
Die Takt-Quelle liegt nie auf einer Taste – nur im MIDI-Weg (Menü oder PAD).

**Änderungen gegenüber 1.81:** PLAY ist nicht mehr „OK“ in Menüs (dafür SEL), STOP ist nicht mehr „zurück“
(dafür BACK), MENU öffnet überall das Menü. Die Tasten leuchten nur noch aus dieser einen Karte – auch im Titelbild
und im Spiel (Saiten in den Farben der Notenbahn, bei Inspiration orange).

**REC 5 s halten (Regel für alle Zynthian-Apps):** Ein einfacher Druck auf REC nimmt **nie** etwas auf. Erst wenn
REC 5 s am Stück gehalten wird, startet bzw. stoppt die Aufnahme. Während des Haltens steht im Bild
„weiter halten → Aufnahme starten (3 s)“ mit Balken, und die REC-Taste füllt sich von matt zu hellem Rot.
Loslassen oder eine andere Taste/ein Regler bricht ab – ohne dass etwas passiert. Während der Aufnahme pulsiert REC
rot. Aufgenommen wird, was aus dem Zynthian kommt (Band, Melodie, Mikrofon), als WAV nach
`/zynthian/zynthian-my-data/bardhero/aufnahmen/` (mit `jack_capture`, ≈ 0,7 GB je Stunde; unter 2 GB freiem Platz
startet sie nicht, unter 1 GB hört sie von selbst auf). Im Dauertest gibt es keine Aufnahmen.

**MIDI:** Die DIN-Buchse liest Bard Hero jetzt über den gemeinsamen Leser (ein Leser, 31250 Baud, wartet, solange ein
anderes Programm sie hält); läuft der gemeinsame MIDI-Verteiler, meldet sich Bard Hero dort an. Das Thru
(Handpan → Streichfett) kommt aus dem MIDI-Weg. Aus „MIDI-Kanal (Eingang)“ wird der **Keytar-Kanal** des MIDI-Wegs:
◀ ▶ stellt ihn um, **SEL = erkennen** (der nächste Ton der Keytar legt den Kanal fest). Der früher in Bard Hero
eingestellte Kanal wird beim ersten Start einmal übernommen. „MIDI prüfen“ (CTRL) setzt ihn ebenso.

**Menü:** eine flache Liste mit Überschriften (Spiel · Anzeige und Regler · MIDI mit allen Zeilen des MIDI-Wegs ·
Netz · Update · Gerät). Die eigene Seite „Updates …“ gibt es nicht mehr – unter „Update · installiert: Version …“
stehen die Zeilen direkt: „Version … laden und installieren“ bzw. „Installation fortsetzen“, „Jetzt nach Updates
suchen“, „Aufräumen“, „Automatisch suchen“, „Update-Kanal“. Updates laden jetzt **sparsam** (nur geänderte Dateien,
sonst von selbst das ganze Paket). Im Auftritts-Modus steht dort nur „Updates sind gesperrt“, und ganz oben im Menü
„Auftritts-Modus ist an – ausschalten“.

**WLAN und Bluetooth** kommen aus der gemeinsamen Bibliothek (derselbe Verwalter wie im Mischpult) – die Bedienung
bleibt gleich. Ein über die Liste gewähltes Netz wird jetzt auch dann verbunden, wenn gerade noch gesucht wird
(gleich danach).

**Tasten-Helfer:** `python3 -m zyngemeinsam.tasten` (gemeinsam, LEDs gebündelt); steigt er gleich wieder aus, nimmt
Bard Hero seinen eigenen `tasten.py`.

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
  installiert keine. Im Titelmenü und ganz oben im Menü steht „Auftritts-Modus ist an – ausschalten“ – ein Tipp
  schaltet ihn für alle Programme wieder aus. Das Schloss in der Leiste zeigt ihn.
- **Dauertest** (Mischpult → Einstellungen → System): Das Gerät probt allein und drückt auch in Bard Hero wahllos
  Tasten. Solange er läuft, öffnen sich System-Menü und Menü nicht, es gibt keine Updates, keine Aufnahmen und keine
  Änderungen am MIDI-Weg; der Bühnen-Check schaltet keinen Auftritts-Modus ein. Rekorde und Einstellungen werden
  danach zurückgespielt. **BACK lange halten** beendet den Test.

## Updates

Bard Hero sucht beim Start und alle 6 Stunden selbst nach Updates (MENU → Update → „Automatisch suchen“). Gibt es
eins, steht im Titelmenü „⬆ Update auf Version …“ – ein Tipp lädt und installiert es gleich.

- **Kanal Stabil** (Standard): nur Versionen, deren Tests grün sind. **Test**: immer das Neueste.
- Ein Update wird geladen, installiert, und Bard Hero startet von selbst neu.
- **Abgebrochene Installation:** Liegt die neueste Version schon heruntergeladen da, aber ist nicht installiert
  (Strom weg, Neustart …), steht im Menü „Installation fortsetzen“ – ohne neu herunterzuladen.
- **Sparsam:** geladen werden nur die geänderten Dateien (meist Kilobyte); klappt das nicht, das ganze Paket.
- **Aufräumen:** das Menü zeigt, was weg kann – alte oder schon installierte Update-Dateien, abgebrochene
  Downloads, Entpack-Reste, Lieder, die es nicht mehr gibt, und den Paket-Zwischenspeicher – und wie viel Platz
  das bringt. Ein Tipp auf „Aufräumen“ löscht genau das.

## MIDI prüfen, MIDI-Kanal, Lautstärke-Drehregler

- **MIDI prüfen** (CTRL oder Menü → MIDI prüfen …): zeigt, welche MIDI-Eingänge gefunden wurden (JACK, USB,
  DIN-Buchse) und jede ankommende Taste mit Gerät, **Kanal** und Note. „Dein Controller sendet auf Kanal X“ –
  mit ✓ (SEL/Enter) wird genau dieser Kanal fest eingestellt. Kommt gar nichts an, liegt es nicht am Kanal,
  sondern an Kabel/Buchse.
- **Keytar-Kanal (Eingang):** steht im gemeinsamen MIDI-Weg (gilt in jedem Programm): „alle Kanäle“, „erkennt beim
  ersten Ton“ oder Kanal 1–16 – andere Kanäle werden dann ignoriert. SEL = erkennen. Ohne Bibliothek wie bisher
  „MIDI-Kanal (Eingang)“.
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

- **Menüs mit der Keytar:** C ▲ · D ▼ · E ◀ · F ▶ · G ✓ · A zurück. Am Zynthian: Pfeile, SEL, BACK, Regler 2.
  Alle anderen Tasten wirken im Menü wie auf der zuletzt benutzten Seite (siehe „Neu in Version 1.83“).
- **Zynthian-Tasten:** siehe Tabelle in „Neu in Version 1.82“ (PLAY Start · STOP Panik · REC 5 s halten · TEMPO Tap ·
  MENU Menü · ALT Schnellgriffe · ZS3 Spielen · MIXER Ton · CTRL Prüfen · PAD MIDI-Weg/Bühnen-Check).
- **Drehregler 1** = Lautstärke, überall. **BACK 3 s** = Bard Hero verlassen (zum Mischpult, Aus, Neustart). **BACK 10 s am Stück** = Notausgang direkt ins Mischpult, auch wenn das Spiel hängt.
- Hilfe bei Problemen: `bard-hero pruefen` (per SSH) zeigt Pakete, Dienste, Lieder, Bildschirme und MIDI.
  Ein Absturz landet in `/zynthian/zynthian-my-data/bardhero/absturz.log`.
