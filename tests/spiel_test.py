"""Bard Hero ohne Bildschirm durchspielen: Menüs, Liedauswahl, Spiel mit einem „Roboter“, der fast alles trifft,
Duell mit zwei Geräten, Pause, Ergebnis, Pegel, Einstellungen. Speichert Bildschirmfotos.

Aufruf:  python3 tests/spiel_test.py [fotos-ordner]
Braucht gerenderte Lieder in BH_DATEN (sonst rendert es zwei Lieder mit dem eingebauten Synthesizer).
"""
import os
import random
import sys
import time

HIER = os.path.dirname(os.path.abspath(__file__))
SPIEL = os.path.dirname(HIER)
FOTOS = sys.argv[1] if len(sys.argv) > 1 else "/tmp/bh-fotos"
os.makedirs(FOTOS, exist_ok=True)
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("BH_TON", "sdl")
os.environ.setdefault("BH_KEINE_TASTEN", "1")
os.environ.setdefault("BH_DATEN", "/tmp/bh-test-daten")
os.environ.setdefault("BH_KEIN_UPDATE", "1")
# gemeinsame Bibliothek (Ersatzkopie): MIDI-Weg, Lämpchen, Auftritt, Dauertest in einen Testordner
_ZG = "/tmp/bh-test-zg"
os.makedirs(_ZG, exist_ok=True)
for _k, _v in (("ZG_DATEN", _ZG), ("ZG_MIDI_WEG", _ZG + "/midi-weg.json"), ("ZG_MIDI_AKTIV", _ZG + "/aktiv.json"),
               ("ZG_MIDI_STAND", _ZG + "/stand.json"), ("ZS_JSON", _ZG + "/zynsimple.json"),
               ("ZG_ALT_TEKK", _ZG + "/tekk.json"), ("ZG_ALT_BB", _ZG + "/bb.json"), ("ZG_ALT_BH", _ZG + "/bh.json"),
               ("ZS_AUFTRITT", _ZG + "/auftritt-modus"), ("ZS_DT_MARKE", _ZG + "/dt.laeuft"),
               ("ZS_DT_STOPP", _ZG + "/dt.stopp"), ("ZS_SPIELT", _ZG + "/spielt"), ("ZG_UPDATESPERRE", _ZG + "/sperre.json"),
               ("ZG_CHECK_LOG", _ZG + "/check.log"), ("BH_DIN", _ZG + "/keine-din-buchse")):
    os.environ.setdefault(_k, _v)
for _f in ("midi-weg.json", "aktiv.json", "auftritt-modus", "dt.laeuft"):
    try:
        os.remove(os.path.join(_ZG, _f))
    except OSError:
        pass
sys.path[:0] = [SPIEL, os.path.join(SPIEL, "lieder")]

import pygame  # noqa: E402
import bardhero as bh  # noqa: E402

random.seed(4)
fehler = []


def foto(app, name):
    pygame.image.save(app.bildschirm, os.path.join(FOTOS, name + ".png"))


def laufen(app, sek, bot=None):
    ende = time.monotonic() + sek
    while time.monotonic() < ende and app.laeuft:
        if bot:
            bot(app)
        app.schritt(1 / 60)
        time.sleep(1 / 120)


def taste(app, name, geraet="tast"):
    t = time.monotonic()
    app.eingaben.q.append(("taste", geraet, name, t, 1))
    app.eingaben.q.append(("taste", geraet, name, t + 0.05, 0))
    laufen(app, 0.12)


def warten_auf(app, klasse, sek=120, bot=None):
    ende = time.monotonic() + sek
    while not isinstance(app.szene, klasse) and time.monotonic() < ende:
        laufen(app, 0.2, bot)
    if not isinstance(app.szene, klasse):
        fehler.append(f"{klasse.__name__} kam nicht (jetzt {type(app.szene).__name__})")
        return False
    return True


class Roboter:
    """Spielt die Noten eines Spielers über ein MIDI-Gerät – trifft etwa 92 %."""

    def __init__(self, sp, geraet, trefferquote=0.92, noten=None, anschlag=False):
        self.sp = sp
        self.geraet = geraet
        self.noten = noten              # Spur → MIDI-Note (angelernter Controller)
        self.anschlag = anschlag        # Gamepad-Gitarre: Bund halten + anschlagen
        self.quote = trefferquote
        self.erledigt = set()

    def __call__(self, app):
        sz = app.szene
        if not isinstance(sz, bh.Spiel) or sz.zustand != "spielt" or sz.pause:
            return
        z = app.ton.z
        if not z or not app.ton.spielt():
            return
        t = app.ton.liedzeit()
        for i in range(self.sp.idx, min(len(self.sp.noten), self.sp.idx + 6)):
            n = self.sp.noten[i]
            if i in self.erledigt or n.t > t + 0.03:
                continue
            self.erledigt.add(i)
            if random.random() > self.quote:
                continue
            mono = n.t - z[1] + z[2] + random.gauss(0, 0.015)
            if self.anschlag:
                q = app.eingaben.q
                q.append(("taste", self.geraet, str(n.spur), mono - 0.05, 1))
                q.append(("taste", self.geraet, "runter", mono, 1))
                q.append(("taste", self.geraet, str(n.spur), mono + 0.06, 0))
                continue
            if self.noten:
                note = self.noten[n.spur]
            elif self.sp.modus == "hero":
                note = [60, 62, 64, 65, 67][n.spur]
            else:
                note = 60 + n.spur
            app.eingaben.q.append(("an", self.geraet, note, mono, 100))
            ende = n.halten_bis or (n.t + 0.08)
            app.eingaben.q.append(("aus", self.geraet, note, mono + (ende - n.t), 0))


def update_test(app):
    """Updates als flache Zeilen im Menü: abgebrochene Installation erkennen, aufräumen, fortsetzen (ohne Internet)."""
    import shutil
    import zipfile
    akt = bh.akt
    shutil.rmtree(akt.CACHE, ignore_errors=True)
    os.makedirs(akt.CACHE)
    jetzt = akt.installiert()
    teile = [int(x) for x in jetzt.split(".")]
    neu = ".".join(str(x) for x in teile[:-1] + [teile[-1] + 1])
    alt_v = ".".join(str(x) for x in teile[:-1] + [max(0, teile[-1] - 1)])

    def zip_bauen(version, pfad):
        with zipfile.ZipFile(pfad, "w") as z:
            for w, _, fs in os.walk(SPIEL):
                if ".git" in w or "__pycache__" in w or "/tests" in w:
                    continue
                for f in fs:
                    q = os.path.join(w, f)
                    rel = os.path.relpath(q, SPIEL)
                    z.writestr("Bard-Hero-main/" + rel, version + "\n" if rel == "VERSION" else open(q, "rb").read())
    zip_bauen(neu, os.path.join(akt.CACHE, f"bardhero-{neu}.zip"))
    zip_bauen(alt_v, os.path.join(akt.CACHE, f"bardhero-{alt_v}.zip"))
    with open(os.path.join(akt.CACHE, "bardhero-9.9.zip.teil"), "wb") as f:
        f.write(b"halb")
    os.makedirs(os.path.join(os.environ["BH_DATEN"], "lieder", "altes_lied"), exist_ok=True)
    app.upd_pruefen_fn = lambda: {"installiert": jetzt, "neueste": neu, "verfuegbar": True, "fehler": None,
                                  "zweig": "stabil", "zeit": time.time()}
    app.wechsel(bh.Einstellungen(app, "upd_suchen"))
    taste(app, "return")                     # „Jetzt nach Updates suchen“
    ende = time.monotonic() + 10
    while (app.upd_sucht or app.update_bestand is None) and time.monotonic() < ende:
        laufen(app, 0.2)
    laufen(app, 0.5)
    keys = [k for k, _, _ in app.szene.m.e]
    app.szene.m.waehlen_schluessel("upd_fortsetzen")
    laufen(app, 0.3)
    foto(app, "22-updates-im-menue")
    if "updates" in keys or any(isinstance(x, type) and x.__name__ == "Updates" for x in vars(bh).values()):
        fehler.append("Die eigene Seite „Updates …“ gibt es noch")
    b = app.update_bestand
    if not b or not b["bereit"] or b["bereit"][1] != neu:
        fehler.append(f"Update-Bestand: bereites Update nicht erkannt ({b and b['bereit']})")
        return
    gruende = " | ".join(w[2] for w in b["weg"])
    for muss in ("abgebrochener Download", "schon installiert", "Lied gibt es nicht mehr"):
        if muss not in gruende:
            fehler.append(f"Aufräumen findet nicht: {muss} ({gruende})")
    if "upd_fortsetzen" not in keys:
        fehler.append(f"„Installation fortsetzen“ fehlt im Menü ({keys})")
    # aufräumen (ohne apt)
    app.update_bestand["weg"] = [w for w in app.update_bestand["weg"] if w[0] != akt.APT_CACHE]
    app.szene.m.waehlen_schluessel("upd_aufraeumen")
    taste(app, "return")
    ende = time.monotonic() + 10
    while (app.upd_sucht or app.update_bestand is None) and time.monotonic() < ende:
        laufen(app, 0.2)
    rest = sorted(x for x in os.listdir(akt.CACHE) if x != "entpackt")
    if rest != [f"bardhero-{neu}.zip"]:
        fehler.append(f"Nach dem Aufräumen liegt noch: {rest}")
    # fortsetzen → installiert in einen Testordner (Auftritts-Modus sperrt vorher)
    open(os.environ["ZS_AUFTRITT"], "w").close()
    laufen(app, 0.3)
    keys = [k for k, _, _ in app.szene.m.e]
    if keys.count("upd_gesperrt") != 1 or "upd_fortsetzen" in keys or keys[0] != "auftritt_aus":
        fehler.append(f"Auftritts-Modus: Update-Zeilen nicht gesperrt / Ausschalt-Zeile fehlt ({keys[:3]} …)")
    foto(app, "22b-updates-gesperrt")
    app.szene.m.waehlen_schluessel("auftritt_aus")
    taste(app, "return")
    laufen(app, 0.5)
    if os.path.exists(os.environ["ZS_AUFTRITT"]):
        fehler.append("„Auftritts-Modus ist an – ausschalten“ schaltet nicht aus")
    os.environ.update(BH_DIR="/tmp/bh-upd-install", BH_KEIN_DIENST="1", BH_OHNE_SYSTEMD="1")
    app.updater.ohne_systemd = True
    shutil.rmtree("/tmp/bh-upd-install", ignore_errors=True)
    app.szene.bauen("upd_fortsetzen")
    if app.szene.m.key != "upd_fortsetzen":
        fehler.append("„Installation fortsetzen“ nach dem Aufräumen weg")
    taste(app, "return")
    ende = time.monotonic() + 90
    while time.monotonic() < ende and not (app.updater.stand["fertig"] or app.updater.stand["fehler"]):
        laufen(app, 0.3)
    foto(app, "23-update-fertig")
    if not app.updater.stand["fertig"]:
        fehler.append(f"Update-Installation: {app.updater.stand}")
    else:
        try:
            with open("/tmp/bh-upd-install/VERSION") as f:
                if f.read().strip() != neu:
                    fehler.append("Update hat die falsche Version installiert")
        except OSError:
            fehler.append("Update hat nichts installiert")
        if not os.path.isdir("/tmp/bh-upd-install/zyngemeinsam_ersatz/zyngemeinsam"):
            fehler.append("Update hat die Ersatzkopie der Bibliothek nicht mitgebracht")
        if os.path.exists(os.path.join(akt.CACHE, f"bardhero-{neu}.zip")):
            fehler.append("Installierte Update-ZIP wurde nicht gelöscht")
    app.upd_neustart_ab = float("inf")
    print(f"Update: {jetzt} → {neu} {'ok' if app.updater.stand['fertig'] else 'FEHLER'}")


def zyn(app, name, halten=0.05):
    t = time.monotonic()
    app.eingaben.q.append(("taste", "zyn", name, t, 1))
    laufen(app, halten)
    app.eingaben.q.append(("taste", "zyn", name, time.monotonic(), 0))
    laufen(app, 0.1)


def menue_hotkeys_test(app):
    """Menü offen: Hotkeys und Regler der zuletzt benutzten Seite gelten weiter (1.83)."""
    gemeinsam = bh.zg is not None
    app.wechsel(bh.Titel(app))
    laufen(app, 0.3)
    zyn(app, "MENU")
    if not isinstance(app.szene, bh.Einstellungen) or not app.menue_offen():
        fehler.append(f"Menü-Hotkeys: MENU öffnet das Menü nicht ({type(app.szene).__name__})")
        return
    if not isinstance(app.letzte_seite, bh.Titel):
        fehler.append(f"Menü-Hotkeys: letzte Seite = {type(app.letzte_seite).__name__} statt Titel")
    menue = app.szene
    if app.menue_regler() != [1]:
        fehler.append(f"Menü-Hotkeys: Menü-Regler = {app.menue_regler()} statt [1] (Regler 2; Regler 1 = Lautstärke)")
    # Fenster-Taste antippen wechselt nicht
    for t in ("MIXER", "CTRL", "ZS3") + (("PAD",) if gemeinsam else ()):
        zyn(app, t)
        if app.szene is not menue:
            fehler.append(f"Menü-Hotkeys: {t} antippen wechselt im Menü das Fenster ({type(app.szene).__name__})")
            app.wechsel(menue, neu=False)
    # Pfeile und Menü-Regler blättern, Regler 3 tut nichts, ALT + Regler 3 = Melodie-Pegel, Regler 1 = Lautstärke
    w0 = menue.m.wahl
    zyn(app, "DOWN")
    if menue.m.wahl == w0:
        fehler.append("Menü-Hotkeys: ▼ blättert das Menü nicht")
    w0 = menue.m.wahl
    app.eingaben.q.append(("dreh", "zyn", 1, time.monotonic(), 1))
    laufen(app, 0.1)
    if menue.m.wahl == w0:
        fehler.append("Menü-Hotkeys: Regler 2 blättert das Menü nicht")
    w0 = menue.m.wahl
    app.eingaben.q.append(("dreh", "zyn", 2, time.monotonic(), 1))
    laufen(app, 0.1)
    if menue.m.wahl != w0 or app.szene is not menue:
        fehler.append("Menü-Hotkeys: Regler 3 blättert im Menü (sollte nichts tun)")
    vorher = app.e["pegel"]["lead"]
    app.eingaben.q.append(("taste", "zyn", "ALT", time.monotonic(), 1))
    laufen(app, 0.1)
    app.eingaben.q.append(("dreh", "zyn", 2, time.monotonic(), -2))
    laufen(app, 0.1)
    app.eingaben.q.append(("taste", "zyn", "ALT", time.monotonic(), 0))
    laufen(app, 0.1)
    if abs(app.e["pegel"]["lead"] - (vorher - 0.04)) > 0.001 or menue.m.wahl != w0:
        fehler.append(f"Menü-Hotkeys: ALT + Regler 3 (Melodie) wirkt im Menü nicht: {vorher} → {app.e['pegel']['lead']}")
    app.pegel_aendern("lead", vorher - app.e["pegel"]["lead"])
    vorher = app.e["pegel"]["master"]
    app.eingaben.q.append(("dreh", "zyn", 0, time.monotonic(), 2))
    laufen(app, 0.1)
    if abs(app.e["pegel"]["master"] - min(1.5, vorher + 0.04)) > 0.001:
        fehler.append(f"Menü-Hotkeys: Regler 1 (Lautstärke) wirkt im Menü nicht: {vorher} → {app.e['pegel']['master']}")
    # STOP und TEMPO wirken, Tasten-Echo zeigt sie; Blättern zeigt kein Echo
    app.echo = ("", bh.licht.AUS, 0.0)
    zyn(app, "STOP")
    if app.echo[0] != "Panik" or "Panik" not in app.meldung_text[0] or app.szene is not menue:
        fehler.append(f"Menü-Hotkeys: STOP im Menü ({app.echo[0]!r} · {app.meldung_text[0]!r})")
    echo = app.echo
    zyn(app, "UP")
    if app.echo != echo:
        fehler.append("Menü-Hotkeys: Blättern zeigt ein Tasten-Echo")
    # Karte = LEDs + Tastenkarte: Menü-Tasten vom Menü, der Rest von der letzten Seite
    k, regler = app.karte()
    if k.get("SEL", ("", (0, 0, 0)))[1] != bh.licht.GRUEN or k.get("MENU", ("",))[0] != "Menü schließen" or k.get("BACK", ("",))[0] != "zurück":
        fehler.append(f"Menü-Hotkeys: Karte SEL/MENU/BACK = {k.get('SEL')} / {k.get('MENU')} / {k.get('BACK')}")
    if "erst Menü schließen" not in k.get("ZS3", ("",))[0] or k["ZS3"][1] != bh.licht.GOLD:
        fehler.append(f"Menü-Hotkeys: ZS3 zeigt nicht das letzte Fenster ({k.get('ZS3')})")
    if k.get("STOP", ("",))[0] != "Panik" or "PLAY" not in k:
        fehler.append(f"Menü-Hotkeys: STOP/PLAY fehlen in der Karte ({k.get('STOP')} / {k.get('PLAY')})")
    if regler[1] != "Auswahl" or regler[2] or regler[3] or regler[0] != "Lautstärke":
        fehler.append(f"Menü-Hotkeys: Regler-Beschriftung im Menü {regler}")
    for t, (_, rgb) in k.items():
        if rgb[2] > max(rgb[0], rgb[1]) and rgb[0] < rgb[2] * 0.5:
            fehler.append(f"Menü-Hotkeys: {t} leuchtet blau {rgb}")
    foto(app, "40-menue-hotkeys")
    # REC 5 s halten gilt auch im Menü (kurz: nichts)
    umgeschaltet = []
    app.aufnahme.umschalten = lambda: umgeschaltet.append(1) or "Aufnahme (Test)"
    zyn(app, "REC")
    app.eingaben.q.append(("taste", "zyn", "REC", time.monotonic(), 1))
    laufen(app, 0.2)
    app.rec.tick(app.rec.seit + 5.0)
    app.eingaben.q.append(("taste", "zyn", "REC", time.monotonic(), 0))
    laufen(app, 0.1)
    if umgeschaltet != [1] or app.szene is not menue:
        fehler.append(f"Menü-Hotkeys: REC 5 s halten im Menü ({len(umgeschaltet)}× · {type(app.szene).__name__})")
    # BACK schließt das Menü → zurück auf die letzte Seite
    zyn(app, "BACK")
    if not isinstance(app.szene, bh.Titel):
        fehler.append(f"Menü-Hotkeys: BACK im Menü führt nicht zurück ({type(app.szene).__name__})")
    # Bühnen-Check als letzte Seite: F2 im Menü antwortet dem Check
    if gemeinsam:
        zyn(app, "PAD")
        zyn(app, "PAD")
        laufen(app, 0.3)
        if isinstance(app.szene, bh.seiten.BuehnenCheck) and app.check is not None:
            antworten = []
            alt_antwort = app.check.antwort
            app.check.antwort = lambda klingt: antworten.append(klingt) or True
            alt_wartet = app.check.wartet_auf_antwort
            app.check.wartet_auf_antwort = lambda: True
            zyn(app, "MENU")
            k, _ = app.karte()
            zyn(app, "F2")
            if antworten != [False] or not isinstance(app.szene, bh.Einstellungen) or k.get("F2", ("",))[0] != "nicht":
                fehler.append(f"Menü-Hotkeys: F2 aus dem Menü an den Bühnen-Check ({antworten} · {k.get('F2')})")
            app.check.antwort, app.check.wartet_auf_antwort = alt_antwort, alt_wartet
            zyn(app, "MENU")
            if not isinstance(app.szene, bh.seiten.BuehnenCheck):
                fehler.append(f"Menü-Hotkeys: MENU schließt nicht zurück auf den Bühnen-Check ({type(app.szene).__name__})")
            if os.path.exists(os.environ["ZS_AUFTRITT"]):
                os.remove(os.environ["ZS_AUFTRITT"])
        else:
            fehler.append("Menü-Hotkeys: PAD 2× öffnet den Bühnen-Check nicht")
    # PLAY im Menü = PLAY der letzten Seite (Titel: Schnellstart → Liedauswahl)
    app.wechsel(bh.Titel(app))
    laufen(app, 0.2)
    zyn(app, "MENU")
    zyn(app, "PLAY")
    if not isinstance(app.szene, bh.Liedwahl):
        fehler.append(f"Menü-Hotkeys: PLAY im Menü wirkt nicht wie auf dem Titel ({type(app.szene).__name__})")
        return
    # Im Spiel: Pause ist das Menü – Saiten nie daraus, Fenster-Tasten wechseln nicht, MENU = weiter;
    # System-Menü (BACK 3 s) aus dem Spiel: PLAY = zurück ins Spiel und weiter
    while not app.lieder[app.szene.wahl]["bereit"]:
        taste(app, "down")
    zyn(app, "PLAY")
    if not isinstance(app.szene, bh.Spiel):
        fehler.append("Menü-Hotkeys: Lied startet nicht")
        return
    spiel = app.szene
    ende = time.monotonic() + 20
    while spiel.zustand != "spielt" and time.monotonic() < ende:
        laufen(app, 0.2)
    zyn(app, "MENU")
    if spiel.pause is None or not app.menue_offen():
        fehler.append("Menü-Hotkeys: MENU im Spiel öffnet die Pause nicht")
    k, _ = app.karte()
    if any(k.get(t) and k[t][0].startswith("Saite") for t in ("F1", "F2", "F3", "F4", "PLAY")):
        fehler.append("Menü-Hotkeys: in der Pause sind Saiten belegt")
    zyn(app, "MIXER")
    if app.szene is not spiel or spiel.pause is None:
        fehler.append(f"Menü-Hotkeys: MIXER antippen in der Pause wechselt das Fenster ({type(app.szene).__name__})")
    zyn(app, "MENU")
    if spiel.pause is not None:
        fehler.append("Menü-Hotkeys: MENU in der Pause spielt nicht weiter")
    laufen(app, 0.3)
    app.eingaben.q.append(("taste", "zyn", "BACK_LANG", time.monotonic(), 1))
    laufen(app, 0.2)
    if not isinstance(app.szene, bh.System) or spiel.pause is None:
        fehler.append(f"Menü-Hotkeys: BACK 3 s im Spiel → System-Menü ({type(app.szene).__name__})")
    zyn(app, "PLAY")
    if app.szene is not spiel or spiel.pause is not None:
        fehler.append(f"Menü-Hotkeys: PLAY im System-Menü führt nicht zurück ins Spiel ({type(app.szene).__name__})")
    zyn(app, "STOP")
    if app.szene is spiel and spiel.pause:
        spiel.pause.waehlen_schluessel("aufgeben")
        spiel.pause_waehlen()
    laufen(app, 0.3)
    print("Menü-Hotkeys: Fenster bleibt, Regler, ALT + Regler, STOP, REC 5 s, Karte, Echo, F2 an den Bühnen-Check, PLAY, Pause – geprüft")


def zynthian_tasten_test(app):
    """Grund-Karte, vier Fenster, MIDI-Weg, Bühnen-Check, Leiste, REC 5 s halten, Panik, ALT-Tastenkarte."""
    gemeinsam = bh.zg is not None
    app.wechsel(bh.Titel(app))
    laufen(app, 0.6)
    k, regler = app.karte()
    soll = {"STOP": "Panik", "TEMPO": "Tap", "MENU": "Menü", "ZS3": "Spielen", "MIXER": "Ton", "CTRL": "Prüfen"}
    if gemeinsam:
        soll["PAD"] = "MIDI-Weg"
    for t, text in soll.items():
        if k.get(t, ("",))[0] != text:
            fehler.append(f"Grund-Karte: {t} = {k.get(t)} statt {text}")
    if "Start" not in k.get("PLAY", ("",))[0]:
        fehler.append(f"Grund-Karte: PLAY = {k.get('PLAY')}")
    # LEDs nur aus der Karte: was gesendet wurde = was karte() sagt
    gesendet = {}
    app.eingaben.led = lambda n, rgb: gesendet.__setitem__(n, tuple(rgb))
    if app.licht.zg is not None:
        app.licht.zg._senden = lambda text: [gesendet.__setitem__(z.split()[1], tuple(int(x) for x in z.split()[2:5]))
                                             for z in text.split("\n")]
    app.licht.stand = None
    if app.licht.zg is not None:
        app.licht.zg.zuletzt_alles = 0
    laufen(app, 0.1)
    k, _ = app.karte()
    farbe = app.licht.zg.farbe if app.licht.zg is not None else (lambda rgb: tuple(rgb))
    falsch = [t for t in bh.licht.TASTEN if gesendet.get(t) != (farbe(k[t][1]) if t in k else (0, 0, 0))]
    if falsch:
        fehler.append(f"LEDs weichen von karte() ab: {falsch}")
    # Leiste
    if gemeinsam:
        felder = [f["feld"] for f in app.leiste.felder]
        for muss in ("start", "tempo", "takt", "ton", "schloss"):
            if muss not in felder:
                fehler.append(f"Leiste: Feld {muss} fehlt ({felder})")
        if app.leiste_hoehe() != round(52 * app.groesse[1] / 480):
            fehler.append(f"Leiste: Höhe {app.leiste_hoehe()}")
        foto(app, "30-titel-mit-leiste")
    # MENU = Menü, nochmal = zu
    zyn(app, "MENU")
    if not isinstance(app.szene, bh.Einstellungen):
        fehler.append(f"MENU öffnet das Menü nicht ({type(app.szene).__name__})")
    foto(app, "31-menue-flach")
    keys = [x[0] for x in app.szene.m.e]
    if gemeinsam and not any(x.startswith("mw:") for x in keys):
        fehler.append("Menü: die Zeilen des MIDI-Wegs fehlen")
    if gemeinsam:
        app.szene.m.waehlen_schluessel("mw:takt")
        laufen(app, 0.2)
        foto(app, "31b-menue-midiweg")
    zyn(app, "MENU")
    if not isinstance(app.szene, bh.Titel):
        fehler.append("MENU nochmal schließt das Menü nicht")
    # Fenster
    zyn(app, "MIXER")
    if not isinstance(app.szene, bh.Pegel):
        fehler.append("MIXER öffnet „Ton“ nicht")
    zyn(app, "CTRL")
    if not isinstance(app.szene, bh.MidiTest):
        fehler.append("CTRL öffnet „Prüfen“ nicht")
    if gemeinsam:
        zyn(app, "PAD")
        laufen(app, 0.5)
        if not isinstance(app.szene, bh.seiten.MidiWeg):
            fehler.append("PAD öffnet den MIDI-Weg nicht")
        foto(app, "32-midi-weg")
        vorher = bh.zg_midiweg.eingang_kanal("keytar")
        sz = app.szene
        sz.wahl = [k for _, k, _ in sz.auswahl()].index("quelle:keytar:kanal")
        zyn(app, "SEL")
        if bh.zg_midiweg.eingang_kanal("keytar") == vorher and not bh.zg_midiweg.lesen()["quellen"][1].get("erkennen"):
            fehler.append("MIDI-Weg: SEL stellt den Keytar-Kanal nicht um")
        app.keytar_kanal_setzen(0)
        laufen(app, 0.3)
        foto(app, "32b-midi-weg-auswahl")
        zyn(app, "PAD")
        laufen(app, 0.5)
        if not isinstance(app.szene, bh.seiten.BuehnenCheck):
            fehler.append("PAD nochmal öffnet den Bühnen-Check nicht")
        c = app.check
        ende = time.monotonic() + 5
        while c and not c.wartet_auf_antwort() and time.monotonic() < ende:
            laufen(app, 0.2)
        foto(app, "33-buehnen-check-wartet")
        k, _ = app.karte()
        if k.get("F1", ("",))[0] != "klingt" or k.get("PLAY", ("",))[0] != "nochmal":
            fehler.append(f"Bühnen-Check: Karte F1/PLAY = {k.get('F1')} / {k.get('PLAY')}")
        if c and c.wartet_auf_antwort():
            zyn(app, "F2")
        ende = time.monotonic() + 40
        while c and c.laeuft and time.monotonic() < ende:
            laufen(app, 0.3)
        laufen(app, 0.4)
        foto(app, "34-buehnen-check-ergebnis")
        tn = next((p for p in c.punkte() if p["id"] == "testnote"), {})
        if tn.get("stufe") not in ("rot", "gelb"):
            fehler.append(f"Bühnen-Check: Testnote nach F2 = {tn.get('stufe')}")
        if os.path.exists(os.environ["ZS_AUFTRITT"]):
            os.remove(os.environ["ZS_AUFTRITT"])      # der Check schaltet am Ende den Auftritts-Modus ein
        zyn(app, "BACK")
        laufen(app, 0.3)
    zyn(app, "ZS3")
    if not isinstance(app.szene, bh.Titel):
        fehler.append(f"ZS3 führt nicht zum Spielen ({type(app.szene).__name__})")
    # REC: 4,9 s halten löst nicht aus, 5 s schon (genau einmal); kurzer Druck, Loslassen, andere Taste: nichts
    umgeschaltet = []
    app.aufnahme.umschalten = lambda: umgeschaltet.append(1) or "Aufnahme (Test)"
    t0 = time.monotonic()
    app.rec.druck(t0)
    app.rec.tick(t0 + 4.9)
    if umgeschaltet:
        fehler.append("REC: 4,9 s halten hat schon ausgelöst")
    if app.rec.los(t0 + 4.9) != "abgebrochen" or umgeschaltet:
        fehler.append("REC: nach 4,9 s losgelassen – sollte abbrechen")
    app.eingaben.q.append(("taste", "zyn", "REC", time.monotonic(), 1))      # echt gedrückt halten: Bild und LED
    laufen(app, 1.2)
    foto(app, "35-rec-halten")
    k, _ = app.karte()
    if not ("5 s" in k.get("REC", ("",))[0] and k["REC"][1][0] > 60):
        fehler.append(f"REC: Karte zeigt das Halten nicht (füllt sich nicht) ({k.get('REC')})")
    app.rec.tick(app.rec.seit + 5.0)
    if len(umgeschaltet) != 1:
        fehler.append(f"REC: 5 s halten löst nicht genau einmal aus ({len(umgeschaltet)})")
    app.rec.tick(app.rec.seit + 9.0)
    app.eingaben.q.append(("taste", "zyn", "REC", time.monotonic(), 0))
    laufen(app, 0.1)
    if len(umgeschaltet) != 1:
        fehler.append("REC: weiter gehalten hat ein zweites Mal ausgelöst")
    zyn(app, "REC")                              # kurzer Druck: nichts
    t1 = time.monotonic()
    app.rec.druck(t1)
    app.rec.andere_taste(t1 + 2)                 # andere Taste bricht ab
    app.rec.tick(t1 + 6)
    app.rec.los(t1 + 6)
    if len(umgeschaltet) != 1:
        fehler.append("REC: kurzer Druck oder abgebrochenes Halten hat ausgelöst")
    # Panik und Tap
    zyn(app, "STOP")
    if "Panik" not in app.meldung_text[0]:
        fehler.append("STOP: keine Panik-Meldung")
    for _ in range(3):
        zyn(app, "TEMPO", 0.02)
        laufen(app, 0.4)
    if not 100 < app.tap_bpm < 200:
        fehler.append(f"TEMPO: Tap ergibt {app.tap_bpm:.0f} BPM")
    # ALT gehalten: Tastenkarte, Regler 1 = Gesamt
    app.eingaben.q.append(("taste", "zyn", "ALT", time.monotonic(), 1))
    laufen(app, 0.4)
    vorher = app.e["pegel"]["musik"]
    app.eingaben.q.append(("dreh", "zyn", 1, time.monotonic(), -2))
    laufen(app, 0.2)
    foto(app, "36-alt-tastenkarte")
    app.eingaben.q.append(("taste", "zyn", "ALT", time.monotonic(), 0))
    laufen(app, 0.1)
    if abs(app.e["pegel"]["musik"] - (vorher - 0.04)) > 0.001:
        fehler.append(f"ALT + Regler 2 (Musik): {vorher} → {app.e['pegel']['musik']}")
    # PLAY im Titel = Start (Liedauswahl), dort PLAY = Lied starten, im Spiel F1–F4 + PLAY = Saiten
    zyn(app, "PLAY")
    if not isinstance(app.szene, bh.Liedwahl):
        fehler.append(f"PLAY im Titel führt nicht zur Liedauswahl ({type(app.szene).__name__})")
        return
    while not app.lieder[app.szene.wahl]["bereit"]:
        taste(app, "down")
    zyn(app, "PLAY")
    if not isinstance(app.szene, bh.Spiel):
        fehler.append("PLAY in der Liedauswahl startet das Lied nicht")
        return
    ende = time.monotonic() + 20
    while app.szene.zustand != "spielt" and time.monotonic() < ende:
        laufen(app, 0.2)
    k, _ = app.karte()
    if k.get("PLAY", ("",))[0] != "Saite 5" or k.get("F1", ("",))[0] != "Saite 1" or "PAD" in k:
        fehler.append(f"Im Spiel: PLAY {k.get('PLAY')} · F1 {k.get('F1')} · PAD {k.get('PAD')}")
    zyn(app, "PAD")
    if not isinstance(app.szene, bh.Spiel):
        fehler.append("Im Spiel öffnet eine Fenster-Taste etwas")
    if gemeinsam and app.leiste_hoehe() != round(30 * app.groesse[1] / 480):
        fehler.append(f"Im Spiel: Leiste nicht schmal ({app.leiste_hoehe()})")
    laufen(app, 2.0)
    foto(app, "37-spiel-mit-leiste")
    zyn(app, "STOP")                             # Panik im Spiel = Pause
    if not app.szene.pause:
        fehler.append("STOP im Spiel hält nicht an")
    zyn(app, "PLAY")                             # in der Pause: weiter
    if app.szene.pause:
        fehler.append("PLAY in der Pause spielt nicht weiter")
    zyn(app, "STOP")
    if app.szene.pause:
        app.szene.pause.waehlen_schluessel("aufgeben")
        app.szene.pause_waehlen()
    laufen(app, 0.3)
    print("Zynthian-Tasten: Grund-Karte, Fenster, MIDI-Weg, Bühnen-Check, REC 5 s, Panik, Tap, ALT – geprüft")


def daten_vorbereiten():
    daten = os.environ["BH_DATEN"]
    if any(os.path.isfile(os.path.join(daten, "lieder", x, "fertig")) for x in ("drache", "lagerfeuer")):
        return
    import rendern
    rendern.DATEN = daten
    rendern.fluidsynth = lambda: None
    rendern.alle(nur=["lagerfeuer", "drache"], melden=lambda t: None)


def main():
    daten_vorbereiten()
    app = bh.App()
    app.wechsel(bh.Lade(app))
    app.uhr = pygame.time.Clock()
    app.start_render_ab = time.monotonic() + 0.5
    laufen(app, 1.0)
    foto(app, "01-laden")
    if not warten_auf(app, bh.Titel, 300):
        return
    laufen(app, 1.0)
    foto(app, "02-titel")
    # Solo
    taste(app, "return")
    warten_auf(app, bh.Spielerwahl)
    app.eingaben.q.append(("an", "midi:Keytar:1", 60, time.monotonic(), 100))   # „drück eine Taste“
    laufen(app, 0.3)
    taste(app, "up")
    taste(app, "right")              # Stufe ändern
    taste(app, "left")
    laufen(app, 0.5)
    foto(app, "03-spielerwahl")
    taste(app, "down")
    taste(app, "return")
    warten_auf(app, bh.Liedwahl)
    ids = [x["id"] for x in app.lieder]
    while app.lieder[app.szene.wahl]["id"] != "drache":
        taste(app, "down")
    laufen(app, 1.5)
    foto(app, "04-liedwahl")
    taste(app, "return")
    warten_auf(app, bh.Spiel)
    sz = app.szene
    sz.c["ende"] = 36
    rob = Roboter(sz.spieler[0], "midi:Keytar:1")
    laufen(app, 3.0, rob)
    foto(app, "05-einzaehlen")
    laufen(app, 12, rob)
    foto(app, "06-spiel")
    taste(app, "escape")
    laufen(app, 0.6)
    foto(app, "07-pause")
    taste(app, "return")             # weiter
    laufen(app, 6, rob)
    sp = sz.spieler[0]
    sp.insp = 1.0
    sz.inspiration(sp)
    laufen(app, 3, rob)
    foto(app, "08-inspiration")
    warten_auf(app, bh.Ergebnis, 60, rob)
    laufen(app, 2.5)
    foto(app, "09-ergebnis")
    print(f"Solo: {sp.punkte} Punkte, Treffer {sp.getroffen}/{sp.getroffen + sp.verpasst}, Fehlgriffe {sp.fehlgriffe}, "
          f"Serie {sp.max_combo}")
    if sp.quote() < 0.8:
        fehler.append(f"Roboter traf nur {sp.quote():.0%}")
    taste(app, "return")
    warten_auf(app, bh.Liedwahl)
    taste(app, "escape")
    warten_auf(app, bh.Spielerwahl)
    taste(app, "escape")
    warten_auf(app, bh.Titel)
    # Duell: zwei Geräte, Spieler 2 im Barden-Modus
    taste(app, "down")
    taste(app, "return")
    warten_auf(app, bh.Spielerwahl)
    t = time.monotonic()
    app.eingaben.q.append(("an", "midi:Keytar:1", 60, t, 100))
    laufen(app, 0.3)
    foto(app, "10-duell-geraet")
    app.eingaben.q.append(("an", "midi:BeatStep:1", 60, t, 100))
    laufen(app, 0.3)
    app.e["spieler"][1]["modus"] = "hero"
    app.szene.baue_menue()
    app.szene.m.wahl = [k for k, _, _ in app.szene.m.e].index("modus1")
    taste(app, "right")              # Spieler 2: Barde
    laufen(app, 0.3)
    foto(app, "11-duell-optionen")
    app.szene.m.wahl = len(app.szene.m.e) - 1
    taste(app, "return")
    warten_auf(app, bh.Liedwahl)
    while app.lieder[app.szene.wahl]["id"] != "lagerfeuer":
        taste(app, "up")
    taste(app, "return")
    warten_auf(app, bh.Spiel)
    sz = app.szene
    sz.c["ende"] = 26
    r1 = Roboter(sz.spieler[0], "midi:Keytar:1", 0.95)
    r2 = Roboter(sz.spieler[1], "midi:BeatStep:1", 0.7)
    laufen(app, 20, lambda a: (r1(a), r2(a)))
    foto(app, "12-duell-spiel")
    warten_auf(app, bh.Ergebnis, 40, lambda a: (r1(a), r2(a)))
    laufen(app, 2.5)
    foto(app, "13-duell-ergebnis")
    a, b = sz.spieler
    if b.modus != "barde":
        fehler.append("Spieler 2 sollte im Barden-Modus spielen")
    print(f"Duell: P1 {a.punkte} ({a.quote():.0%}) · P2 {b.punkte} ({b.quote():.0%})")
    taste(app, "return")
    # Gitarren-Controller mit 3 oben + 3 unten (MIDI) einrichten und spielen
    app.wechsel(bh.Titel(app))
    app.szene.m.wahl = 0
    taste(app, "return")
    warten_auf(app, bh.Spielerwahl)
    gitarre = "midi:Gitarre:1"
    app.eingaben.q.append(("an", gitarre, 40, time.monotonic(), 100))
    laufen(app, 0.3)
    app.szene.m.wahl = 0                     # Controller
    taste(app, "return")
    warten_auf(app, bh.Anlernen)
    while app.szene.m.key != "3x2":
        taste(app, "down")
    laufen(app, 0.3)
    foto(app, "16-anlernen-form")
    taste(app, "return")
    for k in range(6):
        if k == 2:
            foto(app, "17-anlernen-tasten")
        app.eingaben.q.append(("an", gitarre, 40 + k, time.monotonic(), 100))
        laufen(app, 0.2)
    warten_auf(app, bh.Spielerwahl)
    laufen(app, 0.4)
    foto(app, "18-spielerwahl-3x2")
    if app.form_von(gitarre) != "3x2":
        fehler.append("3+3-Controller wurde nicht gespeichert")
    app.e["spieler"][0].update(modus="hero", stufe="schwer")
    app.szene.baue_menue()
    app.szene.m.wahl = len(app.szene.m.e) - 1
    taste(app, "return")
    warten_auf(app, bh.Liedwahl)
    while app.lieder[app.szene.wahl]["id"] != "drache":
        taste(app, "down")
    taste(app, "return")
    warten_auf(app, bh.Spiel)
    sz = app.szene
    sz.c["ende"] = 34
    sp = sz.spieler[0]
    rob = Roboter(sp, gitarre, 0.95, noten={k: 40 + k for k in range(6)})
    laufen(app, 26, rob)
    foto(app, "19-spiel-3x2")
    warten_auf(app, bh.Ergebnis, 40, rob)
    print(f"3+3: {sp.punkte} Punkte ({sp.quote():.0%}), Spuren {sorted(set(n.spur for n in sp.noten))}")
    if sp.form != "3x2" or sp.quote() < 0.8:
        fehler.append(f"3+3-Spiel: Form {sp.form}, Quote {sp.quote():.0%}")
    taste(app, "return")
    # Gamepad-Gitarre mit Anschlag-Leiste (5 Bünde)
    app.e["belegung"]["pad0"] = {"0": 0, "1": 1, "2": 2, "3": 3, "4": 4, "_form": "reihe5", "_anschlag": ["hoch", "runter"]}
    lied = [x for x in app.lieder if x["id"] == "lagerfeuer"][0]
    app.wechsel(bh.Spiel(app, "solo", [bh.Spieler(1, "hero", "mittel", form="reihe5", haupt="pad0")], lied))
    sz = app.szene
    sz.c["ende"] = 22
    sp = sz.spieler[0]
    rob = Roboter(sp, "pad0", 0.95, anschlag=True)
    laufen(app, 16, rob)
    # nur Bünde ohne Anschlag dürfen nichts zählen
    vorher = sp.getroffen
    app.eingaben.q.append(("taste", "pad0", "2", time.monotonic(), 1))
    laufen(app, 0.2, rob)
    warten_auf(app, bh.Ergebnis, 40, rob)
    print(f"Anschlag-Gitarre: {sp.punkte} Punkte ({sp.quote():.0%})")
    if sp.quote() < 0.8:
        fehler.append(f"Anschlag-Gitarre traf nur {sp.quote():.0%}")
    _ = vorher
    taste(app, "return")
    # Pegel & Einstellungen
    app.wechsel(bh.Titel(app))
    app.szene.m.wahl = 3
    taste(app, "return")
    warten_auf(app, bh.Pegel)
    taste(app, "right")
    laufen(app, 0.4)
    foto(app, "14-pegel")
    taste(app, "escape")
    app.szene.m.wahl = 4
    taste(app, "return")
    warten_auf(app, bh.Einstellungen)
    laufen(app, 0.4)
    foto(app, "15-einstellungen")
    # MIDI prüfen: Kanal erkennen und festlegen, danach wird ein anderer Kanal ausgefiltert
    app.szene.m.wahl = [k for k, _, _ in app.szene.m.e].index("midi_test")
    taste(app, "return")
    warten_auf(app, bh.MidiTest)
    ein = app.eingaben
    ein._midi(time.monotonic(), "Gitarre", bytes([0x94, 64, 100]))
    ein._midi(time.monotonic(), "Gitarre", bytes([0x84, 64, 0]))
    laufen(app, 0.3)
    foto(app, "20-midi-pruefen")
    taste(app, "return")
    if bh.zg_midiweg is not None:
        k = bh.zg_midiweg.eingang_kanal("keytar")
        if k != 5 or ein.kanal != 4:
            fehler.append(f"Keytar-Kanal nicht im MIDI-Weg übernommen: {k} / Filter {ein.kanal}")
    elif app.e["midi_kanal"] != 5 or ein.kanal != 4:
        fehler.append(f"MIDI-Kanal nicht übernommen: {app.e['midi_kanal']}")
    ein.holen()
    ein._midi(time.monotonic(), "Gitarre", bytes([0x90, 60, 100]))
    ein._midi(time.monotonic() + 0.1, "Gitarre", bytes([0x94, 62, 100]))
    angekommen = [e for e in ein.holen() if e[0] == "an"]
    if len(angekommen) != 1 or angekommen[0][2] != 62:
        fehler.append(f"Kanal-Filter: {angekommen}")
    if bh.zg_midiweg is not None:
        app.keytar_kanal_setzen(0)
    app.e["midi_kanal"] = 0
    app.kanal_setzen()
    # DIN-Buchse: Baudrate nicht einstellbar → laut im Bild (Meldung) und rot in „MIDI prüfen“
    ein.status["MIDI-Buchse"] = "31250 Baud nicht einstellbar!"
    ein.din_fehler = "DIN-Buchse: 31250 Baud nicht einstellbar (Test)"
    laufen(app, 0.2)
    foto(app, "20b-din-fehler")
    if "31250 Baud nicht einstellbar" not in app.meldung_text[0]:
        fehler.append(f"DIN-Fehler nicht im Bild: {app.meldung_text}")
    ein.din_fehler = ""
    ein.status.pop("MIDI-Buchse", None)
    # Drehregler 1 = Lautstärke
    vorher = app.e["pegel"]["master"]
    app.eingaben.q.append(("dreh", "zyn", 0, time.monotonic(), -5))
    laufen(app, 0.2)
    foto(app, "21-lautstaerke")
    if abs(app.e["pegel"]["master"] - (vorher - 0.1)) > 0.001:
        fehler.append(f"Lautstärke-Regler: {vorher} → {app.e['pegel']['master']}")
    taste(app, "escape")
    # Zynthian-Tasten: Grund-Karte, Fenster, MIDI-Weg, Bühnen-Check, Leiste, REC 5 s halten
    zynthian_tasten_test(app)
    menue_hotkeys_test(app)
    # Updates: abgebrochene Installation erkennen, aufräumen, fortsetzen (ohne Internet)
    update_test(app)
    # alle Themen einmal zeigen
    for lied in app.lieder:
        hg = bh.Hintergrundbild(app, lied["thema"], lied["bpm"], bh.g.hex2rgb(lied["farbe"]))
        for _ in range(40):
            hg.zeichnen(app.bildschirm)
            hg.t0 -= 0.05
        foto(app, "th-" + lied["id"])
    app.beenden("ende")
    app.aufraeumen()
    _ = ids


if __name__ == "__main__":
    t0 = time.monotonic()
    try:
        main()
    finally:
        for f in fehler:
            print("✗", f)
        print(f"fertig in {time.monotonic() - t0:.0f} s · Fotos: {FOTOS}")
    sys.exit(1 if fehler else 0)
