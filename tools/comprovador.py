#!/usr/bin/env python3
"""Comprovador d'abans i després de les webs de Camins d'Esperança [Activa].

Compara dues carpetes docs/ (la de «abans», la línia de base, i la de «després») i diu
què ha desaparegut. Una baixa no prevista fa fallar el comprovador (codi de sortida 1).

Ús:
    python3 tools/comprovador.py --base <docs d'abans> --new docs [--permesos tools/comprovador_permesos.json]
                                 [--base-log build-abans.log] [--new-log build-despres.log]

Com treure el «abans» (el que hi ha publicat a main):
    git worktree add /tmp/base main        # i després  --base /tmp/base/docs
(o, si hi ha canvis sense desar, copiar docs/ abans de tornar a compilar).

Què compara:
  1. Pàgines: les adreces del sitemap.xml i les carpetes amb index.html.
  2. Ids: tots els id="…" de cada pàgina (les rutes són els que acaben en «-ruta-N»).
  3. Cercador per ubicació (assets/rutas.json): les rutes que hi eren, i que n'hi hagi el mateix nombre.
  4. Avisos «rutes sense punt d'inici» de build.py (no han de pujar). Cal passar els dos logs.
  5. Enllaços de fora (Wikiloc, My Maps, Thinkific, Instagram…): cap pàgina en pot perdre cap.
  6. Enllaços interns: que cada enllaç de la web (pàgina i #àncora) tingui destí. Només falla si
     l'enllaç trencat és NOU (els que ja eren trencats abans es llisten però no fan fallar).
  7. Fitxers (assets): cap fitxer d'assets no ha de desaparèixer.

Llista permesa (--permesos, JSON): només el que s'ha decidit retirar. Claus, totes llistes de patrons
(fnmatch; «*» val per qualsevol tros):
  "pagines":   ["economia-social"]                       adreces de pàgina (sense barra final)
  "ids":       ["catalunya-central#manresa-centres-*"]   «pàgina#id»
  "rutas":     ["pagina#id-ruta"]                         entrades de rutas.json
  "enllacos":  ["pagina -> https://…"]                    enllaços de fora
  "fitxers":   ["assets/img/vell.png"]
  "moguts":    {"economia-social": "sostenir-la-vida"}   pàgina que canvia d'adreça (vella → nova). La vella ha de passar a
               ser de redirecció cap a la nova, la nova ha de ser al sitemap, i els ids i enllaços de fora de la vella
               es busquen a la nova (no compten com a baixes ni com a ids nous).
Una pàgina permesa que passa a ser de redirecció ha de tenir, a més, el destí existent.
"""
import argparse, fnmatch, json, re, sys
from pathlib import Path
from urllib.parse import urlsplit, unquote

ID_RE = re.compile(r'\bid="([^"]+)"')
HREF_RE = re.compile(r'\b(?:href|src)="([^"]*)"')
# Les etiquetes hreflang apunten per definició a l'altra web: no són enllaços interns d'aquesta (no es comproven aquí; ho fa tools/comprova_hreflang.py)
ALT_RE = re.compile(r'<link rel="alternate" hreflang="[^"]*" href="[^"]*">')
REFRESH_RE = re.compile(r'<meta[^>]+http-equiv="refresh"[^>]+content="[^"]*url=([^"]+)"', re.I)
LOC_RE = re.compile(r"<loc>([^<]+)</loc>")
ROUTE_ID_RE = re.compile(r"-ruta-\d+$")
SINPUNT_RE = re.compile(r"ATENCI[ÓO]:\s*(\d+) rutes sense punt d'inici")
OWN_HOSTS = ("esperanzaactiva.org", "www.esperanzaactiva.org", "xn--esperanaactiva-mjb.cat", "www.xn--esperanaactiva-mjb.cat",
             "esperançaactiva.cat", "lespiral.github.io")
# Només aquests «src» de fora no compten com a enllaç a vigilar (tipografies i similars)
IGNORED_EXT = ("fonts.googleapis.com", "fonts.gstatic.com")


def page_key(docs, f):
    rel = f.relative_to(docs).as_posix()
    if rel == "index.html":
        return ""
    if rel.endswith("/index.html"):
        return rel[: -len("/index.html")]
    return rel  # p. ex. 404.html


def scan(docs):
    docs = Path(docs)
    pages, files = {}, set()
    for f in docs.rglob("*"):
        if not f.is_file():
            continue
        rel = f.relative_to(docs).as_posix()
        if f.suffix == ".html":
            txt = f.read_text(encoding="utf-8", errors="replace")
            ids = ID_RE.findall(txt)
            hrefs = HREF_RE.findall(ALT_RE.sub('', txt))
            m = REFRESH_RE.search(txt)
            pages[page_key(docs, f)] = {"ids": set(ids), "hrefs": hrefs, "refresh": m.group(1) if m else None}
        elif rel.startswith("assets/") or rel in ("CNAME", "robots.txt", "sitemap.xml"):
            files.add(rel)
    sm = docs / "sitemap.xml"
    sitemap = set(LOC_RE.findall(sm.read_text(encoding="utf-8"))) if sm.exists() else set()
    rutas = {}
    rj = docs / "assets" / "rutas.json"
    if rj.exists():
        for r in json.loads(rj.read_text(encoding="utf-8"))["routes"]:
            rutas[f"{r[3]}#{r[5]}"] = (r[0], r[1])
    return {"docs": docs, "pages": pages, "files": files, "sitemap": sitemap, "rutas": rutas}


def classify(href, page):
    """Torna ('ext', url) | ('int', pàgina, fragment) | ('asset', camí) | None."""
    href = href.strip()
    if not href or href.startswith(("mailto:", "tel:", "javascript:", "data:")):
        return None
    sp = urlsplit(href)
    if sp.scheme in ("http", "https") or href.startswith("//"):
        host = (sp.netloc or "").lower()
        if host in OWN_HOSTS:
            path, frag = sp.path, sp.fragment
            if host == "lespiral.github.io":  # …/esperanzaactiva/ o …/esperancaactiva/
                path = "/" + "/".join(path.strip("/").split("/")[1:])
            return resolve(path, frag, page, absolute=True)
        if host in IGNORED_EXT:
            return None
        return ("ext", href)
    return resolve(sp.path, sp.fragment, page, absolute=False)


def resolve(path, frag, page, absolute):
    path = unquote(path)
    if absolute or path.startswith("/"):
        parts = [p for p in path.split("/") if p]
    elif path == "":
        parts = [p for p in page.split("/") if p] if not page.endswith(".html") else []
        return ("int", page, unquote(frag))
    else:
        base = [p for p in page.split("/") if p]
        if page.endswith(".html"):
            base = base[:-1]
        parts = base[:]
        for p in path.split("/"):
            if p in ("", "."):
                continue
            if p == "..":
                if parts:
                    parts.pop()
            else:
                parts.append(p)
    rel = "/".join(parts)
    last = parts[-1] if parts else ""
    if "." in last and not last.endswith(".html"):
        return ("asset", rel)
    if last.endswith(".html"):
        return ("int", rel, unquote(frag))
    return ("int", rel, unquote(frag))


def analyse_links(s):
    """Enllaços de fora per pàgina i enllaços interns trencats."""
    ext, broken = {}, set()
    pages, files = s["pages"], s["files"]
    for page, d in pages.items():
        e = set()
        for h in d["hrefs"]:
            c = classify(h, page)
            if not c:
                continue
            if c[0] == "ext":
                e.add(c[1])
            elif c[0] == "asset":
                if c[1] not in files and not (s["docs"] / c[1]).exists():
                    broken.add(f"{page or '/'} -> {c[1]} (fitxer)")
            else:
                _, tgt, frag = c
                if tgt not in pages:
                    broken.add(f"{page or '/'} -> /{tgt} (pàgina)")
                elif frag and frag not in pages[tgt]["ids"]:
                    broken.add(f"{page or '/'} -> /{tgt}#{frag} (àncora)")
        ext[page] = e
    return ext, broken


def allowed(item, patterns):
    return any(fnmatch.fnmatchcase(item, p) for p in patterns)


def log_sinpunt(path):
    if not path:
        return None
    m = SINPUNT_RE.search(Path(path).read_text(encoding="utf-8", errors="replace"))
    return int(m.group(1)) if m else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", required=True, help="docs/ d'abans (línia de base)")
    ap.add_argument("--new", required=True, help="docs/ de després")
    ap.add_argument("--permesos", help="JSON amb la llista permesa")
    ap.add_argument("--base-log"), ap.add_argument("--new-log")
    ap.add_argument("--max-llista", type=int, default=15, help="quants elements mostrar de cada llista")
    a = ap.parse_args()

    perm = json.loads(Path(a.permesos).read_text(encoding="utf-8")) if a.permesos else {}
    P = {k: perm.get(k, []) for k in ("pagines", "ids", "rutas", "enllacos", "fitxers")}
    MOV = perm.get("moguts", {})
    A, B = scan(a.base), scan(a.new)
    fails, notes = [], []

    def show(title, items, fail=True):
        items = sorted(items)
        if not items:
            return
        (fails if fail else notes).append(f"{title}: {len(items)}")
        print(f"\n{'✗' if fail else '·'} {title}: {len(items)}")
        for i in items[: a.max_llista]:
            print("    " + str(i))
        if len(items) > a.max_llista:
            print(f"    … i {len(items) - a.max_llista} més")

    print(f"Abans: {len(A['pages'])} pàgines, {len(A['sitemap'])} al sitemap, {sum(len(p['ids']) for p in A['pages'].values())} ids "
          f"({sum(1 for p in A['pages'].values() for i in p['ids'] if ROUTE_ID_RE.search(i))} de ruta), {len(A['rutas'])} rutes al cercador")
    print(f"Després: {len(B['pages'])} pàgines, {len(B['sitemap'])} al sitemap, {sum(len(p['ids']) for p in B['pages'].values())} ids "
          f"({sum(1 for p in B['pages'].values() for i in p['ids'] if ROUTE_ID_RE.search(i))} de ruta), {len(B['rutas'])} rutes al cercador")

    # 1. Pàgines i sitemap
    gone_pages = [p for p in A["pages"] if p not in B["pages"] and not allowed(p, P["pagines"])]
    show("Pàgines que han desaparegut", gone_pages)
    for old, new in MOV.items():
        print(f"\n· Pàgina moguda: /{old}/ → /{new}/")
        if old not in A["pages"]:
            show(f"Pàgina moguda que no existia abans ({old})", [old])
        if new not in B["pages"] or B["pages"][new]["refresh"]:
            show(f"Pàgina moguda sense destí ({old} → {new})", [new])
        dest = B["pages"].get(old, {}).get("refresh")
        c = classify(dest, old) if dest else None
        if not (c and c[0] == "int" and c[1] == new):
            show(f"L'adreça vella no redirigeix a la nova ({old} → {dest})", [old])
        if not any(u.rstrip("/").endswith("/" + new) for u in B["sitemap"]):
            show(f"L'adreça nova no és al sitemap ({new})", [new])
        if any(u.rstrip("/").endswith("/" + old) for u in B["sitemap"]):
            show(f"L'adreça vella encara és al sitemap ({old})", [old])
    for p in A["pages"]:
        if p in MOV:
            continue
        if p in B["pages"] and B["pages"][p]["refresh"] and not A["pages"][p]["refresh"]:
            dest = B["pages"][p]["refresh"]
            c = classify(dest, p)
            ok = c and (c[0] == "ext" or (c[0] == "int" and c[1] in B["pages"]))
            if not allowed(p, P["pagines"]):
                show(f"Pàgina que ha passat a ser de redirecció sense estar permesa ({p} → {dest})", [p])
            elif not ok:
                show(f"Redirecció amb destí que no existeix ({p} → {dest})", [p])
    show("Adreces del sitemap que han desaparegut",
         [u for u in A["sitemap"] - B["sitemap"] if not allowed(u.split("//", 1)[-1].split("/", 1)[-1].rstrip("/"), P["pagines"])
          and u.split("//", 1)[-1].split("/", 1)[-1].rstrip("/") not in MOV])
    show("Adreces noves al sitemap (informatiu)", B["sitemap"] - A["sitemap"], fail=False)

    # 2. Ids (pàgines que han desaparegut ja s'han comptat a dalt)
    lost_ids, lost_routes = [], []
    for p, d in A["pages"].items():
        if p not in B["pages"] or p in gone_pages:
            continue
        q = MOV.get(p, p)   # pàgina moguda: els ids es busquen a l'adreça nova
        if q not in B["pages"]:
            continue
        for i in d["ids"] - B["pages"][q]["ids"]:
            key = f"{p}#{i}"
            if allowed(key, P["ids"]) or allowed(p, P["pagines"]):
                continue
            (lost_routes if ROUTE_ID_RE.search(i) else lost_ids).append(key)
    show("Ids de RUTA que han desaparegut", lost_routes)
    show("Altres ids (seccions, grups, mapes) que han desaparegut", lost_ids)
    REV = {n: o for o, n in MOV.items()}
    new_ids = sum(len(d["ids"] - A["pages"].get(REV.get(p, p), {"ids": set()})["ids"] - (A["pages"][p]["ids"] if p in MOV and p in A["pages"] else set()))
                  for p, d in B["pages"].items())
    print(f"\n· Ids nous (informatiu): {new_ids}")

    # 3. Cercador per ubicació
    lost_r = [k for k in A["rutas"] if k not in B["rutas"] and not allowed(k, P["rutas"])]
    show("Rutes que han desaparegut del cercador (assets/rutas.json)", lost_r)
    moved = [k for k, v in A["rutas"].items() if k in B["rutas"] and B["rutas"][k] != v]
    show("Rutes del cercador amb el punt d'inici canviat", moved)
    show("Rutes noves al cercador (informatiu)", set(B["rutas"]) - set(A["rutas"]), fail=False)

    # 4. Avisos «sense punt d'inici»
    sa, sb = log_sinpunt(a.base_log), log_sinpunt(a.new_log)
    if sa is not None and sb is not None:
        print(f"\n· Rutes sense punt d'inici: abans {sa}, després {sb}")
        if sb > sa:
            fails.append("Han pujat les rutes sense punt d'inici")
            print(f"✗ Han pujat les rutes sense punt d'inici ({sa} → {sb})")
    else:
        print("\n· Rutes sense punt d'inici: no comprovat (falten --base-log i --new-log)")

    # 5 i 6. Enllaços
    ext_a, broken_a = analyse_links(A)
    ext_b, broken_b = analyse_links(B)
    lost_ext = []
    for p, e in ext_a.items():
        if p not in B["pages"] or p in gone_pages:
            continue
        for u in e - ext_b.get(MOV.get(p, p), set()):
            if not allowed(f"{p or '/'} -> {u}", P["enllacos"]) and not allowed(p, P["pagines"]):
                lost_ext.append(f"{p or '/'} -> {u}")
    show("Enllaços de fora que una pàgina ha perdut", lost_ext)
    show("Enllaços interns trencats NOUS", broken_b - broken_a)
    show(f"Enllaços interns que ja eren trencats abans (informatiu; abans {len(broken_a)}, després {len(broken_b)})",
         broken_b & broken_a, fail=False)

    # 6b. Enllaços interns que passen per una pàgina de redirecció (p. ex. una adreça vella d'un curs)
    def via_redirect(s):
        out = set()
        for page, d in s["pages"].items():
            if d["refresh"]:
                continue
            for h in d["hrefs"]:
                c = classify(h, page)
                if c and c[0] == "int" and c[1] in s["pages"] and s["pages"][c[1]]["refresh"]:
                    out.add(f"{page or '/'} -> /{c[1]}")
        return out
    vr_a, vr_b = via_redirect(A), via_redirect(B)
    show("Enllaços interns NOUS que passen per una pàgina de redirecció", vr_b - vr_a)
    show(f"Enllaços interns que ja passaven per una redirecció (informatiu)", vr_b & vr_a, fail=False)

    # 7. Fitxers
    show("Fitxers d'assets que han desaparegut", [f for f in A["files"] - B["files"] if not allowed(f, P["fitxers"])])

    print("\n" + ("✗ NO PASSA: " + "; ".join(fails) if fails else "✓ PASSA: cap baixa no prevista."))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
