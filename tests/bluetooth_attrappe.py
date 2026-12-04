#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Attrappe für ZynSimples dj/bluetooth.py (für tests/bluetooth_test.py): gleiche Befehle, EINE Zeile JSON.
Zustand in der Datei $BT_ZUSTAND: {"eingerichtet", "an", "ziel", "name", "geraete": [{mac, name, gekoppelt, verbunden,
audio, gefunden, geht}], "schlaf": s, "haengen": befehl, "aufrufe": [...]}. Geräte mit gefunden=false erscheinen erst
nach „suchen“; geht=false lässt verbinden scheitern."""
import json
import os
import sys
import time

DATEI = os.environ["BT_ZUSTAND"]


def lesen():
    with open(DATEI, encoding="utf-8") as f:
        return json.load(f)


def schreiben(z):
    with open(DATEI, "w", encoding="utf-8") as f:
        json.dump(z, f)


def stand(z):
    ger = [{k: d[k] for k in ("mac", "name", "gekoppelt", "verbunden", "audio")} for d in z["geraete"] if d.get("gefunden", True)]
    ger.sort(key=lambda d: (not d["verbunden"], not d["audio"], not d["gekoppelt"], d["name"].lower()))
    ziel = next((d for d in z["geraete"] if d["mac"] == z.get("ziel")), None)
    return {"da": True, "eingerichtet": z.get("eingerichtet", False), "an": z.get("an", False), "ziel": z.get("ziel", ""),
            "name": z.get("name", ""), "verbunden": bool(ziel and ziel["verbunden"]), "bruecke": bool(z.get("an") and ziel and ziel["verbunden"]),
            "geraete": ger}


def haupt(args):
    z = lesen()
    was = args[0] if args else "stand"
    z.setdefault("aufrufe", []).append(args)
    schreiben(z)
    if z.get("haengen") == was:
        time.sleep(3600)
    time.sleep(float(z.get("schlaf", 0)))
    z = lesen()
    try:
        if was == "stand":
            return stand(z)
        if was == "suchen":
            for d in z["geraete"]:
                d["gefunden"] = True
            schreiben(z)
            return stand(z)
        if was == "verbinden":
            d = next((d for d in z["geraete"] if d["mac"] == (args[1] if len(args) > 1 else "")), None)
            if d is None:
                return {"fehler": "Ungültige Geräte-Adresse"}
            if not d.get("geht", True):
                return {"fehler": "Koppeln ging nicht – ist das Gerät im Kopplungs-Modus (meist Bluetooth-Taste lange drücken)?"}
            for x in z["geraete"]:
                x["verbunden"] = False
            d["gekoppelt"] = d["verbunden"] = True
            z.update(an=True, ziel=d["mac"], name=d["name"])
            schreiben(z)
            return {"ok": True, "text": f"✓ Verbunden mit „{d['name']}“ – die Musik kommt in ein paar Sekunden auch dort"}
        if was == "trennen":
            for x in z["geraete"]:
                if x["mac"] == z.get("ziel"):
                    x["verbunden"] = False
            z["an"] = False
            schreiben(z)
            return {"ok": True, "text": "✓ Bluetooth getrennt – Musik nur noch über den Kabelausgang"}
        if was == "vergessen":
            mac = args[1] if len(args) > 1 else ""
            z["geraete"] = [d for d in z["geraete"] if d["mac"] != mac]
            if z.get("ziel") == mac:
                z.update(an=False, ziel="", name="")
            schreiben(z)
            return {"ok": True, "text": "✓ Gerät vergessen"}
        if was in ("an", "aus"):
            if was == "an" and not z.get("ziel"):
                return {"fehler": "Erst ein Gerät suchen und antippen"}
            z["an"] = was == "an"
            schreiben(z)
            return {"ok": True, "text": "✓ Musik auch über Bluetooth" if z["an"] else "✓ Musik nur noch über den Kabelausgang"}
        if was == "einrichten":
            z["eingerichtet"] = True
            schreiben(z)
            return {"ok": True, "text": "✓ Bluetooth-Ton eingerichtet (bluez-alsa-utils, zita-ajbridge)"}
        return {"fehler": "Unbekannter Befehl"}
    except Exception as e:
        return {"fehler": repr(e)}


if __name__ == "__main__":
    print("ein bisschen Rauschen vorher", file=sys.stderr)
    print(json.dumps(haupt(sys.argv[1:]), ensure_ascii=False))
