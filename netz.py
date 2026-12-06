# -*- coding: utf-8 -*-
"""
Bard Hero – WLAN und Netzwerk über den NetworkManager (nmcli), wie die Tekk-Maschine (netz.py) und ZynSimple
(dj/wlan.py). Bard Hero läuft im Vollbild statt der Zynthian-Oberfläche – darum gibt es hier: aktuelles Netz und
IP-Adresse zeigen, Netze in der Nähe suchen, mit einem Netz verbinden (gespeichert, offen oder mit Passwort) –
auch mitten im Auftritt, ohne Bard Hero zu beenden; der Ton läuft dabei weiter.

Regeln:
- Alles, was nmcli fragt, läuft in einem Hintergrund-Faden (Verwalter) mit Zeitgrenze – die Oberfläche wartet nie.
- Das Netz, über das der Zynthian gerade verbunden ist, wird nie gelöscht. Klappt ein neuer Versuch nicht, geht es
  zurück aufs vorige Netz; ein neu angelegtes, nicht funktionierendes Profil wird wieder entfernt.
- Nach erfolgreichem Verbinden: das Netz verbindet sich künftig von selbst, mit der höchsten Priorität, und gibt nach
  Fehlversuchen nie auf (wie „hartnäckig verbinden“ in ZynSimple).
- Passwörter werden nie protokolliert und nie angezeigt; Fehlermeldungen werden vorsichtshalber davon gereinigt.

Für Tests: BH_NMCLI (Pfad zu einer nmcli-Attrappe), BH_NETZ_ZEIT (Sekunden fürs Verbinden), BH_NETZ_PUFFER.
"""
import fcntl
import os
import re
import shutil
import socket
import struct
import subprocess
import threading
import time

NMCLI = os.environ.get("BH_NMCLI", "nmcli")
ZEIT = int(float(os.environ.get("BH_NETZ_ZEIT", "40")))           # so lange darf das Verbinden dauern
PUFFER = float(os.environ.get("BH_NETZ_PUFFER", "8"))             # dazu: Luft, bis nmcli selbst abgebrochen wird
PRIO_MAX = 90
GRUENDE = {"passwort": "Passwort falsch", "weg": "Netz nicht erreichbar", "zeit": "keine Antwort (Zeit überschritten)",
           "fehlt": "WLAN-Verwaltung (nmcli) fehlt auf diesem Gerät", "kurz": "Passwort braucht 8 bis 63 Zeichen",
           "firma": "Firmen-Netz mit Anmeldung (802.1X) – geht hier nicht", "wep": "altes WEP-Netz – wird nicht unterstützt",
           "sonst": "Verbinden ging nicht"}


class Fehler(ValueError):
    pass


# ---------------------------------------------------------------------------------------------------------
# LAN (Netzwerkkabel): nur /sys und ein ioctl – kein nmcli, wartet nie (darf in die Oberfläche).
# Eingerichtet wird das LAN von ZynSimple (dj/lan.py: Kabel-Profil, LAN vor WLAN); hier wird es nur angezeigt.
# ---------------------------------------------------------------------------------------------------------
SYS_NET = os.environ.get("BH_SYS_NET", "/sys/class/net")


def _sys(pfad):
    try:
        with open(pfad, encoding="ascii", errors="replace") as f:
            return f.read().strip()
    except OSError:                      # carrier ist bei abgeschaltetem Anschluss nicht lesbar
        return None


def lan_stand():
    """→ {da, kabel, ip, mbit}"""
    g = next((n for n in ("eth0", "end0") if os.path.isdir(os.path.join(SYS_NET, n))), "")
    if not g:
        return {"da": False, "kabel": False, "ip": "", "mbit": 0}
    b = os.path.join(SYS_NET, g)
    kabel = _sys(os.path.join(b, "carrier")) == "1"
    ip, mbit = "", 0
    if kabel:
        try:
            mbit = max(0, int(_sys(os.path.join(b, "speed")) or 0))
        except ValueError:
            pass
        if os.path.isfile(os.path.join(b, "ip4")):                  # nur im nachgebauten /sys der Tests
            ip = _sys(os.path.join(b, "ip4")) or ""
        else:
            try:
                so = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                try:
                    ip = socket.inet_ntoa(fcntl.ioctl(so.fileno(), 0x8915, struct.pack("256s", g.encode()))[20:24])
                finally:
                    so.close()
            except OSError:
                ip = ""
    return {"da": True, "kabel": kabel, "ip": ip, "mbit": mbit}


def lan_text(st):
    """„LAN: verbunden · IP … · 1000 Mbit/s“ · „LAN: Kabel steckt – wartet auf eine Adresse“ · „LAN: kein Kabel“"""
    if not st.get("da"):
        return "LAN: kein Anschluss"
    if not st.get("kabel"):
        return "LAN: kein Kabel"
    if not st.get("ip"):
        return "LAN: Kabel steckt – wartet auf eine Adresse"
    return f"LAN: verbunden · IP {st['ip']}" + (f" · {st['mbit']} Mbit/s" if st.get("mbit") else "")


def _nm(*args, zeit=20):
    """nmcli aufrufen → (Rückgabewert, Ausgabe). Kein nmcli → 127, keine Antwort → 124."""
    try:
        r = subprocess.run([NMCLI] + [str(a) for a in args], capture_output=True, text=True, timeout=zeit,
                           env=dict(os.environ, LC_ALL="C", LANG="C"), stdin=subprocess.DEVNULL)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except FileNotFoundError:
        return 127, "nmcli fehlt"
    except subprocess.TimeoutExpired:
        return 124, "keine Antwort vom NetworkManager"
    except OSError as e:
        return 126, str(e)


def _felder(zeile):
    """Eine Zeile aus „nmcli -t“ zerlegen (Trenner „:“, im Text als „\\:“ geschützt)."""
    erg, akt, i = [], "", 0
    while i < len(zeile):
        c = zeile[i]
        if c == "\\" and i + 1 < len(zeile):
            akt += zeile[i + 1]
            i += 2
            continue
        if c == ":":
            erg.append(akt)
            akt = ""
        else:
            akt += c
        i += 1
    erg.append(akt)
    return erg


def da():
    return bool(shutil.which(NMCLI)) or os.path.isfile(NMCLI)


def sicherheit_art(sicherheit):
    """SECURITY-Feld von nmcli → offen · wpa · wpa3 · firma · wep"""
    s = (sicherheit or "").strip().upper()
    if s in ("", "--"):
        return "offen"
    if "802.1X" in s or "EAP" in s:
        return "firma"
    if "WPA3" in s and "WPA2" not in s and "WPA1" not in s:
        return "wpa3"
    if "WPA" in s or "SAE" in s or "PSK" in s:
        return "wpa"
    if "WEP" in s:
        return "wep"
    return "wpa"


def gespeichert():
    """Alle gespeicherten WLAN-Profile, das aktive und bevorzugte zuerst."""
    rc, aus = _nm("-t", "-f", "NAME,UUID,TYPE,AUTOCONNECT,AUTOCONNECT-PRIORITY,ACTIVE", "con", "show")
    if rc != 0:
        raise Fehler(aus.strip()[-200:] or "nmcli antwortet nicht")
    netze = []
    for z in aus.splitlines():
        f = _felder(z)
        if len(f) < 6 or f[2] != "802-11-wireless":
            continue
        n = {"name": f[0], "uuid": f[1], "auto": f[3] == "yes", "prio": int(f[4]) if f[4].lstrip("-").isdigit() else 0,
             "aktiv": f[5] == "yes", "ssid": f[0], "art": "netz"}
        rc2, aus2 = _nm("-g", "802-11-wireless.ssid,802-11-wireless.mode", "con", "show", f[1])
        if rc2 == 0:
            w = aus2.splitlines() + ["", ""]
            n["ssid"] = w[0].replace("\\:", ":") or f[0]
            if w[1].strip() == "ap":
                n["art"] = "eigener-hotspot"            # der Zynthian spannt selbst ein Netz auf
        netze.append(n)
    netze.sort(key=lambda n: (-n["aktiv"], -n["prio"], n["name"].lower()))
    return netze


def in_der_naehe(neu_suchen=True):
    """Netze, die der Zynthian gerade sieht (stärkstes zuerst, jeder Name einmal)."""
    rc, aus = _nm("-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "dev", "wifi", "list", "--rescan", "yes" if neu_suchen else "no", zeit=30)
    if rc != 0:
        raise Fehler(aus.strip()[-200:] or "Suche fehlgeschlagen")
    beste = {}
    for z in aus.splitlines():
        f = _felder(z)
        if len(f) < 4 or not f[1]:
            continue                                     # versteckte Netze (ohne Namen) zeigen wir nicht
        e = {"ssid": f[1], "staerke": int(f[2]) if f[2].isdigit() else 0, "sicherheit": f[3].strip(),
             "art": sicherheit_art(f[3]), "verbunden": f[0].strip() == "*"}
        e["offen"] = e["art"] == "offen"
        alt = beste.get(f[1])
        if alt is None or e["verbunden"] or (e["staerke"] > alt["staerke"] and not alt["verbunden"]):
            beste[f[1]] = e
    return sorted(beste.values(), key=lambda e: -e["staerke"])


def _ip_von(geraet):
    rc, aus = _nm("-g", "IP4.ADDRESS", "dev", "show", geraet)
    if rc != 0:
        return ""
    for teil in aus.replace("|", "\n").split():
        teil = teil.strip()
        if re.match(r"^\d+\.\d+\.\d+\.\d+(/\d+)?$", teil):
            return teil.split("/")[0]
    return ""


def ip_schnell():
    """Die eigene IP-Adresse ohne nmcli und ohne etwas zu senden (UDP-„Verbindung“ wählt nur die Route)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.settimeout(0.2)
            s.connect(("10.255.255.255", 1))
            ip = s.getsockname()[0]
        finally:
            s.close()
        return "" if ip.startswith("127.") or ip == "0.0.0.0" else ip
    except OSError:
        return ""


def geraete():
    """WLAN- und Kabel-Anschlüsse: [{geraet, art (wifi/ethernet), verbunden, profil}]"""
    rc, aus = _nm("-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "dev", "status")
    if rc != 0:
        raise Fehler(aus.strip()[-200:] or "nmcli antwortet nicht")
    erg = []
    for z in aus.splitlines():
        f = _felder(z)
        if len(f) < 4 or f[1] not in ("wifi", "ethernet"):
            continue
        st = f[2].strip()
        erg.append({"geraet": f[0], "art": f[1], "verbunden": st == "connected" or st.startswith("connected "), "profil": f[3]})
    return erg


def wlan_geraet():
    try:
        return next((g["geraet"] for g in geraete() if g["art"] == "wifi"), "")
    except Fehler:
        return ""


def stand():
    """Wie ist der Zynthian gerade verbunden? (dauert ein paar nmcli-Aufrufe – nur aus einem Hintergrund-Faden)"""
    if not da():
        return {"da": False, "wlan": None, "kabel": None, "ip": ip_schnell(), "grund": GRUENDE["fehlt"]}
    try:
        gs = geraete()
    except Fehler as e:
        return {"da": False, "wlan": None, "kabel": None, "ip": ip_schnell(), "grund": str(e)}
    d = {"da": True, "wlan": None, "kabel": None, "ip": "", "geraet": next((g["geraet"] for g in gs if g["art"] == "wifi"), "")}
    for g in gs:
        if not g["verbunden"]:
            continue
        ip = _ip_von(g["geraet"])
        if g["art"] == "ethernet" and d["kabel"] is None:
            d["kabel"] = {"ip": ip, "geraet": g["geraet"]}
        elif g["art"] == "wifi" and d["wlan"] is None:
            d["wlan"] = {"ssid": g["profil"], "signal": 0, "ip": ip, "geraet": g["geraet"], "hotspot": False}
    if d["wlan"]:
        try:
            for n in gespeichert():
                if n["aktiv"]:
                    d["wlan"]["ssid"] = n["ssid"]
                    d["wlan"]["hotspot"] = n["art"] == "eigener-hotspot"
                    break
        except Fehler:
            pass
        try:
            jetzt = next((e for e in in_der_naehe(False) if e["verbunden"]), None)
            if jetzt:
                d["wlan"]["signal"] = jetzt["staerke"]
        except Fehler:
            pass
    d["ip"] = (d["wlan"] or {}).get("ip") or (d["kabel"] or {}).get("ip") or ip_schnell()
    return d


def bevorzugen(uuid):
    """Dieses Netz: von selbst verbinden, höchste Priorität, nach Fehlversuchen nie aufgeben."""
    netze = [x for x in gespeichert() if x["art"] == "netz"]
    hoch = max([x["prio"] for x in netze if x["uuid"] != uuid] + [0])
    if hoch >= PRIO_MAX:                              # Platz schaffen: alle anderen der Reihe nach neu nummerieren
        for i, x in enumerate(sorted((x for x in netze if x["uuid"] != uuid), key=lambda x: x["prio"]), 1):
            _nm("con", "modify", x["uuid"], "connection.autoconnect-priority", str(i))
        hoch = len(netze) - 1
    _nm("con", "modify", uuid, "connection.autoconnect", "yes", "connection.autoconnect-priority", str(hoch + 1),
        "connection.autoconnect-retries", "0")


def _grund(rc, aus):
    a = aus.lower()
    if rc == 124 or "timeout" in a or "timed out" in a:
        return "zeit"
    if "secrets were required" in a or "psk" in a or "password" in a or "4-way" in a or "(7)" in a:
        return "passwort"
    if "could not be found" in a or "no network with ssid" in a or "not found" in a or "ssid-not-found" in a or "no suitable" in a:
        return "weg"
    if rc == 127:
        return "fehlt"
    return "sonst"


def _sauber(text, passwort):
    text = str(text or "")
    if passwort:
        text = text.replace(passwort, "•••")
    return text.strip()[-160:]


def verbinden(ssid, passwort=None, sicherheit="", zeit=None):
    """Mit dem Netz „ssid“ verbinden – blockiert bis zu zeit+PUFFER Sekunden, also nur aus einem Hintergrund-Faden.
    passwort=None: gespeichertes Profil nehmen (oder offenes Netz). Mit Passwort: ein neues Profil anlegen; erst wenn
    es klappt, ersetzt es ältere Profile desselben Namens. → {"ok", "text", "grund", "ip", "ssid"}"""
    zeit = ZEIT if zeit is None else zeit
    ssid = str(ssid or "")
    if not da():
        return {"ok": False, "grund": "fehlt", "text": GRUENDE["fehlt"], "ssid": ssid}
    if not ssid or len(ssid.encode()) > 32:
        return {"ok": False, "grund": "sonst", "text": "Ungültiger Netzname", "ssid": ssid}
    art = sicherheit_art(sicherheit) if sicherheit else ("wpa" if passwort else "offen")
    if art in ("firma", "wep"):
        return {"ok": False, "grund": art, "text": GRUENDE[art], "ssid": ssid}
    if passwort is not None and not (8 <= len(passwort) <= 63 or re.fullmatch(r"[0-9a-fA-F]{64}", passwort)):
        return {"ok": False, "grund": "kurz", "text": GRUENDE["kurz"], "ssid": ssid}
    try:
        netze = gespeichert()
    except Fehler as e:
        return {"ok": False, "grund": "sonst", "text": f"WLAN-Verwaltung antwortet nicht: {e}", "ssid": ssid}
    vorher = next((n for n in netze if n["aktiv"]), None)
    if vorher and vorher["ssid"] == ssid and passwort is None:
        return {"ok": True, "grund": "", "text": f"schon verbunden mit „{ssid}“", "ip": stand().get("ip", ""), "ssid": ssid}
    bekannt = [n for n in netze if n["ssid"] == ssid and n["art"] == "netz"]
    neu = None
    if passwort is None and bekannt:
        uuid = bekannt[0]["uuid"]
    else:
        schutz = []
        if passwort is not None:
            schutz = ["wifi-sec.key-mgmt", "sae" if art == "wpa3" else "wpa-psk", "wifi-sec.psk", passwort]
        rc, aus = _nm("con", "add", "type", "wifi", "ifname", wlan_geraet() or "*", "con-name", ssid, "ssid", ssid, *schutz,
                      "connection.autoconnect", "no")
        m = re.search(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", aus)
        if rc != 0 or not m:
            g = "passwort" if "psk" in aus.lower() else "sonst"
            return {"ok": False, "grund": g, "text": GRUENDE[g] + (": " + _sauber(aus, passwort) if g == "sonst" else ""), "ssid": ssid}
        uuid = neu = m.group(0)
    rc, aus = _nm("-w", str(zeit), "con", "up", uuid, zeit=zeit + PUFFER)
    if rc == 0:
        try:
            bevorzugen(uuid)
            if neu:                                      # alte Profile desselben Namens (z. B. mit altem Passwort) weg – nie das aktive
                for n in gespeichert():
                    if n["ssid"] == ssid and n["uuid"] != uuid and not n["aktiv"] and n["art"] == "netz" and (not vorher or n["uuid"] != vorher["uuid"]):
                        _nm("con", "delete", n["uuid"])
        except Fehler:
            pass
        ip = stand().get("ip", "")
        return {"ok": True, "grund": "", "text": f"verbunden ✓ IP {ip}" if ip else "verbunden ✓", "ip": ip, "ssid": ssid}
    grund = _grund(rc, aus)
    if neu and (not vorher or neu != vorher["uuid"]):
        _nm("con", "delete", neu)                        # das eben angelegte Profil – nie das gerade genutzte
    text = GRUENDE.get(grund, GRUENDE["sonst"])
    if grund == "sonst":
        text += ": " + _sauber(aus, passwort)
    if vorher and vorher["uuid"] != uuid:
        rc2, _ = _nm("-w", "30", "con", "up", vorher["uuid"], zeit=30 + PUFFER)
        text += f" – zurück bei „{vorher['ssid']}“" if rc2 == 0 else f" – „{vorher['ssid']}“ wird wieder versucht"
    return {"ok": False, "grund": grund, "text": text, "ssid": ssid, "bekannt": bool(bekannt)}


class Verwalter:
    """Hält den letzten Stand (für Menü, Liste und Handy) und erledigt alle nmcli-Arbeit in EINEM Hintergrund-Faden.
    Lesen geht jederzeit ohne Warten; Werte werden immer als Ganzes ersetzt."""

    def __init__(self, protokoll=None):
        self.stand = {"da": None, "wlan": None, "kabel": None, "ip": ""}
        self.stand_zeit = 0.0
        self.naehe = []
        self.such_zeit = 0.0
        self.such_fehler = ""
        self.arbeit = ""                 # "" · "schaut" · "sucht" · "verbindet"
        self.ziel = ""
        self.ergebnis = None             # {"ok", "text", "grund", "ssid", "zeit"}
        self.nr = 0                      # zählt jede Änderung (damit die Liste weiß, wann sie neu bauen muss)
        self._faden = None
        self._sperre = threading.Lock()
        self.protokoll = protokoll or (lambda t: None)

    def beschaeftigt(self):
        return self._faden is not None and self._faden.is_alive()

    def _starten(self, art, ziel, arbeit):
        with self._sperre:
            if self.beschaeftigt():
                return False
            self.arbeit, self.ziel = art, ziel
            self.nr += 1
            self._faden = threading.Thread(target=self._lauf, args=(arbeit,), daemon=True, name="netz-" + art)
            self._faden.start()
        return True

    def _lauf(self, arbeit):
        try:
            arbeit()
        except Exception as e:                                   # nie die Oberfläche mitreißen
            self.ergebnis = {"ok": False, "grund": "sonst", "text": f"WLAN: {e!r}"[:160], "ssid": self.ziel, "zeit": time.monotonic()}
        finally:
            self.arbeit = ""
            self.nr += 1

    def _stand_holen(self):
        self.stand = stand()
        self.stand_zeit = time.monotonic()
        self.nr += 1

    def auffrischen(self):
        """Nur den Stand (welches Netz, welche IP) holen – leicht, für Menü und Liste."""
        return self._starten("schaut", "", self._stand_holen)

    def suchen(self):
        def lauf():
            self._stand_holen()
            if not self.stand.get("da"):
                self.naehe, self.such_fehler = [], self.stand.get("grund", "")
                return
            try:
                naehe = in_der_naehe(True)
                self.such_fehler = ""
            except Fehler as e:
                naehe, self.such_fehler = [], str(e)
            try:
                bekannt = {n["ssid"] for n in gespeichert() if n["art"] == "netz"}
            except Fehler:
                bekannt = set()
            for e in naehe:
                e["bekannt"] = e["ssid"] in bekannt
            naehe.sort(key=lambda e: (not e["verbunden"], not e["bekannt"], -e["staerke"], e["ssid"].lower()))
            self.naehe = naehe
            self.such_zeit = time.monotonic()
        return self._starten("sucht", "", lauf)

    def verbinden(self, ssid, passwort=None, sicherheit=""):
        """Im Hintergrund verbinden; False = es läuft schon etwas. Das Passwort lebt nur in diesem Faden."""
        def lauf():
            self.ergebnis = None
            self.protokoll(f"WLAN: verbinde mit „{ssid}“" + (" (neues Passwort)" if passwort is not None else ""))
            erg = verbinden(ssid, passwort, sicherheit)
            erg["zeit"] = time.monotonic()
            self.ergebnis = erg
            self.protokoll(f"WLAN: „{ssid}“ – {erg['text']}")
            self._stand_holen()
            for e in self.naehe:                                 # Liste sofort richtig zeigen, ohne neu zu suchen
                e["verbunden"] = bool(erg["ok"]) and e["ssid"] == ssid
                if erg["ok"] and e["ssid"] == ssid:
                    e["bekannt"] = True
        return self._starten("verbindet", ssid, lauf)

    def ip(self):
        return self.stand.get("ip") or ip_schnell()


# ---------------------------------------------------------------------------------------------------------
# Gemeinsame Bibliothek (zyngemeinsam API 2): DER WLAN-Verwalter und das LAN aller Zynthian-Apps.
# Ist sie da, kommen Verwalter (nmcli im Hintergrund-Faden, Rückfall aufs vorige Netz, „hartnäckig“), Gründe und der
# LAN-Stand von dort – ein Fix wirkt dann in jeder App. Ohne sie bleibt alles oben (der bisherige eigene Weg).
# Die Test-Schalter BH_NMCLI / BH_NETZ_ZEIT / BH_NETZ_PUFFER / BH_SYS_NET gelten für beide Wege.
# ---------------------------------------------------------------------------------------------------------
import gemeinsam  # noqa: E402

QUELLE = "eigen"
if gemeinsam.zg is not None:
    try:
        from zyngemeinsam import netz as _zg_netz, netz_lan as _zg_lan
    except ImportError:
        _zg_netz = None
    if _zg_netz is not None:
        if os.environ.get("BH_NMCLI"):
            _zg_netz.NMCLI = NMCLI
        if os.environ.get("BH_NETZ_ZEIT"):
            _zg_netz.ZEIT = ZEIT
        if os.environ.get("BH_NETZ_PUFFER"):
            _zg_netz.PUFFER = PUFFER
        _eigen_lan_stand = lan_stand

        def _zg_lan_stand():
            """→ {da, kabel, ip, mbit} aus zyngemeinsam.netz_lan (nur /sys, wartet nie)."""
            try:
                st = _zg_lan.stand(SYS_NET)
                return {k: st.get(k) for k in ("da", "kabel", "ip", "mbit")}
            except Exception:
                return _eigen_lan_stand()

        globals().update(lan_stand=_zg_lan_stand, Verwalter=_zg_netz.Verwalter)   # bewusst ersetzt
        GRUENDE = dict(GRUENDE, **_zg_netz.GRUENDE)
        QUELLE = "zyngemeinsam"
