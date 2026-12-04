# -*- coding: utf-8 -*-
"""
Bard Hero – Tastenlicht aus EINER Quelle: karte(app).

Eine Szene, die eine Methode karte() hat, sagt damit für ihren Zustand, was jede Zynthian-Taste tut und in welcher
Farbe sie leuchtet: ({TASTE: (Beschriftung, Farbe)}, [vier Regler-Beschriftungen]). Daraus – und nur daraus – setzt
Licht die LEDs: nur Änderungen, alle 3 s einmal alles (falls der Tasten-Helfer später startete). Taste ohne Eintrag
= aus. Szenen ohne karte() (Spiel, Titel …) setzen ihr Licht wie bisher selbst; beim Wechsel aus einer Szene mit
Karte in eine ohne bekommen alle Tasten die Grundglut des Titelbilds.

Farben wie in allen Zynthian-Programmen (nie Blau).
"""
import time

GOLD = (150, 100, 20)        # Navigation, gewählt, normale Aktion
GRUEN = (0, 140, 40)         # bestätigen, läuft
ROT = (160, 10, 10)          # zurück/abbrechen
ORANGE = (160, 60, 0)        # Rückgängig, löschen
VIOLETT = (110, 20, 140)
GELB = (140, 120, 0)
MATT = (10, 6, 2)            # vorhanden, gerade nicht aktiv
AUS = (0, 0, 0)
GRUNDGLUT = (40, 14, 0)      # wie im Titelbild

TASTEN = ["MENU", "MIXER", "CTRL", "ZS3", "ALT", "TEMPO", "PAD", "F1", "REC", "STOP", "PLAY", "F2",
          "BACK", "UP", "SEL", "F3", "LEFT", "DOWN", "RIGHT", "F4"]
VOLL_ALLE = 3.0


def matt(farbe, anteil=0.3):
    """Dieselbe Farbe, gedimmt (möglich, aber gerade nicht aktiv)."""
    return tuple(int(c * anteil) for c in farbe)


def regler_namen(app, belegt=None):
    """Die vier Regler-Beschriftungen: der Lautstärke-Regler bleibt immer Lautstärke."""
    namen = ["", "", "", ""]
    for nr, text in (belegt or {}).items():
        namen[nr] = text
    lr = app.e.get("laut_regler", 0)
    if 0 <= lr < 4:
        namen[lr] = "Lautstärke"
    return namen


def freie_regler(app):
    """Drehregler, die nicht die Lautstärke sind (für Zeichenwahl usw.), der Reihe nach."""
    lr = app.e.get("laut_regler", 0)
    return [i for i in range(4) if i != lr]


def karte(app):
    """Die einzige Quelle fürs Tastenlicht: ({TASTE: (Beschriftung, Farbe)}, [Regler]) oder None (Szene ohne Karte)."""
    f = getattr(app.szene, "karte", None)
    if f is None:
        return None
    tasten, regler = f()
    return {n: tasten[n] for n in TASTEN if n in tasten}, list(regler)


class Licht:
    def __init__(self, eingaben):
        self.ein = eingaben
        self.stand = None            # {TASTE: Farbe}, None = gerade keine Karte
        self.voll = 0.0

    def schritt(self, app):
        k = karte(app)
        if k is None:
            if self.stand is not None:
                self.ein.leds_alle(GRUNDGLUT)
            self.stand = None
            return
        soll = {n: k[0].get(n, ("", AUS))[1] for n in TASTEN}
        jetzt = time.monotonic()
        alles = self.stand is None or jetzt - self.voll > VOLL_ALLE
        for n, farbe in soll.items():
            if alles or self.stand.get(n) != farbe:
                self.ein.led(n, farbe)
        if alles:
            self.voll = jetzt
        self.stand = soll
