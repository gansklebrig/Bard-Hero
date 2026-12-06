# -*- coding: utf-8 -*-
"""
Bard Hero – die gemeinsame „Was spielt gerade“-Leiste oben (zyngemeinsam.zustand), wie in jeder Zynthian-App.

  ▶/■ · Tempo · Takt-Quelle (Wort + Farbe) · Handpan → Streichfett (zwei Lämpchen) · Tonart · Ton (Pegel; fällt der
  Ton aus: rot „KEIN TON“) · CPU/°C · Schloss (Auftritts-Modus) · Meldung (eigener Platz)

Höhe 52 px bei 800 × 480 (mit der Bildhöhe umgerechnet). Im Spiel eine schmale Fassung (30 px, nur ▶ · Tempo · Takt ·
Ton · Schloss), damit die Notenbahn Platz behält.

Flüssig: die Felder werden höchstens zweimal je Sekunde neu geholt (nur kleine Dateien, < 2 ms) und die Leiste wird nur
neu gezeichnet, wenn sich ihr Inhalt geändert hat – sonst wird das fertige Bild nur aufgelegt.
Bard Hero meldet, was nur es weiß: spielt, tempo, tonart, pegel, clock (und „ton“, wenn die Ton-Maschine schweigt).
Ohne Bibliothek gibt es keine Leiste (Höhe 0) – wie bisher.
"""
import math
import time

import pygame

import gemeinsam
import grafik as g
import netzwahl

zustand = None
if gemeinsam.zg is not None:
    from zyngemeinsam import zustand

HOEHE = 52
HOEHE_SPIEL = 30
SPIEL_FELDER = ("start", "tempo", "takt", "ton", "schloss")
BREITE = {"start": 46, "tempo": 62, "takt": 104, "midi": 200, "tonart": 96, "ton": 96, "last": 64, "schloss": 44,
          "meldung": 150}
HOLEN_ALLE = 0.5


class Leiste:
    def __init__(self, app):
        self.app = app
        self.felder = []
        self.geholt = 0.0
        self.sig = None
        self.bild = None
        self.schmal = False

    @property
    def da(self):
        return zustand is not None

    def hoehe(self, schmal=False):
        if not self.da:
            return 0
        H = self.app.groesse[1]
        return int(round((HOEHE_SPIEL if schmal else HOEHE) * H / 480))

    def melden(self, feld, wert, dauer=None):
        if self.da:
            zustand.melden(feld, wert, dauer)

    def schritt(self, schmal=False):
        """Im Bildtakt: höchstens 2×/s die Felder holen."""
        if not self.da:
            return
        jetzt = time.monotonic()
        if jetzt - self.geholt < HOLEN_ALLE and schmal == self.schmal:
            return
        self.geholt = jetzt
        self.schmal = schmal
        try:
            f = zustand.zustand("Bard Hero")
        except Exception:
            f = []
        if schmal:
            f = [x for x in f if x["feld"] in SPIEL_FELDER]
        self.felder = f

    def _signatur(self, W, h):
        teile = [W, h, self.schmal]
        for f in self.felder:
            w = f.get("wert")
            if f["feld"] == "ton" and isinstance(w, float):
                w = round(w * 10)                       # Pegel in Zehnteln – sonst zeichnet sie dauernd neu
            elif f["feld"] in ("takt", "midi"):
                w = None
            teile.append((f["feld"], f["text"], f["unter"], f["farbe"], f["wichtig"], str(w)))
        return tuple(teile)

    def zeichnen(self, s):
        if not self.da:
            return 0
        W = s.get_width()
        h = self.hoehe(self.schmal)
        sig = self._signatur(W, h)
        if sig != self.sig or self.bild is None:
            self.sig = sig
            self.bild = self._malen(W, h)
        s.blit(self.bild, (0, 0))
        return h

    # ---- Malen (nur bei Änderung) ----
    def _malen(self, W, h):
        b = pygame.Surface((W, h))
        b.fill(g.BG)
        pygame.draw.line(b, g.LINIE, (0, h - 1), (W, h - 1))
        k = h / HOEHE if not self.schmal else h / HOEHE_SPIEL * 0.62
        rand = max(2, int(4 * k))
        felder = [f for f in self.felder if f["feld"] != "meldung"]
        noetig = sum(BREITE.get(f["feld"], 70) for f in felder) * k + (len(felder) + 1) * rand
        if noetig > W:                                  # schmaler Bildschirm: alle Felder passend machen
            k *= (W - (len(felder) + 1) * rand) / (noetig - (len(felder) + 1) * rand)
        x = rand
        gross = max(10, int(h * (0.5 if not self.schmal else 0.62)))
        klein = max(9, int(h * 0.24))
        for f in self.felder:
            w = int(BREITE.get(f["feld"], 70) * k)
            if f["feld"] == "meldung":
                w = W - x - rand
                if w < 60 * k:
                    break
            elif x + w > W - rand + 1:
                break
            r = pygame.Rect(x, rand, w, h - 2 * rand)
            self._feld(b, f, r, gross, klein)
            x += w + rand
        return b

    def _feld(self, b, f, r, gross, klein):
        rgb = f["rgb"]
        art = f["feld"]
        if f["wichtig"] >= 3:                           # rot und groß: KEIN TON, kein Takt!
            g.rrect(b, rgb, r, max(4, r.h // 5))
            g.text_zeigen(b, f["text"], int(gross * 0.8), r.center if not f["unter"] or self.schmal else
                          (r.centerx, r.y + r.h * 0.36), (255, 248, 236), fett=True, schatten=False)
            if f["unter"] and not self.schmal:
                g.text_zeigen(b, f["unter"], klein, (r.centerx, r.y + r.h * 0.78), (255, 248, 236), schatten=False)
            return
        g.rrect(b, g.KARTE, r, max(4, r.h // 5))
        if art == "start":
            spielt = bool(f.get("wert"))
            g.rrect(b, (20, 60, 40) if spielt else g.KARTE, r, max(4, r.h // 5))
            m = r.center
            d = r.h * 0.26
            if spielt:
                pygame.draw.polygon(b, g.GRUEN, [(m[0] - d * 0.8, m[1] - d), (m[0] - d * 0.8, m[1] + d), (m[0] + d, m[1])])
            else:
                pygame.draw.rect(b, (166, 154, 138), (m[0] - d * 0.8, m[1] - d * 0.8, d * 1.6, d * 1.6))
            return
        if art == "schloss":
            an = bool(f.get("wert"))
            if an:
                g.rrect(b, (60, 24, 70), r, max(4, r.h // 5))
            netzwahl.schloss(b, (r.centerx, r.centery), r.h * 0.42, g.VIOLETT if an else (120, 110, 96))
            return
        if art == "midi" and isinstance(f.get("wert"), dict):
            (qn, qf, qrgb), (zn, zf, zrgb) = f["wert"]["quelle"], f["wert"]["ziel"]
            y = r.centery
            gr = int(gross * 0.62)
            while gr > 9 and (g.schrift(gr).size(qn)[0] + g.schrift(gr).size(zn)[0] + g.schrift(gr).size("→")[0]
                              + gr * 0.95 + r.h * 0.86) > r.w:
                gr -= 1                                 # alles muss ins Feld passen (schmale Bildschirme)
            x = r.x + r.h * 0.3
            pygame.draw.circle(b, qrgb if qf != "aus" else g.LINIE, (int(x), int(y)), max(3, int(r.h * 0.14)))
            x += r.h * 0.28
            t = g.text(qn, gr, g.CHAMP)
            b.blit(t, (x, y - t.get_height() / 2))
            x += t.get_width() + gr * 0.35
            t = g.text("→", gr, (166, 154, 138))
            b.blit(t, (x, y - t.get_height() / 2))
            x += t.get_width() + gr * 0.6
            pygame.draw.circle(b, zrgb if zf != "aus" else g.LINIE, (int(x), int(y)), max(3, int(r.h * 0.14)))
            x += r.h * 0.28
            t = g.text(zn, gr, g.CHAMP)
            b.blit(t, (x, y - t.get_height() / 2))
            return
        if art == "ton":
            p = f.get("wert")
            n = 8
            bw = r.w * 0.5
            x0 = r.x + r.w * 0.08
            for i in range(n):
                hi = r.h * (0.25 + 0.5 * (i + 1) / n)
                an = isinstance(p, float) and p * n > i
                farbe = (g.GRUEN if i < 5 else (g.GELB if i < 7 else g.ROT)) if an else g.LINIE
                pygame.draw.rect(b, farbe, (x0 + i * bw / n, r.bottom - r.h * 0.15 - hi, max(2, bw / n - 2), hi))
            g.text_zeigen(b, "Ton", int(gross * 0.55), (r.right - r.w * 0.06, r.centery), g.CHAMP, "rechts", schatten=False)
            return
        unter = f["unter"] and not self.schmal
        groesse = {"tempo": gross, "takt": int(gross * 0.62), "tonart": int(gross * 0.62), "last": int(gross * 0.55),
                   "meldung": int(gross * 0.55)}.get(art, int(gross * 0.6))
        pos = (r.centerx, r.y + r.h * 0.38) if unter else r.center
        text = f["text"]
        while groesse > 9 and g.schrift(groesse, art == "tempo").size(text)[0] > r.w * 0.94:
            groesse -= 1
        g.text_zeigen(b, text, groesse, pos, rgb, fett=art in ("tempo", "takt"), schatten=False)
        if unter:
            g.text_zeigen(b, f["unter"], klein, (r.centerx, r.y + r.h * 0.78), (166, 154, 138), schatten=False)


def pegel_aus_amplitude(a):
    """Amplitude (0…1, wie die Ton-Maschine sie meldet) → 0…1 für die Leiste (−48 dB … 0 dB)."""
    try:
        return max(0.0, min(1.0, (20 * math.log10(max(1e-5, float(a))) + 48) / 48))
    except (TypeError, ValueError):
        return 0.0


def db(a):
    try:
        return 20 * math.log10(max(1e-5, float(a)))
    except (TypeError, ValueError):
        return None
