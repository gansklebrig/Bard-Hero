#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WLAN in Bard Hero (netz.py, netzwahl.py, licht.py) mit einer nachgestellten nmcli (tests/nmcli_attrappe.py):
Stand und IP, Liste, Verbinden (neu mit Passwort, gespeichert, offen), falsches Passwort, Netz weg,
Zeitüberschreitung mit Rückfall aufs vorige Netz, nie das aktive Netz löschen, Passwort nie im Protokoll –
und die Oberfläche wartet nie: Zeile „📶 WLAN“ in den Einstellungen, WLAN-Liste, Bildschirm-Tastatur (Touch,
Drehregler, Pfeile), Tastenlicht aus karte(), Dauertest-Sperre, Auftritts-Modus.   python3 tests/netz_test.py [fotos]"""
import json
import os
import sys
import tempfile
import time

HIER = os.path.dirname(os.path.abspath(__file__))
SPIEL = os.path.dirname(HIER)
sys.path[:0] = [SPIEL, os.path.join(SPIEL, "lieder")]
TMP = tempfile.mkdtemp(prefix="bh-netz-")
ZUSTAND = TMP + "/nmcli.json"
FOTOS = sys.argv[1] if len(sys.argv) > 1 else ""
os.environ.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", BH_TON="sdl", BH_KEINE_TASTEN="1", BH_KEIN_UPDATE="1",
                  BH_DATEN=TMP + "/daten", BH_SPIEL_SOCK=TMP + "/spiel.sock", BH_TON_SOCK=TMP + "/ton.sock", BH_TON_SHM=TMP + "/ton.shm",
                  BH_TASTEN_SOCK=TMP + "/tasten.sock",
                  BH_NMCLI=os.path.join(HIER, "nmcli_attrappe.py"), NMCLI_ZUSTAND=ZUSTAND, BH_NETZ_ZEIT="2",
                  BH_NETZ_PUFFER="1.5", BH_SYS_NET=TMP + "/net", ZS_AUFTRITT=TMP + "/auftritt", ZS_DT_MARKE=TMP + "/dt.laeuft", ZS_DT_STOPP=TMP + "/dt.stopp")

os.makedirs(TMP + "/net/eth0")                                   # LAN-Anschluss nachgebaut: zuerst ohne Kabel
open(TMP + "/net/eth0/carrier", "w").write("0\n")

PW_HEIM, PW_NEU = "heimgeheim1", "Tanz!Gans#2026"
GRUND = {"geraete": [{"dev": "wlan0", "typ": "wifi", "ip": "192.168.178.42"}, {"dev": "eth0", "typ": "ethernet", "ip": "10.0.0.5"}],
         "funk": [{"ssid": "Heimnetz", "signal": 72, "sicherheit": "WPA2", "passwort": PW_HEIM},
                  {"ssid": "Proberaum", "signal": 81, "sicherheit": "WPA1 WPA2", "passwort": PW_NEU},
                  {"ssid": "Café: offen", "signal": 40, "sicherheit": ""},
                  {"ssid": "Firma", "signal": 50, "sicherheit": "WPA2 802.1X"},
                  {"ssid": "Bühne", "signal": 20, "sicherheit": "WPA2", "passwort": "buehne12345"}],
         "profile": [{"name": "Heimnetz", "uuid": "11111111-1111-1111-1111-111111111111", "ssid": "Heimnetz", "psk": PW_HEIM, "auto": True, "prio": 3},
                     {"name": "Bühne", "uuid": "22222222-2222-2222-2222-222222222222", "ssid": "Bühne", "psk": "buehne12345", "auto": True, "prio": 1},
                     {"name": "Weit weg", "uuid": "33333333-3333-3333-3333-333333333333", "ssid": "Weit weg", "psk": "irgendwas1", "auto": True, "prio": 2}],
         "aktiv": "11111111-1111-1111-1111-111111111111"}
HEIM = GRUND["aktiv"]


def zustand(**mehr):
    z = json.loads(json.dumps(GRUND))
    z.update(mehr)
    with open(ZUSTAND, "w", encoding="utf-8") as f:
        json.dump(z, f)


def lesen():
    with open(ZUSTAND, encoding="utf-8") as f:
        return json.load(f)


fehler = []


def pruef(ok, text):
    print(("  ✓ " if ok else "  ✗ ") + text, flush=True)
    if not ok:
        fehler.append(text)


zustand()
import netz  # noqa: E402

print("netz.py – direkt")
st = netz.stand()
pruef(st["da"] and st["wlan"] and st["wlan"]["ssid"] == "Heimnetz" and st["wlan"]["signal"] == 72, f"Stand: verbunden mit Heimnetz, Signal 72 % ({st.get('wlan')})")
pruef(st["ip"] == "192.168.178.42", f"IP-Adresse des WLAN ({st['ip']})")
nah = netz.in_der_naehe()
pruef([n["ssid"] for n in nah][:2] == ["Proberaum", "Heimnetz"], "In der Nähe: stärkstes zuerst")
pruef(next(n for n in nah if n["ssid"] == "Café: offen")["art"] == "offen", "offenes Netz erkannt (Doppelpunkt im Namen geht)")
pruef(next(n for n in nah if n["ssid"] == "Firma")["art"] == "firma", "Firmen-Netz (802.1X) erkannt")
pruef(netz.sicherheit_art("WPA3") == "wpa3" and netz.sicherheit_art("WPA2 WPA3") == "wpa", "WPA3 nur dort als SAE, wo es kein WPA2 gibt")

# neues Netz mit richtigem Passwort
e = netz.verbinden("Proberaum", PW_NEU, "WPA1 WPA2")
z = lesen()
neu = next((p for p in z["profile"] if p["ssid"] == "Proberaum"), None)
pruef(e["ok"] and "192.168.178.42" in e["text"], f"neues Netz mit Passwort: verbunden ✓ IP ({e['text']})")
pruef(neu and z["aktiv"] == neu["uuid"], "das neue Netz ist jetzt aktiv")
pruef(neu and neu["auto"] and neu["prio"] > 3 and neu.get("retries") == 0, "danach: verbindet von selbst, höchste Priorität, gibt nie auf")
pruef(any(p["uuid"] == HEIM for p in z["profile"]), "das vorige Netz bleibt gespeichert")
pruef(not z.get("aktives_geloescht"), "das aktive Netz wurde nie gelöscht")

# falsches Passwort: neues Profil wieder weg, zurück aufs vorige
zustand()
e = netz.verbinden("Proberaum", "ganzfalsch99", "WPA2")
z = lesen()
pruef(not e["ok"] and e["grund"] == "passwort" and "Passwort falsch" in e["text"], f"falsches Passwort erkannt ({e['text']})")
pruef(z["aktiv"] == HEIM and "zurück bei „Heimnetz“" in e["text"], "Rückfall: wieder mit Heimnetz verbunden")
pruef(not any(p["ssid"] == "Proberaum" for p in z["profile"]), "das nicht funktionierende neue Profil ist wieder weg")
pruef(not z.get("aktives_geloescht") and len(z["profile"]) == 3, "kein anderes Profil gelöscht")
pruef("ganzfalsch99" not in json.dumps(e), "das Passwort steht nicht im Ergebnis")

# gespeichertes, aber nicht erreichbares Netz
zustand()
e = netz.verbinden("Weit weg")
pruef(not e["ok"] and e["grund"] == "weg" and "nicht erreichbar" in e["text"], f"Netz nicht erreichbar ({e['text']})")
pruef(lesen()["aktiv"] == HEIM, "Rückfall aufs Heimnetz")

# Zeitüberschreitung
zustand(haengen="Bühne")
t0 = time.monotonic()
e = netz.verbinden("Bühne")
dauer = time.monotonic() - t0
pruef(not e["ok"] and e["grund"] == "zeit", f"Zeitüberschreitung erkannt ({e['text']})")
pruef(dauer < netz.ZEIT + netz.PUFFER + 3, f"bricht nach der Zeitgrenze ab ({dauer:.1f} s)")
pruef(lesen()["aktiv"] == HEIM and "zurück bei" in e["text"], "nach der Zeitüberschreitung zurück aufs Heimnetz")
pruef(any(p["ssid"] == "Bühne" for p in lesen()["profile"]), "ein gespeichertes Netz wird bei einem Fehlschlag nicht gelöscht")

# gespeichertes Netz, offenes Netz, kurze Passwörter, Firmen-Netz
zustand()
e = netz.verbinden("Bühne")
pruef(e["ok"] and lesen()["aktiv"] == "22222222-2222-2222-2222-222222222222", "gespeichertes Netz: verbindet ohne Passwort")
zustand()
e = netz.verbinden("Café: offen", None, "")
pruef(e["ok"] and any(p["ssid"] == "Café: offen" for p in lesen()["profile"]), "offenes Netz: verbunden und gespeichert")
zustand()
e = netz.verbinden("Proberaum", "kurz", "WPA2")
pruef(not e["ok"] and e["grund"] == "kurz" and not any(a[:2] == ["con", "add"] for a in lesen().get("aufrufe", [])), "zu kurzes Passwort: gar nicht erst versucht")
e = netz.verbinden("Firma", "langgenug1", "WPA2 802.1X")
pruef(not e["ok"] and e["grund"] == "firma", "Firmen-Netz: sagt, dass es hier nicht geht")
e = netz.verbinden("Heimnetz")
pruef(e["ok"] and "schon verbunden" in e["text"], "schon verbunden: nichts tun")
alt_nm = netz.NMCLI
netz.NMCLI = "/gibt/es/nicht/nmcli"
pruef(netz.stand()["da"] is False and netz.verbinden("X", None)["grund"] == "fehlt", "ohne nmcli: klare Meldung, kein Absturz")
netz.NMCLI = alt_nm

print("Verwalter – Hintergrund-Faden")
zustand(schlaf=0.4)
prot = []
v = netz.Verwalter(prot.append)
t0 = time.monotonic()
v.suchen()
pruef(time.monotonic() - t0 < 0.05 and v.arbeit == "sucht", f"Suchen kehrt sofort zurück ({(time.monotonic() - t0) * 1000:.0f} ms)")
if netz.QUELLE == "zyngemeinsam":         # gemeinsamer Verwalter: Verbinden wird vorgemerkt, gleich danach erledigt
    pruef(v.verbinden("Proberaum", PW_NEU) and v.vorgemerkt() and v.arbeit == "sucht",
          "während gesucht wird: Verbinden vorgemerkt, nichts Zweites gleichzeitig")
else:
    pruef(not v.verbinden("Proberaum", PW_NEU), "während gesucht wird, startet nichts Zweites")
while v.beschaeftigt():
    time.sleep(0.05)
pruef([n["ssid"] for n in v.naehe][:3] == ["Heimnetz", "Bühne", "Proberaum"], f"sortiert: verbunden, gespeichert, dann Signal ({[n['ssid'] for n in v.naehe]})")
zustand(schlaf=0.2)
t0 = time.monotonic()
v.verbinden("Proberaum", PW_NEU, "WPA2")
pruef(time.monotonic() - t0 < 0.05 and v.arbeit == "verbindet", "Verbinden kehrt sofort zurück")
while v.beschaeftigt():
    time.sleep(0.05)
pruef(v.ergebnis and v.ergebnis["ok"], f"Ergebnis liegt bereit ({v.ergebnis and v.ergebnis['text']})")
pruef(any(n["ssid"] == "Proberaum" and n["verbunden"] for n in v.naehe), "die Liste zeigt das neue Netz gleich als verbunden")
pruef(prot and not any(PW_NEU in p for p in prot), "Protokoll erwähnt das Netz, aber nie das Passwort")

print("Oberfläche")
zustand(schlaf=0.25)
import pygame  # noqa: E402

import bardhero as bh  # noqa: E402
import licht  # noqa: E402
import netzwahl  # noqa: E402

app = bh.App()
app.uhr = pygame.time.Clock()
app.start_render_ab = time.monotonic() + 3600          # keine Lieder rendern – hier geht es ums WLAN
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


def taste(name, an=True):
    t = time.monotonic()
    app.eingaben.q.append(("taste", "zyn", name, t, 1))
    app.eingaben.q.append(("taste", "zyn", name, t + 0.01, 0))
    runde()


def dreh(nr, schritte):
    app.eingaben.q.append(("dreh", "zyn", nr, time.monotonic(), schritte))
    runde()


def warten(bed, sek=20):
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


app.wechsel(bh.Titel(app))
runde()
app.wechsel(bh.Einstellungen(app))
es = app.szene
schl = [e[0] for e in es.m.e]
pruef("wlan" in schl and es.m.e[schl.index("wlan")][1] == "📶 WLAN", "Einstellungen: Zeile „📶 WLAN“")
pruef(warten(lambda: "Heimnetz" in dict((k, w) for k, _, w in app.szene.m.e)["wlan"]),
      "Wert der Zeile: Netz + IP (" + str(dict((k, w) for k, _, w in app.szene.m.e)["wlan"]) + ")")
pruef("192.168.178.42" in dict((k, w) for k, _, w in app.szene.m.e)["wlan"], "IP steht in der Zeile")
pruef(licht_von("SEL")[1] == licht.GRUEN and licht_von("BACK")[1] == licht.KUPFER and licht_von("MIXER")[0].startswith("Ton"),
      "Licht des Menüs aus karte(): SEL grün, BACK kupfer (Grund-Karte), MIXER = Fenster „Ton“ (im Menü: erst schließen)")
pruef(("SEL", licht.GRUEN) in gesendet and ("MIXER", licht.matt(licht.GOLD)) in gesendet, "die LEDs wurden aus der Karte gesetzt")
foto("wlan-einstellungen")
es.m.wahl = schl.index("wlan")
taste("SEL")
pruef(isinstance(app.szene, netzwahl.WlanListe), "SEL auf „📶 WLAN“ öffnet die WLAN-Liste")
pruef(app.netz.arbeit == "sucht", "beim Öffnen wird gleich gesucht")
pruef(licht_von("UP")[1] == licht.GOLD and licht_von("BACK")[1] == licht.KUPFER and licht_von("LEFT")[1] == licht.AUS,
      "Licht der Liste: ▲▼ gold, BACK kupfer, ◀▶ aus")
pruef(warten(lambda: not app.netz.beschaeftigt() and any(z["kennung"] == "netz:Proberaum" for z in app.szene.zeilen)),
      "Netze in der Nähe erscheinen")
kenn = [z["kennung"] for z in app.szene.zeilen]
pruef(kenn.index("suchen") < kenn.index("netz:Heimnetz") < kenn.index("netz:Bühne") < kenn.index("netz:Proberaum"),
      "Aufbau: ↻ Suchen, dann verbunden, gespeichert, nach Signal")
runde()
foto("wlan-liste")
pruef(getattr(app.szene, "lan_text", "") == "LAN: kein Kabel", f"oben: LAN ohne Kabel ({getattr(app.szene, 'lan_text', '')})")
for _n, _w in (("carrier", "1"), ("speed", "1000"), ("ip4", "10.0.0.5")):           # Kabel einstecken
    open(TMP + "/net/eth0/" + _n, "w").write(_w + "\n")
netzwahl._lan["zeit"] = -9.0
runde()
pruef(app.szene.lan_text == "LAN: verbunden · IP 10.0.0.5 · 1000 Mbit/s", f"Kabel gesteckt: Zeile von selbst ({app.szene.lan_text})")
pruef(netzwahl.kurz_text(app).startswith("LAN 10.0.0.5 · Heimnetz"), f"Menü-Wert mit LAN ({netzwahl.kurz_text(app)})")
foto("wlan-liste-lan")
open(TMP + "/net/eth0/carrier", "w").write("0\n")
netzwahl._lan["zeit"] = -9.0
runde()
pruef(app.szene.lan_text == "LAN: kein Kabel" and "LAN" not in netzwahl.kurz_text(app), "Kabel gezogen: kein Kabel")

# geschütztes neues Netz → Bildschirm-Tastatur
liste = app.szene
liste.wahl = kenn.index("netz:Proberaum")
taste("SEL")
tz = app.szene
pruef(isinstance(tz, netzwahl.Zeichenwahl) and tz.ssid == "Proberaum", "geschütztes Netz: Bildschirm-Tastatur poppt auf")
runde()
pruef(tz.tasten()[0][0][2] == "q" and tz.tasten()[0][5][2] == "z" and tz.tasten()[2][1][2] == "y", "QWERTZ-Belegung")
r_q = next(r for a, w, r in tz._tasten_rects if w == "q")
pruef(r_q.h >= app.groesse[1] * 0.14 and r_q.w >= app.groesse[0] * 0.075,
      f"Tasten fingergroß ({r_q.w}×{r_q.h} bei {app.groesse[0]}×{app.groesse[1]})")
alle = set()
for ebene in ("abc", "123", "#+="):
    tz.ebene = ebene
    for sh in (0, 1):
        tz.shift = sh
        alle |= {t[1] for reihe in tz.tasten() for t in reihe if t[0] == "zeichen"}
tz.ebene, tz.shift = "abc", 0
fehlt = [c for c in map(chr, range(33, 127)) if c not in alle]
pruef(not fehlt, f"jedes druckbare ASCII-Zeichen ist erreichbar (fehlt: {fehlt})")


def tippe(text):
    """Wie mit dem Finger: Ebene/⇧ wechseln, dann die Taste antippen (über die Touch-Zonen)."""
    def tap(art, wert=None):
        runde()
        r = next(r for a, w, r in app.szene._tasten_rects if a == art and (wert is None or w == wert))
        app.szene.tipp(r.center)

    for c in text:
        if c == " ":
            tap("leer")
            continue
        for _ in range(4):
            sz = app.szene
            if any(t[1] == c for reihe in sz.tasten() for t in reihe):
                break
            if c.isalpha() and sz.ebene == "abc" and c.lower() != c and not sz.shift:
                tap("shift")
            elif c.isalpha() and sz.ebene == "abc" and sz.shift:
                tap("shift")
            elif sz.ebene == "abc" or (sz.ebene != "abc" and c.isalpha()):
                tap("modus")
            else:
                tap("modus2")
        tap("zeichen", c)


tippe("Tanz!Gans#2026x")
tap_r = next(r for a, w, r in tz._tasten_rects if a == "loeschen")
tz.tipp(tap_r.center)
pruef(tz._pw == PW_NEU, f"Antippen schreibt das Passwort (⇧, 123, #+=), ⌫ löscht ({len(tz._pw)} Zeichen)")
pruef(tz.shift == 0, "⇧ gilt nur für ein Zeichen")
tz.tipp(next(r for a, w, r in tz._tasten_rects if a == "shift").center)
tz.tipp(next(r for a, w, r in tz._tasten_rects if a == "shift").center)
pruef(tz.shift == 2, "⇧ zweimal schnell = feststellen")
tz.shift = 0
runde()
tz.ebene = "abc"
runde()
pruef(licht_von("BACK")[1] == licht.KUPFER and licht_von("SEL")[1] == licht.GRUEN and licht_von("UP")[1] == licht.GOLD,
      "Licht der Tastatur: SEL grün, Pfeile gold, BACK rot")
# Zusatz ohne Touch: Regler wählt die Taste, SEL tippt
vorher = tz._pw
tz.reihe, tz.spalte = 0, 0
z_regler = licht.freie_regler(app)[0]
dreh(z_regler, 1)
dreh(z_regler, 1)
taste("SEL")
pruef(tz._pw == vorher + "e", f"Regler {z_regler + 1} wählt die Taste, SEL tippt („e“)")
taste("DOWN")
taste("SEL")
pruef(tz._pw.endswith("ed"), "▼ wechselt die Reihe (unter „e“ liegt „d“)")
tz._pw = PW_NEU
lr = app.e.get("laut_regler", 0)
alt_laut = app.e["pegel"]["master"]
dreh(lr, -2)
pruef(app.e["pegel"]["master"] < alt_laut and tz._pw == PW_NEU, "der Lautstärke-Regler bleibt Lautstärke")
tz.reihe = len(tz.tasten()) - 1
tz.spalte = len(tz.tasten()[-1]) - 1
runde()
pruef(licht_von("SEL") == ("Verbinden", licht.GRUEN), "auf „✓ Verbinden“: SEL leuchtet grün „Verbinden“")
tz.zeigen = False
tz.tipp(next(r for a, w, r in tz._tasten_rects if a == "auge").center)
pruef(tz.zeigen, "Auge: Passwort zeigen")
tz.auge()
runde()
foto("wlan-tastatur")
taste("BACK")
pruef(isinstance(app.szene, netzwahl.WlanListe) and app.szene.zeilen, "BACK: zurück zur WLAN-Liste")
taste("BACK")
pruef(isinstance(app.szene, bh.Einstellungen) and app.szene.m.key == "wlan", "nochmal BACK: Einstellungen, auf „📶 WLAN“")

# falsches Passwort über die Tastatur: Oberfläche läuft weiter, Meldung, Rückfall
taste("SEL")
warten(lambda: not app.netz.beschaeftigt())
netzwahl.antippen(app, next(n for n in app.netz.naehe if n["ssid"] == "Proberaum"), app.szene.zurueck)
tz = app.szene
tippe("falsch!!123")
t0 = time.monotonic()
tz.tipp(next(r for a, w, r in tz._tasten_rects if a == "verbinden").center)
pruef(time.monotonic() - t0 < 0.1 and tz.wartet, "„✓ Verbinden“ kehrt sofort zurück, Bild zeigt „verbindet …“")
runde()
_k = app.karte()[0]
pruef(not {"UP", "DOWN", "LEFT", "RIGHT", "SEL", "F1", "F2", "F3", "F4"} & set(_k) and "BACK" in _k and "STOP" in _k,
      "während verbunden wird: keine Wahltasten, nur die Grund-Karte (BACK, STOP …)")
bilder, t0 = 0, time.monotonic()
while (app.netz.beschaeftigt() or app.netz_spaeter) and time.monotonic() - t0 < 20:
    runde()
    bilder += 1
runde(2)
pruef(bilder >= 5, f"die Oberfläche zeichnet weiter, während verbunden wird ({bilder} Bilder)")
pruef(app.szene is tz and "Passwort falsch" in tz.meldung[0], f"falsches Passwort: Meldung ({tz.meldung[0]})")
pruef(lesen()["aktiv"] == HEIM, "Rückfall: wieder im Heimnetz")
foto("wlan-falsch")

# richtiges Passwort
prot = []
app.netz.protokoll = prot.append
tz._pw = ""
tippe(PW_NEU)
tz.verbinden()
pruef(warten(lambda: isinstance(app.szene, netzwahl.WlanListe), 25), "richtiges Passwort: zurück in der WLAN-Liste")
pruef(app.netz.ergebnis and app.netz.ergebnis["ok"] and any(z["kennung"] == "ergebnis" and "verbunden ✓" in z["text"]
                                                              for z in app.szene.zeilen), "oben steht „verbunden ✓ IP …“")
pruef(prot and not any(PW_NEU in p for p in prot), "Protokoll ohne Passwort")
foto("wlan-verbunden")

# gespeichertes Netz hängt: Zeitüberschreitung, Rückfall, Oberfläche läuft
zustand(haengen="Bühne", schlaf=0.05)
app.netz.suchen()
warten(lambda: not app.netz.beschaeftigt())
liste = app.szene
liste.wahl = [z["kennung"] for z in liste.zeilen].index("netz:Bühne")
taste("SEL")
bilder, t0 = 0, time.monotonic()
while (app.netz.beschaeftigt() or app.netz_spaeter) and time.monotonic() - t0 < 20:
    runde()
    bilder += 1
pruef(bilder >= 5 and app.netz.ergebnis and app.netz.ergebnis["grund"] == "zeit",
      f"Zeitüberschreitung über die Liste: Oberfläche lief weiter ({bilder} Bilder, {app.netz.ergebnis and app.netz.ergebnis['text']})")
pruef(lesen()["aktiv"] == HEIM, "nach der Zeitüberschreitung zurück aufs Heimnetz")

# Auftritts-Modus: WLAN geht trotzdem
zustand(schlaf=0.05)
open(os.environ["ZS_AUFTRITT"], "w").close()
taste("BACK")
taste("SEL")
pruef(isinstance(app.szene, netzwahl.WlanListe), "Auftritts-Modus: WLAN lässt sich öffnen")
os.remove(os.environ["ZS_AUFTRITT"])
warten(lambda: not app.netz.beschaeftigt())

# Dauertest: WLAN gesperrt
taste("BACK")
einst = app.szene
open(os.environ["ZS_DT_MARKE"], "w").close()
app.wechsel(netzwahl.WlanListe(app, einst))
pruef(app.szene is einst, "Dauertest: WLAN-Liste geht nicht auf")
os.remove(os.environ["ZS_DT_MARKE"])

# zurück ins Titelbild: auch dort kommt das Licht nur aus der Karte (keine Grundglut mehr „von Hand“)
gesendet.clear()
alle_seit = []
app.eingaben.leds_alle = lambda rgb: alle_seit.append(tuple(rgb))
taste("BACK")
runde()
_k = app.karte()[0]
pruef(isinstance(app.szene, bh.Titel) and not alle_seit and _k.get("ZS3", ("",))[0] == "Spielen"
      and _k.get("ZS3", ("", (0, 0, 0)))[1] == licht.GOLD, "Titelbild: Licht aus der Karte, ZS3 „Spielen“ hell")

pruef(not langsam, f"kein Bild hat gewartet ({['%.2f' % x for x in langsam]})")
pruef(not lesen().get("aktives_geloescht"), "das gerade genutzte Netz wurde nie gelöscht")
app.laeuft = False
app.aufraeumen = lambda: None
app.ton.ende()

print()
if fehler:
    print(f"✗ {len(fehler)} Fehler:\n  " + "\n  ".join(fehler))
    os._exit(1)
print("✓ WLAN: alles in Ordnung")
os._exit(0)
