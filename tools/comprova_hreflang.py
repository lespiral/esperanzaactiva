#!/usr/bin/env python3
"""Comprova les etiquetes hreflang de les dues webs de Camins d'Esperança [Activa] (mateix fitxer als dos repositoris).

Ús (amb les dues carpetes docs/ ja compilades):
    python3 tools/comprova_hreflang.py --cat <docs de la .cat> --org <docs de la .org> [--base-cat <docs d'abans>] [--base-org <docs d'abans>]

Què comprova (codi de sortida 1 si falla qualsevol cosa):
  1. Cada pàgina amb etiquetes en té exactament dues (ca i es), i l'adreça de la seva pròpia llengua és EXACTAMENT el seu canonical
     (mateix domini, mateixa barra final; a la .cat, el domini en punycode tal com el serveix el canonical).
  2. L'etiqueta de l'altra llengua apunta a una pàgina que existeix (carpeta amb index.html a l'altra web) i l'adreça és EXACTAMENT
     el canonical d'aquella pàgina; la pàgina no és de redirecció ni té noindex.
  3. Reciprocitat: la pàgina d'arribada té etiquetes que tornen a la pàgina de sortida (les mateixes dues adreces, i la seva és la del canonical d'origen).
  4. Cap pàgina no té etiquetes si no és a data/hreflang.json, i totes les de la taula en tenen a les dues webs.
  5. Llista les pàgines indexables SENSE etiqueta (perquè es vegi què queda fora a propòsit).
  6. Meta description de la portada (i og:description): la de data/site.json, d'un màxim de 155 caràcters.
  7. Amb --base-cat / --base-org: les pàgines de «després» són iguals a les d'«abans» un cop tretes les etiquetes hreflang i les
     marques de temps (?v=) i els espais entre etiquetes; a la portada, també les dues descripcions. Així es veu que només ha canviat el head.
"""
import argparse, html, json, re, sys
from pathlib import Path

ALT_RE = re.compile(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)">')
ALT_LINE_RE = re.compile(r'[ \t]*<link rel="alternate" hreflang="[^"]+" href="[^"]+">\n')
CANON_RE = re.compile(r'<link rel="canonical" href="([^"]*)"')
REFRESH_RE = re.compile(r'http-equiv="refresh"', re.I)
NOINDEX_RE = re.compile(r'<meta name="robots" content="noindex"')
DESC_RE = re.compile(r'<meta name="description" content="([^"]*)"')
OGDESC_RE = re.compile(r'<meta property="og:description" content="([^"]*)"')
LANG_RE = re.compile(r'<html lang="([^"]+)"')
V_RE = re.compile(r'\?v=\d+')
WS_RE = re.compile(r'>\s+<')   # espais i salts de línia entre etiquetes: no compten (el head ara té les etiquetes noves en línies pròpies)


def read_pages(docs: Path):
    """camí (sense barres) -> text HTML, per a cada carpeta amb index.html (i la 404)."""
    out = {}
    for p in docs.rglob("index.html"):
        rel = p.parent.relative_to(docs).as_posix()
        out["" if rel == "." else rel] = p.read_text(encoding="utf-8")
    return out


def url_to_path(url: str, base: str):
    if not url.startswith(base):
        return None
    rest = url[len(base):]
    return rest.rstrip("/")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cat", required=True)
    ap.add_argument("--org", required=True)
    ap.add_argument("--base-cat")
    ap.add_argument("--base-org")
    ap.add_argument("--taula", default=str(Path(__file__).resolve().parent.parent / "data" / "hreflang.json"))
    a = ap.parse_args()

    taula = json.loads(Path(a.taula).read_text(encoding="utf-8"))
    base = {"ca": taula["urls"]["ca"], "es": taula["urls"]["es"]}
    sites = {"ca": read_pages(Path(a.cat)), "es": read_pages(Path(a.org))}
    esperades = {"ca": {p[0] for p in taula["pairs"]}, "es": {p[1] for p in taula["pairs"]}}
    errors, avisos = [], []

    def canon(lang, path):
        h = sites[lang].get(path)
        if h is None:
            return None
        m = CANON_RE.search(h)
        return m.group(1) if m else None

    def tags(lang, path):
        return ALT_RE.findall(sites[lang][path])

    n_ok = 0
    for lang, other in (("ca", "es"), ("es", "ca")):
        site = sites[lang]
        for path, h in sorted(site.items()):
            t = tags(lang, path)
            if not t:
                continue
            etiqueta = f"[{lang}] /{path}{'/' if path else ''}"
            if path not in esperades[lang]:
                errors.append(f"{etiqueta}: té etiquetes però no és a data/hreflang.json")
                continue
            if sorted(l for l, _ in t) != ["ca", "es"]:
                errors.append(f"{etiqueta}: ha de tenir exactament ca i es; té {[l for l, _ in t]}")
                continue
            d = dict(t)
            c = canon(lang, path)
            # 1. autoreferència = canonical exacte
            if d[lang] != c:
                errors.append(f"{etiqueta}: l'etiqueta {lang} ({d[lang]}) no coincideix amb el canonical ({c})")
            if LANG_RE.search(h).group(1) != lang:
                errors.append(f"{etiqueta}: el lang de la pàgina no és {lang}")
            # 2. l'altra llengua: existeix, canonical exacte, indexable
            dest = url_to_path(d[other], base[other])
            if dest is None or dest not in sites[other]:
                errors.append(f"{etiqueta}: l'etiqueta {other} apunta a una pàgina que no existeix: {d[other]}")
                continue
            hd = sites[other][dest]
            if canon(other, dest) != d[other]:
                errors.append(f"{etiqueta}: l'etiqueta {other} ({d[other]}) no coincideix amb el canonical de la pàgina d'arribada ({canon(other, dest)})")
            if REFRESH_RE.search(hd) or NOINDEX_RE.search(hd):
                errors.append(f"{etiqueta}: la pàgina d'arribada {d[other]} és de redirecció o té noindex")
            # 3. reciprocitat
            td = tags(other, dest)
            dd = dict(td)
            if not td:
                errors.append(f"{etiqueta}: {d[other]} no té etiquetes de tornada")
            else:
                if dd.get(lang) != c:
                    errors.append(f"{etiqueta}: {d[other]} no t'etiqueta de tornada (diu {dd.get(lang)}, hauria de dir {c})")
                if dd.get(other) != d[other]:
                    errors.append(f"{etiqueta}: {d[other]} no s'auto-etiqueta com a {d[other]} (diu {dd.get(other)})")
            n_ok += 1
        # 4. totes les de la taula en tenen
        for path in sorted(esperades[lang]):
            if path not in site:
                errors.append(f"[{lang}] /{path}: és a data/hreflang.json però la pàgina no existeix")
            elif not tags(lang, path):
                errors.append(f"[{lang}] /{path}: és a data/hreflang.json però no té etiquetes")

    # 5. pàgines indexables sense etiqueta
    print("Pàgines indexables SENSE etiqueta (a propòsit):")
    for lang, nom in (("ca", ".cat"), ("es", ".org")):
        sense = []
        for path, h in sorted(sites[lang].items()):
            if tags(lang, path) or REFRESH_RE.search(h) or NOINDEX_RE.search(h):
                continue
            sense.append(path)
        grups = {}
        for p in sense:
            grups.setdefault(p.split("/")[0], []).append(p)
        print(f"  {nom}: {len(sense)} pàgines; per arrel: " + ", ".join(f"{k} ({len(v)})" for k, v in list(grups.items())[:14]) + (" …" if len(grups) > 14 else ""))

    # 6. meta description de la portada
    for lang, nom, docs in (("ca", ".cat", a.cat), ("es", ".org", a.org)):
        site_json = json.loads((Path(docs).parent / "data" / "site.json").read_text(encoding="utf-8"))
        esperada = site_json["home"]["meta_description"]
        h = sites[lang][""]
        m, og = DESC_RE.search(h), OGDESC_RE.search(h)
        got = html.unescape(m.group(1)) if m else None
        got_og = html.unescape(og.group(1)) if og else None
        if got != esperada:
            errors.append(f"{nom} portada: meta description ({got}) no és la de site.json")
        if got_og != esperada:
            errors.append(f"{nom} portada: og:description ({got_og}) no és la de site.json")
        if len(esperada) > 155:
            errors.append(f"{nom} portada: la meta description fa {len(esperada)} caràcters (>155)")
        print(f"Portada {nom}: meta description {len(esperada)} caràcters · «{esperada}»")

    # 7. només ha canviat el head
    for lang, nom, docs_b in (("ca", ".cat", a.base_cat), ("es", ".org", a.base_org)):
        if not docs_b:
            continue
        antics = read_pages(Path(docs_b))
        diferents = []
        for path, h in sites[lang].items():
            if path not in antics:
                errors.append(f"{nom} /{path}: pàgina nova que no hi era a l'abans")
                continue
            a_, b_ = antics[path], h
            b_ = ALT_LINE_RE.sub("", b_)
            if path == "":
                for rx in (DESC_RE, OGDESC_RE):
                    a_ = rx.sub("", a_, count=1)
                    b_ = rx.sub("", b_, count=1)
            if WS_RE.sub('><', V_RE.sub("", a_)) != WS_RE.sub('><', V_RE.sub("", b_)):
                diferents.append(path)
        baixes = sorted(set(antics) - set(sites[lang]))
        for p in baixes:
            errors.append(f"{nom} /{p}: pàgina que hi era abans i ara no")
        for p in diferents:
            errors.append(f"{nom} /{p}: canvia alguna cosa més que les etiquetes hreflang i les descripcions de la portada")
        print(f"{nom}: {len(sites[lang])} pàgines després / {len(antics)} abans; pàgines amb canvis fora de les etiquetes hreflang i de la descripció de la portada: {len(diferents)}")

    print(f"Etiquetes d'altra llengua comprovades (existeix, canonical exacte, tornada): {n_ok}")
    if errors:
        print(f"\nERRORS ({len(errors)}):")
        for e in errors[:60]:
            print("  -", e)
        sys.exit(1)
    print("hreflang: tot correcte.")


if __name__ == "__main__":
    main()
