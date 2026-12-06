# -*- coding: utf-8 -*-
"""
Bard Hero – Tastenlicht aus EINER Quelle: App.karte().

App.karte() liefert für den aktuellen Zustand je Zynthian-Taste (Beschriftung, Farbe) und die vier Regler-
Beschriftungen. Daraus – und nur daraus – entstehen die LEDs und die Tastenkarte im Bild. Keine Szene setzt LEDs selbst.

Die Karte erbt die gemeinsame Grund-Karte aller Zynthian-Apps (zyngemeinsam.tasten.karte_erben):
  PLAY Start/Stop · STOP Panik · REC 5 s halten = Aufnahme an/aus · TEMPO Tap · BACK kurz zurück / 3 s System / 10 s Notausgang
  · MENU Menü · ALT Schnellgriffe · F1–F4 Halte-Effekte · PAD · CTRL · MIXER · ZS3 = die vier Fenster.
Eine Szene ergänzt nur ihre Teile (Pfeile, SEL, F1–F4 …). Feste Tasten bleiben, außer sie stehen mit Grund in den
Ausnahmen – in Bard Hero nur: im Spiel sind F1–F4 und PLAY die Saiten.

Ohne Bibliothek gilt dieselbe Grund-Karte aus der eingebauten Tabelle unten (gleiche Regeln, gleiche Farben).
Farben wie in allen Zynthian-Programmen (nie Blau).
"""
import time

import gemeinsam
import haltetaste

GOLD = (150, 100, 20)        # Navigation, gewählt, normale Aktion
GRUEN = (0, 140, 40)         # bestätigen, läuft
ROT = (160, 10, 10)          # Aufnahme, Panik, zurück/abbrechen
ORANGE = (160, 60, 0)        # Live-Effekt, Rückgängig
VIOLETT = (110, 20, 140)     # ALT / Schnellgriffe
GELB = (140, 120, 0)         # Tempo
ROSA = (160, 30, 70)
WARMWEISS = (120, 110, 90)   # die gerade gehaltene Ebenen-Taste
KUPFER = (140, 60, 20)       # BACK
MATT = (10, 6, 2)            # vorhanden, gerade nicht aktiv
AUS = (0, 0, 0)

TASTEN = ["MENU", "MIXER", "CTRL", "ZS3", "ALT", "TEMPO", "PAD", "F1", "REC", "STOP", "PLAY", "F2",
          "BACK", "UP", "SEL", "F3", "LEFT", "DOWN", "RIGHT", "F4"]
LAGE = [["MENU", "MIXER", "CTRL", "ZS3"], ["ALT", "TEMPO", "PAD", "F1"], ["REC", "STOP", "PLAY", "F2"],
        ["BACK", "UP", "SEL", "F3"], ["LEFT", "DOWN", "RIGHT", "F4"]]
VOLL_ALLE = 3.0

zg_tasten = None
if gemeinsam.zg is not None:
    from zyngemeinsam import tasten as zg_tasten
    GOLD, GRUEN, ROT, ORANGE, VIOLETT, GELB = (zg_tasten.GOLD, zg_tasten.GRUEN, zg_tasten.ROT, zg_tasten.ORANGE,
                                               zg_tasten.VIOLETT, zg_tasten.GELB)
    KUPFER, MATT = zg_tasten.KUPFER, zg_tasten.MATT

# Eingebaute Grund-Karte (Rückfall ohne Bibliothek) – dieselbe wie zyngemeinsam/tasten-grund.json
GRUND_FEST = {"PLAY": ("Start/Stop", GRUEN), "STOP": ("Panik", ROT), "REC": ("5 s halten: Aufnahme an/aus", ROT), "TEMPO": ("Tap", GELB),
              "BACK": ("Zurück", KUPFER), "MENU": ("Menü", GOLD), "ALT": ("Schnellgriffe", VIOLETT)}
GRUND_HALTE = {f"F{i}": (f"Effekt {i} halten", ORANGE) for i in range(1, 5)}
GRUND_FENSTER = ["PAD", "CTRL", "MIXER", "ZS3"]
GRUND_NAV = {"UP": "▲", "DOWN": "▼", "LEFT": "◀", "RIGHT": "▶", "SEL": "Auswahl"}


def matt(farbe, anteil=0.3):
    """Dieselbe Farbe, gedimmt (möglich, aber gerade nicht aktiv)."""
    return tuple(int(c * anteil) for c in farbe[:3])


def misch(a, b, x):
    x = max(0.0, min(1.0, x))
    return tuple(int(a[i] + (b[i] - a[i]) * x) for i in range(3))


def _grund_eingebaut(fenster, aktiv, zustand):
    z = zustand or {}
    k = {}
    for taste, (text, rgb) in GRUND_FEST.items():
        an = (taste == "PLAY" and z.get("spielt")) or (taste == "REC" and z.get("aufnahme")) or (taste == "ALT" and z.get("alt"))
        k[taste] = (text, rgb if an or taste in ("STOP", "BACK", "MENU", "TEMPO") else matt(rgb, 0.35))
    k["REC"] = (k["REC"][0], haltetaste.rec_led(z.get("aufnahme"), z.get("rec_halte")))   # füllt sich, blinkt, pulsiert
    for taste, (text, rgb) in GRUND_HALTE.items():
        k[taste] = (text, matt(rgb, 0.45))
    for taste in GRUND_FENSTER:
        name = (fenster or {}).get(taste)
        if name:
            k[taste] = (name, GOLD if taste == aktiv else matt(GOLD, 0.3))
    for taste, text in GRUND_NAV.items():
        k[taste] = (text, matt(GOLD, 0.45))
    return k


def karte_erben(eigene=None, fenster=None, aktiv=None, zustand=None, ausnahmen=None):
    """Grund-Karte + eigene Teile (Bibliothek oder eingebaut, gleiche Regeln). None als Wert = Taste aus."""
    if zg_tasten is not None:
        return zg_tasten.karte_erben(eigene, fenster=fenster, aktiv=aktiv, zustand=zustand, ausnahmen=ausnahmen)
    k = _grund_eingebaut(fenster, aktiv, zustand)
    for taste, wert in (eigene or {}).items():
        if taste in GRUND_FEST and taste not in (ausnahmen or {}):
            continue
        if wert is None:
            k.pop(taste, None)
        else:
            k[taste] = wert
    return k


def menue_durchreichen(karte_letzte_seite, menue_tasten):
    """Menü offen: die Tasten der zuletzt benutzten Seite gelten weiter, nur die Menü-Tasten liegen darüber.
    Nimmt zyngemeinsam.tasten.menue_durchreichen, sobald die Bibliothek sie hat; sonst derselbe Sinn hier:
    Karte der Seite als Grundlage, die Menü-Tasten darüber. Wirft nie."""
    f = getattr(zg_tasten, "menue_durchreichen", None) if zg_tasten is not None else None
    if f is not None:
        try:
            k = f(karte_letzte_seite, menue_tasten)
            if isinstance(k, dict):
                return k
        except Exception:
            pass
    k = dict(karte_letzte_seite or {})
    k.update(menue_tasten or {})
    return k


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


def _farbe(e):
    if isinstance(e, (tuple, list)) and len(e) == 2 and isinstance(e[1], (tuple, list)):
        return tuple(e[1])
    return AUS


class Licht:
    """LEDs aus App.karte(): nur Änderungen, alle 3 s einmal alles (falls der Tasten-Helfer später startete).
    gebuendelt = alle Änderungen in einer Meldung (nur der gemeinsame Tasten-Helfer versteht das)."""

    def __init__(self, eingaben, gebuendelt=False):
        self.ein = eingaben
        self.hell = 1.0
        self.zg = None
        if zg_tasten is not None:
            self.zg = zg_tasten.Licht(eingaben_sock(), gebuendelt=gebuendelt)
        self.stand = None
        self.voll = 0.0

    def karte(self, karte):
        if self.zg is not None:
            self.zg.hell = self.hell
            return self.zg.karte(karte)
        soll = {n: tuple(int(c * self.hell) for c in _farbe(karte.get(n))) for n in TASTEN}
        jetzt = time.monotonic()
        alles = self.stand is None or jetzt - self.voll > VOLL_ALLE
        n = 0
        for name, farbe in soll.items():
            if alles or self.stand.get(name) != farbe:
                self.ein.led(name, farbe)
                n += 1
        if alles:
            self.voll = jetzt
        self.stand = soll
        return n

    def schritt(self, app):
        k = app.karte()
        self.karte(k[0])


def eingaben_sock():
    import eingabe
    return eingabe.TASTEN_SOCK
