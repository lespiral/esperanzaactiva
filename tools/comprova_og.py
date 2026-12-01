#!/usr/bin/env python3
"""Comprova og:image/twitter:image: python3 tools/comprova_og.py <repo> <worktree de main compilat>"""
import sys,re,os,glob,json
from xml.etree import ElementTree as ET
repo,base=sys.argv[1],sys.argv[2]
D=f"{repo}/docs"
sm=open(f"{D}/sitemap.xml",encoding="utf-8").read()
urls=re.findall(r"<loc>(.*?)</loc>",sm)
site=json.load(open(f"{repo}/data/site.json",encoding="utf-8"))
root=site["publish"]["url"]
bad=0
cs={c["slug"]:c for c in site["courses"]}
for u in urls:
    p=u[len(root):].strip("/")
    f=f"{D}/{p}/index.html" if p else f"{D}/index.html"
    h=open(f,encoding="utf-8").read()
    oi=re.findall(r'<meta property="og:image" content="([^"]*)"',h); ti=re.findall(r'<meta name="twitter:image" content="([^"]*)"',h)
    tc=re.findall(r'name="twitter:card"',h)
    exp=root+"assets/og/"+("camins-og-curs%d.jpg"%(list(site["og_image"]["cursos"]).index(site["courses"][[c["slug"] for c in site["courses"]].index(p)]["key"])+1) if p in cs else "camins-og-general.jpg")
    if not(len(oi)==1 and len(ti)==1 and len(tc)==1 and oi==ti==[exp]):
        bad+=1; print("MAL",p,oi,ti,exp)
    # només head canvia: treure les 6 línies i comparar amb base
    q={c["slug"]:(c.get("old_slugs") or [c["slug"]])[0] for c in site["courses"]}.get(p,p)   # curs mogut: es compara amb l'adreça d'abans
    b=open(f"{base}/docs/{q}/index.html" if q else f"{base}/docs/index.html",encoding="utf-8").read()
    h2=re.sub(r'  <meta property="og:image[^\n]*\n|  <meta name="twitter:[^\n]*\n','',h); h2=re.sub(r"\?v=\d+","",h2)
    b=re.sub(r"\?v=\d+","",b)
    if h2!=b: bad+=1; print("DIFF fora del head",p)
print(len(urls),"pàgines; errors:",bad)
for fn in sorted(glob.glob(f"{D}/assets/og/*")): print(os.path.basename(fn),os.path.getsize(fn))
