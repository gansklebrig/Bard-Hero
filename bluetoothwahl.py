# -*- coding: utf-8 -*-
"""
Bard Hero – Bluetooth am Gerät: die Zeile „🎧 Bluetooth“ in den Einstellungen und die Bluetooth-Liste (eine Ebene tief).
Die Musik geht dann ZUSÄTZLICH an einen Bluetooth-Lautsprecher oder eine Anlage; der Kabelausgang bleibt.

Die Arbeit macht die gemeinsame Bibliothek: python3 -m zyngemeinsam.bluetooth (ohne Bibliothek wie bisher ZynSimples
dj/bluetooth.py, ab 10.0)
    … stand | suchen [sek] | verbinden MAC | trennen | vergessen MAC | an | aus | einrichten
antwortet mit EINER Zeile JSON, Fehler stehen in „fehler“. Fehlt beides, zeigt die Zeile „braucht ZynSimple 10.0“ und
tut nichts. Tests: BH_BLUETOOTH (Attrappe) gilt immer vor der Bibliothek.

Alle Aufrufe laufen in EINEM Hintergrund-Faden mit Zeitgrenze; die Oberfläche liest nur den letzten Stand und wartet
nie. Ist der Faden beschäftigt, wird höchstens EIN Auftrag vorgemerkt und gleich danach erledigt.

Wichtig für ein Rhythmus-Spiel: Bluetooth hinkt etwa 0,2 s hinterher – zum Spielen den Kabelausgang nehmen.
Tastenlicht kommt aus karte() (licht.py).
"""
import json
import os
import subprocess
import sys
import threading
import time

import pygame

import gemeinsam
import grafik as g
import licht as L

PFAD = os.environ.get("BH_BLUETOOTH", "/zynthian/zynthian-my-data/zynsimple/dj/bluetooth.py")
# zyngemeinsam.bluetooth als eigener Prozess (hängt Bluetooth, hängt nie die Oberfläche) – außer eine Attrappe ist gesetzt
GEMEINSAM = None if os.environ.get("BH_BLUETOOTH") else gemeinsam.wurzel()
FEHLT = "braucht ZynSimple 10.0"
HINWEIS = "Zum Spielen Kabelausgang – Bluetooth verschiebt den Takt"
ERGEBNIS_SEK = 30.0                 # so lange steht das Ergebnis der letzten Arbeit oben in der Liste
NEU_SCHAUEN = 15.0                  # so oft frischt eine offene Liste den Stand auf (Sekunden)
NOCHMAL_SEK = 4.0                   # „Nochmal tippen“ zum Vergessen gilt so lange
SUCH_SEK = 8
# Zeitgrenzen je Befehl (Sekunden) – das Werkzeug selbst wartet höchstens ~40 s, einrichten (apt) länger
ZEITEN = {"stand": 25, "suchen": SUCH_SEK + 30, "verbinden": 80, "trennen": 25, "vergessen": 25, "an": 15, "aus": 15,
          "einrichten": 1200}
ZEIT_HOECHSTENS = float(os.environ.get("BH_BLUETOOTH_ZEIT", "0") or 0)    # nur für Tests: alle Zeitgrenzen kürzer
ARBEIT_TEXT = {"schaut": "schaut …", "sucht": "sucht …", "verbindet": "verbindet …", "trennt": "trennt …",
               "vergisst": "vergisst …", "schaltet": "schaltet …", "richtet ein": "richtet ein …"}


def da():
    return bool(GEMEINSAM) or os.path.isfile(PFAD)


def befehl(*args):
    """→ (Befehl, Umgebung) für einen Aufruf des Bluetooth-Werkzeugs."""
    if GEMEINSAM:
        return ([sys.executable or "python3", "-m", "zyngemeinsam.bluetooth"] + [str(a) for a in args],
                dict(os.environ, PYTHONPATH=GEMEINSAM))
    return [sys.executable or "python3", PFAD] + [str(a) for a in args], None


def _protokoll(text):
    print(text, file=sys.stderr, flush=True)             # landet im Journal des Dienstes


def aufruf(*args):
    """Das Werkzeug aufrufen (nur im Hintergrund-Faden!) → dict; Fehler stehen in „fehler“."""
    if not da():
        return {"fehler": "Bluetooth: " + FEHLT}
    zeit = ZEITEN.get(args[0] if args else "stand", 30)
    if ZEIT_HOECHSTENS > 0:
        zeit = min(zeit, ZEIT_HOECHSTENS)
    try:
        cmd, env = befehl(*args)
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=zeit, stdin=subprocess.DEVNULL, env=env)
    except subprocess.TimeoutExpired:
        return {"fehler": f"Keine Antwort nach {zeit} s – nochmal versuchen"}
    except OSError as e:
        return {"fehler": f"Bluetooth-Werkzeug startet nicht: {e}"}
    zeilen = [z for z in (r.stdout or "").splitlines() if z.strip()]
    try:
        d = json.loads(zeilen[-1])
        return d if isinstance(d, dict) else {"fehler": "Unverständliche Antwort"}
    except (IndexError, ValueError):
        rest = ((r.stderr or "").strip().splitlines() or ["keine Antwort"])[-1]
        return {"fehler": "Unverständliche Antwort: " + rest[:100]}


class Verwalter:
    """Hält den letzten Stand und erledigt alle Aufrufe in EINEM Hintergrund-Faden. Lesen geht jederzeit."""

    def __init__(self, protokoll=None):
        self.stand = {}                  # leer = noch nicht geschaut
        self.stand_zeit = 0.0
        self.such_zeit = 0.0
        self.arbeit = ""                 # "" · schaut · sucht · verbindet · trennt · vergisst · schaltet · richtet ein
        self.ziel = ""                   # Name des Geräts, mit dem gerade verbunden wird
        self.ergebnis = None             # {"ok", "text", "zeit"}
        self.nr = 0                      # zählt jede Änderung
        self._faden = None
        self._naechstes = None           # (art, ziel, args) – höchstens ein vorgemerkter Auftrag
        self._sperre = threading.Lock()
        self.protokoll = protokoll or (lambda t: None)

    def beschaeftigt(self):
        return self._faden is not None and self._faden.is_alive()

    def wartet(self):
        """Läuft etwas oder ist etwas vorgemerkt?"""
        return self.beschaeftigt() or self._naechstes is not None

    def _auftrag(self, art, ziel, args):
        """Startet den Auftrag oder merkt ihn vor (ein Auftrag – der neueste gewinnt). Kehrt sofort zurück."""
        with self._sperre:
            if self.beschaeftigt():
                if art != "schaut":
                    self._naechstes = (art, ziel, args)
                    self.nr += 1
                return False
            self.arbeit, self.ziel = art, ziel
            self.nr += 1
            self._faden = threading.Thread(target=self._lauf, args=(art, args), daemon=True, name="bluetooth-" + art)
            self._faden.start()
        return True

    def _lauf(self, art, args):
        while True:
            try:
                self._erledigen(art, args)
            except Exception as e:                               # nie die Oberfläche mitreißen
                self.ergebnis = {"ok": False, "text": f"Bluetooth: {e!r}"[:160], "zeit": time.monotonic()}
            with self._sperre:
                if self._naechstes is None:
                    self.arbeit, self.ziel = "", ""
                    self.nr += 1
                    return
                art, self.ziel, args = self._naechstes
                self._naechstes = None
                self.arbeit = art
                self.nr += 1

    def _stand_setzen(self, d):
        if "fehler" in d and "da" not in d:
            d = dict(self.stand, fehler=d["fehler"]) if self.stand else {"da": False, "grund": d["fehler"], "geraete": []}
        self.stand = d
        self.stand_zeit = time.monotonic()
        self.nr += 1

    def _erledigen(self, art, args):
        if art == "schaut":
            return self._stand_setzen(aufruf("stand"))
        if art == "sucht":
            d = aufruf("suchen", SUCH_SEK)
            self.such_zeit = time.monotonic()
            if "fehler" in d:
                self.ergebnis = {"ok": False, "text": d["fehler"], "zeit": time.monotonic()}
            return self._stand_setzen(d)
        self.ergebnis = None
        d = aufruf(*args)
        text = d.get("fehler") or d.get("text") or "✓ erledigt"
        self.ergebnis = {"ok": "fehler" not in d, "text": text, "zeit": time.monotonic()}
        self.protokoll(f"Bluetooth: {' '.join(str(a) for a in args)} – {text}")
        self._stand_setzen(aufruf("stand"))

    # ---- Aufträge (kehren alle sofort zurück) ----
    def auffrischen(self):
        return self._auftrag("schaut", "", ("stand",))

    def suchen(self):
        return self._auftrag("sucht", "", ("suchen", SUCH_SEK))

    def verbinden(self, mac, name=""):
        return self._auftrag("verbindet", name or mac, ("verbinden", mac))

    def trennen(self):
        return self._auftrag("trennt", "", ("trennen",))

    def vergessen(self, mac, name=""):
        return self._auftrag("vergisst", name or mac, ("vergessen", mac))

    def schalten(self, an):
        return self._auftrag("schaltet", "", ("an" if an else "aus",))

    def einrichten(self):
        return self._auftrag("richtet ein", "", ("einrichten",))


def verwalter(app):
    v = getattr(app, "bluetooth", None)
    if v is None:
        v = app.bluetooth = Verwalter(_protokoll)
    return v


def _gesperrt(app):
    f = getattr(app, "dauertest_sperrt", None)
    return bool(f and f())


def _auftritt(app):
    f = getattr(app, "auftritt_an", None)
    return bool(f and f())


def _arbeit_text(v):
    if v.arbeit == "verbindet":
        return f"verbindet mit „{v.ziel}“ …"
    if v.arbeit == "vergisst":
        return f"vergisst „{v.ziel}“ …"
    return ARBEIT_TEXT.get(v.arbeit, "")


def kurz_text(app):
    """Wert der Menüzeile „🎧 Bluetooth“."""
    if not da():
        return FEHLT
    v = verwalter(app)
    st = v.stand
    if v.arbeit and v.arbeit != "schaut":
        return _arbeit_text(v)
    if not st:
        return "schaut …"
    if st.get("da") is False:
        return "nicht verfügbar"
    if st.get("an") and st.get("verbunden"):
        return f"an · {st.get('name') or st.get('ziel')}"
    if st.get("an") and st.get("ziel"):
        return f"an · {st.get('name') or st.get('ziel')} (nicht erreichbar)"
    if not st.get("eingerichtet"):
        return "noch nicht eingerichtet"
    return "aus"


# ---------------------------------------------------------------------------------------------------------
# Kleine Zeichnungen (die Schrift kennt 🎧 und 🔍 nicht)
# ---------------------------------------------------------------------------------------------------------
def kopfhoerer(s, mitte, groesse, farbe=g.GOLD):
    x, y = mitte
    d = max(2, int(groesse * 0.16))
    bogen = pygame.Rect(0, 0, int(groesse), int(groesse))
    bogen.center = (int(x), int(y + groesse * 0.1))
    pygame.draw.arc(s, farbe, bogen, 0, 3.1416, d)
    for sx in (-1, 1):
        r = pygame.Rect(0, 0, int(groesse * 0.26), int(groesse * 0.42))
        r.center = (int(x + sx * groesse * 0.42), int(y + groesse * 0.3))
        pygame.draw.rect(s, farbe, r, border_radius=max(1, int(groesse * 0.08)))


def lupe(s, mitte, groesse, farbe=g.GOLD):
    x, y = mitte
    d = max(2, int(groesse * 0.14))
    pygame.draw.circle(s, farbe, (int(x - groesse * 0.1), int(y - groesse * 0.1)), int(groesse * 0.3), d)
    pygame.draw.line(s, farbe, (x + groesse * 0.12, y + groesse * 0.12), (x + groesse * 0.42, y + groesse * 0.42), d + 1)


# ---------------------------------------------------------------------------------------------------------
# Die Bluetooth-Liste
# ---------------------------------------------------------------------------------------------------------
class BluetoothListe:
    """Oben der Stand und der Hinweis zum Takt. Darunter 🔍 Geräte suchen, ▶ Musik auch über Bluetooth / ■ Trennen,
    ⚙ Bluetooth-Ton einrichten (nur wenn nötig, nicht im Auftritts-Modus), dann die Geräte.
    ▲▼ / Drehregler wählen, SEL / Tipp = antippen (Gerät = verbinden), ◀ oder „vergessen“ = Gerät vergessen
    (nochmal tippen bestätigt). BACK = zurück in die Einstellungen, auf die Bluetooth-Zeile."""

    def __init__(self, app, zurueck, suchen=False):
        self.app = app
        self.zurueck = zurueck
        self.zeilen = []
        self.wahl = 0
        self.oben = 0
        self.rects = []                  # [(index, rect, vergessen_rect_oder_None)]
        self.merker = {"schau": time.monotonic(), "nr": None}
        self.vergessen_scharf = None     # (mac, bis) – „Nochmal tippen“
        self._suchen = suchen

    def betreten(self):
        v = verwalter(self.app)
        if da() and not _gesperrt(self.app):
            if self._suchen:
                v.suchen()
            elif not v.beschaeftigt():
                v.auffrischen()
        self._suchen = False
        self.bauen()

    # ---- Zeilen ----
    def bauen(self):
        app, v = self.app, verwalter(self.app)
        alt = self.zeilen[self.wahl]["kennung"] if self.zeilen and 0 <= self.wahl < len(self.zeilen) else None
        st = v.stand or {}
        z = []
        if not da():
            z.append({"kennung": "fehlt", "text": "Bluetooth: " + FEHLT, "farbe": g.TX2})
        else:
            if v.arbeit and v.arbeit != "schaut":
                z.append({"kennung": "ergebnis", "text": _arbeit_text(v), "farbe": g.GLUT})
            elif v.ergebnis and time.monotonic() - v.ergebnis["zeit"] < ERGEBNIS_SEK:
                z.append({"kennung": "ergebnis", "text": v.ergebnis["text"], "farbe": g.GRUEN if v.ergebnis["ok"] else g.ROT})
            elif st.get("meldung"):
                z.append({"kennung": "ergebnis", "text": st["meldung"], "farbe": g.GELB})
            z.append({"kennung": "suchen", "text": "🔍 Geräte suchen", "ok": lambda: self._tun(v.suchen)})
            if st.get("an"):
                z.append({"kennung": "trennen", "text": "■ Trennen", "farbe_an": g.ROT, "ok": lambda: self._tun(v.trennen)})
            elif st.get("ziel"):
                z.append({"kennung": "an", "text": "▶ Musik auch über Bluetooth",
                          "wert": st.get("name") or st.get("ziel"), "ok": lambda: self._tun(lambda: v.schalten(True))})
            if st and st.get("da") is not False and not st.get("eingerichtet") and not _auftritt(app):
                z.append({"kennung": "einrichten", "text": "⚙ Bluetooth-Ton einrichten", "wert": "einmalig, braucht Internet",
                          "ok": lambda: self._tun(v.einrichten)})
            if st.get("da") is False:
                z.append({"kennung": "fehler", "text": st.get("grund") or "Bluetooth nicht verfügbar", "farbe": g.ROT})
            elif not st.get("geraete"):
                z.append({"kennung": "leer", "text": "sucht …" if v.arbeit == "sucht" else
                          ("schaut …" if not st else "noch keine Geräte – 🔍 Geräte suchen"), "farbe": g.TX2})
            for d in st.get("geraete") or []:
                if not isinstance(d, dict) or not d.get("mac"):
                    continue
                z.append({"kennung": "geraet:" + d["mac"], "text": d.get("name") or d["mac"], "geraet": d,
                          "ok": lambda d=d: self._geraet(d)})
        self.zeilen = z
        self.wahl = next((i for i, x in enumerate(z) if alt and x["kennung"] == alt), None)
        if self.wahl is None:
            self.wahl = next((i for i, x in enumerate(z) if x.get("ok")), 0)

    def zeile(self):
        return self.zeilen[self.wahl] if 0 <= self.wahl < len(self.zeilen) else {}

    def _tun(self, f):
        if _gesperrt(self.app):
            return
        if verwalter(self.app).wartet():
            self.app.meldung("Moment – " + (_arbeit_text(verwalter(self.app)) or "es läuft noch etwas") + " (vorgemerkt)")
        f()
        self.bauen()

    def _geraet(self, d):
        st = verwalter(self.app).stand or {}
        if d.get("verbunden") and st.get("an") and st.get("ziel") == d["mac"]:
            return self.app.meldung(f"Schon verbunden – die Musik läuft auch über „{d.get('name') or d['mac']}“")
        self._tun(lambda: verwalter(self.app).verbinden(d["mac"], d.get("name") or ""))

    def vergessen(self, d):
        """Erstes Mal: „Nochmal tippen“, zweites Mal (innerhalb 4 s): vergessen. Kein Rückfrage-Dialog."""
        if _gesperrt(self.app) or not d.get("gekoppelt"):
            return
        jetzt = time.monotonic()
        if self.vergessen_scharf and self.vergessen_scharf[0] == d["mac"] and jetzt < self.vergessen_scharf[1]:
            self.vergessen_scharf = None
            self._tun(lambda: verwalter(self.app).vergessen(d["mac"], d.get("name") or ""))
        else:
            self.vergessen_scharf = (d["mac"], jetzt + NOCHMAL_SEK)
            self.app.meldung(f"Nochmal tippen = „{d.get('name') or d['mac']}“ vergessen")

    def _scharf(self, mac):
        return bool(self.vergessen_scharf and self.vergessen_scharf[0] == mac and time.monotonic() < self.vergessen_scharf[1])

    # ---- Bedienung ----
    def ereignis(self, ev, nav):
        if nav == "zurueck":
            return self.raus()
        if not self.zeilen:
            return
        if nav in ("hoch", "runter") or (isinstance(nav, tuple) and nav[0] == "dreh"):
            d = (-1 if nav == "hoch" else 1) if isinstance(nav, str) else (1 if nav[1] > 0 else -1)
            self.wahl = max(0, min(len(self.zeilen) - 1, self.wahl + d)) if isinstance(nav, tuple) \
                else (self.wahl + d) % len(self.zeilen)
            self.app.sfx("menue")
        elif nav == "ok":
            self.waehlen()
        elif nav == "links" and self.zeile().get("geraet"):
            self.vergessen(self.zeile()["geraet"])

    def waehlen(self):
        f = self.zeile().get("ok")
        if f:
            self.app.sfx("ok")
            f()

    def tipp(self, pos):
        if getattr(self, "zurueck_rect", None) and self.zurueck_rect.collidepoint(pos):
            return self.raus()
        for i, r, rv in self.rects:
            if rv is not None and rv.collidepoint(pos):
                self.wahl = i
                return self.vergessen(self.zeilen[i]["geraet"])
            if r.collidepoint(pos):
                self.wahl = i
                return self.waehlen()

    def raus(self):
        z = self.zurueck
        if hasattr(z, "bauen") and hasattr(z, "m"):
            z.bauen(next((i for i, e in enumerate(z.m.e) if e[0] == "bluetooth"), z.m.wahl))
        self.app.wechsel(z, neu=False)

    def update(self, dt):
        v = verwalter(self.app)
        jetzt = time.monotonic()
        if da() and jetzt - self.merker["schau"] > NEU_SCHAUEN and not v.wartet() and not _gesperrt(self.app):
            self.merker["schau"] = jetzt
            v.auffrischen()
        neu = v.nr != self.merker["nr"]
        if self.vergessen_scharf and jetzt >= self.vergessen_scharf[1]:
            self.vergessen_scharf = None
            neu = True
        e = v.ergebnis
        if e and not v.arbeit and ERGEBNIS_SEK <= jetzt - e["zeit"] < ERGEBNIS_SEK + 1 and self.merker.get("abgelaufen") != e["zeit"]:
            self.merker["abgelaufen"] = e["zeit"]            # Ergebnis-Zeile verschwindet von selbst
            neu = True
        if neu:
            self.merker["nr"] = v.nr
            self.bauen()

    def karte(self):
        z = self.zeile()
        k = z.get("ok")
        v = verwalter(self.app)
        tasten = {"UP": ("Auswahl ▲", L.GOLD), "DOWN": ("Auswahl ▼", L.GOLD),
                  "BACK": ("zurück", L.ROT), "STOP": ("zurück", L.matt(L.ROT))}
        if k:
            wort = "verbinden" if z.get("geraet") else ("trennen" if z["kennung"] == "trennen" else "antippen")
            farbe = L.ROT if z["kennung"] == "trennen" else L.GRUEN
            tasten["SEL"] = (wort, farbe if not v.wartet() else L.matt(farbe))
            tasten["PLAY"] = ("wie SEL", L.matt(farbe))
        d = z.get("geraet")
        if d and d.get("gekoppelt"):
            tasten["LEFT"] = ("nochmal = vergessen" if self._scharf(d["mac"]) else "vergessen",
                              L.ORANGE if self._scharf(d["mac"]) else L.matt(L.ORANGE))
        return tasten, L.regler_namen(self.app, {i: "Auswahl" for i in L.freie_regler(self.app)})

    # ---- Bild ----
    def zeichnen(self, s):
        v = verwalter(self.app)
        st = v.stand or {}
        W, H = s.get_size()
        s.fill(g.BG)
        kopfhoerer(s, (W * 0.05, H * 0.065), H * 0.05, g.GOLD2)
        g.text_zeigen(s, "Bluetooth", int(H * 0.06), (W * 0.09, H * 0.07), g.GOLD2, "links", fett=True)
        self.zurueck_rect = pygame.Rect(0, 0, W * 0.16, H * 0.075)
        self.zurueck_rect.topright = (W * 0.96, H * 0.03)
        g.rrect(s, g.KARTE2, self.zurueck_rect, 10)
        g.text_zeigen(s, "Zurück", int(H * 0.032), self.zurueck_rect.center, g.CHAMP)
        # Stand
        if not da():
            text, farbe = "Bluetooth: " + FEHLT, g.TX2
        elif not st:
            text, farbe = "schaut, was Bluetooth macht …", g.TX2
        elif st.get("da") is False:
            text, farbe = st.get("grund") or "Bluetooth nicht verfügbar", g.ROT
        elif st.get("an") and st.get("verbunden"):
            text, farbe = f"Musik auch über „{st.get('name') or st.get('ziel')}“" + (" · Brücke läuft" if st.get("bruecke") else ""), g.GRUEN
        elif st.get("an"):
            text, farbe = f"An – „{st.get('name') or st.get('ziel')}“ noch nicht verbunden", g.GELB
        else:
            text, farbe = "Aus – Musik nur über den Kabelausgang", g.CHAMP
        g.text_zeigen(s, text[:70], int(H * 0.036), (W * 0.05, H * 0.155), farbe, "links")
        # Hinweis zum Takt – deutlich: Bard Hero ist ein Rhythmus-Spiel
        hr = pygame.Rect(W * 0.05, H * 0.195, W * 0.9, H * 0.075)
        g.rrect(s, (48, 38, 8), hr, int(hr.h * 0.3))
        g.rrect(s, g.GELB, hr, int(hr.h * 0.3), 2)
        self.hinweis_text = HINWEIS
        g.text_zeigen(s, "⚠ " + HINWEIS, int(H * 0.034), hr.center, g.GELB, fett=True)
        # Liste mit Blättern
        y0, y1 = H * 0.3, H * 0.9
        zh = H * 0.075
        sichtbar = max(1, int((y1 - y0) // zh))
        if self.wahl < self.oben:
            self.oben = self.wahl
        elif self.wahl >= self.oben + sichtbar:
            self.oben = self.wahl - sichtbar + 1
        self.oben = max(0, min(self.oben, max(0, len(self.zeilen) - sichtbar)))
        self.rects = []
        x, bw = W * 0.05, W * 0.9
        gr = int(H * 0.034)
        for j, i in enumerate(range(self.oben, min(len(self.zeilen), self.oben + sichtbar))):
            z = self.zeilen[i]
            r = pygame.Rect(x, y0 + j * zh + zh * 0.08, bw, zh * 0.84)
            an = i == self.wahl
            g.rrect(s, (52, 36, 18) if an else (24, 18, 14), r, int(zh * 0.25))
            g.rrect(s, g.GOLD if an else (60, 46, 34), r, int(zh * 0.25), 3 if an else 1)
            rv = None
            d = z.get("geraet")
            if d:
                rv = self._geraet_malen(s, r, d, gr, an)
            else:
                t = z["text"]
                tx = r.x + gr
                if t.startswith("🔍 "):
                    lupe(s, (r.x + gr * 1.2, r.centery), gr * 0.9, g.GOLD2 if an else g.GOLD)
                    t, tx = t[2:], r.x + gr * 2.2
                wert = z.get("wert", "")
                if z["kennung"] == "suchen":
                    wert = "sucht …" if v.arbeit == "sucht" else (f"vor {int(time.monotonic() - v.such_zeit)} s" if v.such_zeit else "")
                platz = r.right - tx - gr - (g.schrift(int(gr * 0.9)).size(str(wert))[0] + gr if wert else 0)
                gz = gr
                while gz > gr * 0.6 and g.schrift(gz).size(t[:90])[0] > platz:     # lange Meldungen passen sich an
                    gz -= 1
                g.text_zeigen(s, t[:90], gz, (tx, r.centery), z.get("farbe") or z.get("farbe_an") or (g.GOLD2 if an else g.CHAMP), "links")
                if wert:
                    g.text_zeigen(s, str(wert)[:40], int(gr * 0.9), (r.right - gr, r.centery), g.TX2, "rechts")
            self.rects.append((i, r, rv))
        if self.oben > 0:
            g.text_zeigen(s, "▲", gr, (W * 0.975, y0 + zh / 2), g.TX2)
        if self.oben + sichtbar < len(self.zeilen):
            g.text_zeigen(s, "▼", gr, (W * 0.975, y0 + (sichtbar - 0.5) * zh), g.TX2)
        g.text_zeigen(s, "▲ ▼ wählen  ·  ✓ antippen  ·  ◀ vergessen  ·  zurück = Einstellungen  ·  der Ton läuft weiter",
                      int(H * 0.028), (W / 2, H * 0.95), g.TX2)

    def _geraet_malen(self, s, r, d, gr, an):
        st = verwalter(self.app).stand or {}
        ziel = st.get("ziel") == d["mac"]
        farbe = g.GRUEN if d.get("verbunden") else (g.GOLD2 if d.get("gekoppelt") else g.CHAMP)
        if d.get("audio"):
            kopfhoerer(s, (r.x + gr * 1.2, r.centery - gr * 0.15), gr * 0.9, farbe)
        g.text_zeigen(s, (d.get("name") or d["mac"])[:30], gr, (r.x + gr * 2.4, r.centery), farbe, "links")
        rv = None
        if d.get("gekoppelt"):
            rv = pygame.Rect(0, 0, r.w * 0.2, r.h * 0.8)
            rv.midright = (r.right - gr * 0.4, r.centery)
            scharf = self._scharf(d["mac"])
            g.rrect(s, (70, 30, 6) if scharf else (34, 24, 16), rv, int(rv.h * 0.3))
            g.rrect(s, g.ORANGE if scharf else (80, 56, 30), rv, int(rv.h * 0.3), 2 if scharf else 1)
            g.text_zeigen(s, "Nochmal tippen" if scharf else "✕ vergessen", int(gr * 0.75), rv.center,
                          g.ORANGE if scharf else g.TX2)
            rechts = rv.left - gr * 0.6
        else:
            rechts = r.right - gr
        if d.get("verbunden"):
            wert, wf = ("● verbunden · Musik" if ziel and st.get("an") else "● verbunden"), g.GRUEN
        elif d.get("gekoppelt"):
            wert, wf = "✓ gekoppelt", g.GOLD2
        elif d.get("audio"):
            wert, wf = "Lautsprecher · antippen", g.TX2
        else:
            wert, wf = "antippen", g.TX2
        g.text_zeigen(s, wert, int(gr * 0.85), (rechts, r.centery), wf, "rechts")
        return rv
