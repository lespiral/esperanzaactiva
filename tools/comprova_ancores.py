#!/usr/bin/env python3
"""Comprovador d'àncores (Canvi 19, 6/12/2026): a tot el web compilat, l'id de cada enllaç intern amb àncora existeix a la pàgina destí?

Mira:
  1. Els enllaços de les pàgines (<a href>, <area href>): «pagina/#id» i «#id» (mateixa pàgina).
  2. El menú de llocs: assets/llocs.json (cada text «pagina/#id»).
  3. Els desplegables «Ve directament a…» (<select data-jump>): el valor de cada opció és l'id d'un element de la mateixa pàgina.
  4. El cercador per ubicació i els cercadors de centres: assets/rutas.json, assets/rutas-<ciutat>.json i assets/espais.json
     (cada fila porta la pàgina, a la posició 3, i l'id, a la posició 5; la web en fa «pagina/#id»).
També comprova que la pàgina destí existeix (un enllaç a una pàgina que no hi és es compta com a trencat).

Ús (des de l'arrel del repositori, amb docs/ compilat): python3 tools/comprova_ancores.py [docs] [--json sortida.json]
Surt amb codi 1 si hi ha cap àncora o pàgina trencada.
"""
import sys, os, re, json, glob, collections
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse, unquote

args = [a for a in sys.argv[1:] if not a.startswith("--")]
DOCS = os.path.abspath(args[0] if args else "docs")
OUTJSON = sys.argv[sys.argv.index("--json") + 1] if "--json" in sys.argv else None
HOST = ""
cn = os.path.join(os.path.dirname(DOCS), "CNAME")
if os.path.exists(cn):
    HOST = open(cn, encoding="utf8").read().strip()
BASE = "https://" + (HOST or "web.local") + "/"


class P(HTMLParser):
    def __init__(s):
        super().__init__(convert_charrefs=True)
        s.ids = set(); s.links = []; s.jump = []; s._in_jump = False
    def handle_endtag(s, tag):
        if tag == "select": s._in_jump = False
    def handle_starttag(s, tag, attrs):
        a = dict(attrs)
        if tag == "select": s._in_jump = "data-jump" in a
        if tag == "option" and s._in_jump and a.get("value"): s.jump.append(a["value"])
        if a.get("id"): s.ids.add(a["id"])
        if tag == "a" and a.get("name"): s.ids.add(a["name"])
        if tag in ("a", "area") and a.get("href"): s.links.append(a["href"])


def page_url(path):
    rel = os.path.relpath(path, DOCS).replace(os.sep, "/")
    if rel == "index.html": return BASE
    if rel.endswith("/index.html"): return BASE + rel[:-10]
    return BASE + rel


pages = {}   # url de la pàgina -> (ruta, ids)
for root, _, fs in os.walk(DOCS):
    for f in fs:
        if f.endswith(".html"):
            p = os.path.join(root, f)
            x = P(); x.feed(open(p, encoding="utf8").read())
            pages[page_url(p)] = (p, x)


def find(url_path):
    """La pàgina HTML que serveix aquesta adreça (sense àncora), o None."""
    for cand in (url_path, url_path.rstrip("/") + "/", url_path + ".html"):
        if cand in pages: return pages[cand]
    return None


def exists_file(url_path):
    rel = url_path[len(BASE):] if url_path.startswith(BASE) else ""
    return bool(rel) and os.path.exists(os.path.join(DOCS, unquote(rel)))


broken = []      # (origen, destí, motiu)
checked = 0
seen = set()


def check(origin, target, kind):
    """target: adreça absoluta (amb possible #àncora)."""
    global checked
    u = urlparse(target)
    if u.netloc and u.netloc != HOST:   # enllaç extern
        return
    path = u.scheme + "://" + u.netloc + u.path if u.netloc else target.split("#")[0]
    frag = unquote(u.fragment)
    if not frag or frag in ("top",):
        # sense àncora: només cal que la pàgina existeixi
        pass
    key = (origin if kind != "html" else "", path, frag)
    checked += 1
    pg = find(path)
    if pg is None:
        if not exists_file(path):
            broken.append((origin, target, "la pàgina no existeix"))
        return
    if frag and frag not in pg[1].ids:
        broken.append((origin, target, "l'id no existeix a la pàgina destí"))


# 1. enllaços de les pàgines
for url, (p, x) in sorted(pages.items()):
    for h in x.links:
        if re.match(r"^(mailto:|tel:|javascript:|sms:|data:)", h): continue
        if h.strip() in ("", "#"): continue
        t = urljoin(url, h)
        if urlparse(t).netloc and urlparse(t).netloc != HOST: continue
        if "#" not in t:      # sense àncora: no entra aquí (ho comprova l'altre comprovador d'enllaços)
            continue
        check(os.path.relpath(p, DOCS), t, "html")

# 2b. desplegables «Ve directament a…» (data-jump): el valor de cada opció és un id de la mateixa pàgina
for url, (p, x) in sorted(pages.items()):
    for v in x.jump:
        checked += 1
        if v not in x.ids:
            broken.append((os.path.relpath(p, DOCS), url + "#" + v + "  [opció del desplegable]", "l'id no existeix a la pàgina"))

# 2. menú de llocs
def walk_strings(o):
    if isinstance(o, str): yield o
    elif isinstance(o, dict):
        for v in o.values(): yield from walk_strings(v)
    elif isinstance(o, list):
        for v in o: yield from walk_strings(v)

lp = os.path.join(DOCS, "assets", "llocs.json")
if os.path.exists(lp):
    for s in walk_strings(json.load(open(lp, encoding="utf8"))):
        if "/#" in s or s.startswith("#"):
            check("assets/llocs.json", urljoin(BASE, s), "json")

# 4. cercadors (files: [lat, lon, curs, pàgina, lloc, id, nom, mid, …])
for f in sorted(glob.glob(os.path.join(DOCS, "assets", "rutas*.json")) + [os.path.join(DOCS, "assets", "espais.json")]):
    if not os.path.exists(f): continue
    d = json.load(open(f, encoding="utf8"))
    for r in d.get("routes", []):
        if isinstance(r, list) and len(r) > 5 and isinstance(r[3], str) and isinstance(r[5], str):
            check(os.path.relpath(f, DOCS), urljoin(BASE, r[3] + "/#" + r[5]), "json")

by = collections.Counter(o for o, _, _ in broken)
print(f"{DOCS}\n  àncores/enllaços comprovats: {checked} · trencats: {len(broken)}")
uniq = sorted(set(broken))
for o, t, m in uniq[:60]:
    print(f"  - {o} → {t.replace(BASE, '/')} ({m})")
if len(uniq) > 60: print(f"  … i {len(uniq) - 60} més")
if OUTJSON:
    json.dump([{"origen": o, "desti": t.replace(BASE, "/"), "motiu": m} for o, t, m in uniq], open(OUTJSON, "w"), ensure_ascii=False, indent=1)
sys.exit(1 if broken else 0)
