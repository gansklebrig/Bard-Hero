# -*- coding: utf-8 -*-
"""
Bard Hero – Aufnahme (REC 5 s halten = starten / stoppen).

Aufgenommen wird, was aus dem Zynthian kommt (system:playback_1/2 – Band, Melodie, Mikrofon, Effekt-Geräusche), als
WAV in <daten>/aufnahmen/bardhero-<datum>.wav. Das macht jack_capture (gehört zum Zynthian, die Zynthian-Oberfläche
nimmt damit auf) in einem eigenen Prozess – die Ton-Maschine von Bard Hero schreibt nie selbst auf die Karte, im
Ton-Faden passiert dafür nichts.

Platz: vor dem Start wird geprüft, ob mindestens PLATZ_MIN_GB frei sind; während der Aufnahme alle 10 s – fällt der
Platz darunter, hört die Aufnahme von selbst auf (die Datei bis dahin bleibt). Stereo, 48 kHz, 16 bit ≈ 0,7 GB je
Stunde.

Gesperrt im Dauertest (keine Aufnahmen). Fehlt jack_capture (Tests, PC), sagt die Meldung das – sonst passiert nichts.
"""
import os
import shutil
import signal
import subprocess
import time

PLATZ_MIN_GB = float(os.environ.get("BH_AUFNAHME_PLATZ_GB", "2"))
PROGRAMM = os.environ.get("BH_JACK_CAPTURE", "jack_capture")
GB_JE_STUNDE = 0.7


class Aufnahme:
    def __init__(self, daten, protokoll=None):
        self.ordner = os.path.join(daten, "aufnahmen")
        self.proc = None
        self.datei = ""
        self.seit = 0.0
        self.geschaut = 0.0
        self.protokoll = protokoll or (lambda t: None)

    @property
    def laeuft(self):
        return self.proc is not None and self.proc.poll() is None

    def frei_gb(self):
        try:
            os.makedirs(self.ordner, exist_ok=True)
            return shutil.disk_usage(self.ordner).free / 1e9
        except OSError:
            return 0.0

    def umschalten(self):
        """→ Satz für die Meldung."""
        return self.stoppen() if self.laeuft else self.starten()

    def starten(self):
        if self.laeuft:
            return "Aufnahme läuft schon"
        if not shutil.which(PROGRAMM):
            return "Aufnahme geht hier nicht (jack_capture fehlt)"
        frei = self.frei_gb()
        if frei < PLATZ_MIN_GB:
            return f"Zu wenig Platz für eine Aufnahme ({frei:.1f} GB frei, mindestens {PLATZ_MIN_GB:.0f} GB)".replace(".", ",")
        self.datei = os.path.join(self.ordner, time.strftime("bardhero-%Y-%m-%d_%H-%M-%S.wav"))
        cmd = [PROGRAMM, "-f", "wav", "-b", "16", "-dc", self.datei]      # ohne -p: was an system:playback geht
        if shutil.which("nice"):
            cmd = ["nice", "-n", "5"] + cmd
        try:
            self.proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                         stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError as e:
            self.proc = None
            return f"Aufnahme startet nicht: {e.strerror}"
        self.seit = time.monotonic()
        self.protokoll(f"Aufnahme: {self.datei} ({frei:.1f} GB frei ≈ {frei / GB_JE_STUNDE:.0f} h)")
        return f"Aufnahme läuft · {os.path.basename(self.datei)}"

    def stoppen(self, grund=""):
        p, self.proc = self.proc, None
        if p is None:
            return "keine Aufnahme"
        try:
            os.killpg(p.pid, signal.SIGINT)        # jack_capture schreibt die Datei sauber zu Ende
        except OSError:
            pass
        try:
            p.wait(timeout=0.2)                    # nur kurz: nie die Oberfläche anhalten
        except subprocess.TimeoutExpired:
            pass
        dauer = time.monotonic() - self.seit
        self.protokoll(f"Aufnahme gestoppt nach {dauer:.0f} s{(' – ' + grund) if grund else ''}")
        return f"Aufnahme gespeichert ({int(dauer // 60)}:{int(dauer % 60):02d} min){(' – ' + grund) if grund else ''}"

    def schritt(self):
        """Im Bildtakt: alle 10 s den Platz prüfen. → Meldung oder None"""
        if self.proc is None:
            return None
        if self.proc.poll() is not None:
            self.proc = None
            return "Aufnahme hat aufgehört (jack_capture beendet)"
        jetzt = time.monotonic()
        if jetzt - self.geschaut > 10:
            self.geschaut = jetzt
            if self.frei_gb() < PLATZ_MIN_GB * 0.5:
                return self.stoppen("Karte fast voll")
        return None

    def dauer_text(self):
        if not self.laeuft:
            return ""
        d = time.monotonic() - self.seit
        return f"{int(d // 60)}:{int(d % 60):02d}"
