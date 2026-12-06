#!/usr/bin/env python3
"""Lesbarkeits-Prüfung für Bard Hero (pygame): merkt sich je Bild, wo Texte (grafik.text_zeigen) und gefüllte Flächen
(pygame.draw.rect / grafik.rrect) landen, und meldet
  • Text über Text (sichtbar – nicht von einer später gezeichneten Fläche verdeckt, kein Schatten)
  • Text ragt aus seinem Feld (der obersten gefüllten Fläche darunter)
  • Text ragt aus dem Bild
Gemessen wird mit den echten Schriften (pygame) – also genau so, wie es am Gerät aussieht.
Einschalten: BH_LESBAR=bericht.json python3 tests/zufall_test.py 3000
"""
import json

_liste = []          # (rang, art, ziel_id, rect, text)
_probleme = {}
_an = [False]


def einhaengen(grafik, pygame):
    alt_text, alt_rect = grafik.text_zeigen, pygame.draw.rect

    def text_zeigen(ziel, s, groesse, pos, *a, **k):
        r = alt_text(ziel, s, groesse, pos, *a, **k)
        if _an[0] and str(s).strip():
            _liste.append((len(_liste), "T", id(ziel), (r.left, r.top, r.right, r.bottom), str(s), (ziel.get_width(), ziel.get_height())))
        return r

    def rect(ziel, farbe, r, breite=0, *a, **k):
        erg = alt_rect(ziel, farbe, r, breite, *a, **k)
        if _an[0] and not breite and (len(farbe) < 4 or farbe[3] > 200):
            rr = pygame.Rect(r)
            _liste.append((len(_liste), "F", id(ziel), (rr.left, rr.top, rr.right, rr.bottom), "", None))
        return erg

    grafik.text_zeigen = text_zeigen
    pygame.draw.rect = rect
    # Module, die text_zeigen schon direkt importiert haben, bekommen die neue Fassung auch
    import sys
    for m in list(sys.modules.values()):
        if getattr(m, "text_zeigen", None) is alt_text:
            m.text_zeigen = text_zeigen
    _an[0] = True


def neu():
    _liste.clear()


def pruefen(name):
    texte = [e for e in _liste if e[1] == "T"]
    flaechen = [e for e in _liste if e[1] == "F"]
    gesehen = []
    for rang, _, ziel, (x0, y0, x1, y1), s, (W, H) in texte:
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        spaeter = [f for f in flaechen if f[0] > rang and f[2] == ziel]
        if any(f[3][0] <= mx <= f[3][2] and f[3][1] <= my <= f[3][3] for f in spaeter):
            continue                                       # verdeckt
        kurz = s[:60]
        if x0 < -2 or y0 < -2 or x1 > W + 2 or y1 > H + 2:
            _probleme.setdefault(("aus dem Bild", name, kurz), (name, f"{(x0, y0, x1, y1)} bei {W}×{H}"))
        tf = max(1, (x1 - x0) * (y1 - y0))
        felder = [f for f in flaechen if f[0] < rang and f[2] == ziel and f[3][0] <= mx <= f[3][2] and f[3][1] <= my <= f[3][3]
                  and (f[3][2] - f[3][0]) * (f[3][3] - f[3][1]) < W * H * 0.6
                  and (f[3][2] - f[3][0]) * (f[3][3] - f[3][1]) >= tf * 0.5 and (f[3][3] - f[3][1]) >= (y1 - y0) * 0.6]
        if felder:
            f = max(felder)[3]
            raus = max(f[0] - x0, x1 - f[2])                # pygame-Rechtecke enthalten die volle Zeilenhöhe – nur seitlich
            if raus > 3:
                _probleme.setdefault(("ragt aus dem Feld", name, kurz), (name, f"{raus} px · Feld {f}"))
        gesehen.append((rang, ziel, (x0, y0, x1, y1), s))
    for i, (ra, za, a, sa) in enumerate(gesehen):
        for rb, zb, b, sb in gesehen[i + 1:]:
            if za != zb or (sa == sb and abs(a[0] - b[0]) < 4 and abs(a[1] - b[1]) < 4):
                continue
            w = min(a[2], b[2]) - max(a[0], b[0])
            # pygame-Textflächen haben oben/unten Luft (Zeilenhöhe) – erst ab 25 % Überdeckung der Höhe zählt es
            h = min(a[3], b[3]) - max(a[1], b[1]) - 0.25 * min(a[3] - a[1], b[3] - b[1])
            if w > 2 and h > 1:
                ux0, uy0, ux1, uy1 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
                if any(ra < f[0] < rb and f[2] == za and f[3][0] <= ux0 and f[3][1] <= uy0 and f[3][2] >= ux1 and f[3][3] >= uy1
                       for f in flaechen):
                    continue
                _probleme.setdefault(("Text über Text", name, sa[:40] + "  ✕  " + sb[:40]), (name, f"{w}×{h:.0f} px"))


def bericht(datei=None):
    liste = sorted([[k[0], k[1], k[2], v[1]] for k, v in _probleme.items()], key=lambda p: (p[1], p[0], p[2]))
    if datei:
        with open(datei, "w", encoding="utf-8") as f:
            json.dump(liste, f, ensure_ascii=False, indent=1)
    return liste
