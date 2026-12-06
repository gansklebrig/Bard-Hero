#!/usr/bin/env python3
"""Zufallstest: tausende zufällige Zynthian-Tasten (auch lang gehalten), Drehregler, Touch und Keytar-Noten –
wie der Dauertest des Geräts (die Dauertest-Marke ist gesetzt). Kein Absturz, keine Sackgasse (ZS3 führt immer zurück
zum Spielen), jede Taste leuchtet nur aus karte(), nie Blau, kein Bild braucht lange, Bard Hero beendet sich nie selbst.

Aufruf:  python3 tests/zufall_test.py [anzahl] [fotos]          (mit BH_OHNE_ZYNGEMEINSAM=1 im Rückfall)
"""
import os
import random
import sys
import tempfile
import time

HIER = os.path.dirname(os.path.abspath(__file__))
SPIEL = os.path.dirname(HIER)
N = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
FOTOS = sys.argv[2] if len(sys.argv) > 2 else ""
tmp = tempfile.mkdtemp(prefix="bh-zufall-")
os.environ.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", BH_TON="sdl", BH_KEINE_TASTEN="1", BH_KEIN_UPDATE="1",
                  ZS_DT_MARKE=os.path.join(tmp, "dt"), ZS_DT_STOPP=os.path.join(tmp, "stopp"),
                  ZS_AUFTRITT=os.path.join(tmp, "auftritt"), ZG_DATEN=os.path.join(tmp, "zg"),
                  ZG_MIDI_WEG=os.path.join(tmp, "midi-weg.json"), ZG_MIDI_AKTIV=os.path.join(tmp, "aktiv.json"),
                  ZG_MIDI_STAND=os.path.join(tmp, "stand.json"), ZS_SPIELT=os.path.join(tmp, "spielt"),
                  ZG_UPDATESPERRE=os.path.join(tmp, "sperre.json"), ZG_CHECK_LOG=os.path.join(tmp, "check.log"),
                  ZS_JSON=os.path.join(tmp, "zs.json"), ZG_ALT_BH=os.path.join(tmp, "bh.json"),
                  BH_DIN=os.path.join(tmp, "keine-din"), BH_BLUETOOTH=os.path.join(tmp, "kein-bt.py"),
                  BH_NMCLI=os.path.join(tmp, "kein-nmcli"), BH_JACK_CAPTURE=os.path.join(tmp, "kein-jack-capture"))
os.environ.setdefault("BH_DATEN", "/tmp/bh-test-daten")          # vorbereitete Lieder aus spiel_test (sonst ohne)
os.makedirs(os.path.join(tmp, "zg"))
sys.path[:0] = [SPIEL, os.path.join(SPIEL, "lieder")]
import pygame  # noqa: E402
import bardhero as bh  # noqa: E402

random.seed(int(os.environ.get("BH_ZUFALL_SEED", "7")))
LESBAR = os.environ.get("BH_LESBAR")                            # BH_LESBAR=bericht.json: jedes Bild auf Lesbarkeit prüfen
if LESBAR:
    sys.path.insert(0, HIER)
    import lesbar_pg  # noqa: E402
    lesbar_pg.einhaengen(bh.g if hasattr(bh, "g") else __import__("grafik"), pygame)
    pygame.display.get_desktop_sizes = lambda: [(800, 480)]     # wie das Zynthian-Display
TASTEN = [t for t in bh.licht.TASTEN]
fehler = []


def marke():
    open(os.environ["ZS_DT_MARKE"], "w").close()                 # Dauertest läuft (alle 10 s erneuert)


marke()
app = bh.App()
app.uhr = pygame.time.Clock()
app.start_render_ab = time.monotonic() + 3600
app.wechsel(bh.Titel(app))
W, H = app.groesse
langsam = []
szenen = set()
gehalten = {}


def schritt():
    t = time.monotonic()
    vorher = app.szene
    if LESBAR:
        lesbar_pg.neu()
    app.schritt(1 / 60)
    if LESBAR:
        sz = app.szene
        lesbar_pg.pruefen(type(sz).__name__ + "".join(f" +{k}" for k in ("menue", "pause", "overlay", "dialog")
                                                      if getattr(sz, k, None)))
    d = time.monotonic() - t
    # ein Szenenwechsel darf etwas dauern (ein Lied laden baut Notenbahn und Hintergrund) – sonst nie
    if d > (2.0 if app.szene is not vorher else 0.5):
        langsam.append((round(d, 2), type(app.szene).__name__))
    szenen.add(type(app.szene).__name__)


t0 = time.monotonic()
for i in range(N):
    if i % 300 == 0:
        marke()
    r = random.random()
    jetzt = time.monotonic()
    q = app.eingaben.q
    if r < 0.55:
        name = random.choice(TASTEN)
        if name in gehalten:
            q.append(("taste", "zyn", name, jetzt, 0))
            gehalten.pop(name)
        else:
            q.append(("taste", "zyn", name, jetzt, 1))
            if random.random() < 0.85:
                q.append(("taste", "zyn", name, jetzt + 0.05, 0))
            else:
                gehalten[name] = jetzt
    elif r < 0.62:
        q.append(("taste", "zyn", "BACK_LANG", jetzt, 1))
    elif r < 0.75:
        q.append(("dreh", "zyn", random.randrange(4), jetzt, random.choice((-3, -1, 1, 2))))
    elif r < 0.85:
        n = random.choice((60, 62, 64, 65, 67, 69, 48, 71))
        q.append(("an", "midi:Keytar:1", n, jetzt, 100))
        q.append(("aus", "midi:Keytar:1", n, jetzt + 0.08, 0))
    elif r < 0.95:
        app.szene.tipp((random.uniform(0, W), random.uniform(0, app.flaeche[1])))
    else:
        app.rec.druck(jetzt - 6)                                    # „5 s gehalten“ – im Dauertest keine Aufnahme
        app.rec.tick()
    schritt()
    k, regler = app.karte()
    if len(regler) != 4:
        fehler.append(f"Schritt {i}: {len(regler)} Regler in {type(app.szene).__name__}")
    for taste, (text, rgb) in k.items():
        r_, g_, b_ = (int(x) for x in rgb[:3])
        if b_ > max(r_, g_) and not r_ >= 0.6 * b_:
            fehler.append(f"Schritt {i}: {taste} leuchtet blau {rgb} in {type(app.szene).__name__}")
    if not app.laeuft:
        fehler.append(f"Schritt {i}: Bard Hero hat sich beendet (im Dauertest verboten)")
        break
    if fehler and len(fehler) > 5:
        break
for name in list(gehalten):
    app.eingaben.q.append(("taste", "zyn", name, time.monotonic(), 0))
schritt()
if FOTOS:
    os.makedirs(FOTOS, exist_ok=True)
    pygame.image.save(app.bildschirm, os.path.join(FOTOS, "40-zufall-ende.png"))
# keine Sackgasse: aus jeder Lage zurück zum Spielen – BACK, dann ZS3; im Spiel: STOP (= Pause), „Zur Liedauswahl“
def druck(name):
    app.eingaben.q.append(("taste", "zyn", name, time.monotonic(), 1))
    app.eingaben.q.append(("taste", "zyn", name, time.monotonic(), 0))
    schritt()


for _ in range(8):
    if isinstance(app.szene, bh.Titel):
        break
    if isinstance(app.szene, bh.Spiel):
        ende = time.monotonic() + 20
        while app.szene.zustand == "laden" and time.monotonic() < ende:
            schritt()
        druck("STOP")
    else:
        druck("BACK")
        druck("ZS3")
    if isinstance(app.szene, bh.Spiel) and app.szene.pause:
        app.szene.pause.waehlen_schluessel("aufgeben")
        app.szene.pause_waehlen()
        schritt()
    if isinstance(app.szene, (bh.Liedwahl, bh.Spielerwahl, bh.Ergebnis)):
        app.wechsel(bh.Titel(app))
if not isinstance(app.szene, (bh.Titel, bh.Liedwahl, bh.Spielerwahl, bh.Ergebnis)):
    fehler.append(f"Sackgasse: kein Weg zurück zum Spielen aus {type(app.szene).__name__}")
if langsam:                                         # ein einzelner Ausreißer der Testmaschine ist erlaubt
    print("langsame Bilder:", langsam[:5])
    if len(langsam) > 2 or max(d for d, _ in langsam) > 1.5:
        fehler.append(f"langsame Bilder: {langsam[:5]}")
if app.aufnahme.laeuft:
    fehler.append("im Dauertest wurde eine Aufnahme gestartet")
if not os.path.exists(os.environ["ZS_DT_STOPP"]):
    fehler.append("BACK lang hat den Dauertest nicht beendet (Stopp-Datei fehlt)")
dauer = time.monotonic() - t0
app.laeuft = False
app.aufraeumen = lambda: None
app.ton.ende()
print(f"Zufallstest ({'Bibliothek ' + bh.gemeinsam.herkunft() if bh.zg else 'Rückfall'}): {N} Eingaben in {dauer:.0f} s, "
      f"Szenen: {', '.join(sorted(szenen))}")
if LESBAR:
    # Seiten, die der Zufall selten erreicht: Einstellungen (jede Zeile), System, Ergebnis, Kalibrieren, Anlernen
    def _taste(n):
        app.eingaben.q.append(("taste", "zyn", n, time.monotonic(), 1))
        app.eingaben.q.append(("taste", "zyn", n, time.monotonic(), 0))
        schritt()
    try:
        os.remove(os.environ["ZS_DT_MARKE"])                       # Dauertest aus – sonst öffnen Einstellungen/System nicht
    except OSError:
        pass
    for _bau in (lambda: bh.Einstellungen(app), lambda: bh.netzwahl.WlanListe(app, bh.Titel(app), suchen=False),
                 lambda: bh.netzwahl.Zeichenwahl(app, "Heimnetz mit langem Namen", "WPA2", bh.Titel(app)),
                 lambda: bh.bluetoothwahl.BluetoothListe(app, bh.Titel(app)), lambda: bh.System(app, bh.Titel(app)), lambda: bh.Pegel(app, bh.Titel(app)),
                 lambda: bh.MidiTest(app, bh.Titel(app)), lambda: bh.Anlernen(app, 0, zurueck=bh.Titel(app))):
        try:
            _sz = _bau()
        except Exception as _e:
            print("Lesbarkeit: Seite nicht gebaut:", _e)
            continue
        if _sz is None:
            continue
        app.wechsel(_sz)
        for _ in range(3):
            schritt()
        for _k in range(45):
            if app.szene is not _sz:
                break
            if FOTOS and _k in (0, 12, 30):
                os.makedirs(FOTOS, exist_ok=True)
                pygame.image.save(app.bildschirm, os.path.join(FOTOS, f"lesbar-{type(_sz).__name__}-{_k}.png"))
            _taste("DOWN")
    _l = lesbar_pg.bericht(LESBAR)
    print(f"Lesbarkeit: {len(_l)} Stellen → {LESBAR}")
for f in fehler:
    print("✗", f)
print("Zufallstest:", "alles in Ordnung" if not fehler else f"{len(fehler)} Fehler")
os._exit(1 if fehler else 0)
