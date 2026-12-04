# -*- coding: utf-8 -*-
"""
Bard Hero – WLAN am Gerät: die Zeile „📶 WLAN“ in den Einstellungen, die WLAN-Liste (eine Ebene tief) und die
Passwort-Zeichenwahl. Geht jederzeit, auch im Auftritts-Modus, ohne Bard Hero zu beenden; der Ton läuft weiter.

Alle Arbeit macht netz.Verwalter in einem Hintergrund-Faden (mit Zeitgrenzen und Rückfall aufs vorige Netz); hier
wird nur gezeichnet und angestoßen – die Oberfläche wartet nie.

Passwort: eine Bildschirm-Tastatur (QWERTZ) poppt auf – Buchstaben, ⇧, 123 / #+= für Zahlen und Sonderzeichen,
⌫, Leertaste, Auge, „✓ Verbinden“, fingergroß. Zusatz ohne Touch: der erste freie Drehregler (nicht der
Lautstärke-Regler, also meist Regler 2) wählt die Taste, der nächste die Reihe, ▲▼◀▶ ebenso; SEL tippt sie.
Tastenlicht kommt aus karte() (licht.py).
"""
import math
import sys
import time

import pygame

import grafik as g
import licht as L
import netz

NEU_SCHAUEN = 15.0                  # so oft frischt eine offene Liste/Einstellung den Stand auf (Sekunden)
ERGEBNIS_SEK = 30.0                 # so lange steht das Ergebnis des letzten Verbindens oben in der Liste
PW_MAX = 63


def _protokoll(text):
    print(text, file=sys.stderr, flush=True)             # landet im Journal des Dienstes – nie mit Passwort


def verwalter(app):
    v = getattr(app, "netz", None)
    if v is None:
        v = app.netz = netz.Verwalter(_protokoll)
    return v


def _gesperrt(app):
    f = getattr(app, "dauertest_sperrt", None)
    return bool(f and f())


# ---------------------------------------------------------------------------------------------------------
# Kleine Zeichnungen (die Schrift kennt 📶, 🔒 und 👁 nicht)
# ---------------------------------------------------------------------------------------------------------
def wlan_symbol(s, mitte, groesse, signal=100, farbe=g.GOLD):
    """Vier steigende Balken; so viele hell, wie das Signal hergibt."""
    x, y = mitte
    b = max(2, int(groesse * 0.22))
    voll = 0 if signal <= 0 else min(4, int(math.ceil(signal / 25)))
    for i in range(4):
        h = int(groesse * (0.3 + 0.23 * i))
        r = pygame.Rect(int(x - groesse / 2 + i * (b + groesse * 0.07)), int(y + groesse / 2 - h), b, h)
        pygame.draw.rect(s, farbe if i < voll else g.misch(g.KARTE2, farbe, 0.25), r, border_radius=1)


def schloss(s, mitte, groesse, farbe=g.TX2):
    x, y = mitte
    k = pygame.Rect(0, 0, int(groesse), int(groesse * 0.75))
    k.midtop = (int(x), int(y - groesse * 0.1))
    pygame.draw.arc(s, farbe, (x - groesse * 0.32, y - groesse * 0.65, groesse * 0.64, groesse * 0.9), 0, math.pi,
                    max(1, int(groesse * 0.14)))
    pygame.draw.rect(s, farbe, k, border_radius=2)


def auge(s, mitte, groesse, offen, farbe):
    x, y = mitte
    r = pygame.Rect(0, 0, int(groesse * 2), int(groesse))
    r.center = (int(x), int(y))
    pygame.draw.ellipse(s, farbe, r, max(1, int(groesse * 0.14)))
    if offen:
        pygame.draw.circle(s, farbe, (int(x), int(y)), max(2, int(groesse * 0.3)))
    else:
        pygame.draw.line(s, farbe, (x - groesse, y + groesse * 0.6), (x + groesse, y - groesse * 0.6),
                         max(1, int(groesse * 0.16)))


# ---------------------------------------------------------------------------------------------------------
# Die Zeile „📶 WLAN“ in den Einstellungen
# ---------------------------------------------------------------------------------------------------------
_lan = {"zeit": -9.0, "st": {"da": False, "kabel": False, "ip": "", "mbit": 0}}


def lan():
    """LAN-Stand (nur /sys, wartet nie) – höchstens 1 s alt, damit das Zeichnen je Bild nichts kostet."""
    if time.monotonic() - _lan["zeit"] >= 1.0:
        _lan["zeit"] = time.monotonic()
        try:
            _lan["st"] = netz.lan_stand()
        except Exception:
            pass
    return _lan["st"]


def kurz_text(app):
    """Wert der Menüzeile: LAN-IP (wenn ein Kabel steckt) + Netz + IP."""
    t = _kurz_wlan(app)
    ls = lan()
    if ls.get("ip"):
        return f"LAN {ls['ip']} · {t}" if t != "nicht verbunden" else f"LAN {ls['ip']}"
    return t


def _kurz_wlan(app):
    v = verwalter(app)
    st = v.stand
    if v.arbeit == "verbindet":
        return f"verbindet mit „{v.ziel}“ …"
    if st.get("da") is None:
        return "schaut …"
    if st.get("da") is False:
        return "nicht verfügbar"
    w = st.get("wlan")
    if w:
        return f"{w['ssid']} · {w.get('ip') or 'noch ohne IP'}"
    if st.get("kabel"):
        return f"Kabel · {st['kabel'].get('ip') or 'noch ohne IP'}"
    return "nicht verbunden"


def nebenbei(app, merker):
    """Aus update() einer Szene, die den WLAN-Stand zeigt: alle 15 s leicht im Hintergrund auffrischen.
    → True, wenn sich seit dem letzten Aufruf etwas geändert hat."""
    v = verwalter(app)
    spaeter_pruefen(app)
    jetzt = time.monotonic()
    if jetzt - merker.get("schau", 0) > NEU_SCHAUEN and not v.beschaeftigt():
        merker["schau"] = jetzt
        v.auffrischen()
    if v.nr != merker.get("nr"):
        merker["nr"] = v.nr
        return True
    return False


def _warten_und(app, tun, frist=45.0):
    """Ist der Netz-Faden gerade beschäftigt (Suchen, Auffrischen), danach starten – ohne die Oberfläche anzuhalten."""
    if tun():
        app.netz_spaeter = None
        return
    app.netz_spaeter = (tun, time.monotonic() + frist)


def spaeter_pruefen(app):
    """Eine vorgemerkte Verbindung starten, sobald der Faden frei ist."""
    w = getattr(app, "netz_spaeter", None)
    if not w:
        return
    tun, frist = w
    if verwalter(app).beschaeftigt() and time.monotonic() < frist:
        return
    app.netz_spaeter = None
    if time.monotonic() < frist:
        tun()


def antippen(app, n, zurueck):
    """Ein Netz aus der Liste wurde gewählt."""
    v = verwalter(app)
    if _gesperrt(app):
        return
    if v.beschaeftigt() and v.arbeit != "schaut":
        return app.meldung("Moment – " + ("sucht noch …" if v.arbeit == "sucht" else "verbindet gerade …"))
    if n.get("verbunden"):
        return app.meldung(f"Schon verbunden · IP {v.ip() or '–'}")
    if n["art"] in ("firma", "wep"):
        return app.meldung(netz.GRUENDE[n["art"]])
    if n.get("bekannt") or n["art"] == "offen":
        _warten_und(app, lambda: v.verbinden(n["ssid"], None, n.get("sicherheit", "")))
        return
    app.wechsel(Zeichenwahl(app, n["ssid"], n.get("sicherheit", ""), zurueck))


# ---------------------------------------------------------------------------------------------------------
# Die WLAN-Liste
# ---------------------------------------------------------------------------------------------------------
class WlanListe:
    """Oben: verbunden mit …, IP groß. Darunter ↻ Suchen und die Netze in der Nähe (gespeicherte zuerst, dann nach
    Signal). ▲▼ / Drehregler wählen, SEL / Tipp = verbinden (gespeichert oder offen sofort, sonst Passwort).
    BACK = zurück in die Einstellungen, auf die WLAN-Zeile."""

    def __init__(self, app, zurueck, suchen=True):
        self.app = app
        self.zurueck = zurueck                       # die Einstellungen
        self.zeilen = []
        self.wahl = 0
        self.oben = 0
        self.rects = []
        self.merker = {"schau": time.monotonic()}
        self._suchen = suchen

    def betreten(self):
        if self._suchen:
            verwalter(self.app).suchen()
        self._suchen = False
        self.bauen()

    # ---- Zeilen ----
    def bauen(self):
        app, v = self.app, verwalter(self.app)
        alt = self.zeilen[self.wahl]["kennung"] if self.zeilen and 0 <= self.wahl < len(self.zeilen) else None
        z = []
        e = v.ergebnis
        if v.arbeit == "verbindet":
            z.append({"kennung": "ergebnis", "text": f"verbindet mit „{v.ziel}“ …", "farbe": g.GLUT})
        elif e and time.monotonic() - e["zeit"] < ERGEBNIS_SEK:
            neu_pw = e.get("grund") == "passwort"
            z.append({"kennung": "ergebnis", "text": e["text"] + (" – ✓ = neues Passwort" if neu_pw else ""),
                      "farbe": g.GRUEN if e["ok"] else g.ROT,
                      "ok": (lambda ssid=e["ssid"]: app.wechsel(Zeichenwahl(app, ssid, "", self.zurueck))) if neu_pw else None})
        z.append({"kennung": "suchen", "text": "↻ Suchen", "ok": lambda: v.suchen() or app.meldung("Moment – es läuft noch etwas")})
        if v.such_fehler:
            z.append({"kennung": "fehler", "text": v.such_fehler, "farbe": g.ROT})
        elif not v.naehe:
            z.append({"kennung": "leer", "text": "sucht …" if v.arbeit == "sucht" else "noch nichts gefunden – ↻ Suchen",
                      "farbe": g.TX2})
        for n in list(v.naehe):
            z.append({"kennung": "netz:" + n["ssid"], "text": n["ssid"], "netz": n,
                      "ok": lambda n=n: antippen(app, n, self.zurueck)})
        self.zeilen = z
        self.wahl = next((i for i, x in enumerate(z) if alt and x["kennung"] == alt), None)
        if self.wahl is None:
            self.wahl = next((i for i, x in enumerate(z) if x["kennung"].startswith("netz:")),
                             next(i for i, x in enumerate(z) if x["kennung"] == "suchen"))

    def zeile(self):
        return self.zeilen[self.wahl] if 0 <= self.wahl < len(self.zeilen) else {}

    # ---- Bedienung ----
    def ereignis(self, ev, nav):
        if nav == "zurueck":
            return self.raus()
        if nav in ("hoch", "runter") or (isinstance(nav, tuple) and nav[0] == "dreh"):
            d = (-1 if nav == "hoch" else 1) if isinstance(nav, str) else (1 if nav[1] > 0 else -1)
            self.wahl = max(0, min(len(self.zeilen) - 1, self.wahl + d)) if isinstance(nav, tuple) \
                else (self.wahl + d) % len(self.zeilen)
            self.app.sfx("menue")
        elif nav == "ok":
            self.waehlen()

    def waehlen(self):
        f = self.zeile().get("ok")
        if f:
            self.app.sfx("ok")
            f()

    def tipp(self, pos):
        if getattr(self, "zurueck_rect", None) and self.zurueck_rect.collidepoint(pos):
            return self.raus()
        for i, r in self.rects:
            if r.collidepoint(pos):
                self.wahl = i
                return self.waehlen()

    def raus(self):
        z = self.zurueck
        if hasattr(z, "bauen"):
            z.bauen(next((i for i, e in enumerate(z.m.e) if e[0] == "wlan"), z.m.wahl))
        self.app.wechsel(z, neu=False)

    def update(self, dt):
        if nebenbei(self.app, self.merker):
            self.bauen()

    def karte(self):
        k = self.zeile().get("ok")
        tasten = {"UP": ("Auswahl ▲", L.GOLD), "DOWN": ("Auswahl ▼", L.GOLD),
                  "SEL": ("verbinden" if self.zeile().get("netz") else "antippen", L.GRUEN if k else L.matt(L.GRUEN)),
                  "PLAY": ("wie SEL", L.matt(L.GRUEN) if k else L.MATT),
                  "BACK": ("zurück", L.ROT), "STOP": ("zurück", L.matt(L.ROT))}
        return tasten, L.regler_namen(self.app, {i: "Auswahl" for i in L.freie_regler(self.app)})

    # ---- Bild ----
    def zeichnen(self, s):
        v = verwalter(self.app)
        W, H = s.get_size()
        s.fill(g.BG)
        wlan_symbol(s, (W * 0.05, H * 0.07), H * 0.05, 100, g.GOLD2)
        g.text_zeigen(s, "WLAN", int(H * 0.06), (W * 0.09, H * 0.07), g.GOLD2, "links", fett=True)
        self.zurueck_rect = pygame.Rect(0, 0, W * 0.16, H * 0.075)
        self.zurueck_rect.topright = (W * 0.96, H * 0.03)
        g.rrect(s, g.KARTE2, self.zurueck_rect, 10)
        g.text_zeigen(s, "Zurück", int(H * 0.032), self.zurueck_rect.center, g.CHAMP)
        # LAN (Kabel) oben: verbunden · IP … oder kein Kabel – liest nur /sys, ändert sich beim Ein-/Ausstecken von selbst
        ls = lan()
        self.lan_text = netz.lan_text(ls)
        g.text_zeigen(s, self.lan_text[:60], int(H * 0.03), (self.zurueck_rect.left - W * 0.025, H * 0.07),
                      g.GRUEN if ls.get("ip") else (g.GOLD if ls.get("kabel") else g.TX2), "rechts")
        # Stand und IP – groß
        st = v.stand
        w, k = st.get("wlan"), st.get("kabel")
        if st.get("da") is None:
            text, farbe = "schaut, wie der Zynthian verbunden ist …", g.TX2
        elif st.get("da") is False:
            text, farbe = st.get("grund") or netz.GRUENDE["fehlt"], g.ROT
        elif w:
            text = (f"Eigener Hotspot „{w['ssid']}“" if w.get("hotspot") else f"Verbunden mit „{w['ssid']}“") \
                + (f" · Signal {w.get('signal', 0)} %" if not w.get("hotspot") else "")
            farbe = g.GRUEN
        elif k:
            text, farbe = "Verbunden über Kabel", g.GRUEN
        else:
            text, farbe = "Nicht verbunden", g.ROT
        g.text_zeigen(s, text[:70], int(H * 0.036), (W * 0.05, H * 0.155), farbe, "links")
        ip = st.get("ip") or ""
        g.text_zeigen(s, f"IP  {ip}" if ip else "IP-Adresse: noch keine", int(H * (0.07 if ip else 0.036)),
                      (W * 0.05, H * 0.235), g.GOLD2 if ip else g.TX2, "links", fett=bool(ip))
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
            self.rects.append((i, r))
            n = z.get("netz")
            if n:
                self._netz_malen(s, r, n, gr, an)
            else:
                g.text_zeigen(s, z["text"][:90], gr, (r.x + gr, r.centery), z.get("farbe") or (g.GOLD2 if an else g.CHAMP), "links")
                if z["kennung"] == "suchen":
                    wert = "sucht …" if v.arbeit == "sucht" else (f"vor {int(time.monotonic() - v.such_zeit)} s" if v.such_zeit else "")
                    g.text_zeigen(s, wert, gr, (r.right - gr, r.centery), g.TX2, "rechts")
        if self.oben > 0:
            g.text_zeigen(s, "▲", gr, (W * 0.975, y0 + zh / 2), g.TX2)
        if self.oben + sichtbar < len(self.zeilen):
            g.text_zeigen(s, "▼", gr, (W * 0.975, y0 + (sichtbar - 0.5) * zh), g.TX2)
        g.text_zeigen(s, "▲ ▼ wählen  ·  ✓ verbinden  ·  zurück = Einstellungen  ·  der Ton läuft weiter",
                      int(H * 0.028), (W / 2, H * 0.95), g.TX2)

    def _netz_malen(self, s, r, n, gr, an):
        farbe = g.GRUEN if n.get("verbunden") else (g.GOLD2 if n.get("bekannt") else g.CHAMP)
        wlan_symbol(s, (r.x + gr * 1.2, r.centery), gr * 0.9, n["staerke"], farbe)
        g.text_zeigen(s, n["ssid"][:32], gr, (r.x + gr * 2.4, r.centery), farbe, "links")
        if n.get("verbunden"):
            wert, wf = "● verbunden", g.GRUEN
        elif n.get("bekannt"):
            wert, wf = "✓ gespeichert", g.GOLD2
        elif n["art"] == "offen":
            wert, wf = "offen", g.TX2
        elif n["art"] in ("firma", "wep"):
            wert, wf = "geht hier nicht", g.TX2
        else:
            wert, wf = "Passwort", g.TX2
        rt = g.text_zeigen(s, wert, int(gr * 0.9), (r.right - gr, r.centery), wf, "rechts")
        if n["art"] != "offen":
            schloss(s, (rt.x - gr * 0.8, r.centery), gr * 0.5, g.TX2)
        g.text_zeigen(s, f"{n['staerke']} %", int(gr * 0.85), (r.right - r.w * 0.3, r.centery), g.TX2, "rechts")


# ---------------------------------------------------------------------------------------------------------
# Passwort-Eingabe: Bildschirm-Tastatur (QWERTZ) zum Antippen – Drehregler und Pfeile als Zusatz
# ---------------------------------------------------------------------------------------------------------
# Tastenreihen je Ebene. Einzelne Zeichen = Zeichen-Taste; Sondertasten als (art, beschriftung, breite).
REIHEN = {
    "abc": ["qwertzuiopü", "asdfghjklöä", [("shift", "⇧", 1.5)] + list("yxcvbnm") + [("loeschen", "⌫", 1.5)]],
    "123": ["1234567890", "-/:;()&@\"", [("modus2", "#+=", 1.5)] + list(".,?!'") + [("loeschen", "⌫", 1.5)]],
    "#+=": ["[]{}#%^*+=", "_\\|~<>$`€", [("modus2", "123", 1.5)] + list("§°ß") + [("loeschen", "⌫", 1.5)]],
}
UNTEN = [("modus", "123", 1.6), ("auge", "", 1.2), ("leer", "Leertaste", 4.6), ("verbinden", "✓ Verbinden", 3.6)]
BREITE = 11.0                         # so viele Tastenbreiten passen in eine Reihe


class Zeichenwahl:
    """Passwort für ein WLAN: eine Bildschirm-Tastatur (QWERTZ) zum Antippen – Buchstaben, ⇧ (zweimal = fest),
    123 / #+= für Zahlen und Sonderzeichen, ⌫, Leertaste, Auge (zeigen/verbergen), „✓ Verbinden“.
    Zusatz ohne Touch: der erste freie Drehregler (meist Regler 2) wählt die Taste der Reihe nach, der nächste die
    Reihe, ▲▼◀▶ bewegen die Auswahl, SEL / ✓ / Regler drücken tippt sie. BACK = zurück zur WLAN-Liste."""

    def __init__(self, app, ssid, sicherheit, zurueck):
        self.app, self.ssid, self.sicherheit, self.zurueck = app, ssid, sicherheit, zurueck
        self.ebene = "abc"                  # abc · 123 · #+=
        self.shift = 0                      # 0 aus · 1 für ein Zeichen · 2 fest
        self._shift_zeit = 0.0
        self._pw = ""                       # nur hier und im Verbindungs-Faden – nie protokolliert
        self.zeigen = False
        self.wartet = False
        self.meldung = ("", g.TX2)
        self.reihe, self.spalte = 0, 0      # Auswahl für Regler und Pfeile
        self.zonen = []
        self._tasten_rects = []

    def betreten(self):
        pass

    # ---- Tasten ----
    def tasten(self):
        """Die Tastenreihen der aktuellen Ebene: [[(art, wert, beschriftung, breite)]]"""
        raus = []
        for reihe in REIHEN[self.ebene]:
            r = []
            for t in reihe:
                if isinstance(t, tuple):
                    art, text, b = t
                    r.append((art, None, text, b))
                else:
                    c = t.upper() if self.ebene == "abc" and self.shift else t
                    r.append(("zeichen", c, c, 1.0))
            raus.append(r)
        unten = []
        for art, text, b in UNTEN:
            if art == "modus":
                text = "abc" if self.ebene != "abc" else "123"
            unten.append((art, None, text, b))
        raus.append(unten)
        return raus

    def gewaehlt(self):
        t = self.tasten()
        self.reihe = max(0, min(self.reihe, len(t) - 1))
        self.spalte = max(0, min(self.spalte, len(t[self.reihe]) - 1))
        return t[self.reihe][self.spalte]

    def tippen(self, taste):
        art, wert = taste[0], taste[1]
        if art == "zeichen":
            self.anhaengen(wert)
            if self.shift == 1:
                self.shift = 0
        elif art == "leer":
            self.anhaengen(" ")
        elif art == "loeschen":
            self.loeschen()
        elif art == "shift":
            jetzt = time.monotonic()
            if self.shift == 1 and jetzt - self._shift_zeit < 0.5:
                self.shift = 2                       # zweimal schnell = feststellen
            else:
                self.shift = 0 if self.shift else 1
            self._shift_zeit = jetzt
        elif art == "modus":
            self.ebene = "123" if self.ebene == "abc" else "abc"
            self.shift = 0
        elif art == "modus2":
            self.ebene = "#+=" if self.ebene == "123" else "123"
        elif art == "auge":
            self.auge()
        elif art == "verbinden":
            self.verbinden()

    # ---- Zustand ----
    def bereit(self):
        return 8 <= len(self._pw) <= PW_MAX and not self.wartet

    def anhaengen(self, c):
        if self.wartet:
            return
        if len(self._pw) >= PW_MAX:
            self.meldung = (f"Höchstens {PW_MAX} Zeichen", g.ROT)
            return
        self._pw += c
        self.meldung = ("", g.TX2)

    def loeschen(self):
        if not self.wartet:
            self._pw = self._pw[:-1]

    def auge(self):
        self.zeigen = not self.zeigen

    def verbinden(self):
        if self.wartet:
            return
        if not 8 <= len(self._pw) <= PW_MAX:
            self.meldung = ("Das Passwort braucht 8 bis 63 Zeichen", g.ROT)
            return
        if _gesperrt(self.app):
            return
        v = verwalter(self.app)
        pw = self._pw
        _warten_und(self.app, lambda: v.verbinden(self.ssid, pw, self.sicherheit))
        self.wartet = True
        self.meldung = (f"verbindet mit „{self.ssid}“ … (der Ton läuft weiter)", g.GLUT)

    def zurueck_zur_liste(self):
        self._pw = ""
        self.app.wechsel(WlanListe(self.app, self.zurueck, suchen=False))

    def update(self, dt):
        """Läuft eine Verbindung: Ergebnis abholen. Klappt es, zurück zur WLAN-Liste; sonst bleibt das Passwort."""
        spaeter_pruefen(self.app)
        if not self.wartet:
            return
        v = verwalter(self.app)
        if v.beschaeftigt() or getattr(self.app, "netz_spaeter", None):
            return
        e = v.ergebnis
        self.wartet = False
        if e and e.get("ok") and e.get("ssid") == self.ssid:
            self.zurueck_zur_liste()
        elif e and e.get("ssid") == self.ssid:
            self.meldung = (e["text"], g.ROT)
        else:
            self.meldung = ("Nicht verbunden – „✓ Verbinden“ versucht es nochmal", g.ROT)

    # ---- Bedienung ohne Touch (Zusatz) ----
    def regler(self):
        frei = L.freie_regler(self.app)
        return (frei + [None, None])[:2]                  # (Taste, Reihe)

    def _weiter(self, d):
        """Taste der Reihe nach (über Reihenenden hinweg)."""
        t = self.tasten()
        flach = [(r, s) for r in range(len(t)) for s in range(len(t[r]))]
        self.gewaehlt()
        i = flach.index((self.reihe, self.spalte))
        self.reihe, self.spalte = flach[(i + d) % len(flach)]

    def _reihe_weiter(self, d):
        t = self.tasten()
        alt = self.tasten()[self.reihe] if self.reihe < len(t) else []
        mitte = sum(x[3] for x in alt[:self.spalte]) + (alt[self.spalte][3] / 2 if alt else 0)
        self.reihe = (self.reihe + d) % len(t)
        pos, self.spalte = 0.0, len(t[self.reihe]) - 1
        for j, x in enumerate(t[self.reihe]):                 # die Taste, die darunter/darüber liegt
            if pos + x[3] > mitte:
                self.spalte = j
                break
            pos += x[3]

    def ereignis(self, ev, nav):
        t_regler, r_regler = self.regler()
        if ev[0] == "dreh":
            if ev[2] == t_regler:
                self._weiter(1 if ev[4] > 0 else -1)
            elif ev[2] == r_regler:
                self._reihe_weiter(1 if ev[4] > 0 else -1)
            return
        if ev[0] == "taste" and ev[1] == "zyn" and str(ev[2]).startswith("DREH"):
            if ev[4]:
                self.tippen(self.gewaehlt())
            return
        if nav == "zurueck":
            self.zurueck_zur_liste()
        elif nav == "ok":
            self.tippen(self.gewaehlt())
        elif nav in ("links", "rechts"):
            self.gewaehlt()
            self.spalte = (self.spalte + (1 if nav == "rechts" else -1)) % len(self.tasten()[self.reihe])
        elif nav in ("hoch", "runter"):
            self._reihe_weiter(-1 if nav == "hoch" else 1)

    def tipp(self, pos):
        for r, f in reversed(self.zonen):
            if r.collidepoint(pos):
                return f()

    def karte(self):
        t_regler, r_regler = self.regler()
        belegt = {}
        if t_regler is not None:
            belegt[t_regler] = "Taste wählen"
        if r_regler is not None:
            belegt[r_regler] = "Reihe wählen"
        if self.wartet:
            return {"BACK": ("zurück", L.ROT), "STOP": ("zurück", L.matt(L.ROT))}, L.regler_namen(self.app)
        art = self.gewaehlt()[0]
        sel = {"verbinden": ("Verbinden", L.GRUEN if self.bereit() else L.matt(L.GRUEN, 0.15)),
               "loeschen": ("löschen", L.ORANGE if self._pw else L.matt(L.ORANGE))}.get(art, ("Taste tippen", L.GRUEN))
        tasten = {"SEL": sel, "PLAY": (sel[0], L.matt(sel[1], 0.4)),
                  "UP": ("Reihe ▲", L.GOLD), "DOWN": ("Reihe ▼", L.GOLD),
                  "LEFT": ("Taste ◀", L.GOLD), "RIGHT": ("Taste ▶", L.GOLD),
                  "BACK": ("zurück", L.ROT), "STOP": ("zurück", L.matt(L.ROT))}
        return tasten, L.regler_namen(self.app, belegt)

    # ---- Bild ----
    def zeichnen(self, s):
        W, H = s.get_size()
        s.fill(g.BG)
        self.zonen = []
        self._tasten_rects = []
        x0, bw = W * 0.02, W * 0.96
        gr = int(H * 0.036)
        # oben: Netz, Zurück
        g.text_zeigen(s, f"Passwort für „{self.ssid}“"[:48], int(H * 0.045), (x0 + W * 0.01, H * 0.06), g.GOLD2, "links", fett=True)
        zu = pygame.Rect(0, 0, W * 0.17, H * 0.085)
        zu.topright = (x0 + bw, H * 0.018)
        g.rrect(s, g.KARTE2, zu, 10)
        g.text_zeigen(s, "Zurück", gr, zu.center, g.CHAMP)
        self.zonen.append((zu, self.zurueck_zur_liste))
        # Passwort-Feld
        feld = pygame.Rect(x0, H * 0.115, bw, H * 0.1)
        g.rrect(s, g.KARTE2, feld, 10)
        g.rrect(s, g.GOLD if not self.wartet else g.LINIE, feld, 10, 2)
        if self._pw:
            sicht = (self._pw if self.zeigen else "•" * len(self._pw)) + ("" if self.wartet else "▏")
            gz = int(H * 0.05)
            while gz > 8 and g.schrift(gz).size(sicht)[0] > feld.w - gr * 4:
                gz -= 1
            g.text_zeigen(s, sicht, gz, (feld.x + gr * 0.6, feld.centery), g.CHAMP, "links")
        else:
            g.text_zeigen(s, "Passwort eintippen", gr, (feld.x + gr * 0.6, feld.centery), g.TX2, "links")
        g.text_zeigen(s, f"{len(self._pw)} Zeichen", int(gr * 0.8), (feld.right - gr * 0.5, feld.centery),
                      g.GOLD2 if len(self._pw) >= 8 else g.TX2, "rechts")
        self.zonen.append((feld, self.auge))
        # Meldung oder Hinweis
        if self.meldung[0]:
            g.text_zeigen(s, self.meldung[0][:90], int(H * 0.032), (x0 + W * 0.01, H * 0.255), self.meldung[1], "links")
        else:
            g.text_zeigen(s, "Tasten antippen · ⇧ zweimal = fest · Regler/Pfeile wählen, SEL tippt · der Ton läuft weiter",
                          int(H * 0.028), (x0 + W * 0.01, H * 0.255), g.TX2, "links")
        # Tastatur – fingergroß
        t = self.tasten()
        self.gewaehlt()
        y0, y1 = H * 0.295, H * 0.985
        rh = (y1 - y0) / len(t)
        einheit = bw / BREITE
        luecke = max(2, int(W * 0.006))
        for ri, reihe in enumerate(t):
            breite = sum(x[3] for x in reihe)
            x = x0 + (BREITE - breite) * einheit / 2
            for si, (art, wert, text, b) in enumerate(reihe):
                r = pygame.Rect(int(x + luecke / 2), int(y0 + ri * rh + luecke / 2), int(b * einheit - luecke),
                                int(rh - luecke))
                x += b * einheit
                an = (ri, si) == (self.reihe, self.spalte)
                grund = g.KARTE2
                farbe = g.CHAMP
                if art == "verbinden":
                    grund = g.misch(g.KARTE2, g.GRUEN, 0.55 if self.bereit() else 0.12)
                    farbe = g.CHAMP if self.bereit() else g.TX2
                    if self.wartet:
                        text = "verbindet …"
                elif art == "loeschen":
                    grund, farbe = g.misch(g.KARTE2, g.ORANGE, 0.25), g.ORANGE
                elif art == "shift":
                    if self.shift:
                        grund = g.misch(g.KARTE2, g.GOLD, 0.55 if self.shift == 2 else 0.3)
                    farbe = g.GOLD2 if self.shift else g.TX2
                elif art in ("modus", "modus2", "auge"):
                    grund, farbe = g.misch(g.KARTE2, g.KARTE, 0.5), g.GOLD2
                g.rrect(s, grund, r, 8)
                if an:
                    g.rrect(s, g.GOLD2, r, 8, 3)
                if art == "auge":
                    auge(s, r.center, rh * 0.17, self.zeigen, g.GOLD2 if self.zeigen else g.TX2)
                else:
                    groesse = int(rh * 0.42) if art == "zeichen" else int(rh * 0.3)
                    g.text_zeigen(s, text, groesse, r.center, farbe, fett=art == "verbinden" and self.bereit(),
                                  schatten=False)
                self.zonen.append((r, lambda taste=(art, wert, text, b): self.tippen(taste)))
                self._tasten_rects.append((art, wert, r))
