#!/usr/bin/env python3
"""Comprova el canvi d'adreça dels cursos (data/site.json › courses › old_slugs): a totes les pàgines del sitemap, el cos és igual al de main
un cop canviades les adreces velles per les noves, cap enllaç a una adreça vella, la vella fora del sitemap i la nova dins.
Ús: python3 tools/comprova_adreces_cursos.py <repo> <worktree de main compilat>"""
import re, json, sys
from pathlib import Path
R=Path(sys.argv[1]); base=Path(sys.argv[2])/"docs"; D=R/"docs"
s=json.load(open(R/"data/site.json",encoding="utf-8")); U=s["publish"]["url"]
MOV={o:c["slug"] for c in s["courses"] for o in c.get("old_slugs",[])}
pages=[u[len(U):].strip("/") for u in re.findall(r"<loc>(.*?)</loc>",(D/"sitemap.xml").read_text(encoding="utf-8"))]
REV={v:k for k,v in MOV.items()}
def norm(x):
    x=re.sub(r'\?v=\d+','',x)
    for o,n in MOV.items(): x=x.replace(f'/{o}/',f'/{n}/').replace(f'"{o}/"',f'"{n}/"')
    return x
bad=0; head_changed=[]
for p in pages:
    f=lambda d,q: d/q/"index.html" if q else d/"index.html"
    h=f(D,p).read_text(encoding="utf-8"); b=f(base,REV.get(p,p)).read_text(encoding="utf-8")
    hh,hb=h.split("</head>",1); bh,bb=b.split("</head>",1)
    if norm(hb)!=norm(bb): bad+=1; print("COS diferent:",p)
    if re.sub(r'\?v=\d+','',hh)!=re.sub(r'\?v=\d+','',bh): head_changed.append(p)
    for o in MOV:   # cap enllaç a una adreça vella
        if re.search(rf'href="[^"]*(?<![\w-]){o}/', h): bad+=1; print("enllaç a adreça vella:",p,o)
print(f"{len(pages)} pàgines del sitemap; cos igual (amb l'adreça nova) a totes: {bad==0}; head canviat a: {head_changed}")
for o,n in MOV.items(): print("al sitemap:", o, (U+o+"/") in (D/"sitemap.xml").read_text(), "|", n, (U+n+"/") in (D/"sitemap.xml").read_text())
sys.exit(1 if bad else 0)
