#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Eine nachgestellte nmcli für die Tests (BH_NMCLI zeigt hierher). Der Zustand liegt in der JSON-Datei NMCLI_ZUSTAND:
  geraete  [{dev, typ, ip, verbunden}]          Anschlüsse (wifi/ethernet)
  funk     [{ssid, signal, sicherheit, passwort}] Netze in der Nähe (passwort = das richtige)
  profile  [{name, uuid, ssid, psk, auto, prio, mode}] gespeicherte Profile
  aktiv    uuid des verbundenen Profils (oder null)
  haengen  Netzname (oder true für alle): „con up“ antwortet nie (Zeitüberschreitung)
  schlaf   Sekunden, die jeder Aufruf dauert (Oberfläche darf trotzdem nicht warten)
  aufrufe  hier wird jeder Aufruf mitgeschrieben"""
import json
import os
import sys
import time
import uuid as U

PFAD = os.environ["NMCLI_ZUSTAND"]


def laden():
    with open(PFAD, encoding="utf-8") as f:
        return json.load(f)


def sichern(z):
    tmp = PFAD + ".neu"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(z, f, ensure_ascii=False, indent=1)
    os.replace(tmp, PFAD)


def esc(t):
    return str(t).replace("\\", "\\\\").replace(":", "\\:")


def profil(z, u):
    return next((p for p in z["profile"] if p["uuid"] == u), None)


def main(a):
    z = laden()
    z.setdefault("aufrufe", []).append(a)
    sichern(z)
    time.sleep(float(z.get("schlaf", 0)))
    if a[:1] == ["-w"]:
        a = a[2:]
    if a[:4] == ["-t", "-f", "NAME,UUID,TYPE,AUTOCONNECT,AUTOCONNECT-PRIORITY,ACTIVE", "con"]:
        for p in z["profile"]:
            print(":".join([esc(p["name"]), p["uuid"], "802-11-wireless", "yes" if p.get("auto") else "no", str(p.get("prio", 0)),
                            "yes" if p["uuid"] == z.get("aktiv") else "no"]))
        return 0
    if a[:1] == ["-g"] and a[2:4] == ["con", "show"]:
        p = profil(z, a[4])
        if not p:
            print("Error: no such connection profile.", file=sys.stderr)
            return 10
        werte = {"802-11-wireless.ssid": p["ssid"], "802-11-wireless.mode": p.get("mode", "infrastructure")}
        print("\n".join(werte.get(k, "") for k in a[1].split(",")))
        return 0
    if a[:4] == ["-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "dev"]:
        akt = profil(z, z.get("aktiv"))
        for n in z["funk"]:
            print(":".join(["*" if akt and akt["ssid"] == n["ssid"] else " ", esc(n["ssid"]), str(n["signal"]), n.get("sicherheit", "")]))
        return 0
    if a[:4] == ["-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "dev"]:
        akt = profil(z, z.get("aktiv"))
        for g in z["geraete"]:
            if g["typ"] == "wifi":
                print(":".join([g["dev"], "wifi", "connected" if akt else "disconnected", esc(akt["name"]) if akt else "--"]))
            else:
                print(":".join([g["dev"], g["typ"], "connected" if g.get("verbunden") else "unavailable", "Kabel" if g.get("verbunden") else "--"]))
        return 0
    if a[:1] == ["-g"] and a[1] == "IP4.ADDRESS":
        g = next((g for g in z["geraete"] if g["dev"] == a[4]), None)
        if g and (g["typ"] != "wifi" or z.get("aktiv")):
            print((g.get("ip") or "") + "/24")
        return 0
    if a[:2] == ["radio", "wifi"] or a[:3] == ["-t", "radio", "wifi"]:
        print("enabled")
        return 0
    if a[:4] == ["con", "add", "type", "wifi"]:
        w = dict(zip(a[4::2], a[5::2]))
        psk = w.get("wifi-sec.psk")
        if psk is not None and not 8 <= len(psk) <= 64:
            print("Error: failed to modify 802-11-wireless-security.psk: property is invalid.", file=sys.stderr)
            return 2
        u = str(U.uuid4())
        z = laden()
        z["profile"].append({"name": w["con-name"], "uuid": u, "ssid": w["ssid"], "psk": psk, "auto": w.get("connection.autoconnect") == "yes", "prio": 0})
        sichern(z)
        print(f"Connection '{w['con-name']}' ({u}) successfully added.")
        return 0
    if a[:2] == ["con", "up"]:
        z = laden()
        p = profil(z, a[2])
        if not p:
            print("Error: unknown connection.", file=sys.stderr)
            return 10
        z["aktiv"] = None                                 # wie der NetworkManager: das alte Netz geht beim Wechsel weg
        sichern(z)
        if z.get("haengen") in (True, p["ssid"]):
            time.sleep(3600)
        n = next((n for n in z["funk"] if n["ssid"] == p["ssid"]), None)
        if n is None:
            print("Error: Connection activation failed: The Wi-Fi network could not be found.", file=sys.stderr)
            return 4
        if n.get("passwort") and p.get("psk") != n["passwort"]:
            print("Error: Connection activation failed: (7) Secrets were required, but not provided.", file=sys.stderr)
            return 4
        z["aktiv"] = p["uuid"]
        sichern(z)
        print(f"Connection successfully activated (D-Bus active path: /org/freedesktop/NetworkManager/ActiveConnection/{len(z['aufrufe'])})")
        return 0
    if a[:2] == ["con", "modify"]:
        z = laden()
        p = profil(z, a[2])
        if not p:
            return 10
        w = dict(zip(a[3::2], a[4::2]))
        if "connection.autoconnect" in w:
            p["auto"] = w["connection.autoconnect"] == "yes"
        if "connection.autoconnect-priority" in w:
            p["prio"] = int(w["connection.autoconnect-priority"])
        if "connection.autoconnect-retries" in w:
            p["retries"] = int(w["connection.autoconnect-retries"])
        sichern(z)
        return 0
    if a[:2] == ["con", "delete"]:
        z = laden()
        if a[2] == z.get("aktiv"):
            z["aktives_geloescht"] = True                 # darf nie passieren – der Test prüft das
        z["profile"] = [p for p in z["profile"] if p["uuid"] != a[2]]
        sichern(z)
        return 0
    print("Attrappe kennt das nicht: " + " ".join(a), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
