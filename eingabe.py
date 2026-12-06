# -*- coding: utf-8 -*-
"""
Bard Hero – alle Eingaben an einem Ort.

Quellen:
  • MIDI über die Ton-Maschine (JACK, jedes Gerät einzeln)          → Socket /tmp/bardhero-spiel.sock
  • MIDI direkt (/dev/snd/midi*, DIN-Buchse /dev/ttyAMA0), falls JACK sie nicht hat
  • Zynthian-Tasten und Drehregler (Helfer tasten.py)              → gleicher Socket
  • Tastatur, Gamepad, Touch/Maus (pygame, im Hauptprogramm)

Jedes Ereignis bekommt einen genauen Zeitstempel (time.monotonic) – daraus rechnet das Spiel die Liedzeit.
Ereignis = (art, geraet, wert, zeit, extra)
  art: an · aus (Note) · cc · taste (Taste gedrückt/losgelassen, extra 1/0) · dreh · ton (Meldung der Ton-Maschine)
"""
import collections
import fcntl
import glob
import os
import re
import select
import socket
import struct
import sys
import termios
import threading
import time
import tty

SPIEL = os.environ.get("BH_SPIEL_SOCK", "/tmp/bardhero-spiel.sock")
TASTEN_SOCK = os.environ.get("BH_TASTEN_SOCK", "/tmp/bardhero-tasten.sock")
DIN = os.environ.get("BH_DIN", "/dev/ttyAMA0")
PROC = os.environ.get("BH_PROC", "/proc")
DIN_BELEGT_PAUSE = 10.0      # so oft wird nachgesehen, ob ein anderes Programm die Buchse wieder freigegeben hat

# Standard-Belegung der Hero-Spuren
MIDI_TONKLASSE = {0: 0, 2: 1, 4: 2, 5: 3, 7: 4}                 # C D E F G (jede Oktave)
ZYN_SPUREN = ["F1", "F2", "F3", "F4", "PLAY"]
TASTATUR_SPUREN = [["1", "a"], ["2", "s"], ["3", "d"], ["4", "f"], ["5", "g"], ["6", "h"]]
SPUR_NAMEN_MIDI = ["C", "D", "E", "F", "G"]


import gemeinsam                       # lädt zyngemeinsam (API 2: installiert oder Ersatzkopie, die neuere)

zyngemeinsam = gemeinsam.zg
zg_midi = zg_midiweg = zg_alsa = None
if zyngemeinsam is not None:           # API 2: DIN-Buchse über midi.DinLeser, Lämpchen über midiweg
    from zyngemeinsam import midi as zg_midi, midiweg as zg_midiweg, midi_alsa as zg_alsa
elif not os.environ.get("BH_OHNE_ZYNGEMEINSAM"):
    try:                               # Rückfall: ältere Bibliothek (API 1) – nur für die Baudrate
        import zyngemeinsam
        if getattr(zyngemeinsam, "API_VERSION", 0) < 1:
            raise ImportError
        from zyngemeinsam import midi as zg_midi
    except ImportError:
        zyngemeinsam = zg_midi = None
DIN_LESER = zg_midi is not None and hasattr(zg_midi, "DinLeser") and zg_midiweg is not None

BOOT_KONFIG = os.environ.get("BH_BOOT_KONFIG", "")      # leer = /boot/firmware/config.txt, dann /boot/config.txt
BAUD_FEHLER = "DIN-Buchse: 31250 Baud nicht einstellbar"


def _log(text):
    print(time.strftime("%F %T"), "Bard Hero:", text, file=sys.stderr, flush=True)   # landet im Journal des Dienstes


def overlay_midi_uart(pfad=None):
    """Overlay „midi-uart“ in der config.txt aktiv? True/False – None, wenn keine config.txt lesbar ist."""
    pfad = pfad or BOOT_KONFIG
    for p in ([pfad] if pfad else ["/boot/firmware/config.txt", "/boot/config.txt"]):
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                return re.search(r"^\s*dtoverlay\s*=\s*midi-uart", f.read(), re.M) is not None
        except OSError:
            continue
    return None


def baud_31250(fd):
    """Echte 31250 Baud über termios2/BOTHER (stty und termios kennen die Zahl nicht) – und nachlesen.
    → True nur, wenn die Schnittstelle danach wirklich 31250 meldet."""
    TCGETS2, TCSETS2, CBAUD, BOTHER = 0x802C542A, 0x402C542B, 0o010017, 0o010000
    st = struct.Struct("<4I B 19s 2I")
    try:
        roh = bytearray(st.size)
        fcntl.ioctl(fd, TCGETS2, roh)
        i, o, c, l_, line, cc, _, _ = st.unpack(bytes(roh))
        c = (c & ~CBAUD & ~(CBAUD << 16)) | BOTHER | (BOTHER << 16)
        fcntl.ioctl(fd, TCSETS2, st.pack(i, o, c, l_, line, cc, 31250, 31250))
        roh = bytearray(st.size)
        fcntl.ioctl(fd, TCGETS2, roh)
        w = st.unpack(bytes(roh))
        return w[6] == 31250 and w[7] == 31250
    except (OSError, struct.error, TypeError, ValueError):
        return False


def _din_baud_eingebaut(fd):
    """Rückfall, wenn zyngemeinsam fehlt – dieselbe Logik wie zyngemeinsam.midi.din_baud_einstellen:
      • Overlay midi-uart aktiv → 38400 einstellen (der Treiber macht daraus 31250 an der Buchse)
      • sonst echte 31250 über termios2/BOTHER, nachgelesen
      • klappt das nicht: ok = False – NIE still auf 38400 (ohne Overlay käme nur Kauderwelsch an)
    → {"ok", "overlay", "baud", "text"}"""
    overlay = overlay_midi_uart()
    unbekannt = overlay is None
    if unbekannt:
        overlay = True                 # wie das Zynthian-Abbild (setzt das Overlay) – steht aber im Text
    try:
        tty.setraw(fd)
    except (termios.error, OSError):
        return {"ok": False, "overlay": overlay, "baud": "", "text": "keine serielle Schnittstelle"}
    if overlay:
        try:
            a = termios.tcgetattr(fd)
            a[4] = a[5] = termios.B38400
            termios.tcsetattr(fd, termios.TCSANOW, a)
            ok = termios.tcgetattr(fd)[4] == termios.B38400
        except (termios.error, OSError):
            ok = False
        text = "31250 Baud (Overlay midi-uart, eingestellt 38400)" if ok else "38400 ließ sich nicht einstellen"
        if unbekannt:
            text += " · config.txt nicht lesbar – Overlay angenommen"
        return {"ok": ok, "overlay": True, "baud": "31250" if ok else "", "text": text}
    if baud_31250(fd):
        return {"ok": True, "overlay": False, "baud": "31250", "text": "31250 Baud (termios2)"}
    return {"ok": False, "overlay": False, "baud": "", "text": "kein Overlay midi-uart und termios2 abgelehnt"}


def din_baud_einstellen(fd):
    """DIE Stelle für die Geschwindigkeit der DIN-Buchse: zyngemeinsam, wenn da – sonst der eingebaute Rückfall."""
    if zg_midi is not None and hasattr(zg_midi, "din_baud_einstellen"):
        try:
            erg = zg_midi.din_baud_einstellen(fd)
            if isinstance(erg, dict) and "ok" in erg:
                erg.setdefault("text", "")
                erg["quelle"] = "zyngemeinsam"
                return erg
        except Exception as e:                       # Fehler in der Bibliothek → lieber selbst einstellen
            _log(f"zyngemeinsam.midi.din_baud_einstellen: {e} – nehme eingebaute Logik")
    erg = _din_baud_eingebaut(fd)
    erg["quelle"] = "eingebaut"
    return erg


def tty_benutzer(pfad, ich=None):
    """Welche anderen Programme haben die Buchse offen? (ttymidi, MIDI-Verteiler, Tekk-Maschine …) – zwei Leser an
    einer seriellen Buchse teilen sich die Bytes zufällig, Noten kämen zerstückelt an. → [(pid, name)]"""
    if zg_midi is not None and hasattr(zg_midi, "tty_benutzer"):
        try:
            return list(zg_midi.tty_benutzer(pfad, ich))
        except Exception:
            pass
    ich = os.getpid() if ich is None else ich
    try:
        ziel = os.path.realpath(pfad)
    except OSError:
        return []
    erg = []
    try:
        pids = [int(p) for p in os.listdir(PROC) if p.isdigit()]
    except OSError:
        return []
    for pid in pids:
        if pid == ich:
            continue
        try:
            for fd in os.listdir(f"{PROC}/{pid}/fd"):
                try:
                    if os.readlink(f"{PROC}/{pid}/fd/{fd}") == ziel:
                        try:
                            with open(f"{PROC}/{pid}/comm", encoding="utf-8", errors="replace") as f:
                                name = f.read().strip() or str(pid)
                        except OSError:
                            name = str(pid)
                        erg.append((pid, name))
                        break
                except OSError:
                    continue
        except OSError:
            continue
    return erg


class MidiParser:
    """Rohe MIDI-Bytes → Nachrichten (mit Running Status, SysEx und Clock werden übergangen)."""

    def __init__(self):
        self.status = 0
        self.daten = []
        self.sysex = False

    def futter(self, bytes_):
        raus = []
        for b in bytes_:
            if b >= 0xF8:
                continue
            if b == 0xF0:
                self.sysex = True
                continue
            if b == 0xF7:
                self.sysex = False
                continue
            if self.sysex:
                continue
            if b & 0x80:
                self.status = b
                self.daten = []
                continue
            if not self.status:
                continue
            self.daten.append(b)
            typ = self.status & 0xF0
            braucht = 1 if typ in (0xC0, 0xD0) else 2
            if len(self.daten) == braucht:
                raus.append(bytes([self.status] + self.daten))
                self.daten = []
        return raus


class Eingaben:
    def __init__(self):
        self.q = collections.deque(maxlen=2000)
        self.geraete = {}                  # id → Anzeigename
        self.ton_meldungen = collections.deque(maxlen=50)
        self.laeuft = True
        self.jack_midi = False
        self.letzte = collections.deque(maxlen=64)    # (zeit, bytes, geraet) – zum Erkennen doppelter Wege
        self.doppelt = collections.Counter()
        self.ignoriert = set()
        self.lock = threading.Lock()
        self.kanal = None                  # None = alle MIDI-Kanäle, sonst 0–15
        self.monitor = collections.deque(maxlen=14)   # (zeit, quelle, kanal, bytes, angenommen)
        self.status = {}                   # Quelle → Zustand (für „MIDI prüfen“)
        self.jack_quellen = []
        self.din_baud = ""
        self.din_einstellung = None        # Ergebnis von din_baud_einstellen
        self.din_fehler = ""               # laut im Bild (App.schritt) und im Protokoll
        self.din_naechster = 0.0
        self.din_bytes = self.din_msgs = 0
        # gemeinsame Bibliothek (API 2): EIN Leser an der DIN-Buchse (midi.DinLeser, mit Thru aus dem MIDI-Weg) –
        # läuft der gemeinsame MIDI-Verteiler, meldet sich Bard Hero dort an (midi.Anmeldung) statt selbst zu lesen.
        self.din_leser = None
        self.anmeldung = None
        self.clock_zeit = 0.0              # time.time() des letzten Clock-Schlags an der DIN-Buchse (für die Leiste)
        self.noten_hoerer = None           # f(anschluss, bytes) – z. B. der Bühnen-Check (aus dem Lese-Faden!)
        self.takt_hoerer = None            # f() bei jedem Clock-Schlag (aus dem Lese-Faden!)
        try:
            os.remove(SPIEL)
        except OSError:
            pass
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        self.sock.bind(SPIEL)
        self.sock_tasten = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        threading.Thread(target=self._socket, daemon=True).start()
        threading.Thread(target=self._roh, daemon=True).start()

    # ---- MIDI-Nachricht → Ereignis ----
    @staticmethod
    def anschluss(quelle):
        """Name einer Quelle → Anschluss im MIDI-Weg („din“ oder „usb:<schlüssel>“)."""
        if quelle == "MIDI-Buchse" or re.search(r"ttymidi|serial|uart|\bDIN\b", quelle, re.I):
            return "din"
        return "usb:" + (zg_alsa.schluessel(quelle.replace("_", " ")) if zg_alsa else quelle.lower())

    def _midi(self, t, quelle, daten, aktivitaet=True):
        if len(daten) < 2:
            return
        if aktivitaet and zg_midiweg is not None:      # Lämpchen + Selbsterkennung (nur Speicher, darf aus dem Faden)
            try:
                zg_midiweg.aktivitaet(self.anschluss(quelle), daten)
            except Exception:
                pass
        h = self.noten_hoerer
        if h is not None:
            try:
                h(self.anschluss(quelle), daten)
            except Exception:
                pass
        st = daten[0] & 0xF0
        ch = daten[0] & 0x0F
        geraet = f"midi:{quelle}:{ch + 1}"
        angenommen = self.kanal is None or ch == self.kanal
        if st in (0x80, 0x90, 0xB0, 0xE0):
            self.monitor.append((t, quelle, ch, daten, angenommen))
        if not angenommen:
            return
        # gleiche Nachricht kurz vorher über einen anderen Weg? (JACK und direkt zugleich) → zweiten Weg stilllegen
        if geraet in self.ignoriert:
            return
        for (t2, d2, g2) in self.letzte:
            if d2 == daten and g2 != geraet and abs(t - t2) < 0.03 and g2.split(":")[1] != quelle:
                self.doppelt[geraet] += 1
                if self.doppelt[geraet] >= 3:
                    self.ignoriert.add(geraet)
                return
        self.letzte.append((t, daten, geraet))
        if geraet not in self.geraete:
            self.geraete[geraet] = quelle.replace("_", " ") + (f" · Kanal {ch + 1}" if ch else "")
        if st == 0x90 and len(daten) >= 3 and daten[2] > 0:
            self.q.append(("an", geraet, daten[1], t, daten[2]))
        elif st == 0x80 or (st == 0x90 and len(daten) >= 3):
            self.q.append(("aus", geraet, daten[1], t, 0))
        elif st == 0xB0 and len(daten) >= 3:
            self.q.append(("cc", geraet, daten[1], t, daten[2]))
        elif st == 0xE0 and len(daten) >= 3:
            wert = ((daten[2] << 7) | daten[1]) - 8192
            self.q.append(("cc", geraet, -1, t, wert))

    def _socket(self):
        while self.laeuft:
            try:
                d = self.sock.recv(4096).decode("utf-8", "replace")
            except OSError:
                time.sleep(0.1)
                continue
            teile = d.split(" ")
            art = teile[0]
            try:
                if art == "M" and len(teile) >= 4:
                    self.jack_midi = True
                    self._midi(float(teile[1]), teile[2], bytes.fromhex(teile[3]))
                elif art == "T" and len(teile) >= 3:          # Zynthian-Taste
                    t = float(teile[3]) if len(teile) > 3 else time.monotonic()
                    self.q.append(("taste", "zyn", teile[1], t, int(teile[2])))
                    self.geraete.setdefault("zyn", "Zynthian-Tasten")
                elif art == "D" and len(teile) >= 3:          # Drehregler
                    self.q.append(("dreh", "zyn", int(teile[1]), time.monotonic(), int(teile[2])))
                elif art == "G":                              # neues Gerät bei JACK
                    self.jack_midi = True
                    self.jack_quellen.append(d[2:])
                    self.ton_meldungen.append(d)
                else:
                    self.ton_meldungen.append(d)
            except (ValueError, IndexError):
                pass

    # ---- MIDI direkt (ohne JACK) ----
    def _roh(self):
        offen = {}                 # pfad → (fd, parser, name)
        parser = {}
        zuletzt = 0.0
        while self.laeuft:
            jetzt = time.monotonic()
            if jetzt - zuletzt > 2.0:
                zuletzt = jetzt
                for pfad, name in self._roh_geraete():
                    if pfad in offen:
                        continue
                    try:
                        if pfad == DIN:
                            fd = self._din_oeffnen(pfad, name)
                            if fd is None:
                                continue
                        else:
                            fd = os.open(pfad, os.O_RDONLY | os.O_NONBLOCK)
                            self.status[name] = f"offen ({pfad})"
                        offen[pfad] = (fd, name)
                        parser[pfad] = MidiParser()
                    except OSError as e:
                        offen[pfad] = (None, name)          # belegt (z. B. von JACK) – nicht nochmal versuchen
                        self.status[name] = "belegt (läuft über JACK)" if e.errno == 16 else f"geht nicht: {e.strerror}"
                # verschwundene Geräte
                for pfad in list(offen):
                    if not os.path.exists(pfad):
                        fd = offen.pop(pfad)[0]
                        if fd is not None:
                            os.close(fd)
            if DIN_LESER and jetzt - getattr(self, "_din_geschaut", 0.0) > 2.0:
                self._din_geschaut = jetzt
                self._din_gemeinsam()
            fds = {v[0]: k for k, v in offen.items() if v[0] is not None}
            if self.anmeldung is not None:
                fds[self.anmeldung.fd()] = "verteiler"
            if not fds:
                time.sleep(0.5)
                continue
            try:
                r, _, _ = select.select(list(fds), [], [], 0.25)
            except (OSError, ValueError):
                time.sleep(0.2)
                continue
            t = time.monotonic()
            for fd in r:
                pfad = fds[fd]
                if pfad == "verteiler":
                    self._verteiler_holen()
                    continue
                try:
                    daten = os.read(fd, 256)
                except OSError:
                    os.close(fd)
                    offen[pfad] = (None, offen[pfad][1])
                    continue
                msgs = parser[pfad].futter(daten)
                for msg in msgs:
                    self._midi(t, offen[pfad][1], msg)
                if pfad == DIN:
                    self._din_pruefen(pfad, len(daten), len(msgs))

    def _din_oeffnen(self, pfad, name):
        """DIN-Buchse öffnen und auf 31250 Baud stellen. → fd oder None (dann steht der Grund in status/din_fehler).
        Hält schon ein anderes Programm die Buchse, wird sie nicht geöffnet – nie zwei Leser."""
        jetzt = time.monotonic()
        if jetzt < self.din_naechster:
            return None
        andere = tty_benutzer(pfad)
        if andere:
            self.din_naechster = jetzt + DIN_BELEGT_PAUSE
            namen = ", ".join(sorted({n for _, n in andere}))
            self.status[name] = f"belegt von {namen} – Bard Hero liest nicht mit"
            return None
        fd = os.open(pfad, os.O_RDONLY | os.O_NONBLOCK | os.O_NOCTTY)
        erg = din_baud_einstellen(fd)
        self.din_einstellung = erg
        if not erg.get("ok"):
            os.close(fd)
            self.din_naechster = jetzt + DIN_BELEGT_PAUSE * 6        # nicht dauernd neu versuchen
            text = f"{BAUD_FEHLER} ({erg.get('text') or 'unbekannt'})"
            self.status[name] = "31250 Baud nicht einstellbar!"          # kurz – Einzelheiten in din_fehler
            if self.din_fehler != text:
                _log(text)
            self.din_fehler = text
            return None
        self.din_fehler = ""
        self.din_baud = erg.get("baud", "31250")
        self.status[name] = f"offen ({pfad}, 31250 Baud)"
        _log(f"DIN-Buchse {pfad}: {erg.get('text')} [{erg.get('quelle')}]")
        return fd

    # ---- DIN-Buchse über die gemeinsame Bibliothek ----
    def _din_gemeinsam(self):
        """Alle 2 s: Verteiler da → anmelden; sonst EIN eigener DinLeser (wartet von selbst, solange ttymidi o. a. die
        Buchse hat – nie zwei Leser). Hat JACK die Buchse schon (ttymidi), liest der DinLeser nicht mit."""
        try:
            verteiler = zg_midi.stand_lesen() is not None
        except Exception:
            verteiler = False
        if verteiler:
            if self.din_leser is not None:
                self.din_leser.stop()
                self.din_leser = None
            if self.anmeldung is None:
                try:
                    self.anmeldung = zg_midi.Anmeldung("bardhero", quellen=["din"], arten=["kanal", "takt"])
                    _log("DIN-Buchse: über den gemeinsamen MIDI-Verteiler")
                except OSError as e:
                    self.status["MIDI-Buchse"] = f"Verteiler: {e.strerror}"
            if self.anmeldung is not None:
                self.status["MIDI-Buchse"] = "offen (über den gemeinsamen MIDI-Verteiler)"
            return
        if self.anmeldung is not None:
            self.anmeldung.ende()
            self.anmeldung = None
        if not DIN or not os.path.exists(DIN) or self.jack_midi_din():
            if self.din_leser is not None:
                self.din_leser.stop()
                self.din_leser = None
            return
        if self.din_leser is None:
            self.din_leser = zg_midi.DinLeser(DIN, bei_nachricht=self._din_nachricht, bei_takt=self._din_takt,
                                              melden=_log, neu_oeffnen_s=DIN_BELEGT_PAUSE)
            self.din_leser.start()
        z = self.din_leser.zustand
        baud = self.din_leser.baud or {}
        if self.din_leser.fd is not None and baud and not baud.get("ok"):
            text = f"{BAUD_FEHLER} ({baud.get('text') or 'unbekannt'})"
            self.status["MIDI-Buchse"] = "31250 Baud nicht einstellbar!"
            self.din_fehler = text
        elif z.startswith("offen"):
            self.status["MIDI-Buchse"] = f"offen ({DIN}, {baud.get('text') or '31250 Baud'})"
            self.din_baud = baud.get("baud", "31250")
            self.din_fehler = ""
            self.din_einstellung = baud
        elif z.startswith("wartet"):
            self.status["MIDI-Buchse"] = z.replace("wartet (liest gerade: ", "belegt von ").rstrip(")") + \
                " – Bard Hero liest nicht mit"
        else:
            self.status["MIDI-Buchse"] = z

    def _din_nachricht(self, m, t):
        """Rückruf des DinLeser (Lese-Faden): Aktivität hat der Leser schon gemeldet."""
        self._midi(time.monotonic(), "MIDI-Buchse", m, aktivitaet=False)

    def _din_takt(self, b, t):
        if b == 0xF8:
            self.clock_zeit = t
            h = self.takt_hoerer
            if h is not None:
                try:
                    h()
                except Exception:
                    pass

    def _verteiler_holen(self):
        try:
            for quelle, zeit, d in self.anmeldung.holen():
                if not d:
                    continue
                if d[0] >= 0xF8:
                    if zg_midiweg is not None:
                        zg_midiweg.aktivitaet(quelle, d, zeit)
                    self._din_takt(d[0], zeit)
                elif quelle == "din":
                    if zg_midiweg is not None:
                        zg_midiweg.aktivitaet("din", d, zeit)
                    self._midi(time.monotonic(), "MIDI-Buchse", d, aktivitaet=False)
        except Exception:
            pass

    def din_senden(self, daten):
        """An den DIN-Ausgang (Streichfett) – nur über den eigenen Leser oder den Verteiler, nie ins Leere.
        → True/False, None = es gibt gerade keinen Weg zur Buchse."""
        if self.anmeldung is not None:
            return self.anmeldung.senden("din", daten)
        lz = self.din_leser
        if lz is None or lz.fd is None:
            return None
        return lz.senden(daten)

    def _din_pruefen(self, pfad, nbytes, nmsgs):
        """Kommen an der DIN-Buchse Bytes, aber keine gültigen Nachrichten, stimmt etwas nicht. Früher wurde hier
        blind zwischen 31250 und 38400 umgeschaltet – das ergab ohne Overlay Kauderwelsch. Jetzt nur laut melden."""
        self.din_bytes += nbytes
        self.din_msgs += nmsgs
        if self.din_msgs == 0 and self.din_bytes >= 24:
            text = "DIN-Buchse: nur Datensalat – Kabel oder Baudrate prüfen"
            self.status["MIDI-Buchse"] = "offen, aber Datensalat – Kabel prüfen"
            if self.din_fehler != text:
                _log(text)
            self.din_fehler = text
            self.din_bytes = 0
        elif self.din_msgs and self.din_bytes > 10000:
            self.din_bytes = self.din_msgs = 1

    def _roh_geraete(self):
        raus = []
        try:
            with open("/proc/asound/cards", encoding="utf-8") as f:
                karten = {int(m.group(1)): m.group(3).strip() for m in
                          re.finditer(r"^\s*(\d+)\s+\[(\S+)\s*\]:\s*(.*)$", f.read(), re.M)}
        except OSError:
            karten = {}
        for p in sorted(glob.glob("/dev/snd/midiC*D*")):
            m = re.search(r"midiC(\d+)D(\d+)", p)
            name = karten.get(int(m.group(1)), p) if m else p
            if re.search(r"VirMIDI|Virtual|Midi Through", name, re.I):
                continue
            name = name.split(" - ")[-1].strip() or name
            raus.append((p, name.replace(" ", "_")[:32]))
        if DIN and os.path.exists(DIN) and not self.jack_midi_din() and not DIN_LESER:
            raus.append((DIN, "MIDI-Buchse"))
        return raus

    def jack_midi_din(self):
        return any(re.search(r"ttymidi|serial|uart|\bDIN\b", q, re.I) for q in self.jack_quellen)

    # ---- Zynthian-LEDs ----
    def led(self, name, rgb):
        try:
            self.sock_tasten.sendto(f"L {name} {rgb[0]} {rgb[1]} {rgb[2]}".encode(), TASTEN_SOCK)
        except OSError:
            pass

    def leds_alle(self, rgb):
        try:
            self.sock_tasten.sendto(f"A {rgb[0]} {rgb[1]} {rgb[2]}".encode(), TASTEN_SOCK)
        except OSError:
            pass

    def holen(self):
        raus = []
        while self.q:
            raus.append(self.q.popleft())
        return raus

    def ende(self):
        self.laeuft = False
        if self.din_leser is not None:
            self.din_leser.stop()
        if self.anmeldung is not None:
            self.anmeldung.ende()
        try:
            self.sock.close()
        except OSError:
            pass


# ---------------------------------------------------------------------------------------------------------
# Was bedeutet ein Ereignis? (Menü-Steuerung und Spuren)
# ---------------------------------------------------------------------------------------------------------
ZYN_NAV = {"UP": "hoch", "DOWN": "runter", "LEFT": "links", "RIGHT": "rechts", "SEL": "ok", "BACK": "zurueck",
           "MENU": "menue", "DREH1": "ok", "DREH2": "ok", "DREH3": "ok", "DREH4": "ok"}
TASTATUR_NAV = {"up": "hoch", "down": "runter", "left": "links", "right": "rechts", "return": "ok", "enter": "ok",
                "space": "ok", "escape": "zurueck", "backspace": "zurueck", "tab": "menue"}
MIDI_NAV = {0: "hoch", 2: "runter", 4: "links", 5: "rechts", 7: "ok", 9: "zurueck"}   # C D E F G A


def navigation(ev):
    """Ereignis → hoch/runter/links/rechts/ok/zurueck/menue, ('dreh', ±n) oder None."""
    art, geraet, wert, t, extra = ev
    if art == "taste" and extra:
        if geraet == "zyn":
            return ZYN_NAV.get(wert)
        if geraet == "tast":
            return TASTATUR_NAV.get(wert)
        if geraet.startswith("pad"):
            return {"hoch": "hoch", "runter": "runter", "links": "links", "rechts": "rechts", "0": "ok",
                    "1": "zurueck", "7": "menue", "9": "menue"}.get(str(wert))
    if art == "an":
        return MIDI_NAV.get(wert % 12)
    if art == "dreh":
        return ("dreh", extra)
    return None


def belegung_von(belegung, geraet):
    """Angelernte Belegung eines Geräts (MIDI: unabhängig vom Kanal)."""
    if not geraet:
        return None
    return belegung.get(geraet) or belegung.get(geraet.rsplit(":", 1)[0] if geraet.startswith("midi:") else geraet)


def hero_spur(ev, belegung, anzahl=5):
    """Ereignis → (Spur, gedrückt?) im Hero-Modus. belegung: {geraet: {schlüssel: spur}} (angelernt)."""
    art, geraet, wert, t, extra = ev
    eigen = belegung_von(belegung, geraet)
    if art in ("an", "aus"):
        gedrueckt = art == "an"
        if eigen:
            s = eigen.get(str(wert))
            if s is None:
                s = eigen.get("k" + str(wert % 12))
        else:
            s = MIDI_TONKLASSE.get(wert % 12)
        return (s, gedrueckt) if s is not None and s < anzahl else (None, gedrueckt)
    if art == "taste":
        if eigen:
            s = eigen.get(str(wert))
        elif geraet == "zyn":
            s = ZYN_SPUREN.index(wert) if wert in ZYN_SPUREN else None
        elif geraet == "tast":
            s = next((i for i, k in enumerate(TASTATUR_SPUREN) if wert in k), None)
        elif geraet.startswith("pad"):
            s = int(wert) if str(wert).isdigit() else None
        else:
            s = None
        return (s, bool(extra)) if s is not None and s < anzahl else (None, bool(extra))
    return (None, False)


def barden_ton(ev):
    """Barden-Modus: Notenereignis → (Tonklasse, gedrückt?)."""
    art, geraet, wert, t, extra = ev
    if art in ("an", "aus"):
        return wert % 12, art == "an"
    return None, False
