#!/bin/bash
# Code-Prüfung: Python ohne Tippfehler/unbenutzte Namen, Shell-Skripte ohne Syntaxfehler.
set -e
cd "$(dirname "$0")/.."
# tests/gemeinsam2_test.py ist der unveränderte Bibliotheks-Test aus ZynSimple – er wird nicht hier, sondern mit
# tests/gemeinsam2_lauf.py geprüft (die Ersatzkopie zyngemeinsam_ersatz/ ebenso).
python3 -m pyflakes *.py lieder $(ls tests/*.py | grep -v gemeinsam2_test.py)
for f in bard-hero *.sh; do bash -n "$f"; done
echo "Code-Prüfung: alles sauber"
