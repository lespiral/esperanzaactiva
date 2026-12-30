#!/usr/bin/env python3
"""Imatges de compartir de Camins (og:image, 1200 x 630), plantilla de les d'El Trabajo (docs 106 i 107 del Drive; aprovada 30/12/2026).
Ús: construeix la web (python3 build.py) i després python3 tools/genera-og-camins.py -> escriu src/og/ (el build les copia a docs/assets/og/).
Cal Playwright, /usr/bin/google-chrome, Pillow i les fonts Montserrat (800 i 700) instal·lades al sistema. El títol és l'H1 de la pàgina ja construïda.
Contingut nou: afegeix-lo a PAGES/PHOTO/LABEL i a data/site.json › og_image › v2."""
import io, base64, html, json, re
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parent.parent; HERE = ROOT / "src"; OUT = ROOT / "src" / "og"; OUT.mkdir(exist_ok=True)
FOT = ROOT / "src" / "img" / "fotos"
LANGS = ("es",) if "esperanza" in ROOT.name else ("ca",)   # una web, una llengua (esperancaactiva = ca, esperanzaactiva = es)
PH_W = 610
PANEL, BAR, TITLE, SEC = "#11352c", "#e2c668", "#ffffff", "#e3eee9"
TAG = {"ca": "Atura't, reflexiona i fes un pas", "es": "Detente, reflexiona y da un paso"}
BRAND = {"ca": ("Camins d'Esperança [Activa]", "esperançaactiva.cat"), "es": ("Caminos de Esperanza [Activa]", "esperanzaactiva.org")}
H1 = lambda lang, d: re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>","",re.search(r"<h1[^>]*>(.*?)</h1>",open(ROOT / "docs" / d, encoding="utf-8").read(),re.S).group(1)))).strip()
PARC = ("parc-1920.webp", "36%")
# clau: (foto, focus) per pàgina; etiqueta; secció (None = domini)
PAGES = {  # id: {lang: (slug de la pàgina, fitxer H1)}
 "portada":   {"ca":("portada","index.html"),                          "es":("portada","index.html")},
 "cursos":    {"ca":("cursos","cursos/index.html"),                    "es":("cursos","cursos/index.html")},
 "benvinguda":{"ca":("benvinguda","benvinguda/index.html"),            "es":("bienvenida","bienvenida/index.html")},
 "preguntes": {"ca":("preguntes","preguntes/index.html"),              "es":("preguntas","preguntas/index.html")},
 "contacte":  {"ca":("contacte","contacte/index.html"),                "es":("contacto","contacto/index.html")},
 "centres":   {"ca":("centres-colaboradors","centres-colaboradors/index.html"), "es":("centros-colaboradores","centros-colaboradores/index.html")},
 "ciutats":   {"ca":("ciutats","ciutats/index.html"),                  "es":("ciudades","ciudades/index.html")},
 "rutes":     {"ca":("rutes-centres-educatius","rutes-centres-educatius/index.html"), "es":("rutas-centros-educativos","rutas-centros-educativos/index.html")},
 "c-clima":   {"ca":("accio-climatica","accio-climatica/index.html"), "es":("accion-climatica","accion-climatica/index.html")},
 "c-cura":    {"ca":("cura-collectiva","cura-collectiva/index.html"), "es":("cuidado-colectivo","cuidado-colectivo/index.html")},
 "c-comu":    {"ca":("el-que-es-de-tots","el-que-es-de-tots/index.html"), "es":("lo-que-es-de-todos","lo-que-es-de-todos/index.html")},
 "c-malestar":{"ca":("malestar-emocional","malestar-emocional/index.html"), "es":("malestar-emocional","malestar-emocional/index.html")},
 "c-vida":    {"ca":("sostenir-la-vida","sostenir-la-vida/index.html"), "es":("sostener-la-vida","sostener-la-vida/index.html")},
}
PHOTO = {"portada":PARC,"cursos":PARC,"benvinguda":PARC,"preguntes":PARC,"contacte":PARC,"centres":PARC,"ciutats":PARC,"rutes":PARC,
 "c-clima":("riu-1600.webp","75%"),"c-cura":("dones-1600.webp","46%"),"c-comu":("curs5_capcalera-1600.webp","41%"),"c-malestar":("terrassa-1600.webp","70%"),"c-vida":("bus-1600.webp","48%")}
LABEL = {"portada":("Cursos gratuïts","Cursos gratuitos"),"cursos":("Cursos gratuïts","Cursos gratuitos"),"benvinguda":("Benvinguda","Bienvenida"),
 "preguntes":("Ajuda","Ayuda"),"contacte":("Escriu-nos","Escríbenos"),"centres":("Centres i entitats","Centros y entidades"),
 "ciutats":("Rutes a peu","Rutas a pie"),"rutes":("Rutes a peu","Rutas a pie")}
for c in ("c-clima","c-cura","c-comu","c-malestar","c-vida"): LABEL[c]=("Curs gratuït","Curso gratuito")
SECCIO = {"ca":"Els cursos","es":"Los cursos"}

def photo_uri(img, focus):
    im = Image.open(FOT/img).convert("RGB"); W, H = im.size
    w = round(H*PH_W/630); fx = float(focus.rstrip("%"))/100
    x0 = min(max(round(fx*W - w/2), 0), W-w); im = im.crop((x0, 0, x0+w, H)).resize((PH_W, 630), Image.LANCZOS)
    b = io.BytesIO(); im.save(b, "JPEG", quality=92); return "data:image/jpeg;base64,"+base64.b64encode(b.getvalue()).decode()

HTML = """<html><head><meta charset="utf-8"><style>
@font-face{font-family:L;src:url(file://%(f)s/lato-bold.woff);font-weight:700}
body{margin:0;width:1200px;height:630px;background:%(panel)s;position:relative;overflow:hidden}
.ph{position:absolute;right:0;top:0;width:%(pw)dpx;height:630px;background:url(%(img)s) center/cover}
.t{position:absolute;left:52px;top:56px;width:%(tw)dpx;color:%(title)s}
.k{font:700 19px/1.4 Montserrat;letter-spacing:.06em;color:%(sec)s;text-transform:uppercase}
.bar{width:72px;height:5px;background:%(bar)s;margin:24px 0 32px}
h1{font:800 %(fs)dpx/1.16 Montserrat;margin:0;letter-spacing:-.01em}
.b{position:absolute;left:52px;bottom:44px;display:flex;align-items:center;gap:18px;color:#fff}
.b img{width:54px;height:54px;border-radius:50%%;background:#fff;padding:9px;box-sizing:border-box}
.b b{font:700 23px/1.2 Montserrat;display:block}.b span{font:700 18px/1.4 L;color:%(sec)s}
</style></head><body><div class=ph></div><div class=t><div class=k>%(k)s</div><div class=bar></div><h1>%(t)s</h1></div>
<div class=b><img src="file://%(logo)s"><div><b>%(brand)s</b><span>%(s)s</span></div></div></body></html>"""


rows=[]
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox", "--allow-file-access-from-files"])
    pg = b.new_page(viewport={"width":1200,"height":630}); tmp = OUT/"_tmp.html"
    for pid in PAGES:
        for lang in LANGS:
            slug, f = PAGES[pid][lang]; img, focus = PHOTO[pid]
            title = TAG[lang] if pid=="portada" else H1(lang, f)
            label = LABEL[pid][0 if lang=="ca" else 1]
            sub = SECCIO[lang] if pid.startswith("c-") else BRAND[lang][1]
            brand = BRAND[lang][0]
            name = f"og-camins-{slug}-v2-{lang}.jpg"
            n = len(title); fs = 50 if n < 40 else 42 if n < 60 else 36
            tmp.write_text(HTML % dict(f=str(HERE/"fonts"), pw=PH_W, tw=1200-PH_W-90, img=photo_uri(img, focus), k=html.escape(label), t=html.escape(title),
                s=html.escape(sub), brand=html.escape(brand), fs=fs, logo=str(HERE/"img"/"logo.png"), panel=PANEL, bar=BAR, title=TITLE, sec=SEC), encoding="utf-8")
            pg.goto("file://"+str(tmp)); pg.wait_for_timeout(500)
            m = pg.evaluate("""()=>({h1:document.querySelector('h1').getBoundingClientRect().bottom, kh:document.querySelector('.k').getBoundingClientRect().height,
              bt:document.querySelector('.b').getBoundingClientRect().top, br:document.querySelector('.b div').getBoundingClientRect().right,
              nh:document.querySelector('.b b').getBoundingClientRect().height})""")
            im = Image.open(io.BytesIO(pg.screenshot(type="png"))).convert("RGB")
            for q in (88,84,80,76,72):
                im.save(OUT/name,"JPEG",quality=q,optimize=True,progressive=True)
                if (OUT/name).stat().st_size < 290_000: break
            sz=(OUT/name).stat().st_size
            ok = m['h1'] < m['bt']-24 and m['kh'] < 30 and m['br'] < 575 and m['nh'] < 30 and sz < 300_000
            rows.append(dict(id=pid,lang=lang,file=name,page=slug,label=label,title=title,section=sub,photo=img.split('-')[0].split('_')[0] if pid!='c-comu' else 'curs5_capcalera',focus=focus,kb=sz//1024,ok=bool(ok),h1b=round(m['h1']),br=round(m['br'])))
            print(name,sz//1024,"KB", "OK" if ok else "REVISAR", round(m['h1']), round(m['br']))
    tmp.unlink(); b.close()

