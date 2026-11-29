"""Auftritts-Modus und Dauertest (gemeinsame Marken aller Zynthian-Programme, siehe ANLEITUNG):
im Dauertest öffnen sich System, Einstellungen und Updates nicht, BACK lang beendet ihn;
im Auftritts-Modus gibt es keine Updates und im Titelmenü den Eintrag zum Ausschalten."""
import os
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
SPIEL = os.path.dirname(HIER)
tmp = tempfile.mkdtemp()
os.environ.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", BH_TON="sdl", BH_KEINE_TASTEN="1", BH_KEIN_UPDATE="1",
                  BH_DATEN=os.path.join(tmp, "daten"), ZS_DT_MARKE=os.path.join(tmp, "marke"),
                  ZS_DT_STOPP=os.path.join(tmp, "stopp"), ZS_AUFTRITT=os.path.join(tmp, "auftritt"))
sys.path[:0] = [SPIEL, os.path.join(SPIEL, "lieder")]
import bardhero as bh  # noqa: E402

fehler = 0


def pruef(text, ok):
    global fehler
    print(("ok   " if ok else "FEHLER ") + text)
    fehler += 0 if ok else 1


app = bh.App()
import pygame  # noqa: E402
import time  # noqa: E402
app.uhr = pygame.time.Clock()
app.start_render_ab = time.monotonic() + 3600
app.wechsel(bh.Titel(app))
titel = app.szene
pruef("ohne Marken: kein Auftritts-Eintrag", "auftritt" not in [e[0] for e in titel.m.e])
app.wechsel(bh.System(app, titel))
pruef("System-Menü offen", isinstance(app.szene, bh.System))
app.wechsel(titel, neu=False)

# ---- Dauertest ----
open(os.environ["ZS_DT_MARKE"], "w").close()
pruef("Dauertest erkannt", bh.dauertest_laeuft())
for klasse, bau in ((bh.System, lambda: bh.System(app, titel)), (bh.Einstellungen, lambda: bh.Einstellungen(app)),
                    (bh.Updates, lambda: bh.Updates(app, titel))):
    app.wechsel(bau())
    pruef(f"Dauertest: {klasse.__name__} öffnet sich nicht", app.szene is titel)
app.beenden("aus")
pruef("Dauertest: Ausschalten wird übergangen", app.laeuft and app.ziel is None)
app.eingaben.q.append(("taste", "zyn", "BACK_LANG", 0.0, 1))
app.schritt(0.02)
pruef("Dauertest: BACK lang legt die Stopp-Datei an, kein System-Menü",
      os.path.exists(os.environ["ZS_DT_STOPP"]) and app.szene is titel)
os.remove(os.environ["ZS_DT_MARKE"])
pruef("ohne Marke: kein Dauertest", not bh.dauertest_laeuft())

# ---- Auftritts-Modus ----
open(os.environ["ZS_AUFTRITT"], "w").close()
app.update_info = {"verfuegbar": True, "neueste": "9.9"}
pruef("Auftritt: kein Update-Hinweis", app.update_hinweis() is None)
app.wechsel(bh.Updates(app, titel))
pruef("Auftritt: Updates öffnen sich nicht", app.szene is titel)
titel.betreten()
schluessel = [e[0] for e in titel.m.e]
titel.m.wahl = len(schluessel) - 2
pruef("Auftritt: Eintrag im Titelmenü (vor „Zum Mischpult“)", titel.m.key == "auftritt")
titel.waehlen()
pruef("Eintrag schaltet den Auftritts-Modus aus", not bh.auftritt_an())
pruef("danach wieder Update-Hinweis", app.update_hinweis() is not None)

print("Modus-Test: alles in Ordnung" if not fehler else f"{fehler} Fehler")
os._exit(1 if fehler else 0)
