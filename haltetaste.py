# -*- coding: utf-8 -*-
"""
Bard Hero – „REC 5 s halten“ (Regel für alle Zynthian-Apps, Dezember 2026).

REC startet oder stoppt eine Aufnahme NUR, wenn man die Taste 5 s am Stück hält. Ein einfacher Druck löst nie etwas
aus. Während des Haltens zeigt das Bild „weiter halten → Aufnahme starten/stoppen (n s)“ und die REC-LED füllt sich
über karte() von matt zu hellem Rot; nach dem Auslösen blinkt sie kurz, während der Aufnahme pulsiert sie rot.
Loslassen oder eine andere Taste/ein Regler bricht ab – ohne dass etwas passiert.

Die gemeinsame Bibliothek hat dafür seit 10.92 (API 2.1) tasten.HalteTaste, tasten.REC_HALTEN_S und das Merkmal
tasten.HAT_HALTETASTE. Ist sie da, wird ihre Klasse benutzt (waehlen()). Sonst gilt diese Fassung – mit denselben Namen
und demselben Verhalten:

    rec = HalteTaste("REC", REC_HALTEN_S, bei_fertig=…)
    rec.druck() · rec.tick() (im Bildtakt; ruft bei_fertig genau einmal) · rec.los() → "fertig"|"antippen"|"abgebrochen"|""
    rec.andere_taste() (= abbrechen) · rec.fortschritt() 0…1 · rec.rest() ganze Sekunden · rec.zeigt() (nach dem Vorlauf)
    rec.text(laeuft) „weiter halten → Aufnahme starten (3 s)“ · rec.led(laeuft) Farbe oder None · rec.blinkt()
"""
import math
import time

HAT_HALTETASTE = True
REC_HALTEN_S = 5.0
ANTIPPEN_S = 0.45
ROT = (160, 10, 10)
ROT_HELL = (235, 25, 15)
AUS = (0, 0, 0)


def _matt(rgb, anteil):
    return tuple(int(x * anteil) for x in rgb[:3])


class HalteTaste:
    BLINK_S = 0.8
    PULS_S = 1.2

    def __init__(self, name="REC", sekunden=REC_HALTEN_S, bei_fertig=None, uhr=None, vorlauf=ANTIPPEN_S,
                 was=("Aufnahme starten", "Aufnahme stoppen")):
        self.name = name
        self.sekunden = max(0.1, float(sekunden))
        self.bei_fertig = bei_fertig
        self.uhr = uhr or time.monotonic
        self.vorlauf = min(float(vorlauf), self.sekunden)
        self.was = was
        self.seit = None
        self.erledigt = False
        self.abgebrochen = False
        self.ausgeloest = None
        self.fehler = None

    def _j(self, jetzt):
        return self.uhr() if jetzt is None else jetzt

    def druck(self, jetzt=None):
        self.seit = self._j(jetzt)
        self.erledigt = self.abgebrochen = False

    def gedrueckt(self):
        return self.seit is not None

    def gehalten(self):
        return self.seit is not None and not self.erledigt and not self.abgebrochen

    def dauer(self, jetzt=None):
        return 0.0 if self.seit is None else max(0.0, self._j(jetzt) - self.seit)

    def fortschritt(self, jetzt=None):
        if self.seit is not None and self.erledigt:
            return 1.0
        if not self.gehalten():
            return 0.0
        return max(0.0, min(1.0, self.dauer(jetzt) / self.sekunden))

    def rest(self, jetzt=None):
        if not self.gehalten():
            return 0
        return max(1, int(math.ceil(self.sekunden - self.dauer(jetzt) - 1e-9)))

    def zeigt(self, jetzt=None):
        return self.gehalten() and self.dauer(jetzt) >= self.vorlauf

    def tick(self, jetzt=None):
        """→ True genau in dem Aufruf, der auslöst."""
        if not self.gehalten():
            return False
        j = self._j(jetzt)
        if j - self.seit + 1e-9 < self.sekunden:
            return False
        self.erledigt = True
        self.ausgeloest = j
        if self.bei_fertig is not None:
            try:
                self.bei_fertig()
                self.fehler = None
            except Exception as e:              # nie die Tasten-Auswertung abbrechen
                self.fehler = str(e)
        return True

    def los(self, jetzt=None):
        if self.seit is None:
            return ""
        j = self._j(jetzt)
        self.tick(j)
        d = j - self.seit
        if self.erledigt:
            erg = "fertig"
        elif self.abgebrochen or d >= self.vorlauf:
            erg = "abgebrochen"
        else:
            erg = "antippen"
        self.seit = None
        self.erledigt = self.abgebrochen = False
        return erg

    def andere_taste(self, jetzt=None):
        if self.gehalten():
            self.abgebrochen = True
            return True
        return False

    abbrechen = andere_taste

    def text(self, laeuft=False, jetzt=None):
        return f"weiter halten → {self.was[1] if laeuft else self.was[0]} ({self.rest(jetzt)} s)"

    def blinkt(self, jetzt=None):
        return self.ausgeloest is not None and 0 <= self._j(jetzt) - self.ausgeloest < self.BLINK_S

    def led(self, laeuft=False, jetzt=None):
        j = self._j(jetzt)
        if self.blinkt(j):
            return ROT_HELL if int((j - self.ausgeloest) / 0.1) % 2 == 0 else AUS
        if self.zeigt(j):
            p = self.fortschritt(j)
            a = _matt(ROT, 0.15)
            return tuple(int(a[i] + (ROT_HELL[i] - a[i]) * p) for i in range(3))
        if laeuft:
            f = 0.2 + 0.8 * (0.5 + 0.5 * math.sin(2 * math.pi * j / self.PULS_S))
            return tuple(int(x * f) for x in ROT_HELL)
        return None


def rec_led(aufnahme=False, halte=None, jetzt=None):
    """Farbe der REC-Taste: Halte-Fortschritt/Blinken > Puls bei laufender Aufnahme > matt rot."""
    if halte is not None:
        rgb = halte.led(aufnahme, jetzt)
        if rgb is not None:
            return rgb
    elif aufnahme:
        return HalteTaste().led(True, jetzt)
    return _matt(ROT, 0.35)


def waehlen(tasten_modul=None):
    """Die HalteTaste der Bibliothek, wenn es sie gibt – sonst diese hier. → (klasse, sekunden, herkunft)"""
    if tasten_modul is not None and getattr(tasten_modul, "HAT_HALTETASTE", False) and hasattr(tasten_modul, "HalteTaste"):
        return tasten_modul.HalteTaste, float(getattr(tasten_modul, "REC_HALTEN_S", REC_HALTEN_S)), "zyngemeinsam"
    return HalteTaste, REC_HALTEN_S, "eigen"
