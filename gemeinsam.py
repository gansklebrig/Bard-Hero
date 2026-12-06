# -*- coding: utf-8 -*-
"""
Bard Hero – die gemeinsame Bibliothek aller Zynthian-Apps (zyngemeinsam, API 2) sicher laden.

Zwei Kandidaten: die installierte Bibliothek (/usr/local/lib/zyngemeinsam, kommt mit ZynSimple und aktualisiert sich
vor den Apps) und die Ersatzkopie, die Bard Hero mitbringt (zyngemeinsam_ersatz/zyngemeinsam). zg_laden wählt die
neuere, die mindestens API 2 kann – ohne vorher etwas auszuführen.

    import gemeinsam
    zg = gemeinsam.zg                  # Modul zyngemeinsam oder None
    if zg is None: …                   # Rückfall: der bisherige, eigene Weg von Bard Hero

Rückfall (zg = None), wenn:
  • keine der beiden Fassungen da ist oder keine API 2 kann
  • die Umgebung BH_OHNE_ZYNGEMEINSAM gesetzt ist (Tests: eigener Weg erzwingen)
Für Tests: BH_ZG_ERSATZ (anderer Ersatz-Ordner, z. B. einer, den es nicht gibt), ZG_ZIEL (installierte Bibliothek).
"""
import importlib.util
import os

HIER = os.path.dirname(os.path.abspath(__file__))
ERSATZ = os.environ.get("BH_ZG_ERSATZ") or os.path.join(HIER, "zyngemeinsam_ersatz")
INSTALLIERT = os.environ.get("ZG_ZIEL", "/usr/local/lib/zyngemeinsam")
MINDEST_API = 2


def _zg_laden(mindest_api):
    for p in (os.path.join(INSTALLIERT, "zyngemeinsam", "zg_laden.py"), os.path.join(ERSATZ, "zyngemeinsam", "zg_laden.py")):
        if not os.path.isfile(p):
            continue
        try:
            spec = importlib.util.spec_from_file_location("zg_laden", p)
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            return m.laden(mindest_api, ERSATZ)
        except Exception:
            continue
    return None


zg = None if os.environ.get("BH_OHNE_ZYNGEMEINSAM") else _zg_laden(MINDEST_API)


def wurzel():
    """Ordner, der das Paket zyngemeinsam enthält (für PYTHONPATH von Hilfsprozessen) – oder None."""
    if zg is None:
        return None
    return os.path.dirname(os.path.dirname(os.path.abspath(zg.__file__)))


def version():
    if zg is None:
        return ""
    try:
        return zg.version()
    except Exception:
        return "?"


def herkunft():
    """„installiert 10.89“ / „Ersatzkopie 10.89“ / „eigener Weg“ – für Menü und Protokoll."""
    w = wurzel()
    if w is None:
        return "eigener Weg (ohne Bibliothek)"
    art = "Ersatzkopie" if os.path.realpath(w) == os.path.realpath(ERSATZ) else "installiert"
    return f"{art} {version()}"
