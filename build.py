#!/usr/bin/env python3
"""Genera la web estàtica de Caminos de Esperanza [Activa] (esperanzaactiva.org) a la carpeta docs/.

Ús:  python3 build.py

L'adreça pública de la web i si ha de sortir als cercadors es configuren a
data/site.json, a "publish": {"url": ..., "index": true/false}.

Els textos són a data/site.json. Les rutes de cada ciutat:
- ciutats de la resta de l'Estat: data/<ciutat>.json, en castellà;
- ciutats de Catalunya ("source": "cat" a data/site.json): data/cat/<ciutat>.json, còpia
  del repositori de la web en català (python3 sync_cat.py), amb els textos traduïts a
  data/traducciones/<ciutat>.json.
"""
import collections, json, math, os, re, shutil, sys, time, unicodedata
from pathlib import Path
from urllib.parse import quote
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

ROOT = Path(__file__).resolve().parent
# BUILD_OUT permet generar a una altra carpeta (renders de prova) sense tocar docs/
DATA, SRC, OUT = ROOT / "data", ROOT / "src", Path(os.environ.get("BUILD_OUT") or ROOT / "docs")

from urllib.parse import urlparse

ICONS = json.loads((SRC / "icons.json").read_text(encoding="utf-8"))


def icon(name, cls=None):
    vb = ICONS.get(name + "__vb", "0 0 256 256")
    c = "i" + (" " + cls if cls else "")
    return Markup(f'<svg class="{c}" viewBox="{vb}" fill="currentColor" aria-hidden="true" focusable="false">{ICONS[name]}</svg>')


def slugify(s):
    s = s.replace("l·l", "ll").replace("L·L", "LL")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def map_viewer(mid):
    return "https://www.google.com/maps/d/viewer?mid=" + quote(mid, safe="")


def assign_maps(g, routes):
    """Cada ruta porta l'enllaç al mapa de My Maps on és (botó «Obre el mapa»).
    Si el grup té un sol mapa, totes hi són. Si en té diversos, cada mapa diu
    quines rutes té amb "routes": [1, 2, ...]."""
    maps = g.get("maps") or []
    for r in routes:
        if not maps:
            # Grup sense mapa encara ("map_pending"): la ruta surt sense el botó «Abrir el mapa»
            assert g.get("map_pending"), f"«{g['title']}» no té mapes: posa-hi \"maps\" o \"map_pending\""
            r["map_url"] = r["map_title"] = None
            continue
        if len(maps) == 1:
            m = maps[0]
        else:
            # "routes" pot dir el número de la ruta (5) o el seu id ("barri-sants-ruta-2")
            found = [m for m in maps if r["n"] in (m.get("routes") or []) or r.get("id") in (m.get("routes") or [])]
            assert len(found) == 1, f"la ruta {r['n']} de «{g['title']}» ha de ser en un sol mapa (posa-la a \"routes\" del mapa)"
            m = found[0]
        r["map_url"] = map_viewer(m["mid"])
        r["map_title"] = m["title"]


# Desplegable «Ve directamente a…»: surt dins d'un bloc de curs quan hi ha
# com a mínim aquests mapes o districtes per triar.
ZONES_MIN = 3
ZONES_TEXT = {
    # tipus: (etiqueta, primera opció, enllaç sota cada mapa per tornar al desplegable)
    "zona": ("Ve directamente a tu zona", "Elige una zona", "Cambia de zona"),
    "mapa": ("Ve directamente al mapa", "Elige un mapa", "Cambia de mapa"),
}


# ---------- Ciutats de Catalunya: dades de la .cat amb els textos traduïts ----------
# Es tradueixen els textos d'aquestes claus. Els noms de les rutes i les adreces
# («name», «address») són noms propis i es deixen com són, si no hi ha traducció.
TR_KEYS = {"title", "summary", "intro", "text", "note", "desc", "start", "label", "zone", "ascent", "access",
           "nav", "placeholder", "back", "html", "district", "map_pending", "empty", "count", "credit"}
TR_OPTIONAL = {"name", "address"}


def tr_info(s):
    """«2,15 km · 26–32 min caminant · 35–50 min amb pauses · circular» en castellà."""
    return s.replace(" caminant", " caminando").replace(" amb pauses", " con pausas").replace("amb tram d'anada i tornada", "con tramo de ida y vuelta").replace("anada i tornada", "ida y vuelta")


def translate(obj, tr, missing):
    """Tradueix, dins les dades d'una ciutat, els textos de TR_KEYS amb el diccionari tr
    (català → castellà). Els que no hi són es queden en català i van a missing."""
    def one(v):
        if v in tr and tr[v]:
            return tr[v]
        missing.add(v)
        return v
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in TR_KEYS and isinstance(v, str):
                obj[k] = one(v)
            elif k in TR_KEYS and isinstance(v, list) and all(isinstance(x, str) for x in v):
                obj[k] = [one(x) for x in v]
            elif k == "info" and isinstance(v, str):
                obj[k] = tr_info(v)
            elif k in TR_OPTIONAL and isinstance(v, str):
                obj[k] = tr.get(v) or v
            elif not isinstance(v, str):
                translate(v, tr, missing)
    elif isinstance(obj, list):
        for x in obj:
            translate(x, tr, missing)


def _route_list(groups):
    for g in groups:
        for s in g.get("sections") or []:
            yield from s["routes"]
        yield from g.get("routes") or []


def _fmt(x, up=False):
    """Un decimal, redondeado hacia abajo (mínimo) o hacia arriba (máximo) para que el rango incluya todas las rutas; sin «,0»."""
    v = (math.ceil(x * 10 - 1e-9) if up else math.floor(x * 10 + 1e-9)) / 10
    return f"{v:.1f}".replace(".", ",").removesuffix(",0")


def _rang(fa, fb):
    return fa if fa == fb else f"{fa}–{fb}"


def telegraph(groups, extra=None):
    """«N rutas · X–Y km · A–B min caminando», calculado a partir del campo «info» de cada ruta
    («2,56 km · 31–38 min caminando · …»): rango mínimo–máximo global de todas las rutas del curso."""
    routes = list(_route_list(groups))
    kms, mins = [], []
    for r in routes:
        m = re.match(r"([\d,]+) km", r["info"]); w = re.search(r"(\d+)–(\d+) min caminando", r["info"])
        assert m and w, f"«info» no reconocido en la ruta {r.get('id')}: {r['info']}"
        kms.append(float(m.group(1).replace(",", "."))); mins += [int(w.group(1)), int(w.group(2))]
    n = len(routes)
    if extra:   # rutas que no están en los grupos de la página (las de los centros educativos): n, km mín. y máx., minutos mín. y máx.
        n += extra["n"]; kms += [extra["kmin"], extra["kmax"]]; mins += [extra["cmin"], extra["cmax"]]
    # Una sola ruta: su distancia redondeada; varias: el rango que las incluye todas
    km = f"{round(kms[0], 1):.1f}".replace(".", ",").removesuffix(",0") if n == 1 else _rang(_fmt(min(kms)), _fmt(max(kms), True))
    return f"{n} {'ruta' if n == 1 else 'rutas'} · {km} km · {_rang(str(min(mins)), str(max(mins)))} min caminando"



def freeze_ids(city):
    """Abans de traduir, fixa els ids que build.py treu dels títols (grups, districtes,
    barris i mapes), perquè les adreces directes (/vic/#parcs-…) no canviïn si es
    retoca una traducció. Segueix les mateixes regles que process_groups i add_zones."""
    for b in city["blocks"]:
        course = courses[b["course"]]
        for p in b.get("parts") or [{"groups": b.get("groups") or []}]:
            groups = p["groups"]
            for g in groups:
                if g.get("sections"):
                    g.setdefault("id", slugify(g["title"]))
                    for s in g["sections"]:
                        s.setdefault("id", slugify(s["title"]))
                else:
                    g.setdefault("id", f"{course['anchor']}-rutas" if len(groups) == 1 else slugify(g["title"]))
            if len(groups) == 1 and len(groups[0]["maps"]) > 1:
                for m in groups[0]["maps"]:
                    name = m.get("zone") or m.get("label") or m["title"]
                    m.setdefault("id", f"{course['anchor']}-{slugify(name)}")


# Paquet A (1/12/2026): una sola entrada per poble als desplegables (la primera secció del poble).
# Un poble que continua en un altre mapa té una secció nova (manresa-centres-educatius-2) amb el
# mateix route_prefix: no surt al desplegable, però la secció i el seu id es mantenen.
def _town_key(s):
    return s.get("route_prefix") or s["id"]


def _first_of_town(s, seen):
    k = _town_key(s)
    if k in seen:
        return False
    seen.add(k)
    return True


def _zone_label(s):
    """Nom del poble al desplegable: el «nav» si diu una altra cosa que el mapa (p. ex. «Torelló · Osonament»); si no, el títol."""
    nav = s.get("nav")
    if nav and not re.search(r"\bmapa\b", nav):
        return nav
    return s["title"]


def add_zones(b, groups, course, cfg, pid=None):
    """Si un bloc (o una part d'un bloc) té molts mapes, hi posa un desplegable per
    saltar al districte, la zona o el mapa. Diversos grups (p. ex. un per districte):
    cada grup és una opció (o cada districte, si el grup en té diversos). Un sol grup
    amb diversos mapes: cada mapa és una opció. Amb "zones": {"by": "district"} al
    bloc, una opció per districte (camp "district" de cada grup). Els textos es poden
    canviar amb "zones" a la ciutat o al bloc: {"label": ..., "placeholder": ..., "back": ...}."""
    options, targets = [], []
    seen_towns = set()
    if cfg.get("by") == "section":
        # Una opció per secció (p. ex. un municipi d'un territori), que porta a la secció.
        # Funciona amb un sol grup o amb diversos (un per mapa).
        kind = "zona"
        for g in groups:
            options += [(_zone_label(s), s["id"]) for s in g.get("sections") or [] if _first_of_town(s, seen_towns)]
            if g["maps"]:
                targets.append((g["maps"][0], g["title"]))
    elif len(groups) > 1 and cfg.get("by") == "district":
        # Diversos grups per districte (p. ex. un per mapa): una opció per districte,
        # que porta al primer grup; cada mapa té l'enllaç per tornar al desplegable.
        kind = "zona"
        for g in groups:
            d = g.get("district") or g["title"]
            if d not in [o[0] for o in options]:
                options.append((d, g["id"]))
            if g["maps"]:
                targets.append((g["maps"][0], g["title"]))
    elif len(groups) > 1:
        kind = "zona"
        for g in groups:
            if g.get("sections"):
                options += [(_zone_label(s), g["id"]) for s in g["sections"] if _first_of_town(s, seen_towns)]
            else:
                options.append((g["title"], g["id"]))
            if g["maps"]:
                targets.append((g["maps"][0], g["title"]))
    elif groups and len(groups[0]["maps"]) > 1:
        kind = "mapa"
        for m in groups[0]["maps"]:
            name = m.get("zone") or m.get("label") or m["title"]
            m["id"] = m.get("id") or f"{course['anchor']}-{slugify(name)}"
            options.append((name, m["id"]))
            targets.append((m, name))
    else:
        return
    if len(options) < ZONES_MIN:
        return
    label, placeholder, back = ZONES_TEXT[kind]
    pid = pid or f"{course['anchor']}-tria"
    b["zones"] = {"id": pid, "label": cfg.get("label", label), "placeholder": cfg.get("placeholder", placeholder), "options": options}
    for m, name in targets:
        m["label"] = m.get("label") or name   # cada mapa amb el seu nom a sobre
        m["back"] = {"href": pid, "text": cfg.get("back", back)}


site = json.loads((DATA / "site.json").read_text(encoding="utf-8"))
SITE_URL = site["publish"]["url"].rstrip("/") + "/"
NOINDEX = not site["publish"].get("index", False)
BASE = urlparse(SITE_URL).path or "/"   # p. ex. /esperancaactiva/ a GitHub Pages, / amb domini propi
courses = {c["key"]: c for c in site["courses"]}
# Inscripció als cursos (doc 47): l'enllaç només existeix si el curs és «disponible» i té enllaç a la llengua d'aquesta web.
# Amb l'interruptor apagat o l'enllaç buit, enroll = "" i les plantilles no generen cap enllaç a Thinkific.
LANG = "es"
for c in site["courses"]:
    c["enroll"] = (c.get("inscripcio") or {}).get(LANG, "").strip() if c.get("disponible") is True else ""

# HTML fields (written by us in site.json) are trusted markup
site["safety_html"] = Markup(site["safety_html"])
bw = site["before_walk"]
for _k in ("help_html", "help_html_cat", "help_html_fr"):
    if bw.get(_k):
        bw[_k] = Markup(bw[_k])
bw_html = Markup("<p>{}</p><ul class=\"ticks\">{}</ul>").format(
    bw["intro"], Markup("").join(Markup("<li>{}</li>").format(i) for i in bw["list"]))
fp = site["faq_page"]
fp["contact_html"] = Markup(fp["contact_html"])
for s in fp["sections"]:
    s["id"] = slugify(s["title"])
    # Cada pregunta: [pregunta, resposta] o [pregunta, resposta, infografia] (p. ex. "i-despres": la infografia surt dins la resposta)
    s["items"] = [(it[0], bw_html if it[1] == "__before_walk__" else Markup(f"<p>{it[1]}</p>"), slugify(it[0]), it[2] if len(it) > 2 else None) for it in s["items"]]
hp = site["health_page"]
hp["safety_html"] = Markup(hp["safety_html"])
site["home"]["faq"] = [(q, Markup(f"<p>{a}</p>")) for q, a in site["home"]["faq"]]

# Canvi 6 (3/12/2026): títols i etiquetes de mapes sense números de ruta ni codis.
_RNG = r"\d+\s*[–-]\s*\d+"


def _strip_range1(s):
    """Treu el rang de rutes d'un títol: torna (base, (i, M) o None, tenia_rang)."""
    pats = [(rf"\s*\(mapa (\d+)/(\d+), rut[ae]s? {_RNG}\)$", True),
            (rf"\s*\(rut[ae]s? {_RNG}\)$", False),
            (r"\s*\(\d+(?:[–-]\d+)?(?:, \d+(?:[–-]\d+)?)*\)$", False),
            (rf",\s*rut[ae]s? {_RNG}$", False),
            (r"\s*[·:]\s*rut[ae]s? \d+ a \d+$", False)]
    for pat, has in pats:
        m = re.search(pat, s, re.I)
        if m:
            return s[:m.start()], ((int(m.group(1)), int(m.group(2))) if has else None), True
    m = re.match(r"^Rut[ae]s? \d+ a \d+(?: · (.*))?$", s, re.I)
    if m:
        return (m.group(1) or ""), None, True
    return s, None, False


def _strip_range(s):
    """Com _strip_range1, però pot treure un sufix «(1)» i després el prefix «Rutes N a M ·»."""
    base, info, had = _strip_range1(s)
    if had:
        b2, i2, h2 = _strip_range1(base)
        if h2 and b2.strip():
            return b2, info or i2, True
    return base, info, had


def _renumber(items):
    """items: [(objecte, camp, text de reserva)]. Els textos amb rang passen a «Base · mapa i de M»
    (sense «mapa» si n'hi ha un de sol). Torna el nombre de textos canviats."""
    parsed = []
    for o, f, fb in items:
        s = o.get(f)
        if not isinstance(s, str):
            continue
        base, info, had = _strip_range(s)
        if not had:
            continue
        if not base.strip() and fb:
            base = fb
        m = re.match(r"^(.*) · mapa (\d+)$", base)
        if m:
            base, info = m.group(1), (int(m.group(2)), None)
        parsed.append((o, f, base, info))
    by_base = {}
    for o, f, base, info in parsed:
        by_base.setdefault(base, []).append((o, f, info))
    for base, lst in by_base.items():
        M = len(lst)
        for i, (o, f, info) in enumerate(lst, 1):
            ii, mm = info if info else (i, M)
            o[f] = base if (M == 1 and not info) else f"{base} · mapa {ii} de {mm or M}"
            o["fresh"] = True
    return len(parsed)


_CODED = re.compile(r"^(?:Las|Les|Los|Els) \d+ rut(?:as|es)(?: del mapa \S+)?$")
_MAPN = re.compile(r"^Mapa (\d+) de (\d+) \(\d+ rut[ae]s?\)$")


def friendly_part(city, p, course, cfg):
    groups = p["groups"]
    # Els ids dels mapes (selector «Vés directament al mapa») es congelen abans de canviar els noms
    if cfg.get("by") != "section" and len(groups) == 1 and len(groups[0]["maps"]) > 1:
        for m in groups[0]["maps"]:
            m["id"] = m.get("id") or f"{course['anchor']}-{slugify(m.get('zone') or m.get('label') or m['title'])}"
    maps = [m for g in groups for m in g["maps"]]
    def title_base(m):
        t = _strip_range(m["title"])[0] if isinstance(m.get("title"), str) else ""
        return t
    _renumber([(m, "title", None) for m in maps])
    for f in ("label", "zone"):
        _renumber([(m, f, title_base(m)) for m in maps])
    _renumber([(g, "title", None) for g in groups])
    # «Les 5 rutes del mapa 1cCAoJ» → «Cuenca · mapa 2 de 4» (també els germans sense codi); «Mapa 5 de 12 (4 rutes)» → «Vic · mapa 5 de 12»
    cand = [g for g in groups if " del mapa " in g["title"] and _CODED.match(g["title"])]
    if cand:
        for i, g in enumerate(cand, 1):
            g["title"] = f"{city['name']} · mapa {i} de {len(cand)}" if len(cand) > 1 else city["name"]
            g["fresh"] = True
    for g in groups:
        m = _MAPN.match(g["title"])
        if m:
            g["title"] = f"{city['name']} · mapa {m.group(1)} de {m.group(2)}"
            g["fresh"] = True

# Paquet A (1/12/2026): només presentació, cap id ni ruta es mou.
PRES_T = {"rutes": "rutas", "ruta": "ruta", "here": "en esta página", "munis": "municipios",
          # Canvi 14 (6/12/2026): pueblos con rutas de más de un curso
          "in_courses": "en {m} cursos", "more": ["Este pueblo tiene {n} ruta más", "Este pueblo tiene {n} rutas más"],
          "of_course": "del curso «{c}»", "n_of": "{n} de «{c}»", "and": "y",
          "where_one": "Está en otra lista", "where_same": "Están en otra lista", "where_many": "Están en otras listas",
          "below": "más abajo en esta misma página", "above": "más arriba en esta misma página",
          "both": "unas más arriba y otras más abajo en esta misma página",
          "see_one": "Ver la ruta de «{c}»", "see_many": "Ver las {n} rutas de «{c}»",
          "pills_label": "Rutas de este pueblo, por curso"}


def presentacio(city, blocks, is_territory):
    """Capçalera dels blocs de 10 rutes d'un sol poble que en té més d'un («Manresa · rutes 5–14»),
    resum per poble (si el poble és en més d'un mapa o curs) i resum de la pàgina, tot de les dades."""
    T = PRES_T
    town = {}   # títol del poble → {bloc: [n rutes, id de la primera secció, nom curt del curs, lloc del curs a la pàgina]}
    last_sec = {}   # (títol del poble, curs) → l'última secció del poble en aquest curs (hi va l'avís de «més rutes»)
    for bi, b in enumerate(blocks):
        per_key = {}
        for g in b["groups"]:
            for s in g.get("sections") or []:
                per_key.setdefault(_town_key(s), set()).add(g["id"])
                t = town.setdefault(s["title"], {})
                v = t.setdefault(b["course"]["anchor"], [0, s["id"], b["course"]["short"], bi])
                v[0] += len(s["routes"])
                last_sec[(s["title"], b["course"]["anchor"])] = s
        b["_per_key"] = per_key
    # Canvis 4, 6 i 8 (3/12/2026): un desplegable per poble (territoris), sense el tipus de lloc de sortida (pot canviar);
    # si el poble té més d'un mapa, a tota la pàgina: «Girona · mapa 2 de 4», numerats junts tots els mapes del poble.
    joint = {}
    if is_territory:
        for b in blocks:
            for g in b["groups"]:
                for s in g.get("sections") or []:
                    joint.setdefault(s["title"], set()).add((b["course"]["key"], g["id"]))
    idx = {}
    for b in blocks:
        per_key = b["_per_key"]
        if not is_territory:
            idx = {}
        for g in b["groups"]:
            secs = g.get("sections") or []
            if is_territory:
                g["split"] = len(secs) > 1
            for s in secs:
                key = s["title"] if is_territory else _town_key(s)
                n = len(joint[key]) if is_territory else len(per_key[key])
                s["tag"] = None
                if n > 1:
                    idx[key] = idx.get(key, 0) + 1
                    s["head"] = f"{s['title']} · mapa {idx[key]} de {n}"
                else:
                    s["head"] = s["title"]
            g["tag"] = None
            if len(secs) == 1:
                s = secs[0]
                key = s["title"] if is_territory else _town_key(s)
                if (len(joint[key]) if is_territory else len(per_key[key])) > 1:
                    g["head"], g["fresh"] = s["head"], True
                    for m in g["maps"]:
                        if m.get("label") == g["title"]:
                            m["label"] = g["head"]
    for b in blocks:
        done = set()
        for g in b["groups"]:
            for s in g.get("sections") or []:
                if s["title"] in done:
                    continue
                done.add(s["title"])
                t = town[s["title"]]
                if len(t) < 2 and len(b["_per_key"][_town_key(s)]) < 2:
                    continue
                tot = sum(v[0] for v in t.values())
                if is_territory and len(t) > 1:
                    # Canvi 14 (6/12/2026): el poble té rutes de més d'un curs. Tot surt de les dades: recomptes, plurals,
                    # noms de curs, enllaços (a la primera secció del poble de cada curs) i si l'altra llista és més amunt o més avall.
                    cur = b["course"]["anchor"]
                    bi_cur = t[cur][3]
                    s["town_sum"] = {"head": f"{tot} {T['ruta'] if tot == 1 else T['rutes']} " + T["in_courses"].format(m=len(t)),
                                     "label": T["pills_label"], "parts": [],
                                     "pills": [{"text": f"{v[2]} · {v[0]} {T['ruta'] if v[0] == 1 else T['rutes']}",
                                                "href": None if a == cur else v[1],
                                                "dir": None if a == cur else ("up" if v[3] < bi_cur else "down")}
                                               for a, v in sorted(t.items(), key=lambda kv: kv[1][3])]}
                    others = sorted(((a, v) for a, v in t.items() if a != cur), key=lambda kv: kv[1][3])
                    more = sum(v[0] for a, v in others)
                    pair = T["more"]
                    first = (pair[0] if more == 1 else pair[1]).format(n=more)
                    if len(others) == 1:
                        first += ", " + T["of_course"].format(c=others[0][1][2])
                    else:
                        items = [T["n_of"].format(n=v[0], c=v[2]) for a, v in others]
                        first += ": " + ", ".join(items[:-1]) + f" {T['and']} " + items[-1]
                    where = T["where_one"] if more == 1 else (T["where_same"] if len(others) == 1 else T["where_many"])
                    dirs = {"up" if v[3] < bi_cur else "down" for a, v in others}
                    pos = T["both"] if len(dirs) == 2 else (T["above"] if dirs == {"up"} else T["below"])
                    last_sec[(s["title"], cur)]["town_note"] = {
                        "text": f"{first}. {where}, {pos}.",
                        "buttons": [{"label": (T["see_one"] if v[0] == 1 else T["see_many"]).format(n=v[0], c=v[2]), "href": v[1],
                                     "dir": "up" if v[3] < bi_cur else "down"} for a, v in others]}
                    continue
                s["town_sum"] = {"head": f"{s['title']}: {tot} {T['ruta'] if tot == 1 else T['rutes']} {T['here']}",
                                 "parts": [{"text": f"{v[2]} {v[0]}", "href": None if a == b["course"]["anchor"] else v[1]} for a, v in t.items()] if len(t) > 1 else []}
        del b["_per_key"]
    tot = sum(b["total"] for b in blocks)
    if tot:
        line = f"{city['name']}: {tot} {T['ruta'] if tot == 1 else T['rutes']}"
        if is_territory and len(town) > 1:
            line += f" en {len(town)} {T['munis']}"
        city["page_sum"] = line


def process_groups(groups, course):
    """Posa els ids als grups, als districtes o barris i a les rutes, i l'enllaç al
    mapa de cada ruta. Torna el nombre de rutes."""
    total = 0
    for g in groups:
        if g.get("sections"):
            g["id"] = g.get("id") or slugify(g["title"])
            for s in g["sections"]:
                s["id"] = s.get("id") or slugify(s["title"])
                # Si un barri continua en un altre mapa, la secció nova porta un id propi
                # (barri-sants-2) i les rutes mantenen el del barri (barri-sants-ruta-6).
                prefix = s.get("route_prefix") or s["id"]
                for r in s["routes"]:
                    r["id"] = f"{prefix}-ruta-{r['n']}"
                assign_maps(g, s["routes"])
            g["count"] = sum(len(s["routes"]) for s in g["sections"])
        else:
            g["id"] = g.get("id") or (f"{course['anchor']}-rutas" if len(groups) == 1 else slugify(g["title"]))
            # Un sol grup: /vic/#quan-el-mon-ruta-5. Diversos grups (p. ex. un per districte): /barcelona/#cap-gracia-ruta-6
            prefix = course["anchor"] if len(groups) == 1 else g["id"]
            for r in g["routes"]:
                r["id"] = f"{prefix}-ruta-{r['n']}"
            assign_maps(g, g["routes"])
            g["count"] = len(g["routes"])
        total += g["count"]
    return total


# Cities
# ── Canvi 9 (3/12/2026): pàgines de ciutat amb una sola llista per curs (el tipus de cada ruta viu a data/ › routes[].tipus, ocult) ──
_TY_CA = (r"CAP i hospitals|CAP i l'hospital|(?-i:CAPs?)|hospitals|entitats del Tercer Sector Social|biblioteques i centres cívics i culturals|biblioteques i centres|"
          r"cooperatives i economia solidària|economia social i solidària|economia social|equipaments comunitaris|equipaments|parcs i jardins|parcs, camins i senders|parcs|"
          r"miradors?|rutes saludables PAFES|rutes saludables|centres educatius|centre cívic i cultural")
_TY_ES = (r"centros de salud|(?-i:CAPs?)|entidades de la economía social y solidaria|economía social y solidaria|economía social|equipamientos comunitarios|equipamientos|parques y jardines|parques y plazas|"
          r"parques, caminos y senderos|parques|miradores?|centros educativos|cooperativas y economía solidaria|bibliotecas y centros cívicos y culturales|bibliotecas y centros|centro cívico y cultural|"
          r"entidades del Tercer Sector Social|rutas saludables PAFES|rutas saludables")
_TY = _TY_ES if LANG == "es" else _TY_CA
_HAS_TYPE = re.compile(rf"(?<!\w)(?:{_TY})(?!\w)", re.I)
_SEG_TYPE = re.compile(rf"^(?:mapa de |rut(?:es|as) (?:des|desde) (?:(?:dels?|de|d'|del)\s*|(?:la |las |los |el )?)|des (?:dels?|de|del|d')\s*|desde (?:la |las |los |el )?)?(?:{_TY})(?:\s*\((?P<par>[^)]*)\))?(?:,\s*(?P<rest>.*))?$", re.I)
_SEG_COUNT = re.compile(r"^((?:(?:Les|Els|Las|Los) )?\d+ rut(?:es|as|a))\s+(?:des|desde)\b.*$", re.I)


def strip_type(s, city_name):
    """Treu el tipus de lloc de sortida d'un títol o etiqueta de mapa («Olot · entitats del Tercer Sector Social» → «Olot»)."""
    if not isinstance(s, str) or not _HAS_TYPE.search(s):
        return s
    out = []
    for seg in s.split(" · "):
        t = seg.strip()
        m = _SEG_TYPE.match(t)
        if m:
            keep = []
            par = (m.group("par") or "").strip()
            if par and not re.match(r"^(?:mapa|rut|\d)", par, re.I):
                keep.append(par)
            rest = (m.group("rest") or "").strip()
            if rest and re.match(r"^mapa\b", rest, re.I):
                keep.append(rest)
            out += keep
            continue
        m = _SEG_COUNT.match(t)
        if m and _HAS_TYPE.search(t):
            t = m.group(1)
        out.append(t)
    res = " · ".join(x for x in out if x)
    if not res:
        return city_name
    if re.match(r"^mapa\b", res, re.I):
        res = f"{city_name} · {res}"
    return res[0].upper() + res[1:] if res[:1].islower() and not res.startswith(city_name[:1].lower()) else res


NOTE_FIX = [
    (r"Els traçats estan reconstruïts sobre OpenStreetMap a partir de la ubicació de cada mirador i no s'han revisat a peu: són orientatius\.",
     "Els traçats reconstruïts sobre OpenStreetMap a partir del punt de sortida no s'han revisat a peu: són orientatius."),
    (r"El mirador és només el punt de referència del recorregut\.", "El punt de sortida és només el punt de referència del recorregut."),
    (r"a partir de la ubicació de cada (?:cooperativa o entitat|entitat|equipament|centre)", "a partir del punt de sortida"),
    (r"a partir de l'adreça de cada entitat", "a partir del punt de sortida"),
    (r"El centre només és el punt de sortida de la ruta: no l'organitza ni la recomana\.", "El punt de sortida només és la referència de la ruta: no l'organitza ni la recomana."),
] if LANG != "es" else [
    (r"Los trazados están reconstruidos sobre OpenStreetMap a partir de la ubicación de cada mirador y no se han revisado a pie: son orientativos\.",
     "Los trazados reconstruidos sobre OpenStreetMap a partir del punto de salida no se han revisado a pie: son orientativos."),
    (r"El mirador es solo el punto de referencia del recorrido\.", "El punto de salida es solo el punto de referencia del recorrido."),
    (r"a partir de la ubicación de cada (?:cooperativa o entidad|entidad|equipamiento|centro)", "a partir del punto de salida"),
    (r"a partir de la dirección de cada entidad", "a partir del punto de salida"),
    (r"El centro solo es el punto de salida de la ruta: no la organiza ni la recomienda\.", "El punto de salida solo es la referencia de la ruta: no la organiza ni la recomienda."),
]


def neutral_note(h):
    s = str(h)
    for pat, rep in NOTE_FIX:
        s = re.sub(pat, rep, s)
    return s


def neutral_part(city, p):
    """Títols i etiquetes sense el tipus de lloc de sortida (pàgines de ciutat)."""
    nm = city["name"]
    for g in p["groups"]:
        for f in ("title", "head"):
            if g.get(f):
                g[f] = strip_type(g[f], nm)
        for m in g["maps"]:
            for f in ("title", "label", "zone"):
                if m.get(f):
                    m[f] = strip_type(m[f], nm)


def flatten_city_block(b, parts):
    """Una sola llista per curs: sense seccions, títols ni textos per tipus. Els avisos de cada part es conserven (sense repetir) al bloc;
    l'id de cada part queda com a àncora buida perquè cap enllaç existent es trenqui."""
    b["flat"] = True
    seen = {(nk, b[nk]["title"], str(h)) for nk in ("notice", "notice_pafes") if b.get(nk) for h in b[nk]["html"]}
    notes, by_title = [], {}
    for p in parts:
        for nk in ("notice", "notice_pafes"):
            n = p.get(nk)
            if not n:
                continue
            tgt = by_title.get((nk, n["title"]))
            if tgt is None:
                tgt = by_title[(nk, n["title"])] = dict(n, html=[])
                notes.append(tgt)
            for h in n["html"]:
                if (nk, n["title"], str(h)) not in seen:
                    seen.add((nk, n["title"], str(h)))
                    tgt["html"].append(h)
    notes = [n for n in notes if n["html"]]
    b["part_notes"] = notes
    maps = [m for p in parts for g in p["groups"] for m in g["maps"]]
    cnt = collections.Counter(m.get("title") for m in maps)
    done = {}
    for m in maps:
        t = m.get("title")
        if t and cnt[t] > 1:
            lab = m.get("label")
            same = [x for x in maps if x.get("title") == t]
            if lab and len({x.get("label") for x in same}) == len(same) and lab != t:
                m["title"] = f"{t} · {lab[0].lower() + lab[1:] if lab[:1].isupper() and not lab[:2].isupper() else lab}"
            else:
                done[t] = done.get(t, 0) + 1
                m["title"] = f"{t} · mapa {done[t]} de {cnt[t]}"


ROUTE_FACTS = site.get("route_facts")
FACTS_MISSING = collections.Counter()


def route_facts(city, b):
    """Fitxa de ruta (14/12/2026): cada ruta porta, en text HTML, les dades que els cercadors i els assistents d'IA han de poder llegir
    sense obrir el mapa: lloc, desnivell, accessibilitat i per a qui és. Només es mostra el que la ruta té de debò (camps «ascent» i «access»
    de data/*.json): res no se suposa ni s'inventa. «Per a qui és» surt del camp «use» del curs (data/site.json › courses).
    Les rutes que encara no tenen desnivell o accessibilitat es compten i el build ho diu al final."""
    F = ROUTE_FACTS
    if not F:
        return
    course = b["course"]
    use = (course.get("use") or "").strip()
    for_whom = ""
    if use:
        use = use[:1].lower() + use[1:] if not use[:2].isupper() else use
        for_whom = F["for_fmt"].format(title=course["title"], use=use)
    for p in b["parts"]:
        for g in p["groups"]:
            for s in (g.get("sections") or [g]):
                for r in s["routes"]:
                    rows = []
                    if city["kind"] == "city":
                        rows.append(("city", F["labels"]["city"], city["name"]))
                    for k in ("ascent", "access"):
                        if r.get(k):
                            rows.append((k, F["labels"][k], r[k]))
                        else:
                            FACTS_MISSING[k] += 1
                    if for_whom:
                        rows.append(("for", F["labels"]["for"], for_whom))
                    r["facts"] = rows


C15 = site.get("c15")


def c15_block(city, b):
    """Canvi 15 · Fase A (6/12/2026), pàgines de ciutat: el títol, la descripció i la categoria de cada part (el seu «tipus de lloc de sortida»)
    surten del diccionari data/site.json › c15 › tipus, a partir del camp «tipus» de cada ruta. Si una ruta té un tipus que no hi és, el build s'atura."""
    for p in b["parts"]:
        rs = [r for g in p["groups"] for s in (g.get("sections") or [g]) for r in s["routes"]]
        p["tb"] = None
        if not rs:
            continue
        for r in rs:
            e = C15["tipus"].get(r.get("tipus"))
            if not e:
                sys.exit(f"Canvi 15: la ruta {city['slug']}#{r.get('id')} té el tipus «{r.get('tipus')}», que no és a data/site.json › c15 › tipus. "
                         f"Afegeix-hi el títol i la descripció (ca i es) i la categoria del desplegable.")
            r["cat"] = e["cat"]
            r["type_label"] = e["label"]
        ts = collections.Counter(r["tipus"] for r in rs)
        cs = collections.Counter(r["cat"] for r in rs)
        cats = {c["k"]: c for c in C15["cats"]}
        U = C15["ui"]
        review = False
        if len(ts) == 1:
            e = C15["tipus"][next(iter(ts))]
            title, desc = e["title"], e["desc"]
        elif len(cs) == 1:
            e = cats[next(iter(cs))]
            title, desc = e["title"], e["desc"]
        else:   # Una llista que barreja tipus de categories diferents: títol neutre i es marca per revisar (cap tipus s'inventa)
            review = True
            title = U["mixed_title"].format(n=len(rs))
            desc = U["mixed_desc"].format(types=", ".join(cats[c]["label"] for c in cats if c in cs).lower())
            print(f"REVISAR (Canvi 15): {city['slug']} · {b['course']['key']}: part amb tipus barrejats {dict(ts)}")
        single = len(p["groups"]) == 1 and not p["groups"][0].get("sections")
        p["tb"] = {"open": not any(q.get("tb") for q in b["parts"][:b["parts"].index(p)]), "title": title, "desc": desc, "n": len(rs), "cats": " ".join(sorted(cs)), "single": single, "review": review}
    # Línia «Surten de…» de la targeta del curs: la de data/site.json › courses (curs 1) o la de c15 › origin (cursos 2–4; esborrany pendent de revisar)
    c = b["course"]
    origin = C15["origin"].get(c["key"]) or (c.get("origin_generic_walks") if (b.get("walks") and c.get("origin_generic_walks")) else c.get("origin_generic"))
    if not origin:
        sys.exit(f"Canvi 15: el curs «{c['key']}» no té la línia «Surten de…» (data/site.json › c15 › origin ni origin_generic del curs).")
    b["c15_origin"] = origin


def meta_total(city, total):
    """Canvi 9 (3/12/2026): metadescripció només amb el total de rutes, sense recomptes per tipus ni per curs."""
    return f"{city['name']}: {total} {'ruta' if total == 1 else 'rutas'} a pie para hacer el tiempo de reflexión de cada paso."


# Ciutats i territoris. Un territori (p. ex. el Baix Llobregat) té la mateixa forma que
# una ciutat, però agrupa les rutes per municipi i només mostra els cursos que hi tenen rutes.
cities, territories = [], []
BLOCK_TOTALS, CITY_NAMES = {}, {}   # nombre de rutes de cada curs a la pàgina de cada lloc (per als enllaços «té pàgina pròpia»)
summaries = {}
course_summaries = {k: {} for k in courses}
territory_summaries = {k: {} for k in courses}
pending = {}   # textos de les ciutats de Catalunya que encara no tenen traducció
subpages = []
for c in site["cities"] + site.get("territories", []) + site.get("subpages", []):
    if not c.get("slug"):
        continue
    is_territory = c in site.get("territories", [])
    is_subpage = c in site.get("subpages", [])
    fname = c.get("file", c["slug"])
    if c.get("source") == "cat":
        city = json.loads((DATA / "cat" / f"{fname}.json").read_text(encoding="utf-8"))
        trf = DATA / "traducciones" / f"{fname}.json"
        tr = json.loads(trf.read_text(encoding="utf-8")) if trf.exists() else {}
        freeze_ids(city)
        missing = set()
        translate(city, tr, missing)
        if missing:
            pending[fname] = sorted(missing)
        city["source"] = "cat"
    else:
        city = json.loads((DATA / f"{fname}.json").read_text(encoding="utf-8"))
    city.setdefault("title", f"Caminar por {city['name']}")
    city["icon"] = c["icon"]
    # Bloque de ayuda de «Antes de salir»: el 061 es solo de Cataluña y el 024 es de España; en la Cataluña Norte y en Iparralde solo va el 112
    if c["slug"] in bw.get("help_fr_slugs", []) and bw.get("help_html_fr"):
        city["help"] = bw["help_html_fr"]
    elif c.get("source") == "cat" and bw.get("help_html_cat"):
        city["help"] = bw["help_html_cat"]
    city["kind"] = "territory" if is_territory else "subpage" if is_subpage else "city"
    if C15 and city["kind"] == "territory":   # Canvi 18 · Fase B: el tipus de lloc de sortida de les rutes de territori (si en tenen) ha de ser del diccionari
        for _b in city["blocks"]:
            for _g in _b.get("groups") or []:
                for _s in _g.get("sections") or [_g]:
                    for _r in _s.get("routes") or []:
                        if _r.get("tipus") is not None and _r["tipus"] not in C15["tipus"]:
                            sys.exit(f"Canvi 18: la ruta {city['slug']}/{_s.get('title')}#{_r.get('n')} té el tipus «{_r['tipus']}», que no és a data/site.json › c15 › tipus.")
    # Enllaços a una altra pàgina, p. ex. {"text": ..., "city": "el-prat", "course": "dia"} → el-prat/#cuando-sostener
    for s in city.get("see_also") or []:
        s["href"] = f"{s['city']}/#{courses[s['course']]['anchor']}"
    by_course = {b["course"]: b for b in city["blocks"]}
    blocks = []
    for key, course in courses.items():
        if (is_territory or is_subpage or course.get("only_with_routes")) and key not in by_course:   # Canvi 21: un curs amb «only_with_routes» (curs 5) no surt a un lloc on no té rutes
            continue
        b = by_course.get(key, {"course": key, "text": f"Todavía no hay rutas de este curso en {city['name']}. Mientras tanto, puedes hacer el tiempo de reflexión de cada paso caminando cerca de casa o en un lugar tranquilo."})
        b = dict(b, course=course)
        for sa in b.get("see_also") or []:   # enllaç de bloc: {"text", "href"} (adreça relativa a l'arrel) o {"text", "city", "course"}
            sa["href"] = sa.get("href") or f"{sa['city']}/#{courses[sa['course']]['anchor']}"
        # Un bloc pot tenir diverses parts, cada una amb el seu títol, text, avís,
        # grups i desplegable (Barcelona «Quan la vida»: rutes des dels CAP i rutes
        # «Caminant fem salut»). Sense "parts", el bloc és una sola part sense títol.
        parts = b.get("parts") or [{"groups": b.get("groups") or []}]
        total = 0
        for i, p in enumerate(parts):
            assert i == 0 or p.get("id") and p.get("title"), "cada part, a partir de la segona, necessita id i title"
            p["count"] = process_groups(p["groups"], course)
            if p.get("tele") is True and p["count"]:
                p["tele"] = telegraph(p["groups"])
            total += p["count"]
            for nk in ("notice", "notice_pafes"):
                if p.get(nk):
                    p[nk] = dict(p[nk], html=[Markup(neutral_note(h)) for h in p[nk]["html"]])
            # La primera part manté el desplegable del curs (#quan-la-vida-tria); les altres, el seu (#caminant-fem-salut-tria)
            cfg = dict(city.get("zones") or {}, **(b.get("zones") or {}), **(p.get("zones") or {}))
            friendly_part(city, p, course, cfg)
            if city["kind"] == "city":
                neutral_part(city, p)
            add_zones(p, p["groups"], course, cfg, pid=None if i == 0 else f"{p['id']}-tria")
        if course.get("only_with_routes") and not total:   # Canvi 21: ni targeta ni secció ni recompte d'un curs sense rutes en aquest lloc
            continue
        for nk in ("notice", "notice_pafes"):
            if b.get(nk):
                b[nk] = dict(b[nk], html=[Markup(neutral_note(h)) for h in b[nk]["html"]])
        b["parts"] = parts
        if city["kind"] == "city":
            flatten_city_block(b, parts)
            if C15:
                c15_block(city, b)
        route_facts(city, b)
        b["groups"] = [g for p in parts for g in p["groups"]]
        b["total"] = total
        BLOCK_TOTALS[(city["slug"], key)] = total
        CITY_NAMES[city["slug"]] = city["name"]
        b["summary"] = b.get("summary") or ("Todavía no hay rutas de este curso" if not total else (f"{total} rutas" if total != 1 else "1 ruta"))
        b["tele"] = telegraph(b["groups"]) if total else "Todavía no hay rutas de este curso"
        if not is_subpage:
            (territory_summaries if is_territory else course_summaries)[key][city["slug"]] = {"text": b["summary"] if total else "Todavía no hay rutas de este curso. Puedes caminar cerca de casa.", "has": bool(total)}
        blocks.append(b)
    # Meta descripción: número de rutas por curso (formato corto), calculado; el «summary» del JSON solo vale si no hay ninguna ruta
    if sum(b["total"] for b in blocks) and not is_subpage:   # Canvi 9: solo el total de rutas (también en las páginas de territorio)
        city["summary"] = meta_total(city, sum(b["total"] for b in blocks))
    # Todas las páginas de lugar llevan el resumen de uso + datos telegráficos; la frase de dónde salen es genérica por curso (data/site.json › origin_generic)
    city["tele"] = True
    # Primer els cursos que tenen rutes en aquesta ciutat; després, els que encara no en tenen
    city["blocks"] = [b for b in blocks if b["total"]] + [b for b in blocks if not b["total"]]
    if C15 and city["kind"] == "city":   # Canvi 15 · Fase A: les categories de tipus de lloc que la ciutat té de debò (per al desplegable)
        present = {r["cat"] for b in blocks for g in b["groups"] for s in (g.get("sections") or [g]) for r in s["routes"]}
        city["c15"] = {"cats": [c for c in C15["cats"] if c["k"] in present]}
    # Canvi 7: l'enllaç a la pàgina pròpia d'un poble és una fila de la llista de pobles del seu curs, amb el nombre de rutes
    # de la pàgina d'aquell poble (no un text escrit a mà) i només al bloc del seu propi curs.
    if is_territory:
        placed = 0
        for b in blocks:
            b["see_rows"] = []
            for sa in (b.get("see_also") or []) + (city.get("see_also") or []):
                if sa["course"] == b["course"]["key"]:
                    assert (sa["city"], sa["course"]) in BLOCK_TOTALS, f"{sa['city']} s'ha de generar abans que {city['slug']}"
                    b["see_rows"].append({"name": CITY_NAMES[sa["city"]], "n": BLOCK_TOTALS[(sa["city"], sa["course"])], "href": sa["href"]})
                    placed += 1
        assert placed == len(city.get("see_also") or []) + sum(len(b.get("see_also") or []) for b in blocks), f"{city['slug']}: hi ha enllaços a pàgina pròpia que no surten a cap bloc"
        # El poble amb pàgina pròpia surt també a la targeta de cada altre curs on aquella pàgina té rutes
        # (abans l'enllaç del curs «dia» es repetia a totes les targetes, amb el nombre i l'àncora d'un altre curs).
        linked = list(dict.fromkeys(sa["city"] for sa in (city.get("see_also") or [])))   # només els enllaços de tota la pàgina (abans es repetien a totes les targetes)
        for b in blocks:
            have = {r["href"].split("/")[0] for r in b["see_rows"]}
            for cs in linked:
                if cs not in have and BLOCK_TOTALS.get((cs, b["course"]["key"])):
                    b["see_rows"].append({"name": CITY_NAMES[cs], "n": BLOCK_TOTALS[(cs, b["course"]["key"])], "href": f"{cs}/#{b['course']['anchor']}"})
    presentacio(city, blocks, is_territory)
    if is_subpage:   # página colgada de una ciudad: no sale en las listas de ciudades, menús ni resúmenes
        subpages.append(city)
        continue
    summaries[city["slug"]] = {"text": city["summary"], "has": True}
    (territories if is_territory else cities).append(city)


def places_for(course=None):
    """Desplegable «Ve directamente a tu pueblo»: les ciutats i els municipis dels territoris,
    en ordre alfabètic, amb l'adreça de la pàgina (relativa a l'arrel). Amb un curs, només
    els llocs que en tenen rutes, i l'adreça porta al bloc del curs."""
    out = []
    for city in cities:
        b = next((b for b in city["blocks"] if b["course"]["key"] == course), None) if course else None
        if course and not (b and b["total"]):
            continue
        out.append((city["name"], f"{city['slug']}/" + (f"#{b['course']['anchor']}" if b else "")))
    for t in territories:
        for b in t["blocks"]:
            if course and b["course"]["key"] != course:
                continue
            for g in b["groups"]:
                for s in g.get("sections") or []:
                    out.append((f"{s['title']} ({t['name']})", f"{t['slug']}/#{s['id']}"))
    seen, res = set(), []
    for name, href in sorted(out, key=lambda x: slugify(re.sub(r"^(El|La|Els|Les|Los|Las|L') ?", "", x[0]))):
        if name not in seen:
            seen.add(name); res.append((name, href))
    return res


# Menú «Elige dónde quieres caminar»: provincia › comarca › pueblo o ciudad. La comarca i la
# província de cada lloc de Catalunya són a data/cat/comarques.json (el copia sync_cat.py de la .cat).
COMARQUES = {slugify(k): v for k, v in json.loads((DATA / "cat" / "comarques.json").read_text(encoding="utf-8")).items() if not k.startswith("_")}


# Lugares que no son de Cataluña: data/lugares.json (comunidad, provincia, comarca o equivalente)
_lf = DATA / "lugares.json"
LUGARES = {slugify(k): v for k, v in json.loads(_lf.read_text(encoding="utf-8")).items() if not k.startswith("_")} if _lf.exists() else {}


def sort_key(name):
    return slugify(re.sub(r"^(El|La|Els|Les|Los|Las|L') ?", "", name))


def place_path(name):
    """On va un lloc al menú, de dalt a baix, sense el lloc: [comunitat, província, comarca].
    (A la .cat: [província, comarca].) Un nivell per columna de site.json › place_nav.
    Els llocs de Catalunya són a data/cat/comarques.json; els de la resta de l'Estat, a data/lugares.json."""
    if slugify(name) in LUGARES:
        return LUGARES[slugify(name)]
    com, prov = COMARQUES[slugify(name)]
    return ["Cataluña", prov, com]


def plural(pair, n):
    return pair[0] if n == 1 else pair[1].replace("{n}", str(n))


def place_tree(course=None):
    """Les ciutats i els pobles amb rutes, agrupats pels nivells de place_path() (comunitat,
    província i comarca), amb l'adreça (relativa a l'arrel) i el nombre de rutes de cada lloc.
    Amb un curs, només els llocs que en tenen rutes, amb les rutes d'aquest curs, i l'adreça
    porta al bloc del curs. Torna les llistes de cada nivell («lists»: id, nivell, nom i
    elements) i el nombre de llocs («n»)."""
    L = site["place_nav"]
    depth = len(L["columns"])
    places = {}

    def add(name, href, n, ckey=None):
        p = places.setdefault(name, {"name": name, "href": href, "routes": 0, "courses": set()})
        p["routes"] += n
        if n and ckey:   # només els pobles de les pàgines de territori (a les pàgines de ciutat cada curs ja té la seva llista visible)
            p["courses"].add(ckey)

    for city in cities:
        if course:
            b = next((b for b in city["blocks"] if b["course"]["key"] == course and b["total"]), None)
            if b:
                add(city["name"], f"{city['slug']}/#{b['course']['anchor']}", b["total"])
        else:
            add(city["name"], f"{city['slug']}/", sum(b["total"] for b in city["blocks"]))
    for t in territories:
        for b in t["blocks"]:
            if course and b["course"]["key"] != course:
                continue
            for g in b["groups"]:
                for s in g.get("sections") or []:
                    add(s["title"], f"{t['slug']}/#{s['id']}", len(s["routes"]), b["course"]["key"])
    missing = sorted(p for p in places if slugify(p) not in COMARQUES and slugify(p) not in LUGARES)
    if missing:
        sys.exit("Falten la comarca i la província d'aquests llocs a data/cat/comarques.json (s'afegeixen a la .cat i es copien amb sync_cat.py): " + ", ".join(missing))
    root = {"name": None, "kids": {}, "towns": []}
    for p in places.values():
        path = place_path(p["name"])
        assert len(path) == depth - 1, f"{p['name']}: place_path() ha de tornar {depth - 1} noms"
        node = root
        for name in path:
            node = node["kids"].setdefault(name, {"name": name, "kids": {}, "towns": []})
        node["towns"].append(p)

    def totals(node):
        n, r = len(node["towns"]), sum(t["routes"] for t in node["towns"])
        for k in node["kids"].values():
            kn, kr = totals(k)
            n, r = n + kn, r + kr
        return n, r

    # A les fitxes de la cerca, «comarca · província»; el primer nivell només si n'hi ha més d'un
    skip_top = len(root["kids"]) == 1
    lists = []

    def walk(node, lid, level, names):
        items = []
        if level == depth - 1:
            where = " · ".join(reversed(names[1:] if skip_top else names))
            for t in sorted(node["towns"], key=lambda t: sort_key(t["name"])):
                sub = plural(L["routes"], t["routes"])
                if len(t["courses"]) > 1:   # Canvi 14: «3 rutas · 2 cursos» si el poble té rutes de més d'un curs
                    sub += " · " + plural(L["courses"], len(t["courses"]))
                items.append({"name": t["name"], "href": t["href"], "sub": sub, "where": where})
        else:
            for name in sorted(node["kids"], key=sort_key):
                k = node["kids"][name]
                n, r = totals(k)
                sub = (plural(L["towns"], n) + " · " + plural(L["routes"], r)) if level + 1 == depth - 1 \
                    else (plural(L["units"][level + 1], len(k["kids"])) + " · " + plural(L["towns"], n))
                items.append({"name": name, "id": (f"{lid}--" if level else "") + slugify(name), "sub": sub})
        lists.append({"id": lid, "level": level, "name": node["name"], "items": items})
        for it in items:
            if "id" in it:
                walk(node["kids"][it["name"]], it["id"], level + 1, names + [it["name"]])

    walk(root, "tots", 0, [])
    # Curs «cuidar»: totes les rutes dels centres educatius són del curs; les comunitats que
    # no hi són van al nivell 0 com a enllaç directe, i a les que ja hi són, un enllaç al final de les províncies
    cf = site_t.get("centros_fuera")
    centros = 0
    if course == "cuidar" and cf and cf.get("menu"):
        by_id = {l["id"]: l for l in lists}
        for m in cf["menu"]:
            centros += m["n"]
            sub = plural(L["units"][len(L["units"]) - 2], m["nprovs"]) + " · " + plural(L["towns"], m["ntowns"])
            cid = slugify(m["name"])
            if cid in by_id and cid != "tots":
                by_id[cid]["items"].append({"name": L["centros_name"], "href": m["path"] + "/", "sub": sub, "where": m["name"]})
                # la comunitat ja era al menú: el resum del primer nivell suma les províncies i els pobles de les dues menes de ruta
                node = next(k for nm, k in root["kids"].items() if slugify(nm) == cid)
                ps = {slugify(x).replace("castellon", "castello") for x in node["kids"]} | {slugify(x).replace("castellon", "castello") for x in m["provnames"]}
                ts = set()
                def _towns(nd):
                    ts.update(slugify(t["name"]) for t in nd["towns"])
                    for kk in nd["kids"].values():
                        _towns(kk)
                _towns(node)
                ts |= {slugify(x) for x in m["townnames"]}
                top = next(i for i in by_id["tots"]["items"] if slugify(i["name"]) == cid)
                top["sub"] = plural(L["units"][len(L["units"]) - 2], len(ps)) + " · " + plural(L["towns"], len(ts))
            else:
                by_id["tots"]["items"].append({"name": m["name"], "href": m["path"] + "/", "sub": sub, "where": ""})
        by_id["tots"]["items"].sort(key=lambda i: sort_key(i["name"]))
    return {"lists": lists, "depth": depth, "n": len(places), "skip_top": skip_top, "centros": centros}


# Sanity checks
all_ids = []
n_routes = 0
for city in cities + territories + subpages:
    ids = []
    for b in city["blocks"]:
        ids.append(b["course"]["anchor"])
        for p in b["parts"]:
            if p.get("id"):
                ids.append(p["id"])
            if p.get("zones"):
                ids.append(p["zones"]["id"])
        for g in b["groups"]:
            ids.append(g["id"])
            ids += [m["id"] for m in g["maps"] if m.get("id")]
            for s in g.get("sections") or [g]:
                if s is not g:
                    ids.append(s["id"])
                for r in s["routes"]:
                    ids.append(r["id"]); n_routes += 1
    dup = {i for i in ids if ids.count(i) > 1}
    assert not dup, f"ids repetits a {city['slug']}: {dup}"


# Cerca per ubicació: punt d'inici de cada ruta (data/inicis.json, per pàgina i id de ruta) → docs/assets/rutas.json
INICIS = json.loads((DATA / "inicis.json").read_text(encoding="utf-8")) if (DATA / "inicis.json").exists() else {}
RUTAS, sense_inici, SENSE_DETALL = [], [], []
RUTAS_CITY = {}   # Canvi 15
for city in cities + territories + subpages:
    ll = INICIS.get(city["slug"], {})
    for b in city["blocks"]:
        ci = list(courses).index(b["course"]["key"])
        for g in b["groups"]:
            for s in g.get("sections") or [g]:
                for r in s["routes"]:
                    c = ll.get(r["id"])
                    if not c:
                        sense_inici.append(f"{city['slug']}#{r['id']}")
                        SENSE_DETALL.append({"pagina": city["slug"], "id": r["id"], "n": r.get("n"), "nom": r.get("name"), "wikiloc": r.get("wikiloc"), "curs": b["course"]["key"], "tipus_pagina": city["kind"], "regio": city.get("region"), "lloc": city["name"], "grup": g.get("title"), "seccio": s.get("title") if s is not g else None})
                        continue
                    lat, lon = c.split(",")
                    mid = r["map_url"].split("mid=")[-1] if r.get("map_url") else ""
                    lloc = g["title"] if city["kind"] == "territory" else city["name"]
                    RUTAS.append([float(lat), float(lon), ci, city["slug"], lloc, r["id"], r["name"], mid])
                    if city.get("c15"):   # Canvi 15: la cerca de la pàgina de ciutat (assets/rutas-<ciutat>.json): amb la categoria i l'enllaç de Wikiloc de la ruta
                        _k = [c["k"] for c in city["c15"]["cats"]]
                        RUTAS_CITY.setdefault(city["slug"], []).append(RUTAS[-1] + [_k.index(r["cat"]), r.get("wikiloc") or ""])
if os.environ.get("PUNTS_SENSE"):  # export de les rutes sense punt d'inici (per a tools/punts_inici.py)
    Path(os.environ["PUNTS_SENSE"]).write_text(json.dumps(SENSE_DETALL, ensure_ascii=False), encoding="utf-8")
if sense_inici:
    print(f"ATENCIÓ: {len(sense_inici)} rutes sense punt d'inici a data/inicis.json (no surten a la cerca per ubicació): {', '.join(sense_inici[:8])}…")

def cities_with_a(names):
    """«en Barcelona, El Prat de Llobregat, Olot y Vic»: la llista de ciutats per a una frase.
    Sense ciutats, torna un text buit (les plantilles posen un altre text)."""
    if not names:
        return ""
    s = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " y " + names[-1]
    return "en " + s


def milers(n):
    """Regla de l'Aleix (3/12/2026): 4 xifres sense punt (1822); 5 o més amb punt (11.125)."""
    n = int(n)
    return f"{n:,}".replace(",", ".") if abs(n) >= 10000 else str(n)

env = Environment(loader=FileSystemLoader(SRC / "templates"), autoescape=select_autoescape(["html"]), trim_blocks=True, lstrip_blocks=True)
def hl(s):
    """Posa en <strong> el que va entre **…** (paraules clau, amb subratllat suau a la pàgina de centres)."""
    return Markup(re.sub(r"\*\*(.+?)\*\*", r'<strong class="mk">\1</strong>', str(Markup.escape(s))))

def elara(s):
    """Enllaça «Elara Social» amb la seva web (el text es manté escapat)."""
    return Markup(str(Markup.escape(s)).replace("Elara Social", '<a href="https://elarasocial.com/es/" target="_blank" rel="noopener">Elara Social</a>'))



env.filters["hl"] = hl
env.filters["milers"] = milers
env.filters["elara"] = elara


def _marca(o):
    """Els textos de data/site.json amb **…** surten amb les paraules clau subratllades."""
    if isinstance(o, dict):
        return {k: _marca(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_marca(v) for v in o]
    return hl(o) if isinstance(o, str) and "**" in o else o


site_t = _marca(site)
# Etiqueta d'exemple del mapa il·lustrat de la portada: dades REALS (km i temps caminant) de la primera ruta amb dades,
# tal com surten publicades (res escrit a mà). Es pot apagar amb data/site.json › visuals › map_label = false.
def _example_route():
    if (site.get("visuals") or {}).get("map_label") is False:
        return ""
    for city in cities:
        for b in city["blocks"]:
            for g in b["groups"]:
                for sec in g.get("sections") or [g]:
                    for r in sec["routes"]:
                        info = [x.strip() for x in (r.get("info") or "").split("·")]
                        if len(info) >= 2 and info[0] and info[1]:
                            return " · ".join(info[:2])
    return ""
EXAMPLE_ROUTE = _example_route()

if C15:
    site_t["c15"]["L"] = {**site_t["nearby"], "js": {**site_t["nearby"]["js"], **site_t["c15"]["js"]}}
env.globals.update(c15_L=(site_t["c15"]["L"] if C15 else None), icon=icon, milers=milers, school_privacy_url=json.loads((DATA / "legal.json").read_text(encoding="utf-8")).get("school_privacy_url", ""), site=site_t, noindex=NOINDEX, version=str(int(time.time())),
                   logo=(SRC / "img" / "logo.png").exists(),
                   partners_logo=(SRC / "img" / "lespiral-elara.png").exists(), example_route=EXAMPLE_ROUTE,
                   facilitator_photo=(SRC / "img" / "aleix-boronat.jpg").exists(),
                   summaries=summaries, course_summaries=course_summaries,
                   territory_summaries=territory_summaries, places_for=places_for, place_tree=place_tree,
                   territories=[t for t in site.get("territories", []) if t.get("slug")],
                   cities_with_a=cities_with_a([c["name"] for c in site["cities"] if c.get("slug")]),
                   h=site_t["home"], cc=site_t["course_common"], hp=hp)


PAGES = []
# ---- hreflang (data/hreflang.json): etiquetes només a les pàgines amb parella real a l'altra web ----
# Cada pàgina de la taula porta una etiqueta per llengua (ca i es), amb la seva pròpia inclosa; l'adreça de la seva llengua
# ha de ser exactament el canonical. Si una pàgina de la taula no existeix, la compilació s'atura.
_hl = json.loads((DATA / "hreflang.json").read_text(encoding="utf-8"))
_HL_IDX = 1   # 0 = .cat, 1 = .org
HL = {}
for _pair in _hl["pairs"]:
    HL[_pair[_HL_IDX]] = [("ca", _hl["urls"]["ca"] + _pair[0] + ("/" if _pair[0] else "")),
                          ("es", _hl["urls"]["es"] + _pair[1] + ("/" if _pair[1] else ""))]
HL_SEEN = set()


OG_USED = {}   # fitxer de la imatge per compartir -> clau de la foto (data/site.json › photos)


def render(template, path, **ctx):
    depth = len([p for p in path.split("/") if p])
    root = ctx.pop("root", "../" * depth)
    redirect_to = ctx.get("redirect_to")
    canonical = None if path.endswith(".html") else SITE_URL + (path + "/" if path else "")
    nositemap = ctx.pop("nositemap", False)   # páginas de ejemplo: no salen en el sitemap
    if canonical and not redirect_to and not nositemap:
        PAGES.append(canonical)
    if redirect_to:   # página de redirección: el canonical es la página nueva y no sale en el sitemap
        canonical = redirect_to
    if isinstance(ctx.get("page_description"), str):
        ctx["page_description"] = ctx["page_description"].replace("**", "")
    alternates = None
    if path in HL and not redirect_to and canonical:
        alternates = HL[path]
        HL_SEEN.add(path)
        _own = dict(alternates)["ca" if _HL_IDX == 0 else "es"]
        if _own != canonical:
            raise SystemExit(f"hreflang: l'adreça pròpia de «{path}» ({_own}) no coincideix amb el canonical ({canonical})")
    # Imatge per compartir (og:image / twitter:image): la foto de la capçalera de la pàgina (la del curs, la de la portada, la del
    # centre d'exemple) i, a la resta, la foto per defecte (la de la portada). El JPG de 1200 x 630 es genera en construir la web
    # (vegeu més avall) amb el mateix punt focal que la capçalera; el nom és nou per pàgina (og-camins-<pagina>.jpg).
    _og = site["og_image"]
    _course = ctx.get("course") if template == "course.html" else None
    _cen = ctx.get("centre") if template == "centre.html" else None
    if _course and _course["key"] in site["photos"]:   # Canvi 21: un curs sense foto (curs 5) fa servir la imatge general
        _og_key, _og_file = _course["key"], f"og-camins-{_course['slug']}.jpg"
    elif _cen and ("centre-" + str(_cen.get("escena"))) in site["photos"]:
        _og_key, _og_file = "centre-" + _cen["escena"], f"og-camins-centre-{_cen['escena']}.jpg"
    else:
        _og_key, _og_file = _og["default"], "og-camins-portada.jpg"
    OG_USED[_og_file] = _og_key
    og_image = SITE_URL + _og["carpeta"] + _og_file
    og_alt = site["photos"][_og_key]["alt"]
    html = env.get_template(template).render(root=root, canonical=canonical, alternates=alternates, og_image=og_image, og_alt=og_alt, **ctx)
    dest = OUT / path / "index.html" if not path.endswith(".html") else OUT / path
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(html, encoding="utf-8")


if OUT.exists():
    shutil.rmtree(OUT)
OUT.mkdir()

# ---- Redirecciones hacia las páginas de entidades de Elara Social (data/site.json › redirects) ----
# GitHub Pages no hace 301: cada página antigua pasa a ser una página con meta refresh, canonical y enlace visible.
_rd = site["redirects"]
REDIR = {src_: dst for src_, dst in _rd["items"]} if (_rd.get("active") or os.environ.get("REDIRECTS") == "1") else {}
_render = render


def render(template, path, **ctx):
    if path in REDIR:
        return _render("redirect.html", path, section="entidades", page_title=_rd["title"], redirect_to=REDIR[path], rd=_rd, root=ctx.get("root", "../" * len([p for p in path.split("/") if p])))
    return _render(template, path, **ctx)


sys.path.insert(0, str(ROOT / "tools"))
import centros_fuera
CF_STATS = centros_fuera.build(render, ROOT, DATA, OUT, site_t, "es")

# Las rutas de los centros educativos son del curso «cuidar»: en la página de cada ciudad, el resumen del curso las cuenta
# (sin repetir las rutas: el botón lleva al municipio en la página de su comunidad)
_cf = site_t.get("centros_fuera") or {}
_cities_cf = json.loads((DATA / "centros-fuera.json").read_text(encoding="utf-8")).get("cities", {})
for city in cities:   # Canvi 16: la xifra de la targeta i del bloc és la de les rutes que es veuen en aquesta pàgina (sense les dels centres educatius, que són a una altra)
    for b in city["blocks"]:
        b["page_total"], b["page_tele"] = b["total"], b["tele"]
for city in cities:
    ref = _cities_cf.get(city["slug"])
    st = ref and _cf.get("muni", {}).get(tuple(ref))
    if not st:
        continue
    key = "cuidar"
    b = next(b for b in city["blocks"] if b["course"]["key"] == key)
    groups_total = b["total"]
    b["school"] = {"n": st["n"], "href": st["href"]}
    b["total"] = groups_total + st["n"]
    b["tele"] = telegraph(b["groups"], st) if groups_total else telegraph([], st)
    b["summary"] = f"{b['total']} rutas" if b["total"] != 1 else "1 ruta"
    course_summaries[key][city["slug"]] = {"text": b["summary"], "has": True}
    city["summary"] = meta_total(city, sum(x["total"] for x in city["blocks"]))
    summaries[city["slug"]] = {"text": city["summary"], "has": True}
    city["blocks"] = [x for x in city["blocks"] if x["total"]] + [x for x in city["blocks"] if not x["total"]]
# ---- Pàgines de centre: data/centros/<slug>.json → /centros/<slug>/ (mateixa lògica que la .cat; aquí sense pàgina de llista) ----
# Un centre real porta "consentiment": true (acord per escrit del centre); sense això, el build s'atura.
# Un exemple ("exemple": true) no porta mai consentiment: només pot ser fictiu (slug «ejemplo-…», sense nom real, cap logo),
# surt amb el rètol d'exemple, noindex, fora del sitemap i fora de la llista de centres col·laboradors, i es publica sempre
# (decisió de l'Aleix del 5/12/2026: ja no depèn que els cursos siguin oberts). La ruta es treu de les dades ja publicades (res escrit a mà): "origen": "ciutat" (una ruta d'una
# pàgina de ciutat, per id) o "espai" (un espai promotor de data/site.json › afins_page › espais, per id).
CENTRE_REQUIRED = ("nom", "etiqueta", "subtitol", "escena", "missatge", "cursos", "limits", "peu")
CENTRE_EX_PREFIX = "ejemplo-"
PENDING_RE = re.compile(r"\[(?:PENDENT|PENDIENTE|PER CONFIRMAR|POR CONFIRMAR|PER DECIDIR|POR DECIDIR)", re.I)


def _centre_ruta(f, c):
    """Resol c["ruta"] i deixa a c: ruta_r (dades per a route_item), ruta_mapa (mapa incrustable o None), ruta_path (adreça a Camins o None), ruta_etiqueta."""
    r = c["ruta"]
    ce_ = site_t["centre_page"]
    if r["origen"] == "ciutat":
        city = next((x for x in cities if x["slug"] == r["ciutat"]), None)
        hit = None
        for b in (city or {"blocks": []})["blocks"]:
            for g in b["groups"]:
                for rr in _route_list([g]):
                    if rr.get("id") == r["id"]:
                        hit = (g, rr)
        if not hit:
            sys.exit(f"{f.name}: no trobo la ruta «{r['id']}» a la pàgina «{r['ciutat']}»")
        g, rr = hit
        rt = dict(rr, id="ruta-exemple", n=1)
        m = g["maps"][0] if len(g.get("maps") or []) == 1 else None
        c["ruta_mapa"] = {"mid": m["mid"], "ll": r.get("ll") or rr.get("dest") or m["ll"], "z": 15, "title": m["title"]} if m else None
        c["ruta_path"] = f"{city['slug']}/#{rr['id']}"
        shown = ("Ruta PAFES " if rr.get("pafes") else "") + rr["name"]
    elif r["origen"] == "espai":
        e = next((x for x in site_t["afins_page"]["espais"] if x["id"] == r["id"]), None)
        if not e:
            sys.exit(f"{f.name}: no trobo l'espai «{r['id']}»")
        rt = {"n": 1, "id": "ruta-exemple", "name": e["name"], "start": e["start"], "info": e["info"], "address": e["address"], "wikiloc": e.get("wikiloc"), "note": e.get("note")}
        c["ruta_mapa"], c["ruta_path"] = None, None   # el mapa compartit dels espais pot mostrar altres entitats: no s'incrusta
        shown = e["start"]
    else:
        sys.exit(f"{f.name}: ruta.origen ha de ser «ciutat» o «espai»")
    c["ruta_r"] = rt
    c["ruta_etiqueta"] = f"{ce_['route_label']} · {shown}, {r['lloc']}"


CENTRES, EXEMPLES = [], []
_cfiles = sorted((DATA / "centros").glob("*.json")) if (DATA / "centros").exists() else []
for _f in _cfiles:
    _c = json.loads(_f.read_text(encoding="utf-8"))
    _ex = _c.get("exemple") is True
    _c["slug"] = _f.stem
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", _c["slug"]):
        sys.exit(f"{_f.name}: el nom del fitxer (slug) només pot dur minúscules, xifres i guions")
    _miss = [k for k in CENTRE_REQUIRED if not _c.get(k)]
    if _miss:
        sys.exit(f"{_f.name}: falten camps: {', '.join(_miss)}")
    # El text de sota el títol va en tres nivells (principal, linia2, linia3); es manté també tot junt per a la descripció de la pàgina.
    _sub = _c["subtitol"]
    if not (isinstance(_sub, dict) and all(_sub.get(k) for k in ("principal", "linia2", "linia3"))):
        sys.exit(f"{_f.name}: «subtitol» ha de dur principal, linia2 i linia3")
    _c["subtitol_text"] = " ".join((_sub["principal"], _sub["linia2"], _sub["linia3"]))
    if _ex:
        if "consentiment" in _c:
            sys.exit(f"{_f.name}: un exemple no porta «consentiment» (només els centres reals)")
        if not _c["slug"].startswith(CENTRE_EX_PREFIX) or _c.get("logo"):
            sys.exit(f"{_f.name}: un exemple ha de ser fictici: slug «{CENTRE_EX_PREFIX}…» i sense logo")
        for k in ("retol", "ruta"):
            if not _c.get(k):
                sys.exit(f"{_f.name}: un exemple necessita «{k}»")
        if not _c["missatge"].get("nota"):
            sys.exit(f"{_f.name}: el missatge d'un exemple ha de dur la nota «Text d'exemple…»")
    else:
        if _c.get("consentiment") is not True:
            sys.exit(f"{_f.name}: falta \"consentiment\": true (acord per escrit del centre). Cap centre ni logo es publica sense consentiment.")
        if not _c.get("ciutat"):
            sys.exit(f"{_f.name}: falta «ciutat»")
        if _c.get("logo") and not (SRC / "img" / "centres" / _c["logo"]).exists():
            sys.exit(f"{_f.name}: el logo src/img/centres/{_c['logo']} no existeix")
    if not (SRC / "templates" / "ilustracions" / f"centre-{_c['escena']}.svg").exists():
        sys.exit(f"{_f.name}: no existeix l'escena src/templates/ilustracions/centre-{_c['escena']}.svg")
    _bad = [k for k in _c["cursos"] if k not in courses]
    if _bad:
        sys.exit(f"{_f.name}: cursos desconeguts: {_bad}")
    _c["cursos_l"] = [next(x for x in site_t["courses"] if x["key"] == k) for k in _c["cursos"]]
    _badph = [n for n in _c["limits"]["telefons"] if n not in site_t["centre_page"]["phones"]]
    if _badph:
        sys.exit(f"{_f.name}: telèfons sense etiqueta a data/site.json › centre_page › phones: {_badph}")
    if _c.get("ruta"):
        _centre_ruta(_f, _c)
    if _ex:
        # Decisió de l'Aleix (5/12/2026): les pàgines d'exemple es publiquen encara que els cursos no siguin oberts
        # (els botons «Veure el curs» van a les pàgines de curs, que ja existeixen). Cap curs es marca com a obert.
        EXEMPLES.append(_c)
    else:
        CENTRES.append(_c)
_dup = {c["slug"] for c in CENTRES + EXEMPLES if [x["slug"] for x in CENTRES + EXEMPLES].count(c["slug"]) > 1}
assert not _dup, f"centres repetits: {_dup}"
CENTRES.sort(key=lambda c: sort_key(c["nom"]))

for _c in CENTRES + EXEMPLES:
    _p = f"centros/{_c['slug']}"
    render("centro.html", _p, section="entitats", page_title=_c["etiqueta"], page_description=_c["subtitol_text"], centre=_c, ce=site_t["centre_page"],
           centre_prova=bool(_c.get("exemple")), nositemap=bool(_c.get("exemple")))
    if PENDING_RE.search((OUT / _p / "index.html").read_text(encoding="utf-8")):
        sys.exit(f"{_p}: hi ha un [PENDENT] / [PER CONFIRMAR] visible a la pàgina")
render("home.html", "", section="inicio", page_description=site_t["home"]["meta_description"])
render("courses.html", "cursos", section="cursos", page_title="Los cursos", cp=site_t["courses_page"])
render("cities.html", "ciudades", section="ciudades", page_title=site_t["cities_page"]["title"], cp=site_t["cities_page"])
render("faq.html", "preguntas", section="preguntas", page_title="Preguntas", fp=fp)
ep = site["edu_page"]
ep["safety_html"] = Markup(ep["safety_html"])
render("educ.html", "centros-educativos", section="educativos", page_title="Para centros educativos", page_description=ep["lead"].replace("**", ""), ep=ep)
render("health.html", "centros-de-salud", section="centros", page_title="Para centros de salud", page_description=hp["lead"].replace("**", ""), hp=hp)
_nb = dict(site_t["nearby"]); _nb.update({k: v for k, v in site_t["afins_page"]["nearby"].items() if k != "js"}); _nb["js"] = {**site_t["nearby"]["js"], **site_t["afins_page"]["nearby"]["js"]}
site_t["afins_page"]["nearby_L"] = _nb
site_t["afins_page"]["safety_html"] = Markup(site["afins_page"]["safety_html"])
render("afines.html", "entidades-y-espacios-afines", section="entidades", page_title="Para entidades y espacios afines", page_description=site["afins_page"]["lead"].replace("**", ""), pp=site_t["afins_page"])
# Centros colaboradores (/centros-colaboradores/): misma plantilla que la .cat. Sin centros publicados no hay lista; los espacios promotores salen siempre.
_ap = site_t["afins_page"]
_promoters = [next(e for e in _ap["espais"] if e["id"] == i) for i in site["centros_page"]["promoters"]]
render("centros.html", "centros-colaboradores", section="entidades", page_title=site["centros_page"]["title"], page_description="Centros que colaboran con Caminos de Esperanza [Activa].", cp=site_t["centros_page"], ap=_ap, promoters=_promoters, centres=CENTRES)
# Pàgina d'arribada per a qui ve d'una entitat (data/site.json › landing). Surt al sitemap, no al menú.
_lp = site["landing"]
render("landing.html", _lp["slug"], section=_lp["section"], page_title=_lp["title"], page_description=_lp["lead"], lp=_lp)
for c in site["courses"]:
    render("course.html", c["slug"], section="cursos", page_title=c["title"], page_description=c["subtitle"], course=c)
    # Adreces velles del curs (data/site.json › courses › old_slugs): pàgina de redirecció a l'adreça nova (meta refresh,
    # canonical a la nova i enllaç visible), com les de data/site.json › redirects. No surten al sitemap.
    for _old in c.get("old_slugs", []):
        _render("redirect.html", _old, section="cursos", page_title=_rd["title"], redirect_to=SITE_URL + c["slug"] + "/",
                rd={"title": _rd["title"], "link": _rd["link"]}, root="../")
for city in cities:
    render("city.html", city["slug"], section="ciudades", page_title=city["name"], page_description=city["summary"], city=city)
for t in subpages:
    render("city.html", t["slug"], section="ciudades", page_title=t["name"], page_description=t["summary"], city=t)
for t in territories:
    render("city.html", t["slug"], section="ciudades", page_title=t["name"], page_description=t["summary"], city=t)
# Textos legales (data/legal.json): aviso legal, política de privacidad y política de cookies
_legal = json.loads((DATA / "legal.json").read_text(encoding="utf-8"))
_school = _legal.get("school_privacy_url", "")
_school_html = (f'<a href="{_school}" target="_blank" rel="noopener">política de privacidad de la escuela en línea</a>' if _school
                else "[Por confirmar: enlace de la política de privacidad de la escuela en línea]")
for _slug, _p in _legal["pages"].items():
    _body = _p["html"].replace("{{root}}", "../").replace("{{updated}}", _p.get("updated", _legal["updated"])).replace("{{school}}", _school_html)
    render("legal.html", _slug, section="legal", page_title=_p["title"], page_description=_p["desc"], lp={"title": _p["title"], "body": Markup(_body)})
render("404.html", "404.html", page_title="Página no encontrada", root=BASE, base=BASE)

(OUT / "assets").mkdir(exist_ok=True)
# Canvi 19 (7/12/2026): ja no es genera assets/espais.json (el cercador de la pàgina d'espais afins; aquesta pàgina és ara una redirecció i cap pàgina no el carregava).
# Si la pàgina d'espais afins torna a activar-se, cal tornar a generar-lo (vegeu git: commit anterior) i que els ids d'espais.json existeixin a la pàgina.
# Avís del cercador («aquest curs no té rutes a prop teu»): pàgina que ja existeix de cada lloc, comarca i província,
# perquè l'enllaç porti a la de la persona (assets/llocs.json: t = pobles i ciutats; c = comarques; p = províncies).
# Una comarca o una província només hi surt si tots els seus llocs són a la mateixa pàgina (i el nom no és ambigu).
def _llocs():
    pt = place_tree()
    t, groups = {}, {"c": {}, "p": {}}
    for lst in pt["lists"]:
        if lst["level"] != pt["depth"] - 1:
            continue
        for it in lst["items"]:
            t.setdefault(slugify(it["name"]).replace("-", " "), [it["name"], it["href"]])
            parts = it["where"].split(" · ")
            page = it["href"].split("#")[0]
            for key, nm in (("c", parts[0] if parts else ""), ("p", parts[1] if len(parts) > 1 else "")):
                if nm:
                    groups[key].setdefault(nm, set()).add(page)
    out = {"t": t, "c": {}, "p": {}}
    for key, g in groups.items():
        seen = {}
        for nm, pages in g.items():
            seen.setdefault(slugify(nm).replace("-", " "), []).append((nm, pages))
        for k, lst in seen.items():
            if len(lst) == 1 and len(lst[0][1]) == 1:
                out[key][k] = [lst[0][0], next(iter(lst[0][1]))]
    return out
def _cursos_json(routes):
    """Canvi 21: llista de cursos del cercador. Un curs amb «only_with_routes» sense cap ruta en aquest conjunt no hi surt
    (només si és darrere dels que hi surten: la posició del curs és l'índex de les rutes)."""
    used = {r[2] for r in routes}
    keep = list(courses.items())
    while keep and keep[-1][1].get("only_with_routes") and (len(keep) - 1) not in used:
        keep.pop()
    for i, (k, c) in enumerate(keep):
        assert not (c.get("only_with_routes") and i not in used and any(j > i for j in used)), f"Canvi 21: el curs «{k}» no té rutes però no és l'últim del cercador"
    return [{"k": k, "t": c["title"], "s": c["slug"]} for k, c in keep]


(OUT / "assets" / "llocs.json").write_text(json.dumps(_llocs(), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
(OUT / "assets" / "rutas.json").write_text(json.dumps({"courses": _cursos_json(RUTAS), "routes": RUTAS}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
for _c in cities:   # Canvi 15 · Fase A: la cerca per ubicació de cada pàgina de ciutat només busca entre les rutes d'aquella ciutat
    if _c.get("c15"):
        (OUT / "assets" / f"rutas-{_c['slug']}.json").write_text(json.dumps({"courses": _cursos_json(RUTAS_CITY.get(_c["slug"], [])), "cats": [{"k": c["k"], "t": c["label"]} for c in _c["c15"]["cats"]], "routes": RUTAS_CITY.get(_c["slug"], [])}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
# Canvi 21b: cap pàgina pot dur una marca [PENDENT]/[PENDIENTE] visible (el curs 5 es publica com els altres quatre). Si en porta, la compilació s'atura.
_pend = [str(f.relative_to(OUT)) for f in OUT.rglob("*.html") if re.search(r"\[(PENDENT|PENDIENTE)\]", f.read_text(encoding="utf-8"))]
if _pend:
    sys.exit(f"Canvi 21b: hi ha marques [PENDENT] visibles a: {_pend[:8]}")
if not any(c["enroll"] for c in site["courses"]):
    _bad = [str(f.relative_to(OUT)) for f in OUT.rglob("*.html") if "thinkific.com/enroll" in f.read_text(encoding="utf-8")]
    if _bad:
        sys.exit(f"Cap curs és disponible, però hi ha enllaços d'inscripció a Thinkific a: {_bad[:5]}")
shutil.copy(SRC / "site.css", OUT / "assets" / "site.css")
shutil.copy(SRC / "site.js", OUT / "assets" / "site.js")
# Imatges per compartir: JPG 1200 x 630 (< 300 KB) generats a partir de la foto de la capçalera (src/img/fotos/), amb el seu punt
# focal (site.photos › pos, com l'object-position de la capçalera). Si es canvia la foto, es canvia també aquí en tornar a compilar.
OG_W, OG_H, OG_MAX = 1200, 630, 290_000
(OUT / "assets" / "og").mkdir(parents=True)
from PIL import Image


def _og_jpg(key, dest):
    _p = site["photos"][key]
    _ws = [960, 1600, 1920] if _p["stem"] == "parc" else [480, 960, 1600]
    im = Image.open(SRC / "img" / "fotos" / f"{_p['stem']}-{_ws[-1]}.webp").convert("RGB")
    W, H = im.size
    cw, ch = W, round(W * OG_H / OG_W)   # el retall més gran possible amb la proporció 1200 x 630
    if ch > H:
        cw, ch = round(H * OG_W / OG_H), H
    px, py = [float(v.strip().rstrip("%")) / 100 for v in (_p.get("pos") or "50% 50%").split()]
    x0, y0 = round((W - cw) * px), round((H - ch) * py)
    im = im.crop((x0, y0, x0 + cw, y0 + ch)).resize((OG_W, OG_H), Image.LANCZOS)
    for q in range(88, 40, -4):
        im.save(dest, "JPEG", quality=q, optimize=True, progressive=True)
        if dest.stat().st_size <= OG_MAX:
            return
    sys.exit(f"og_image: {dest.name} pesa massa")


for _f, _k in sorted(OG_USED.items()):
    _og_jpg(_k, OUT / "assets" / "og" / _f)
if (SRC / "img").exists():
    shutil.copytree(SRC / "img", OUT / "assets" / "img")
if (SRC / "fonts").exists():
    shutil.copytree(SRC / "fonts", OUT / "assets" / "fonts")
(OUT / ".nojekyll").write_text("")
_hl_falten = sorted(set(HL) - HL_SEEN)
if _hl_falten:
    raise SystemExit("hreflang: pàgines de data/hreflang.json que no existeixen en aquesta web: " + ", ".join(_hl_falten))
print(f"hreflang: {len(HL_SEEN)} pàgines amb etiquetes")
if NOINDEX:
    (OUT / "robots.txt").write_text("User-agent: *\nDisallow: /\n")
else:
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}sitemap.xml\n")
    today = time.strftime("%Y-%m-%d")
    urls = "".join(f"  <url><loc>{u}</loc><lastmod>{today}</lastmod></url>\n" for u in PAGES)
    (OUT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n', encoding="utf-8")
if (ROOT / "CNAME").exists():
    shutil.copy(ROOT / "CNAME", OUT / "CNAME")

for slug, texts in pending.items():
    out = DATA / "traducciones" / f"{slug}.pendientes.json"
    out.write_text(json.dumps({t: "" for t in texts}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"ATENCIÓ: {slug}: {len(texts)} textos sense traduir (surten en català). Són a {out.relative_to(ROOT)}: tradueix-los i passa'ls a data/traducciones/{slug}.json.")
for f in (DATA / "traducciones").glob("*.pendientes.json"):
    if f.name.split(".")[0] not in pending:
        f.unlink()

print(f"Centros de fuera de Cataluña: {CF_STATS}")
print(f"Fet: {len(cities)} ciutats, {len(territories)} territoris, {n_routes} rutes, {sum(len(g['maps']) for c in cities + territories for b in c['blocks'] for g in b['groups'])} mapes. adreça={SITE_URL} cercadors={'no' if NOINDEX else 'sí'}")
if ROUTE_FACTS:
    print(f"Ficha de ruta: {FACTS_MISSING['ascent']} rutas todavía sin «desnivel» y {FACTS_MISSING['access']} sin «accesibilidad» (no se muestran; las tiene que entregar el proyecto de Rutas).")
