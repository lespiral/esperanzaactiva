#!/usr/bin/env python3
"""Carrega a data/inicis.json els punts d'inici de les rutes que la web publica i encara no en tenen.

Ús (des de l'arrel del repositori):
  PUNTS_SENSE=/tmp/sense.json python3 build.py          # exporta les rutes sense punt d'inici
  python3 tools/carrega_punts_inici.py --taula punts.csv --sense /tmp/sense.json \
        [--revisio tools/revisio-punts-inici.csv] [--resum /tmp/resum.json] [--aplica]

La taula és el full «Punts d'inici de rutes» (pestanya Punts, en CSV: columnes tipus, numero_serie,
id_wikiloc, codi, comunitat, provincia, lloc, nom_ruta, latitud, longitud, font, qualitat, ...).
Regles:
  - Es casa per l'id de Wikiloc de la ruta (mai pel número de sèrie, que es repeteix).
  - No se sobreescriu cap punt que ja és a inicis.json: només s'omplen els que falten.
  - Cap coordenada inventada: una fila sense id, sense latitud/longitud o fora de rang no es carrega.
  - Control de distància: per a cada punt, es compara amb els punts d'inici de les altres rutes de la
    mateixa pàgina (els que ja hi són i els candidats). A les pàgines de ciutat, si és a més de --max-km
    (30) de la mediana, no es carrega i va a la llista de revisió. Les pàgines de territori són
    províncies o regions senceres (a 100-200 km una punta de l'altra), i allà la mediana de la pàgina no
    serveix: el punt es carrega si és a menys de --max-km de la mediana O a menys de --max-km d'algun altre
    punt de la mateixa pàgina; si és a prop de la mediana i de cap altre punt, va a la llista de revisió.
    Amb --mode literal es fa servir sempre la mediana de la pàgina (la regla estricta).
    Les rutes de --revisar-ids van sempre a revisió.
Sense --aplica no escriu res (només l'informe)."""
import argparse, collections, csv, json, math, re, statistics
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--taula", required=True)
ap.add_argument("--sense", required=True)
ap.add_argument("--inicis", default="data/inicis.json")
ap.add_argument("--revisio")
ap.add_argument("--resum")
ap.add_argument("--max-km", type=float, default=30)
ap.add_argument("--revisar-ids", default="", help="números de ruta que van sempre a revisió (p. ex. 5229,5230)")
ap.add_argument("--mode", choices=["adaptat", "literal"], default="adaptat")
ap.add_argument("--aplica", action="store_true")
a = ap.parse_args()

def km(p, q):
    r = math.pi / 180
    dl, dn = (q[0] - p[0]) * r, (q[1] - p[1]) * r
    h = math.sin(dl / 2) ** 2 + math.cos(p[0] * r) * math.cos(q[0] * r) * math.sin(dn / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))

def fmt(x):
    return f"{x:.6f}".rstrip("0").rstrip(".")

inicis_path = Path(a.inicis)
INICIS = json.loads(inicis_path.read_text(encoding="utf-8"))
sense = json.loads(Path(a.sense).read_text(encoding="utf-8"))
taula = list(csv.DictReader(open(a.taula, encoding="utf-8")))
byid = collections.defaultdict(list)
for r in taula:
    if r["id_wikiloc"].strip():
        byid[r["id_wikiloc"].strip()].append(r)
forcats = {s.strip() for s in a.revisar_ids.split(",") if s.strip()}

# 1) Casar per id de Wikiloc
cands, no_carregades = [], []   # no_carregades: (motiu, ruta, fila|None, detall)
for x in sense:
    m = re.search(r"id=(\d+)", x["wikiloc"] or "")
    wid = m.group(1) if m else None
    if not wid:
        no_carregades.append(("la web no té id de Wikiloc", x, None, "")); continue
    rs = byid.get(wid, [])
    if not rs:
        no_carregades.append(("l'id de Wikiloc no és al full", x, None, wid)); continue
    if len(rs) > 1:
        no_carregades.append(("id de Wikiloc repetit al full", x, rs[0], wid)); continue
    r = rs[0]
    try:
        lat, lon = float(r["latitud"]), float(r["longitud"])
    except ValueError:
        no_carregades.append(("el full no té coordenada", x, r, wid)); continue
    if r["qualitat"].strip() == "sense dada" or not (26 <= lat <= 44.5 and -19 <= lon <= 6):
        no_carregades.append(("coordenada dubtosa o fora de rang", x, r, f"{lat},{lon}")); continue
    cands.append((x, r, (lat, lon)))

# 2) Control de distància, per pàgina: punts que ja hi són + candidats
punts_pagina = collections.defaultdict(list)   # pagina -> [(id_ruta, (lat, lon))]
for pag, d in INICIS.items():
    for rid, c in d.items():
        la, lo = c.split(",")
        punts_pagina[pag].append((rid, (float(la), float(lo))))
for x, r, ll in cands:
    punts_pagina[x["pagina"]].append((x["id"], ll))

carrega, revisio = [], []
for x, r, ll in cands:
    altres = [p for rid, p in punts_pagina[x["pagina"]] if rid != x["id"]]
    if str(x["n"]) in forcats:
        revisio.append((x, r, ll, "marcada per revisar (mateixa coordenada que una altra ruta)", ""))
        continue
    if len(altres) >= 1:
        med = (statistics.median(p[0] for p in altres), statistics.median(p[1] for p in altres))
        d = km(ll, med)
        if d > a.max_km:
            veí = min(km(ll, p) for p in altres)
            if a.mode == "adaptat" and x["tipus_pagina"] == "territory" and veí <= a.max_km:
                pass   # província o regió sencera: és a prop d'un altre punt de la pàgina
            elif a.mode == "adaptat" and x["tipus_pagina"] == "territory":
                revisio.append((x, r, ll, f"a {d:.0f} km de la mediana i a {veí:.0f} km del punt més proper de la pàgina (>{a.max_km:.0f} km)", f"{d:.1f}"))
                continue
            else:
                revisio.append((x, r, ll, f"a {d:.0f} km de la mediana dels altres punts de la pàgina (>{a.max_km:.0f} km)", f"{d:.1f}"))
                continue
    carrega.append((x, r, ll))

# 3) Cap sobreescriptura
nous = collections.defaultdict(dict)
for x, r, ll in carrega:
    if x["id"] in INICIS.get(x["pagina"], {}):
        raise SystemExit("ja existeix: " + x["pagina"] + "#" + x["id"])   # no hauria de passar (són «sense punt»)
    nous[x["pagina"]][x["id"]] = f"{fmt(ll[0])},{fmt(ll[1])}"

resum = {
    "sense_abans": len(sense), "carregades": len(carrega), "revisio": len(revisio),
    "no_carregades": len(no_carregades), "queden_sense_punt": len(sense) - len(carrega),
    "carregades_per_tipus": dict(collections.Counter(r["tipus"] for _, r, _ in carrega)),
    "carregades_per_comunitat": dict(collections.Counter((x.get("regio") or x["pagina"]) for x, _, _ in carrega).most_common()),
    "motius_no_carregades": dict(collections.Counter(m for m, *_ in no_carregades)),
    "sense_per_tipus_i_comunitat": None,
    "revisio_motius": dict(collections.Counter(("marcada" if "marcada" in m else ("mediana i punt més proper" if "punt més proper" in m else "mediana")) for *_, m, _ in revisio)),
    "revisio_per_pagina": dict(collections.Counter(x["pagina"] for x, *_ in revisio).most_common()),
}
cc = collections.Counter()
for x in sense:
    m = re.search(r"id=(\d+)", x["wikiloc"] or "")
    rs = byid.get(m.group(1), []) if m else []
    cc[(rs[0]["tipus"] if rs else "sense casar", x.get("regio") or x["pagina"])] += 1
resum["sense_per_tipus_i_comunitat"] = [[t, c, n] for (t, c), n in sorted(cc.items(), key=lambda k: (-k[1], k[0]))]

print(json.dumps({k: v for k, v in resum.items() if k != "sense_per_tipus_i_comunitat"}, ensure_ascii=False, indent=1))
if a.resum:
    Path(a.resum).write_text(json.dumps(resum, ensure_ascii=False, indent=1), encoding="utf-8")
if a.revisio:
    with open(a.revisio, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["pagina", "id_ruta", "n", "nom", "id_wikiloc", "lloc", "regio", "latitud", "longitud", "motiu", "km_mediana", "estat"])
        for x, r, ll, motiu, d in revisio:
            w.writerow([x["pagina"], x["id"], x["n"], x["nom"], r["id_wikiloc"], x["lloc"], x.get("regio") or "", fmt(ll[0]), fmt(ll[1]), motiu, d, "no carregada"])
        for motiu, x, r, det in no_carregades:
            w.writerow([x["pagina"], x["id"], x["n"], x["nom"], (r or {}).get("id_wikiloc", ""), x["lloc"], x.get("regio") or "", "", "", motiu, "", "no carregada"])

if a.aplica:
    # Mateix estil que el fitxer actual: una pàgina per bloc, una ruta per línia; el que ja hi era no es toca
    for pag, d in nous.items():
        INICIS.setdefault(pag, {}).update(d)
    out = ["{"]
    pags = list(INICIS)
    for i, pag in enumerate(pags):
        out.append(json.dumps(pag, ensure_ascii=False) + ":{")
        items = list(INICIS[pag].items())
        for j, (rid, c) in enumerate(items):
            out.append(json.dumps(rid, ensure_ascii=False) + ":" + json.dumps(c) + ("," if j < len(items) - 1 else ""))
        out.append("}" + ("," if i < len(pags) - 1 else ""))
    out.append("}")
    inicis_path.write_text("\n".join(out) + "\n", encoding="utf-8")
    print("escrit", inicis_path)
