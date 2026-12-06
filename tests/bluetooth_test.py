#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bluetooth in Bard Hero (bluetoothwahl.py) mit einer nachgestellten ZynSimple-bluetooth.py (tests/bluetooth_attrappe.py):
Aufruf und JSON, Hintergrund-Faden mit Zeitgrenze (Oberfläche wartet nie), Zeile „🎧 Bluetooth“ in den Einstellungen,
Liste (Suchen, Verbinden, Trennen, Musik an, Einrichten, Vergessen mit „Nochmal tippen“), Hinweis zum Takt,
Tastenlicht aus karte(), Auftritts-Modus, Dauertest-Sperre und „braucht ZynSimple 10.0“.
    python3 tests/bluetooth_test.py [fotos]"""
import json
import os
import sys
import tempfile
import time

HIER = os.path.dirname(os.path.abspath(__file__))
SPIEL = os.path.dirname(HIER)
sys.path[:0] = [SPIEL, os.path.join(SPIEL, "lieder")]
TMP = tempfile.mkdtemp(prefix="bh-bt-")
ZUSTAND = TMP + "/bt.json"
FOTOS = sys.argv[1] if len(sys.argv) > 1 else ""
os.environ.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", BH_TON="sdl", BH_KEINE_TASTEN="1", BH_KEIN_UPDATE="1",
                  BH_DATEN=TMP + "/daten", BH_SPIEL_SOCK=TMP + "/spiel.sock", BH_TON_SOCK=TMP + "/ton.sock", BH_TON_SHM=TMP + "/ton.shm",
                  BH_TASTEN_SOCK=TMP + "/tasten.sock", BH_NMCLI="/gibt/es/nicht/nmcli",
                  BH_BLUETOOTH=os.path.join(HIER, "bluetooth_attrappe.py"), BT_ZUSTAND=ZUSTAND, BH_BLUETOOTH_ZEIT="2",
                  ZS_AUFTRITT=TMP + "/auftritt", ZS_DT_MARKE=TMP + "/dt.laeuft", ZS_DT_STOPP=TMP + "/dt.stopp")

BOX, KOPF, HANDY = "AA:BB:CC:00:00:01", "AA:BB:CC:00:00:02", "AA:BB:CC:00:00:03"
GRUND = {"eingerichtet": False, "an": False, "ziel": "", "name": "",
         "geraete": [{"mac": BOX, "name": "Party-Box", "gekoppelt": False, "verbunden": False, "audio": True, "gefunden": False},
                     {"mac": KOPF, "name": "Kopfhörer", "gekoppelt": True, "verbunden": False, "audio": True},
                     {"mac": HANDY, "name": "Handy", "gekoppelt": False, "verbunden": False, "audio": False, "gefunden": False,
                      "geht": False}]}


def zustand(**mehr):
    z = json.loads(json.dumps(GRUND))
    z.update(mehr)
    with open(ZUSTAND, "w", encoding="utf-8") as f:
        json.dump(z, f)


def lesen():
    with open(ZUSTAND, encoding="utf-8") as f:
        return json.load(f)


def aendern(**mehr):
    z = lesen()
    z.update(mehr)
    with open(ZUSTAND, "w", encoding="utf-8") as f:
        json.dump(z, f)


fehler = []


def pruef(ok, text):
    print(("  ✓ " if ok else "  ✗ ") + text, flush=True)
    if not ok:
        fehler.append(text)


zustand()
import bluetoothwahl as bw  # noqa: E402

print("Aufruf – direkt")
st = bw.aufruf("stand")
pruef(st.get("da") and st["eingerichtet"] is False and [d["name"] for d in st["geraete"]] == ["Kopfhörer"],
      f"stand: JSON gelesen (Rauschen auf stderr stört nicht) ({[d['name'] for d in st.get('geraete', [])]})")
pruef(bw.aufruf("verbinden", "kaputt").get("fehler") == "Ungültige Geräte-Adresse", "Fehler kommen in „fehler“ an")
aendern(haengen="stand")
t0 = time.monotonic()
e = bw.aufruf("stand")
pruef("fehler" in e and "Keine Antwort" in e["fehler"] and time.monotonic() - t0 < 4, f"Zeitgrenze: hängt das Werkzeug, kommt ein Fehler ({e})")
zustand()

print("Verwalter – Hintergrund-Faden")
aendern(schlaf=0.3)
v = bw.Verwalter()
t0 = time.monotonic()
v.suchen()
pruef(time.monotonic() - t0 < 0.05 and v.arbeit == "sucht", f"Suchen kehrt sofort zurück ({(time.monotonic() - t0) * 1000:.0f} ms)")
v.verbinden(BOX, "Party-Box")
pruef(v.wartet() and v.arbeit == "sucht", "Verbinden während der Suche: vorgemerkt, nichts Zweites zugleich")
t0 = time.monotonic()
while v.wartet() and time.monotonic() - t0 < 10:
    time.sleep(0.05)
pruef(v.ergebnis and v.ergebnis["ok"] and "Party-Box" in v.ergebnis["text"], f"danach verbunden ({v.ergebnis})")
pruef(v.stand.get("an") and v.stand.get("ziel") == BOX and v.stand.get("verbunden"), "Stand danach: an, Ziel Party-Box, verbunden")
pruef([a[0] for a in lesen()["aufrufe"]] == ["suchen", "verbinden", "stand"], f"Reihenfolge der Aufrufe ({[a[0] for a in lesen()['aufrufe']]})")
v.verbinden(HANDY, "Handy")
while v.wartet():
    time.sleep(0.05)
pruef(v.ergebnis and not v.ergebnis["ok"] and "Koppeln ging nicht" in v.ergebnis["text"], "Fehlschlag: Grund steht im Ergebnis")
alt = bw.PFAD
bw.PFAD = TMP + "/gibt-es-nicht.py"
pruef(not bw.da() and "fehler" in bw.aufruf("stand") and bw.kurz_text(type("A", (), {})()) == bw.FEHLT,
      "ohne ZynSimple 10.0: „braucht ZynSimple 10.0“, kein Absturz")
bw.PFAD = alt

print("Oberfläche")
zustand(schlaf=0.15)
import pygame  # noqa: E402

import bardhero as bh  # noqa: E402
import licht  # noqa: E402

app = bh.App()
app.uhr = pygame.time.Clock()
app.start_render_ab = time.monotonic() + 3600          # keine Lieder rendern – hier geht es um Bluetooth
gesendet = []
app.eingaben.led = lambda n, rgb: gesendet.append((n, tuple(rgb)))
app.licht.zg = None                    # LEDs zum Mitschreiben über den eigenen Sender (gleiche Karte, gleiche Farben)
langsam = []


def runde(n=1):
    for _ in range(n):
        t = time.monotonic()
        app.schritt(1 / 60)
        d = time.monotonic() - t
        if d > 0.25:
            langsam.append(d)


def taste(name):
    t = time.monotonic()
    app.eingaben.q.append(("taste", "zyn", name, t, 1))
    app.eingaben.q.append(("taste", "zyn", name, t + 0.01, 0))
    runde()


def warten(bed, sek=15):
    t0 = time.monotonic()
    while not bed() and time.monotonic() - t0 < sek:
        runde()
        time.sleep(0.02)
    return bed()


def licht_von(t):
    k = app.karte()
    return k[0].get(t, ("", licht.AUS)) if k else None


def foto(name):
    if FOTOS:
        os.makedirs(FOTOS, exist_ok=True)
        pygame.image.save(app.bildschirm, os.path.join(FOTOS, name + ".png"))


def kenn():
    return [z["kennung"] for z in app.szene.zeilen]


def waehle(k):
    app.szene.wahl = kenn().index(k)
    runde()


def wert():
    return dict((k, w) for k, _, w in app.szene.m.e)["bluetooth"]


app.wechsel(bh.Titel(app))
runde()
app.wechsel(bh.Einstellungen(app))
es = app.szene
schl = [e[0] for e in es.m.e]
pruef("bluetooth" in schl and schl.index("bluetooth") == schl.index("wlan") + 1 and es.m.e[schl.index("bluetooth")][1] == "🎧 Bluetooth",
      "Einstellungen: Zeile „🎧 Bluetooth“ direkt unter „📶 WLAN“")
pruef(warten(lambda: wert() == "noch nicht eingerichtet"), f"Wert der Zeile kommt aus dem Hintergrund ({wert()})")
es.m.wahl = schl.index("bluetooth")
runde()
pruef(licht_von("SEL") == ("öffnen", licht.GRUEN), "Licht auf der Zeile: SEL grün „öffnen“")
foto("bluetooth-einstellungen")
taste("SEL")
pruef(isinstance(app.szene, bw.BluetoothListe), "SEL auf „🎧 Bluetooth“ öffnet die Bluetooth-Liste")
pruef(warten(lambda: not app.bluetooth.wartet() and "suchen" in kenn()), "Liste aufgebaut")
pruef(kenn()[:2] == ["suchen", "einrichten"] and "geraet:" + KOPF in kenn() and "an" not in kenn() and "trennen" not in kenn(),
      f"Aufbau ohne Ziel: 🔍 Suchen, ⚙ Einrichten, gekoppelte Geräte ({kenn()})")
runde()
pruef(getattr(app.szene, "hinweis_text", "") == bw.HINWEIS == "Zum Spielen Kabelausgang – Bluetooth verschiebt den Takt",
      "Hinweis zum Takt steht deutlich oben")
pruef(licht_von("UP")[1] == licht.GOLD and licht_von("BACK")[1] == licht.KUPFER and licht_von("MIXER")[0].startswith("Ton"),
      "Licht der Liste: ▲▼ gold, BACK rot, Rest aus")
foto("bluetooth-liste")

# suchen
waehle("suchen")
t0 = time.monotonic()
taste("SEL")
pruef(time.monotonic() - t0 < 0.25 and app.bluetooth.arbeit == "sucht", "🔍 Geräte suchen kehrt sofort zurück")
pruef(kenn()[0] == "ergebnis" and app.szene.zeilen[0]["text"] == "sucht …", "oben steht „sucht …“")
bilder = 0
while app.bluetooth.wartet():
    runde()
    bilder += 1
    time.sleep(0.01)
runde()
pruef(bilder >= 5, f"die Oberfläche zeichnet weiter, während gesucht wird ({bilder} Bilder)")
pruef(kenn().index("geraet:" + KOPF) < kenn().index("geraet:" + BOX) < kenn().index("geraet:" + HANDY),
      f"gefundene Geräte: gekoppelt, dann Lautsprecher, dann Sonstiges ({kenn()})")

# verbinden durch Antippen
waehle("geraet:" + BOX)
pruef(licht_von("SEL") == ("verbinden", licht.GRUEN) and licht_von("LEFT") == ("", licht.AUS),
      "auf einem neuen Gerät: SEL „verbinden“, ◀ aus (nichts zu vergessen)")
taste("SEL")
pruef(app.bluetooth.arbeit == "verbindet" and "Party-Box" in app.szene.zeilen[0]["text"], "Anzeige „verbindet mit „Party-Box“ …“")
foto("bluetooth-verbindet")
pruef(warten(lambda: not app.bluetooth.wartet()), "Verbinden fertig")
runde()
pruef(app.szene.zeilen[0]["kennung"] == "ergebnis" and "Verbunden" in app.szene.zeilen[0]["text"], "Ergebnis oben: ✓ Verbunden")
pruef("trennen" in kenn() and "an" not in kenn(), "jetzt steht „■ Trennen“ da")
pruef(lesen()["an"] and lesen()["ziel"] == BOX, "Musik geht auch an die Party-Box")
foto("bluetooth-verbunden")

# trennen, dann wieder an
waehle("trennen")
pruef(licht_von("SEL") == ("trennen", licht.ROT), "auf „■ Trennen“: SEL rot")
taste("SEL")
warten(lambda: not app.bluetooth.wartet())
runde()
pruef(not lesen()["an"] and "an" in kenn() and "trennen" not in kenn(), "getrennt: „▶ Musik auch über Bluetooth“ erscheint")
waehle("an")
taste("SEL")
warten(lambda: not app.bluetooth.wartet())
runde()
pruef(lesen()["an"] and "trennen" in kenn(), "▶ schaltet die Musik wieder auf Bluetooth")

# einrichten – im Auftritts-Modus nicht angeboten
open(os.environ["ZS_AUFTRITT"], "w").close()
app.szene.bauen()
pruef("einrichten" not in kenn(), "Auftritts-Modus: kein „⚙ Bluetooth-Ton einrichten“")
os.remove(os.environ["ZS_AUFTRITT"])
app.szene.bauen()
waehle("einrichten")
taste("SEL")
warten(lambda: not app.bluetooth.wartet())
runde()
pruef(lesen()["eingerichtet"] and "einrichten" not in kenn(), "eingerichtet: der Eintrag verschwindet")

# vergessen: erst „Nochmal tippen“, dann weg
waehle("geraet:" + KOPF)
pruef(licht_von("LEFT")[0] == "vergessen", "auf einem gekoppelten Gerät: ◀ = vergessen (matt orange)")
taste("LEFT")
pruef(any(d["mac"] == KOPF for d in lesen()["geraete"]) and app.szene.vergessen_scharf, "einmal ◀: noch nicht vergessen, „Nochmal tippen“")
runde()
pruef(licht_von("LEFT") == ("nochmal = vergessen", licht.ORANGE), "◀ leuchtet jetzt orange „nochmal = vergessen“")
foto("bluetooth-vergessen")
taste("LEFT")
warten(lambda: not app.bluetooth.wartet())
runde()
pruef(not any(d["mac"] == KOPF for d in lesen()["geraete"]) and "geraet:" + KOPF not in kenn(), "zweimal ◀: Kopfhörer vergessen")
# per Touch: Feld „✕ vergessen“ – erst nach 4 s wieder unscharf
runde()
i_box = kenn().index("geraet:" + BOX)
rv = next(rv for i, r, rv in app.szene.rects if i == i_box)
app.szene.tipp(rv.center)
pruef(app.szene.vergessen_scharf and app.szene.vergessen_scharf[0] == BOX, "Tipp auf „✕ vergessen“: Nochmal tippen")
app.szene.vergessen_scharf = (BOX, time.monotonic() - 1)
runde()
app.szene.tipp(rv.center)
pruef(any(d["mac"] == BOX for d in lesen()["geraete"]), "nach Ablauf zählt der Tipp wieder als erster – nichts vergessen")
app.szene.vergessen_scharf = None

# Fehlschlag sichtbar
waehle("geraet:" + HANDY)
taste("SEL")
warten(lambda: not app.bluetooth.wartet())
runde()
pruef(app.szene.zeilen[0]["kennung"] == "ergebnis" and "Koppeln ging nicht" in app.szene.zeilen[0]["text"], "Fehlschlag: roter Grund oben")

# hängendes Werkzeug: Zeitgrenze, Oberfläche läuft weiter
aendern(haengen="trennen")
waehle("trennen")
taste("SEL")
bilder, t0 = 0, time.monotonic()
while app.bluetooth.wartet() and time.monotonic() - t0 < 10:
    runde()
    bilder += 1
    time.sleep(0.01)
pruef(bilder >= 20 and not app.bluetooth.wartet(), f"Werkzeug hängt: nach der Zeitgrenze Schluss, Oberfläche lief weiter ({bilder} Bilder)")
pruef("Keine Antwort" in (app.bluetooth.ergebnis or {}).get("text", ""), "… und sagt es")
aendern(haengen="")

# BACK zurück auf die Zeile
taste("BACK")
pruef(isinstance(app.szene, bh.Einstellungen) and app.szene.m.key == "bluetooth", "BACK: Einstellungen, auf „🎧 Bluetooth“")
pruef(warten(lambda: wert().startswith("an · Party-Box")), f"Wert der Zeile: an · Party-Box ({wert()})")
foto("bluetooth-einstellungen-an")

# Dauertest: gesperrt
einst = app.szene
open(os.environ["ZS_DT_MARKE"], "w").close()
app.wechsel(bw.BluetoothListe(app, einst))
pruef(app.szene is einst, "Dauertest: Bluetooth-Liste geht nicht auf")
vor = len(lesen()["aufrufe"])
liste = bw.BluetoothListe(app, einst)
liste.zeilen = [{"kennung": "geraet:" + BOX, "text": "Party-Box", "geraet": lesen()["geraete"][0], "ok": lambda: liste._geraet(lesen()["geraete"][0])}]
liste.wahl = 0
liste.waehlen()
time.sleep(0.3)
pruef(len(lesen()["aufrufe"]) == vor and not app.bluetooth.wartet(), "Dauertest: auch direkt angestoßen passiert nichts")
os.remove(os.environ["ZS_DT_MARKE"])

# ohne ZynSimple 10.0
bw.PFAD = TMP + "/fehlt.py"
app.wechsel(bh.Einstellungen(app, schl.index("bluetooth")))
runde()
pruef(wert() == "braucht ZynSimple 10.0", "fehlt das Werkzeug: Zeile „braucht ZynSimple 10.0“")
taste("SEL")
pruef(isinstance(app.szene, bh.Einstellungen), "… und SEL tut nichts")
pruef(licht_von("SEL")[1] == licht.MATT, "SEL leuchtet dort nur matt")
foto("bluetooth-fehlt")
bw.PFAD = alt

pruef(not langsam, f"kein Bild hat gewartet ({['%.2f' % x for x in langsam]})")
app.laeuft = False
app.aufraeumen = lambda: None
app.ton.ende()

print()
if fehler:
    print(f"✗ {len(fehler)} Fehler:\n  " + "\n  ".join(fehler))
    os._exit(1)
print("✓ Bluetooth: alles in Ordnung")
os._exit(0)
