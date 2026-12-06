# -*- coding: utf-8 -*-
"""
Bard Hero – Seiten aus der gemeinsamen Bibliothek (zyngemeinsam, API 2), gezeichnet mit pygame:

  MidiWeg       PAD: EIN MIDI-Weg für alle Programme (midiweg.bild_daten) – Geräte links, Bard Hero in der Mitte,
                Ziele rechts, Linien (Thru / spielt mit / Takt), Lämpchen. Vorlage: beispiel_app.midiweg_zeichnen.
                ▲▼ / Regler = Auswahl · SEL / Tipp = umstellen (+1) · ◀ ▶ = −1 / +1 · BACK = zurück.
  BuehnenCheck  PAD nochmal: der Bühnen-Check (buehne.BuehnenCheck) – Urteil oben, 3 × 3 Prüfpunkte, „Was tun“ unten.
                PLAY = nochmal prüfen · F1 = klingt · F2 = nicht (nur, solange die Testnote auf Antwort wartet).
  tastenkarte() die Tastenkarte im Bild (ALT gehalten) – aus derselben karte() wie die LEDs.

Flüssig: beide Seiten holen ihre Daten höchstens ein paar Mal je Sekunde und malen nur neu, wenn sich etwas geändert
hat; sonst wird das fertige Bild aufgelegt. Alle Maße hängen an der Bildhöhe (S = H / 480).
"""
import time

import pygame

import gemeinsam
import grafik as g
import licht as L

midiweg = None
if gemeinsam.zg is not None:
    from zyngemeinsam import midiweg

HOLEN_ALLE = 0.5


def _S(H):
    return H / 480.0


class _Seite:
    fenster_taste = "PAD"

    def __init__(self, app, zurueck):
        self.app = app
        self.zurueck = zurueck
        self.bild = None
        self.sig = None
        self.geholt = 0.0

    def betreten(self):
        self.sig = None

    def raus(self):
        z = self.zurueck
        if hasattr(z, "bauen") and hasattr(z, "m"):
            z.bauen(z.m.wahl)
        self.app.wechsel(z, neu=False)

    def update(self, dt):
        pass


# ---------------------------------------------------------------------------------------------------------
# MIDI-Weg
# ---------------------------------------------------------------------------------------------------------
class MidiWeg(_Seite):
    seite = 1

    def __init__(self, app, zurueck):
        super().__init__(app, zurueck)
        self.b = None
        self.wahl = 0
        self.rects = []                 # (rect, schluessel)

    def holen(self, erzwingen=False):
        jetzt = time.monotonic()
        if erzwingen or self.b is None or jetzt - self.geholt > HOLEN_ALLE:
            self.geholt = jetzt
            try:
                self.b = midiweg.bild_daten("Bard Hero")
            except Exception as e:
                self.b = None
                self.fehler = str(e)

    def auswahl(self):
        """Wählbare Teile in Lesereihenfolge: Geräte, Ziele, Wege, Takt-Quelle."""
        b = self.b or {"links": [], "rechts": [], "linien": []}
        teile = [("geraet", e["schluessel"], e["name"] + ": Kanal") for e in b["links"]]
        teile += [("ziel", e["schluessel"], e["name"] + ": Kanal raus") for e in b["rechts"]]
        gesehen = set()
        for li in b["linien"]:
            if li["art"] == "takt" or li["schluessel"] in gesehen:
                continue
            gesehen.add(li["schluessel"])
            teile.append(("weg", li["schluessel"], li["text"]))
        teile.append(("takt", "takt", "Takt kommt von"))
        return teile

    def ereignis(self, ev, nav):
        if nav == "zurueck":
            return self.raus()
        teile = self.auswahl()
        if not teile:
            return
        if nav == "hoch" or (isinstance(nav, tuple) and nav[1] < 0):
            self.wahl = (self.wahl - 1) % len(teile)
        elif nav == "runter" or (isinstance(nav, tuple) and nav[1] > 0):
            self.wahl = (self.wahl + 1) % len(teile)
        elif nav in ("links", "rechts", "ok"):
            self.weiter(teile[self.wahl % len(teile)][1], -1 if nav == "links" else 1)
        self.sig = None

    def weiter(self, schluessel, richtung):
        if self.app.dauertest_sperrt():          # Dauertest: MIDI-Einstellungen sind tabu
            return
        try:
            wert = midiweg.weiter(schluessel, richtung)
        except Exception as e:
            return self.app.meldung(f"MIDI-Weg: {e}")
        self.app.sfx("menue")
        name = next((t for _, k, t in self.auswahl() if k == schluessel), schluessel)
        self.app.meldung(f"{name}: {wert}" if wert else name, 2)
        self.app.midiweg_neu()
        self.holen(True)

    def tipp(self, pos):
        teile = self.auswahl()
        for r, k in self.rects:
            if r.collidepoint(pos):
                i = next((n for n, t in enumerate(teile) if t[1] == k), None)
                if i is None:
                    return
                if i == self.wahl % len(teile):
                    self.weiter(k, 1)
                self.wahl = i
                self.sig = None
                return

    def karte(self):
        teile = self.auswahl()
        art = teile[self.wahl % len(teile)][0] if teile else ""
        sel = {"weg": "an/aus", "takt": "umstellen"}.get(art, "Kanal +1")
        return ({"UP": ("Auswahl ▲", L.GOLD), "DOWN": ("Auswahl ▼", L.GOLD), "LEFT": ("−1 ◀", L.GOLD),
                 "RIGHT": ("+1 ▶", L.GOLD), "SEL": (sel, L.GRUEN)},
                L.regler_namen(self.app, {i: "Auswahl" for i in L.freie_regler(self.app)}))

    def zeichnen(self, s):
        self.holen()
        W, H = s.get_size()
        b = self.b
        teile = self.auswahl()
        wahl = teile[self.wahl % len(teile)][1] if teile else ""
        sig = (W, H, wahl, repr(b))
        if sig != self.sig or self.bild is None:
            self.sig = sig
            self.bild = self._malen(W, H, b, wahl)
        s.blit(self.bild, (0, 0))

    def _malen(self, W, H, b, wahl):
        S = _S(H)
        bild = pygame.Surface((W, H))
        bild.fill(g.BG)
        self.rects = []
        g.text_zeigen(bild, "MIDI-Weg", int(30 * S), (16 * S, 24 * S), g.GOLD2, "links", fett=True)
        g.text_zeigen(bild, "gilt in jedem Programm · eine Einstellung für alle", int(14 * S), (175 * S, 26 * S),
                      g.TX2, "links")
        g.text_zeigen(bild, "vorne: Bard Hero", int(14 * S), (W - 14 * S, 26 * S), g.GLUT, "rechts", fett=True)
        if b is None:
            g.text_zeigen(bild, "MIDI-Weg nicht lesbar: " + getattr(self, "fehler", "?"), int(18 * S), (W / 2, H / 2), g.ROT)
            return bild
        oben, unten = 48 * S, H - 56 * S
        lw = W * 0.3
        n = max(1, len(b["links"]))
        kh = min(86 * S, (unten - oben) / n - 6 * S)
        pos = {}
        for i, e in enumerate(b["links"]):
            r = pygame.Rect(10 * S, oben + i * (kh + 6 * S), lw, kh)
            self._karte(bild, r, e, S, e["schluessel"] == wahl)
            pos[e["id"]] = (r.right, r.centery)
            self.rects.append((r, e["schluessel"]))
        mitte = pygame.Rect(0, 0, W * 0.24, 130 * S)
        mitte.center = (W * 0.5, (oben + unten) / 2)
        g.rrect(bild, (42, 32, 20), mitte, int(14 * S))
        g.rrect(bild, g.GOLD, mitte, int(14 * S), 2)
        g.text_zeigen(bild, b["mitte"]["name"], int(20 * S), (mitte.centerx, mitte.y + 26 * S), g.CHAMP, fett=True)
        for k, z in enumerate(b["mitte"]["zeilen"]):
            g.text_zeigen(bild, z[:30], int(13 * S), (mitte.centerx, mitte.y + (58 + k * 22) * S),
                          g.GLUT if k == 1 else g.TX2)
        pos["app"] = (mitte.x, mitte.centery)
        rw = W * 0.27
        n = max(1, len(b["rechts"]))
        for i, e in enumerate(b["rechts"]):
            r = pygame.Rect(W - rw - 10 * S, oben + 30 * S + i * 120 * S, rw, min(86 * S, kh))
            self._karte(bild, r, e, S, e["schluessel"] == wahl)
            pos[e["id"]] = (r.x, r.centery)
            self.rects.append((r, e["schluessel"]))
        # Linien: rechtwinklig wie im Entwurf; gewählter Weg dicker und gold umrandet
        knick_l, knick_r = 10 * S + lw + 26 * S, W - rw - 36 * S
        for k, li in enumerate(b["linien"]):
            if li["von"] not in pos or li["nach"] not in pos:
                continue
            a, z = pos[li["von"]], pos[li["nach"]]
            zur_app = li["nach"] == "app"
            versatz = (k % 4) * 5 * S
            if zur_app:
                x1 = knick_l + versatz
                y2 = z[1] - 30 * S + (k % 5) * 14 * S
                punkte = [a, (x1, a[1]), (x1, y2), (z[0], y2)]
            else:
                x1 = knick_r - versatz
                punkte = [a, (x1, a[1]), (x1, z[1]), z]
            dick = max(2, int((4 if li["an"] else 1.5) * S))
            if li["schluessel"] == wahl and li["art"] != "takt":
                pygame.draw.lines(bild, g.GOLD2, False, punkte, dick + 4)
            pygame.draw.lines(bild, li["rgb"], False, punkte, dick)
            if not zur_app and li["art"] == "thru":
                t = g.text(li["text"], int(13 * S), li["rgb"], True)
                bild.blit(t, ((knick_l + knick_r) / 2 - t.get_width() / 2 + 30 * S, a[1] - t.get_height() - 3 * S))
                r = t.get_rect(topleft=((knick_l + knick_r) / 2 - t.get_width() / 2 + 30 * S, a[1] - t.get_height() - 3 * S))
                self.rects.append((r.inflate(10 * S, 10 * S), li["schluessel"]))
        # unten: Legende, Takt-Quelle, gewählter Teil
        y = H - 24 * S
        x = 14 * S
        for e in b["legende"]:
            pygame.draw.line(bild, e["rgb"], (x, y), (x + 26 * S, y), max(2, int(4 * S)))
            t = g.text(e["text"], int(13 * S), g.CHAMP)
            bild.blit(t, (x + 32 * S, y - t.get_height() / 2))
            x += 32 * S + t.get_width() + 18 * S
        tz = b["takt"]
        takt_r = pygame.Rect(x, y - 14 * S, W * 0.3, 28 * S)
        if wahl == "takt":
            g.rrect(bild, (52, 36, 18), takt_r, int(8 * S))
            g.rrect(bild, g.GOLD, takt_r, int(8 * S), 2)
        g.text_zeigen(bild, f"Takt: {tz['wort']} · {tz['unter']}".rstrip(" ·"), int(14 * S), (x + 8 * S, y), tz["rgb"],
                      "links", fett=True)
        self.rects.append((takt_r, "takt"))
        name = next((t for _, k, t in self.auswahl() if k == wahl), "")
        g.text_zeigen(bild, f"gewählt: {name} · SEL / Tipp = umstellen · ◀ ▶ = −1 / +1", int(13 * S), (W - 14 * S, y - 24 * S),
                      g.GOLD2, "rechts")
        return bild

    def _karte(self, bild, r, e, S, gewaehlt):
        g.rrect(bild, (52, 36, 18) if gewaehlt else g.KARTE, r, int(12 * S))
        g.rrect(bild, g.GOLD if gewaehlt else g.LINIE, r, int(12 * S), 3 if gewaehlt else 1)
        lampe = e["rgb"] if e["lampe"] != "aus" else (90, 80, 70)
        pygame.draw.circle(bild, lampe, (int(r.x + 16 * S), int(r.y + 18 * S)), max(4, int(8 * S)))
        g.text_zeigen(bild, e["name"], int(19 * S), (r.x + 30 * S, r.y + 18 * S), g.CHAMP, "links", fett=True)
        if r.h > 60 * S:
            g.text_zeigen(bild, e["sub"][:28], int(13 * S), (r.x + 12 * S, r.y + 42 * S), g.TX2, "links")
        g.text_zeigen(bild, e["kanal_text"], int(15 * S), (r.x + 12 * S, r.bottom - 15 * S), g.GOLD2, "links", fett=True)
        g.text_zeigen(bild, e["aktiv"], int(12 * S), (r.right - 10 * S, r.bottom - 15 * S),
                      g.GRUEN if e["lampe"] == "gruen" else g.TX2, "rechts")


# ---------------------------------------------------------------------------------------------------------
# Bühnen-Check
# ---------------------------------------------------------------------------------------------------------
class BuehnenCheck(_Seite):
    seite = 2

    def __init__(self, app, zurueck):
        super().__init__(app, zurueck)
        self.check = app.buehnen_check()

    def betreten(self):
        super().betreten()
        if self.check is not None and not self.check.laeuft and self.check.urteil()["stufe"] == "offen":
            self.starten()

    def starten(self):
        if self.check is None:
            return
        self.check.auftritt_am_ende = not self.app.dauertest_sperrt()   # Dauertest: nichts Dauerhaftes umschalten
        if self.check.starten():
            self.app.sfx("ok")

    def ereignis(self, ev, nav):
        if nav == "zurueck":
            return self.raus()
        if ev and ev[0] == "taste" and ev[1] == "zyn" and ev[4] and ev[2] in ("F1", "F2") and self.check is not None:
            if self.check.antwort(ev[2] == "F1"):
                self.app.sfx("ok")
        elif nav == "ok":
            self.starten()

    def play(self):
        self.starten()

    def tipp(self, pos):
        for r, was in getattr(self, "rects", []):
            if r.collidepoint(pos):
                if was == "nochmal":
                    self.starten()
                elif was in ("klingt", "nicht") and self.check is not None:
                    self.check.antwort(was == "klingt")
                return

    def karte(self):
        w = self.check is not None and self.check.wartet_auf_antwort()
        return ({"F1": ("klingt", L.GRUEN if w else L.matt(L.GRUEN, 0.2)), "F2": ("nicht", L.ROT if w else L.matt(L.ROT, 0.2)),
                 "F3": None, "F4": None, "PLAY": ("nochmal", L.GRUEN), "SEL": ("nochmal", L.GRUEN),
                 "UP": None, "DOWN": None, "LEFT": None, "RIGHT": None},
                L.regler_namen(self.app))

    def zeichnen(self, s):
        W, H = s.get_size()
        if self.check is None:
            s.fill(g.BG)
            g.text_zeigen(s, "Bühnen-Check braucht die gemeinsame Bibliothek (ZynSimple)", int(H * 0.04), (W / 2, H / 2), g.TX2)
            return
        jetzt = time.monotonic()
        if jetzt - self.geholt > 0.25 or self.bild is None:
            self.geholt = jetzt
            u, ps = self.check.urteil(), self.check.punkte()
            sig = (W, H, repr(u), repr(ps), self.check.zeit)
            if sig != self.sig or self.bild is None:
                self.sig = sig
                self.bild = self._malen(W, H, u, ps)
        s.blit(self.bild, (0, 0))

    def _malen(self, W, H, u, ps):
        S = _S(H)
        bild = pygame.Surface((W, H))
        bild.fill(g.BG)
        self.rects = []
        g.text_zeigen(bild, "Bühnen-Check", int(26 * S), (14 * S, 20 * S), g.GOLD2, "links", fett=True)
        g.text_zeigen(bild, f"geprüft für: Bard Hero · {self.check.zeit or '–'}", int(13 * S), (W - 14 * S, 20 * S),
                      g.TX2, "rechts")
        farbe = {"gruen": g.GRUEN, "rot": g.ROT, "laeuft": g.GOLD, "offen": g.GOLD}.get(u["stufe"], g.GOLD)
        r = pygame.Rect(10 * S, 38 * S, W - 20 * S, 62 * S)
        g.rrect(bild, g.misch(g.BG, farbe, 0.22), r, int(12 * S))
        g.rrect(bild, farbe, r, int(12 * S), 3)
        zeichen = {"gruen": "✓", "rot": "✗"}.get(u["stufe"], "…")
        pygame.draw.circle(bild, farbe, (int(r.x + 32 * S), int(r.centery)), int(22 * S))
        g.text_zeigen(bild, zeichen, int(26 * S), (r.x + 32 * S, r.centery), (255, 248, 236), fett=True, schatten=False)
        g.text_zeigen(bild, u["titel"], int(26 * S), (r.x + 66 * S, r.y + 22 * S), g.CHAMP, "links", fett=True)
        g.text_zeigen(bild, u["satz"][:90], int(13 * S), (r.x + 66 * S, r.y + 47 * S), g.CHAMP, "links")
        nochmal = pygame.Rect(0, 0, 150 * S, 30 * S)
        nochmal.midright = (r.right - 10 * S, r.centery)
        g.rrect(bild, g.KARTE2, nochmal, int(8 * S))
        g.text_zeigen(bild, "PLAY = nochmal", int(14 * S), nochmal.center, g.GOLD2, fett=True)
        self.rects.append((nochmal, "nochmal"))
        sp = (W - 20 * S - 2 * 8 * S) / 3
        zh = 78 * S
        for k, p in enumerate(ps[:9]):
            x = 10 * S + (k % 3) * (sp + 8 * S)
            y = 108 * S + (k // 3) * (zh + 6 * S)
            kr = pygame.Rect(x, y, sp, zh)
            pf = {"gruen": g.GRUEN, "rot": g.ROT, "gelb": g.GELB, "wartet": g.GELB}.get(p["stufe"], g.LINIE)
            g.rrect(bild, g.misch(g.BG, pf, 0.12 if p["stufe"] != "offen" else 0.0), kr, int(10 * S))
            g.rrect(bild, pf, kr, int(10 * S), 2)
            z = {"gruen": "✓", "rot": "✗", "gelb": "!", "wartet": "?", "laeuft": "…"}.get(p["stufe"], "·")
            pygame.draw.circle(bild, pf, (int(x + 24 * S), int(y + 26 * S)), int(15 * S))
            g.text_zeigen(bild, z, int(18 * S), (x + 24 * S, y + 26 * S), g.BG if p["stufe"] != "offen" else g.TX2,
                          fett=True, schatten=False)
            titel = p["titel"]
            gr = int(16 * S)
            while gr > 10 and g.schrift(gr, True).size(titel)[0] > sp - 54 * S:
                gr -= 1
            g.text_zeigen(bild, titel, gr, (x + 46 * S, y + 22 * S), g.CHAMP, "links", fett=True)
            satz = p["satz"] or ("wartet …" if p["stufe"] == "offen" else "")
            zeilen = g.umbrechen(satz, int(12 * S), sp - 54 * S)[:2]
            for n, zz in enumerate(zeilen):
                g.text_zeigen(bild, zz, int(12 * S), (x + 46 * S, y + (44 + n * 15) * S), g.TX2, "links")
            if p["id"] == "testnote" and p["stufe"] == "wartet":
                for n, (txt, was, fb) in enumerate((("F1 klingt", "klingt", g.GRUEN), ("F2 nicht", "nicht", g.ROT))):
                    br = pygame.Rect(x + 46 * S + n * 92 * S, y + zh - 24 * S, 86 * S, 20 * S)
                    g.rrect(bild, g.misch(g.BG, fb, 0.35), br, int(5 * S))
                    g.rrect(bild, fb, br, int(5 * S), 2)
                    g.text_zeigen(bild, txt, int(12 * S), br.center, g.CHAMP, fett=True, schatten=False)
                    self.rects.append((br, was))
        wr = pygame.Rect(10 * S, H - 84 * S, W - 20 * S, 76 * S)
        g.rrect(bild, (30, 22, 14), wr, int(12 * S))
        g.rrect(bild, g.GOLD, wr, int(12 * S), 2)
        g.text_zeigen(bild, "WAS TUN", int(12 * S), (wr.x + 14 * S, wr.y + 14 * S), g.GOLD, "links", fett=True)
        text = u.get("was_tun") or ("Alles bereit – viel Spaß auf der Bühne!" if u["stufe"] == "gruen" else
                                     "PLAY = prüfen" if u["stufe"] == "offen" else "prüft …")
        for n, zz in enumerate(g.umbrechen(text, int(16 * S), wr.w - 28 * S)[:2]):
            g.text_zeigen(bild, zz, int(16 * S), (wr.x + 14 * S, wr.y + (38 + n * 22) * S), g.CHAMP, "links",
                          fett=n == 0 and ":" in zz)
        return bild


# ---------------------------------------------------------------------------------------------------------
# Tastenkarte (ALT gehalten) – aus derselben Karte wie die LEDs
# ---------------------------------------------------------------------------------------------------------
def tastenkarte(s, karte, regler, titel="Tastenkarte"):
    W, H = s.get_size()
    S = _S(H)
    bw, bh = 96 * S, 40 * S
    gesamt = pygame.Rect(0, 0, 4 * bw + 5 * 6 * S + 190 * S, 5 * bh + 6 * 6 * S + 30 * S)
    gesamt.center = (W / 2, H / 2)
    dunkel = pygame.Surface((W, H), pygame.SRCALPHA)
    dunkel.fill((0, 0, 0, 150))
    s.blit(dunkel, (0, 0))
    g.rrect(s, g.BG, gesamt, int(14 * S))
    g.rrect(s, g.GOLD, gesamt, int(14 * S), 2)
    g.text_zeigen(s, titel, int(15 * S), (gesamt.x + 12 * S, gesamt.y + 15 * S), g.GOLD2, "links", fett=True)
    for zi, reihe in enumerate(L.LAGE):
        for si, taste in enumerate(reihe):
            r = pygame.Rect(gesamt.x + 6 * S + si * (bw + 6 * S), gesamt.y + 30 * S + zi * (bh + 6 * S), bw, bh)
            e = karte.get(taste)
            farbe = tuple(e[1]) if e else (0, 0, 0)
            hell = max(farbe) > 60
            g.rrect(s, g.misch(g.BG, farbe if max(farbe) else g.LINIE, 0.45 if hell else 0.25), r, int(7 * S))
            g.rrect(s, farbe if max(farbe) else g.LINIE, r, int(7 * S), 2)
            g.text_zeigen(s, taste, int(10 * S), (r.x + 5 * S, r.y + 9 * S), g.TX2, "links", schatten=False)
            if e:
                # passt es nicht in eine Zeile, zwei kleine Zeilen (z. B. „MIDI-Weg“ / „· erst Menü schließen“)
                t, gr = g.passend(e[0], int(12 * S), bw - 8 * S, kleinste=int(9 * S))
                zeilen = [t]
                if t.endswith("…"):
                    zeilen = g.umbrechen(e[0], int(9 * S), bw - 8 * S)[:2]
                    if len(zeilen) == 2 and g.schrift(int(9 * S)).size(zeilen[1])[0] > bw - 8 * S:
                        zeilen[1] = g.passend(zeilen[1], int(9 * S), bw - 8 * S, kleinste=int(9 * S))[0]
                    gr = int(9 * S)
                if len(zeilen) == 1:
                    g.text_zeigen(s, zeilen[0], gr, (r.centerx, r.y + bh * 0.66), g.CHAMP, schatten=False)
                else:
                    for k, z in enumerate(zeilen):
                        g.text_zeigen(s, z, gr, (r.centerx, r.y + bh * (0.52 + 0.27 * k)), g.CHAMP, schatten=False)
    x = gesamt.x + 4 * (bw + 6 * S) + 14 * S
    for i, name in enumerate(regler[:4]):
        y = gesamt.y + 44 * S + i * 44 * S
        pygame.draw.circle(s, g.GOLD, (int(x + 12 * S), int(y)), int(11 * S), 2)
        g.text_zeigen(s, f"Regler {i + 1}", int(11 * S), (x + 30 * S, y - 8 * S), g.TX2, "links", schatten=False)
        g.text_zeigen(s, name or "–", int(13 * S), (x + 30 * S, y + 8 * S), g.CHAMP, "links", schatten=False,
                      breite=gesamt.right - (x + 30 * S) - 8 * S)
