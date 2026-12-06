"""DIN-Buchse: Baudrate richtig einstellen – ohne Zynthian, mit einer Pseudo-Buchse (pty) als Attrappe.

Geprüft wird:
  1. Overlay midi-uart in der config.txt → 38400 eingestellt (= 31250 an der Buchse)
  2. kein Overlay, termios2 klappt (ioctl-Attrappe) → echte 31250, nachgelesen
  3. kein Overlay, termios2 scheitert → Fehler laut (Status, din_fehler, Protokoll), Buchse bleibt zu, NIE still 38400
  4. zyngemeinsam vorhanden (API_VERSION >= 1) → dessen din_baud_einstellen wird benutzt; API 0 → eingebaut
  5. ein anderes Programm hält die Buchse (/proc-Attrappe) → Bard Hero öffnet sie nicht
  6. Ende-zu-Ende: Note über die pty → Ereignis kommt an
  7. gemeinsame Bibliothek API 2 (Ersatzkopie): EIN Leser über midi.DinLeser – Note kommt an, Lämpchen im MIDI-Weg,
     Clock für die Leiste, belegte Buchse wird nicht geöffnet

Aufruf:  python3 tests/din_test.py
"""
import importlib
import io
import os
import shutil
import struct
import sys
import tempfile
import termios
import time
from contextlib import redirect_stderr

HIER = os.path.dirname(os.path.abspath(__file__))
SPIEL = os.path.dirname(HIER)
TMP = tempfile.mkdtemp(prefix="bh-din-")
os.environ["BH_SPIEL_SOCK"] = os.path.join(TMP, "spiel.sock")
os.environ["BH_TASTEN_SOCK"] = os.path.join(TMP, "tasten.sock")
os.environ["BH_OHNE_ZYNGEMEINSAM"] = "1"
os.environ["BH_ZG_ERSATZ"] = os.path.join(TMP, "keine-ersatzkopie")     # 1.–6.: der eigene Weg bzw. eine alte API
os.environ["ZG_ZIEL"] = os.path.join(TMP, "keine-installierte")
sys.path.insert(0, SPIEL)

fehler = []
TCGETS2, TCSETS2 = 0x802C542A, 0x402C542B
ST = struct.Struct("<4I B 19s 2I")


def pruefe(bed, text):
    print(("✓ " if bed else "✗ ") + text)
    if not bed:
        fehler.append(text)


def konfig(inhalt):
    p = os.path.join(TMP, f"config-{abs(hash(inhalt))}.txt")
    with open(p, "w", encoding="utf-8") as f:
        f.write(inhalt)
    return p


def laden(**umgebung):
    for k, v in umgebung.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    import gemeinsam
    importlib.reload(gemeinsam)
    import eingabe
    return importlib.reload(eingabe)


class IoctlAttrappe:
    """termios2: merkt sich, was gesetzt wurde, und gibt es beim Nachlesen zurück (oder scheitert auf Wunsch)."""

    def __init__(self, scheitern=False, falsch_nachlesen=False):
        self.scheitern = scheitern
        self.falsch = falsch_nachlesen
        self.stand = ST.pack(0, 0, 0o000017, 0, 0, b"\0" * 19, 38400, 38400)
        self.aufrufe = []

    def __call__(self, fd, anfrage, puffer):
        self.aufrufe.append(anfrage)
        if self.scheitern:
            raise OSError(22, "Invalid argument")
        if anfrage == TCGETS2:
            puffer[:] = self.stand
            return 0
        if anfrage == TCSETS2:
            w = list(ST.unpack(bytes(puffer)))
            if self.falsch:
                w[6] = w[7] = 38400
            self.stand = ST.pack(*w)
            return 0
        raise OSError(25, "Inappropriate ioctl")


def pty():
    m, s = os.openpty()
    return m, s, os.ttyname(s)


def eingaben_mit(mod, din):
    """Eingaben-Objekt bauen, dessen Roh-Faden nur die Attrappe als DIN-Buchse kennt."""
    mod.DIN = din
    e = mod.Eingaben()
    e._roh_geraete = lambda: [(din, "MIDI-Buchse")]
    return e


def warten(bed, sek=4.0):
    ende = time.monotonic() + sek
    while time.monotonic() < ende:
        if bed():
            return True
        time.sleep(0.05)
    return False


# ---- 1. Overlay aktiv → 38400 (= 31250 an der Buchse) ----
ein = laden(BH_BOOT_KONFIG=konfig("[all]\ndtoverlay=midi-uart0\n"))
pruefe(ein.zg_midi is None, "Test läuft mit dem eingebauten Rückfall (BH_OHNE_ZYNGEMEINSAM)")
pruefe(ein.overlay_midi_uart() is True, "Overlay midi-uart wird erkannt")
m, s, name = pty()
ein.fcntl.ioctl = IoctlAttrappe(scheitern=True)          # darf gar nicht gebraucht werden
erg = ein.din_baud_einstellen(s)
pruefe(erg["ok"] and erg["overlay"] and erg["baud"] == "31250", f"Overlay: ok, 31250 an der Buchse ({erg})")
pruefe(termios.tcgetattr(s)[4] == termios.B38400, "Overlay: Schnittstelle steht auf 38400")
pruefe(ein.fcntl.ioctl.aufrufe == [], "Overlay: kein termios2 nötig")
os.close(m)
os.close(s)

# auskommentiert zählt nicht
ein = laden(BH_BOOT_KONFIG=konfig("#dtoverlay=midi-uart0\ndtoverlay=vc4-kms-v3d\n"))
pruefe(ein.overlay_midi_uart() is False, "auskommentiertes Overlay zählt nicht")
ein = laden(BH_BOOT_KONFIG=os.path.join(TMP, "gibt-es-nicht.txt"))
pruefe(ein.overlay_midi_uart() is None, "keine config.txt → unbekannt")

# ---- 2. kein Overlay, termios2 klappt → echte 31250 ----
ein = laden(BH_BOOT_KONFIG=konfig("dtoverlay=vc4-kms-v3d\n"))
m, s, name = pty()
att = IoctlAttrappe()
ein.fcntl.ioctl = att
erg = ein.din_baud_einstellen(s)
pruefe(erg["ok"] and not erg["overlay"] and erg["baud"] == "31250", f"termios2: 31250 gesetzt ({erg})")
w = ST.unpack(att.stand)
pruefe(w[6] == 31250 and w[7] == 31250 and w[2] & 0o010000, "termios2: BOTHER und 31250 ein/aus gesetzt")
pruefe(att.aufrufe.count(TCGETS2) >= 2, "termios2: danach nachgelesen")
att2 = IoctlAttrappe(falsch_nachlesen=True)
ein.fcntl.ioctl = att2
erg = ein.din_baud_einstellen(s)
pruefe(not erg["ok"], "termios2: Treiber meldet beim Nachlesen etwas anderes → nicht ok")
os.close(m)
os.close(s)

# ---- 3. kein Overlay, termios2 scheitert → laut, Buchse zu, nie still 38400 ----
ein = laden(BH_BOOT_KONFIG=konfig("dtoverlay=vc4-kms-v3d\n"))
ein.fcntl.ioctl = IoctlAttrappe(scheitern=True)
m, s, name = pty()
erg = ein.din_baud_einstellen(s)
pruefe(not erg["ok"] and erg["baud"] == "", f"termios2 scheitert: nicht ok, keine Baudrate ({erg})")
protokoll = io.StringIO()
with redirect_stderr(protokoll):
    e = eingaben_mit(ein, name)
    warten(lambda: e.din_fehler)
    e.ende()
st = e.status.get("MIDI-Buchse", "")
pruefe(ein.BAUD_FEHLER in e.din_fehler, f"termios2 scheitert: din_fehler gesetzt ({e.din_fehler!r})")
pruefe("31250 Baud nicht einstellbar" in st, f"termios2 scheitert: Status laut ({st!r})")
pruefe("31250 Baud nicht einstellbar" in protokoll.getvalue(), "termios2 scheitert: steht im Protokoll")
pruefe("38400" not in st and e.din_baud != "38400", "termios2 scheitert: nicht still auf 38400")
os.close(m)
os.close(s)

# ---- 4. zyngemeinsam vorhanden → wird benutzt ----
paket = os.path.join(TMP, "zg")
os.makedirs(os.path.join(paket, "zyngemeinsam"), exist_ok=True)
sys.dont_write_bytecode = True                # gleich große Dateien in derselben Sekunde → sonst alter Zwischenstand
for api in (1, 0):
    with open(os.path.join(paket, "zyngemeinsam", "__init__.py"), "w", encoding="utf-8") as f:
        f.write(f"API_VERSION = {api}\n")
    with open(os.path.join(paket, "zyngemeinsam", "midi.py"), "w", encoding="utf-8") as f:
        f.write("AUFRUFE = []\n"
                "def din_baud_einstellen(fd, konfig=None):\n"
                "    AUFRUFE.append(fd)\n"
                "    return {'ok': True, 'overlay': True, 'baud': '31250', 'text': 'von zyngemeinsam'}\n"
                "def tty_benutzer(pfad, ich=None, ausser=()):\n"
                "    return []\n")
    shutil.rmtree(os.path.join(paket, "zyngemeinsam", "__pycache__"), ignore_errors=True)
    importlib.invalidate_caches()
    sys.path.insert(0, paket)
    for k in [k for k in sys.modules if k.startswith("zyngemeinsam")]:
        del sys.modules[k]
    ein = laden(BH_OHNE_ZYNGEMEINSAM=None, BH_BOOT_KONFIG=konfig("dtoverlay=vc4-kms-v3d\n"))
    ein.fcntl.ioctl = IoctlAttrappe(scheitern=True)
    m, s, name = pty()
    erg = ein.din_baud_einstellen(s)
    if api == 1:
        pruefe(ein.zg_midi is not None and erg.get("quelle") == "zyngemeinsam" and erg["ok"],
               f"zyngemeinsam API 1: dessen din_baud_einstellen benutzt ({erg})")
        pruefe(sys.modules["zyngemeinsam.midi"].AUFRUFE == [s], "zyngemeinsam API 1: mit dem fd der Buchse aufgerufen")
    else:
        pruefe(ein.zg_midi is None and erg.get("quelle") == "eingebaut" and not erg["ok"],
               f"zyngemeinsam API 0: eingebauter Rückfall ({erg})")
    os.close(m)
    os.close(s)
    sys.path.remove(paket)
    for k in [k for k in sys.modules if k.startswith("zyngemeinsam")]:
        del sys.modules[k]
os.environ["BH_OHNE_ZYNGEMEINSAM"] = "1"

# ---- 5. anderes Programm hält die Buchse → nicht öffnen ----
proc = os.path.join(TMP, "proc")
os.makedirs(os.path.join(proc, "4711", "fd"), exist_ok=True)
m, s, name = pty()
os.symlink(os.path.realpath(name), os.path.join(proc, "4711", "fd", "3"))
with open(os.path.join(proc, "4711", "comm"), "w", encoding="utf-8") as f:
    f.write("ttymidi\n")
ein = laden(BH_PROC=proc, BH_BOOT_KONFIG=konfig("dtoverlay=midi-uart0\n"))
pruefe(ein.tty_benutzer(name) == [(4711, "ttymidi")], f"tty_benutzer findet ttymidi ({ein.tty_benutzer(name)})")
geoeffnet = []
echt_open = ein.os.open


def zaehl_open(pfad, *a, **k):
    if pfad == name:
        geoeffnet.append(pfad)
    return echt_open(pfad, *a, **k)


ein.os.open = zaehl_open
try:
    e = eingaben_mit(ein, name)
    warten(lambda: "belegt" in e.status.get("MIDI-Buchse", ""))
    e.ende()
finally:
    ein.os.open = echt_open
st = e.status.get("MIDI-Buchse", "")
pruefe("belegt von ttymidi" in st, f"belegte Buchse: Status sagt es ({st!r})")
pruefe(geoeffnet == [], "belegte Buchse: nie geöffnet (kein zweiter Leser)")
os.close(m)
os.close(s)

# ---- 6. Ende zu Ende: Note über die pty ----
ein = laden(BH_PROC=os.path.join(TMP, "leer"), BH_BOOT_KONFIG=konfig("dtoverlay=midi-uart0\n"))
m, s, name = pty()
with redirect_stderr(io.StringIO()):
    e = eingaben_mit(ein, name)
    pruefe(warten(lambda: e.status.get("MIDI-Buchse", "").startswith("offen")), "pty: Buchse geöffnet")
    os.write(m, bytes([0x90, 60, 100, 0x80, 60, 0]))
    angekommen = []
    warten(lambda: angekommen.extend(e.holen()) or any(x[0] == "aus" for x in angekommen))
    e.ende()
pruefe([x[0] for x in angekommen] == ["an", "aus"] and angekommen[0][2] == 60, f"pty: Note kommt an ({angekommen})")
pruefe(e.din_fehler == "", "pty: kein Fehler")
os.close(m)
os.close(s)

# ---- 7. gemeinsame Bibliothek (Ersatzkopie, API 2): midi.DinLeser ----
os.environ.pop("BH_ZG_ERSATZ", None)
for k in [k for k in sys.modules if k.startswith("zyngemeinsam")]:
    del sys.modules[k]
os.environ.update(ZG_DATEN=os.path.join(TMP, "zg"), ZG_MIDI_WEG=os.path.join(TMP, "midi-weg.json"),
                  ZG_MIDI_AKTIV=os.path.join(TMP, "aktiv.json"), ZG_MIDI_STAND=os.path.join(TMP, "stand.json"),
                  ZG_BOOT_KONFIG=konfig("dtoverlay=midi-uart0\n"), ZG_ALT_BH=os.path.join(TMP, "bh.json"),
                  ZS_JSON=os.path.join(TMP, "zs.json"))
os.makedirs(os.path.join(TMP, "zg"), exist_ok=True)
ein = laden(BH_OHNE_ZYNGEMEINSAM=None, BH_PROC=os.path.join(TMP, "leer"))
pruefe(ein.DIN_LESER and ein.zyngemeinsam is not None and ein.zyngemeinsam.API_VERSION >= 2,
       "Ersatzkopie geladen (API 2) – DIN-Buchse über midi.DinLeser")
from zyngemeinsam import midiweg  # noqa: E402
m, s, name = pty()
with redirect_stderr(io.StringIO()):
    ein.DIN = name
    e = ein.Eingaben()
    e._roh_geraete = lambda: []
    pruefe(warten(lambda: e.din_leser is not None and e.status.get("MIDI-Buchse", "").startswith("offen"), 8),
           f"DinLeser: Buchse offen ({e.status.get('MIDI-Buchse')})")
    os.write(m, bytes([0xF8, 0x91, 64, 90, 0x81, 64, 0]))
    angekommen = []
    warten(lambda: angekommen.extend(e.holen()) or any(x[0] == "aus" for x in angekommen))
    a = midiweg._akt["quellen"].get("din") or {}
    leser = e.din_leser
    e.ende()
pruefe([x[0] for x in angekommen] == ["an", "aus"] and angekommen[0][2] == 64, f"DinLeser: Note kommt an ({angekommen})")
pruefe(a.get("note") == 64 and a.get("kanal") == 2, f"DinLeser: Lämpchen im MIDI-Weg (Note, Kanal) ({a})")
pruefe(e.clock_zeit > 0, "DinLeser: Clock für die Leiste gemerkt")
pruefe(leser.fd is None, "DinLeser: beim Beenden geschlossen")
os.close(m)
os.close(s)
# belegte Buchse: der DinLeser wartet und öffnet nicht (nie zwei Leser) – hier hält ein zweiter Prozess sie offen
import subprocess  # noqa: E402
m, s, name = pty()
halter = subprocess.Popen([sys.executable, "-c", f"import os,time; f=os.open({name!r}, os.O_RDONLY|os.O_NOCTTY); time.sleep(30)"])
time.sleep(0.5)
with redirect_stderr(io.StringIO()):
    ein.DIN = name
    e = ein.Eingaben()
    e._roh_geraete = lambda: []
    warten(lambda: "belegt" in e.status.get("MIDI-Buchse", ""), 8)
    st = e.status.get("MIDI-Buchse", "")
    offen = e.din_leser is not None and e.din_leser.fd is not None
    e.ende()
halter.kill()
pruefe("belegt von" in st and not offen, f"DinLeser: belegte Buchse wird nicht geöffnet ({st!r})")
os.close(m)
os.close(s)

print("DIN-Buchse:", "alles gut" if not fehler else f"{len(fehler)} Fehler")
sys.exit(1 if fehler else 0)
