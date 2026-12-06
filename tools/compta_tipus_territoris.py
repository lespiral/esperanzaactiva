#!/usr/bin/env python3
"""Canvi 18 · Fase B (6/12/2026): compta les rutes de les pàgines de territori que no tenen el camp «tipus».

Han de ser exactament 6: els hospitals de dia / aules hospitalàries (HDA / AH d'Igualada, Tarragona, Manresa, Tortosa, Girona i Salt),
que es queden sense tipus per decisió d'Aleix. Si en surten més, un generador de tools/ ha tornat a escriure un fitxer de territori
i n'ha esborrat els «tipus» (cap generador no coneix aquest camp): cal tornar-los a omplir (vegeu el README, «Tipus de lloc de sortida a les rutes de territori»).

Ús (des de l'arrel del repositori): python3 tools/compta_tipus_territoris.py
"""
import json, glob, os, sys
SKIP = {"site.json", "comarques.json", "hreflang.json", "inicis.json", "legal.json", "centros-fuera.json"}
total = blancs = 0
sense = []
for f in sorted(glob.glob("data/*.json") + glob.glob("data/cat/*.json")):
    if os.path.basename(f) in SKIP:
        continue
    d = json.load(open(f, encoding="utf8"))
    if not isinstance(d, dict) or d.get("kind") != "territory":
        continue
    for b in d["blocks"]:
        for g in b["groups"]:
            for s in (g.get("sections") or [g]):
                for r in s.get("routes", []):
                    total += 1
                    if r.get("tipus") is None:
                        blancs += 1
                        sense.append(f"{os.path.basename(f)} · {s.get('title') or g.get('title')} · {r.get('name')}")
print(f"{total} rutes de territori; {blancs} sense tipus (n'han de ser 6).")
if blancs != 6:
    print("ATENCIÓ: no són 6. Rutes sense tipus:")
    for x in sense:
        print("  -", x)
    sys.exit(1)
