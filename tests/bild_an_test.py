#!/usr/bin/env python3
"""Bild bleibt für immer an: nichts in Bard Hero schaltet das Bild ab.

Wunsch (6.12.2026): „Das Ruhebild soll niemals verschwinden.“ Geprüft wird:
  1. spiel-sitzung.sh schaltet Bildschirmschoner und DPMS aus (`xset s off -dpms s noblank`) und das Hintergrundlicht an,
     bevor das Spiel startet.
  2. Kein Programmteil schaltet das Bild selbst ab (kein „dpms force off“, kein „xset s on“, kein bl_power=1 …) und es
     gibt keine Einstellung, die das Bild nach einer Zeit abdunkelt oder ausschaltet.
Aufruf (im Repo): python3 tests/bild_an_test.py   → Rückgabe 1, wenn etwas schiefging"""
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fehler = 0


def pruef(text, ok, info=""):
    global fehler
    print(("ok   " if ok else "FEHLER ") + text + ("" if ok else f"  ({info})"))
    fehler += 0 if ok else 1


s = open(os.path.join(REPO, "spiel-sitzung.sh"), encoding="utf-8").read()
pruef("spiel-sitzung.sh setzt „xset s off -dpms s noblank“", "xset s off -dpms s noblank" in s)
pruef("spiel-sitzung.sh schaltet das Hintergrundlicht an", 'echo 0 > "$b"' in s and "bl_power" in s)
pruef("xset kommt vor dem Start des Spiels", s.find("xset s off") < s.find("bardhero.py"))

VERBOTEN = [r"dpms\s+force\s+(off|standby|suspend)", r"xset\s+s\s+on\b", r"xset\s+s\s+blank", r"xset\s+s\s+[1-9]",
            r"xset\s+\+dpms", r"echo\s+1\s*>\s*\S*bl_power", r"powersave_control\.sh\s+on", r"consoleblank=[1-9]",
            r"IdleAction=(?!ignore)", r"vcgencmd\s+display_power\s+0", r"DPMS"]
funde = []
for wurzel, ordner, dateien in os.walk(REPO):
    ordner[:] = [o for o in ordner if o not in (".git", "tests", "lieder")]
    for n in dateien:
        if not n.endswith((".py", ".sh", ".service")) and n != "bard-hero":
            continue
        p = os.path.join(wurzel, n)
        for i, z in enumerate(open(p, encoding="utf-8", errors="ignore").read().splitlines(), 1):
            if any(re.search(v, z.split("#", 1)[0]) for v in VERBOTEN):
                funde.append(f"{os.path.relpath(p, REPO)}:{i}: {z.strip()[:90]}")
pruef("kein Programmteil schaltet das Bild ab", not funde, "; ".join(funde[:5]))

quelle = "".join(open(os.path.join(REPO, n), encoding="utf-8").read() for n in os.listdir(REPO) if n.endswith(".py"))
schluessel = set(re.findall(r'"([a-z_]*(?:dunkel|bild_aus|schwarz|abschalt|standby|schlaf|ruhebild)[a-z_]*)"', quelle))
pruef("keine Einstellung, die das Bild nach einer Zeit abdunkelt oder ausschaltet", not schluessel, schluessel)

print("Bild-an-Test: alles in Ordnung" if not fehler else f"{fehler} Fehler")
sys.exit(1 if fehler else 0)
