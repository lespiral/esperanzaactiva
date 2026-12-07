"""Rutas desde centros educativos públicos de fuera de Cataluña (30/11/2026).

Datos: tools/centros_fuera.tsv (una fila por centro con ruta; sale del full de control del
proyecto de Rutas). Textos: data/centros-fuera.json. Plantilla: src/templates/centros_fuera.html.
El mismo módulo está en los dos repositorios; cada uno lleva su texto y las comunidades que le tocan.

Estructura de páginas (base = "centros-educativos" o "centres-educatius"):
  <base>/<comunidad>/              página de la comunidad (o índice de provincias si tiene más de LIMIT rutas)
  <base>/<comunidad>/<provincia>/  solo en las comunidades grandes (Andalucía, Comunitat Valenciana)
  assets/centros/<ruta>.json       puntos de inicio para la búsqueda por ubicación (formato de assets/rutas.json)
"""
import csv, json, re, unicodedata
from collections import OrderedDict, defaultdict

LIMIT = 1000   # a partir de este nombre de rutas, una comunidad con varias provincias se divide por provincia
ROWS_ABRIR = 0


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", fold(s)).strip("-")


def milers(n):
    """Regla de l'Aleix (3/12/2026): 4 xifres sense punt (1822); 5 o més amb punt (11.125)."""
    n = int(n)
    return f"{n:,}".replace(",", ".") if abs(n) >= 10000 else str(n)

def fmt_km(x):
    return str(x).replace(".", ",")


def sort_key(s):
    k = fold(s)
    return re.sub(r"^(el|la|els|les|los|las|l') ?", "", k)


def _km(a, b, c, d):
    import math
    r = math.pi / 180
    x = math.sin((c - a) * r / 2) ** 2 + math.cos(a * r) * math.cos(c * r) * math.sin((d - b) * r / 2) ** 2
    return 12742 * math.asin(math.sqrt(x))


def doubtful(rows, limit=15):
    """Centros cuyo punto de inicio queda a más de `limit` km de la mediana de su municipio (municipios con 3 o más centros):
    casi seguro que el punto salió mal localizado. No salen en la búsqueda por ubicación."""
    import statistics
    by = defaultdict(list)
    for r in rows:
        by[(r["provincia"], r["localitat"])].append(r)
    bad = set()
    for v in by.values():
        if len(v) < 3:
            continue
        la = statistics.median(float(r["lat"]) for r in v)
        lo = statistics.median(float(r["lon"]) for r in v)
        for r in v:
            if _km(la, lo, float(r["lat"]), float(r["lon"])) > limit:
                bad.add(r["codi"])
    return bad


def load(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def center_type(name, T):
    p = re.split(r"[ .]", name)[0]
    return T["types"].get(p, "")


def build(render, ROOT, DATA, OUT, site_t, lang):
    T = json.loads((DATA / "centros-fuera.json").read_text(encoding="utf-8"))
    rows = [r for r in load(ROOT / "tools" / "centros_fuera.tsv") if r["comunitat"] in T["com"]]
    base = T["base"]
    nl = dict(site_t["nearby"])
    nl.update({k: v for k, v in T.get("nearby", {}).items() if k != "js"})
    nl["js"] = {**site_t["nearby"]["js"], **T.get("nearby", {}).get("js", {})}
    T["nearby_L"] = nl
    assets = OUT / "assets" / "centros"
    assets.mkdir(parents=True, exist_ok=True)

    # comunidad -> provincia -> {maps, towns}
    tree = OrderedDict()
    for r in rows:
        com = tree.setdefault(r["comunitat"], OrderedDict())
        prov = com.setdefault(r["provincia"], {"maps": OrderedDict(), "towns": defaultdict(list), "n": 0})
        prov["maps"].setdefault(r["mid"], [r["mapa"], 0])[1] += 1
        prov["towns"][r["localitat"]].append(r)
        prov["n"] += 1

    muni = {}

    def mapname(title):
        return title.split(" - ", 1)[-1]

    def build_prov(prov_name, p, pid, page, root):
        towns = []
        seen = set()
        for tn in sorted(p["towns"], key=sort_key):
            tid = slugify(tn) or "m"
            tid = f"{pid}-{tid}"
            while tid in seen:
                tid += "-2"
            seen.add(tid)
            items = []
            for r in sorted(p["towns"][tn], key=lambda r: sort_key(r["centre"])):
                a = r["adreca"].strip(" ,")
                addr = (a if fold(tn) in fold(a) else f"{a}, {tn}") if a else tn
                items.append({
                    "id": "c" + r["codi"], "name": r["centre"], "type": center_type(r["centre"], T),
                    "km": fmt_km(r["km"]), "cam": f'{r["cam_min"]}–{r["cam_max"]}', "pau": f'{r["pau_min"]}–{r["pau_max"]}',
                    "addr": addr, "wl": T["wikiloc_url"].format(id=r["wikiloc"]), "q": fold(r["centre"] + " " + tn),
                })
            towns.append({"id": tid, "name": tn, "n": len(items), "rows": items, "q": fold(tn)})
            rr = p["towns"][tn]
            muni[(prov_name, tn)] = {"n": len(rr), "kmin": min(float(r["km"]) for r in rr), "kmax": max(float(r["km"]) for r in rr),
                                     "cmin": min(int(r["cam_min"]) for r in rr), "cmax": max(int(r["cam_max"]) for r in rr), "href": f"{page}/#{tid}"}
        maps = [{"title": mapname(v[0]), "url": "https://www.google.com/maps/d/viewer?mid=" + mid, "n": v[1]} for mid, v in p["maps"].items()]
        return {"name": T.get("prov", {}).get(prov_name, prov_name), "id": pid, "n": p["n"], "towns": towns, "maps": maps}

    dub = doubtful(rows)

    def nearby_json(path, rws):
        rws = [r for r in rws if r["codi"] not in dub]
        pts = [[round(float(r["lat"]), 5), round(float(r["lon"]), 5), 0, page_of[r["codi"]], r["localitat"], "c" + r["codi"], r["centre"], r["mid"]] for r in rws]
        (assets / (path + ".json")).write_text(json.dumps({"courses": [{"k": "c", "t": "", "s": ""}], "routes": pts}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    page_of = {}
    pages = []   # (path, ctx)
    cards = []
    for com_name, provs in tree.items():
        cslug, cdisp = T["com"][com_name]
        total = sum(p["n"] for p in provs.values())
        split = total > LIMIT and len(provs) > 1
        cpath = f"{base}/{cslug}"
        provs_t = []
        for pn, p in provs.items():
            pslug = slugify(T.get("prov", {}).get(pn, pn))
            if split:
                path = f"{cpath}/{pslug}"
            else:
                path = cpath
            for r in [r for ts in p["towns"].values() for r in ts]:
                page_of[r["codi"]] = path
            provs_t.append((pn, pslug, path, p))
        cards.append({"slug": cslug, "name": cdisp, "n": total, "provs": len(provs) if len(provs) > 1 else 0, "nprovs": len(provs), "ntowns": len({(pn, tn) for pn, p in provs.items() for tn in p["towns"]}), "provnames": [T.get("prov", {}).get(pn, pn) for pn in provs], "townnames": sorted({tn for p in provs.values() for tn in p["towns"]}), "path": cpath, "split": split})
        if split:
            idx = []
            for pn, pslug, path, p in provs_t:
                pt = build_prov(pn, p, pslug, path, None)
                pages.append((path, dict(kind="leaf", title=pt["name"], parent=(cdisp, cpath), n=p["n"], provs=[pt], com=cdisp,
                                         rws=[r for ts in p["towns"].values() for r in ts])))
                idx.append({"name": pt["name"], "n": p["n"], "path": path, "towns": len(pt["towns"])})
            pages.append((cpath, dict(kind="split", title=cdisp, n=total, index=idx, parent=(T["t"]["index_name"], base), com=cdisp)))
        else:
            pts = [build_prov(pn, p, slugify(T.get("prov", {}).get(pn, pn)), cpath, None) for pn, _, _, p in provs_t]
            allr = [r for _, _, _, p in provs_t for ts in p["towns"].values() for r in ts]
            pages.append((cpath, dict(kind="leaf", title=cdisp, n=total, parent=(T["t"]["index_name"], base), provs=pts,
                                      single=len(pts) == 1, com=cdisp, rws=allr)))

    n_pages = 0
    for path, ctx in pages:
        rws = ctx.pop("rws", None)
        key = path.replace(base + "/", "").replace("/", "-")
        if rws:
            nearby_json(key, rws)
            ctx["nearby_src"] = f"assets/centros/{key}.json"
        t = T["t"]
        lead = t["lead_split"] if ctx["kind"] == "split" else t["lead"]
        ctx.update(T=t, page_lead=lead.format(n=milers(ctx["n"]), name=ctx["title"]), nearby_L=nl)
        render("centros_fuera.html", path, section=T.get("section", "educativos"), page_title=f'{t["page_title"]}: {ctx["title"]}',
               page_description=ctx["page_lead"], cf=ctx)
        n_pages += 1

    cards.sort(key=lambda c: sort_key(c["name"]))
    nearby_json("todos", rows)
    t = T["t"]
    # Cataluña (y, en la .cat, también Cataluña): las rutas están en las páginas de cada ciudad y territorio (T["cat"]: [página, nº de rutas, ancla])
    names = {c["slug"]: c["name"] for c in site_t["cities"] if c.get("slug")}
    names.update({c["slug"]: c["name"] for c in site_t.get("territories", []) if c.get("slug")})
    # un quart valor opcional és el nom de la targeta (p. ex. «Barcelona» per a la subpàgina barcelona/centres-educatius)
    cat_cards = [{"name": (rest[0] if rest else names[sl]), "n": n, "path": sl, "anchor": an} for sl, n, an, *rest in T.get("cat", [])]
    cat_cards.sort(key=lambda c: sort_key(c["name"]))
    cat_total = sum(c["n"] for c in cat_cards)
    total = len(rows) + cat_total
    render("centros_fuera.html", base, section=T.get("section", "educativos"), page_title=t["page_title"], page_description=t["index_lead"].format(n=milers(total)),
           cf=dict(kind="index", T=t, title=t["index_title"], page_lead=t["index_lead"].format(n=milers(total)), cards=cards, nearby_L=nl,
                   nearby_src="assets/centros/todos.json", n=total, cat_cards=cat_cards, cat_total=cat_total))
    n_pages += 1
    site_t["centros_fuera"] = {"base": base, "T": t, "n": total, "muni": muni, "menu": [{"name": c["name"], "n": c["n"], "path": c["path"], "nprovs": c["nprovs"], "ntowns": c["ntowns"], "provnames": c["provnames"], "townnames": c["townnames"]} for c in cards]}
    return {"pages": n_pages, "routes": len(rows), "communities": len(cards), "sin_ubicacion_fiable": len(dub)}
