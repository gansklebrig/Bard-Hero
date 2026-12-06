#!/usr/bin/env python3
"""Den Bibliotheks-Test gemeinsam2_test.py (unverändert aus gansklebrig/zynsimple:tests) gegen die Ersatzkopie
laufen lassen, die Bard Hero mitbringt (zyngemeinsam_ersatz/zyngemeinsam).

Der Test erwartet den Aufbau des ZynSimple-Repos (<wurzel>/gemeinsam/zyngemeinsam, <wurzel>/tests). Der baut sich hier
in einem Testordner nach. Abschnitt 11 prüft das DJ-Pult von ZynSimple (dj/…) – den gibt es in Bard Hero nicht, er
wird darum weggelassen; alles andere läuft genau so wie in ZynSimple.

Aufruf:  python3 tests/gemeinsam2_lauf.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
SPIEL = os.path.dirname(HIER)
ERSATZ = os.path.join(SPIEL, "zyngemeinsam_ersatz", "zyngemeinsam")

wurzel = tempfile.mkdtemp(prefix="bh-zg2-")
os.makedirs(os.path.join(wurzel, "gemeinsam"))
os.makedirs(os.path.join(wurzel, "tests"))
shutil.copytree(ERSATZ, os.path.join(wurzel, "gemeinsam", "zyngemeinsam"),
                ignore=shutil.ignore_patterns("__pycache__"))
with open(os.path.join(HIER, "gemeinsam2_test.py"), encoding="utf-8") as f:
    text = f.read()
marke = "# 11) DJ-Pult"
if marke in text:
    vorne = text[:text.index(marke)]
    vorne = vorne[:vorne.rstrip().rfind("\n# ----")]          # die Trennlinie davor gehört zum Abschnitt
    text = vorne + "\n\nshutil.rmtree(T, ignore_errors=True)\n" \
        "print(\"zyngemeinsam-2-Test (Ersatzkopie in Bard Hero, ohne DJ-Pult): \" + " \
        "(\"alles in Ordnung\" if not fehler else f\"{fehler} FEHLER\"))\nsys.exit(1 if fehler else 0)\n"
ziel = os.path.join(wurzel, "tests", "gemeinsam2_test.py")
with open(ziel, "w", encoding="utf-8") as f:
    f.write(text)
with open(os.path.join(ERSATZ, "VERSION"), encoding="utf-8") as f:
    print("Ersatzkopie zyngemeinsam", f.read().strip())
r = subprocess.call([sys.executable, ziel])
shutil.rmtree(wurzel, ignore_errors=True)
sys.exit(r)
