#!/usr/bin/env python3
"""Rückfall ohne gemeinsame Bibliothek: Bard Hero läuft dann den bisherigen eigenen Weg – mit derselben Grund-Karte,
derselben REC-Regel (5 s halten) und ohne die Teile, die es nur mit der Bibliothek gibt (Leiste, MIDI-Weg, Bühnen-Check).
Dazu: das Laden (gemeinsam.py) wählt die richtige Fassung.

Aufruf:  python3 tests/rueckfall_test.py
"""
import os
import subprocess
import sys
import tempfile
import time

HIER = os.path.dirname(os.path.abspath(__file__))
SPIEL = os.path.dirname(HIER)
ERSATZ = os.path.join(SPIEL, "zyngemeinsam_ersatz")
tmp = tempfile.mkdtemp(prefix="bh-rueckfall-")
fehler = 0


def pruef(text, ok, info=""):
    global fehler
    print(("ok   " if ok else "FEHLER ") + text + ("" if ok else f"  ({info})"), flush=True)
    fehler += 0 if ok else 1


# ---- 1. Laden: welche Fassung? (eigener Prozess je Fall – das Laden passiert beim Import) ----
def lade(**env):
    e = dict(os.environ, **env)
    for k in [k for k, v in env.items() if v is None]:
        e.pop(k, None)
    r = subprocess.run([sys.executable, "-c", "import gemeinsam; print(gemeinsam.herkunft())"], cwd=SPIEL, env=e,
                       capture_output=True, text=True, timeout=30)
    return r.stdout.strip()


leer = os.path.join(tmp, "nichts")
pruef("ohne installierte Bibliothek: die Ersatzkopie", lade(ZG_ZIEL=leer, BH_OHNE_ZYNGEMEINSAM=None).startswith("Ersatzkopie"),
      lade(ZG_ZIEL=leer, BH_OHNE_ZYNGEMEINSAM=None))
alt = os.path.join(tmp, "alt", "zyngemeinsam")                     # installiert, neuere Nummer, aber nur API 1
os.makedirs(alt)
with open(os.path.join(alt, "__init__.py"), "w") as f:
    f.write("API_VERSION = 1\n")
with open(os.path.join(alt, "VERSION"), "w") as f:
    f.write("99.0\n")
pruef("installiert nur API 1 (auch wenn neuer): die Ersatzkopie mit API 2",
      lade(ZG_ZIEL=os.path.dirname(alt), BH_OHNE_ZYNGEMEINSAM=None).startswith("Ersatzkopie"))
neu = os.path.join(tmp, "neu")
subprocess.run(["cp", "-r", os.path.join(ERSATZ, "zyngemeinsam"), neu], check=True)
with open(os.path.join(neu, "VERSION"), "w") as f:
    f.write("99.0\n")
os.makedirs(os.path.join(tmp, "neu_wurzel"))
os.rename(neu, os.path.join(tmp, "neu_wurzel", "zyngemeinsam"))
pruef("installiert neuer und API 2: die installierte",
      lade(ZG_ZIEL=os.path.join(tmp, "neu_wurzel"), BH_OHNE_ZYNGEMEINSAM=None) == "installiert 99.0")
pruef("weder installiert noch Ersatzkopie: eigener Weg",
      lade(ZG_ZIEL=leer, BH_ZG_ERSATZ=leer, BH_OHNE_ZYNGEMEINSAM=None).startswith("eigener Weg"))

# ---- 2. Bard Hero ohne Bibliothek ----
os.environ.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", BH_TON="sdl", BH_KEINE_TASTEN="1", BH_KEIN_UPDATE="1",
                  BH_DATEN=os.path.join(tmp, "daten"), ZS_DT_MARKE=os.path.join(tmp, "dt"), ZS_DT_STOPP=os.path.join(tmp, "stopp"),
                  ZS_AUFTRITT=os.path.join(tmp, "auftritt"), BH_OHNE_ZYNGEMEINSAM="1", BH_DIN=os.path.join(tmp, "keine-din"))
sys.path[:0] = [SPIEL, os.path.join(SPIEL, "lieder")]
import pygame  # noqa: E402
import bardhero as bh  # noqa: E402

pruef("Bibliothek aus: zg = None, Leiste weg", bh.zg is None and bh.leiste.zustand is None)
app = bh.App()
app.uhr = pygame.time.Clock()
app.start_render_ab = time.monotonic() + 3600
app.wechsel(bh.Titel(app))
app.schritt(0.02)
pruef("keine Leiste: die Szene hat das ganze Bild", app.leiste_hoehe() == 0 and app.flaeche == app.groesse)
k, regler = app.karte()
pruef("Grund-Karte eingebaut: STOP Panik, PLAY Start/Stop, MENU Menü, ZS3 Spielen",
      k["STOP"][0] == "Panik" and k["PLAY"][0] == "Start/Stop" and k["MENU"][0] == "Menü" and k["ZS3"][0] == "Spielen", k)
pruef("ohne Bibliothek kein MIDI-Weg auf PAD", "PAD" not in k)
pruef("netz und Bluetooth: eigener Weg", bh.netzwahl.netz.QUELLE == "eigen" and bh.bluetoothwahl.GEMEINSAM is None)
pruef("Licht über den eigenen Sender", app.licht.zg is None)

# dieselbe Grund-Karte wie die Bibliothek (Ersatzkopie direkt geladen und verglichen)
sys.path.insert(0, ERSATZ)
from zyngemeinsam import tasten as zg_tasten  # noqa: E402
gleich = True
for fenster, aktiv, zustand in (({"ZS3": "Spielen", "MIXER": "Ton"}, "ZS3", {}), ({"PAD": "X"}, None, {"spielt": True, "alt": True}),
                                ({}, None, {"aufnahme": True})):
    a, b = bh.licht._grund_eingebaut(fenster, aktiv, zustand), zg_tasten.grund_karte(fenster, aktiv, zustand)
    if a != b:
        gleich = False
        print("  eingebaut:", a, "\n  Bibliothek:", b)
pruef("eingebaute Grund-Karte = die der Bibliothek", gleich)
ausn = bh.licht.karte_erben({"PLAY": ("Saite", (1, 2, 3)), "F1": None}, ausnahmen={})
pruef("feste Tasten bleiben ohne Ausnahme (PLAY), F1 = None ist aus", ausn["PLAY"][0] == "Start/Stop" and "F1" not in ausn)

# Menü: alter MIDI-Kanal, Updates als flache Zeilen
app.wechsel(bh.Einstellungen(app))
keys = [x[0] for x in app.szene.m.e]
pruef("Menü: „MIDI-Kanal (Eingang)“ wie bisher, keine MIDI-Weg-Zeilen",
      "midi_kanal" in keys and not any(x.startswith("mw:") for x in keys) and "midiweg_seite" not in keys)
pruef("Menü: Update-Zeilen ohne eigene Seite", "upd_suchen" in keys and "updates" not in keys)
app.szene.m.waehlen_schluessel("midi_kanal")
app.szene.aendern(1)
pruef("MIDI-Kanal ändern wirkt auf den Filter", app.e["midi_kanal"] == 1 and app.eingaben.kanal == 0)
app.szene.aendern(-1)

# REC 5 s halten – gleiche Regel ohne Bibliothek
aus = []
app.aufnahme.umschalten = lambda: aus.append(1) or "Test"
t0 = time.monotonic()
app.rec.druck(t0)
app.rec.tick(t0 + 4.9)
pruef("REC 4,9 s: nichts", not aus)
app.rec.tick(t0 + 5.0)
pruef("REC 5 s: Aufnahme an/aus (genau einmal)", aus == [1])
app.rec.tick(t0 + 9.0)
pruef("weiter gehalten: kein zweites Mal", aus == [1] and app.rec.los(t0 + 9.5) == "fertig")
app.rec.druck(t0 + 10)
pruef("losgelassen vor 5 s: nichts", app.rec.los(t0 + 11) == "abgebrochen" and aus == [1])
app.rec.druck(t0 + 12)
pruef("Antippen: nichts", app.rec.los(t0 + 12.1) == "antippen" and aus == [1])
app.rec.druck(t0 + 13)
app.rec.andere_taste(t0 + 14)
app.rec.tick(t0 + 19)
pruef("andere Taste bricht ab", app.rec.los(t0 + 19) == "abgebrochen" and aus == [1])
app.rec.druck(t0 + 20)
pruef("Fortschritt im Bild: „weiter halten → Aufnahme starten (3 s)“", app.rec.text(False, t0 + 22) ==
      "weiter halten → Aufnahme starten (3 s)" and app.rec.zeigt(t0 + 22))
app.rec.los()
app.rec.druck(time.monotonic() - 3)
k = bh.licht.karte_erben({}, zustand={"rec_halte": app.rec})
pruef("REC-LED füllt sich von matt zu hellem Rot", k["REC"][0].startswith("5 s halten") and k["REC"][1][0] > 60)
app.rec.los()
# dieselbe Regel wie die Bibliothek (gleiche Namen, gleiche Ergebnisse)
from zyngemeinsam import tasten as zt  # noqa: E402
if getattr(zt, "HAT_HALTETASTE", False):
    for dauer in (0.2, 2.0, 4.9, 5.0, 7.0):
        a, b = bh.haltetaste.HalteTaste(uhr=lambda: 0.0), zt.HalteTaste(uhr=lambda: 0.0)
        a.druck(0.0)
        b.druck(0.0)
        a.tick(dauer)
        b.tick(dauer)
        pruef(f"eigene HalteTaste = Bibliothek nach {dauer} s", (a.los(dauer), a.fortschritt(dauer), a.led(False, dauer))
              == (b.los(dauer), b.fortschritt(dauer), b.led(False, dauer)))

app.laeuft = False
app.aufraeumen = lambda: None
app.ton.ende()
subprocess.run(["rm", "-rf", tmp])
print("Rückfall-Test: " + ("alles in Ordnung" if not fehler else f"{fehler} FEHLER"))
os._exit(1 if fehler else 0)
