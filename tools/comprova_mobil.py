#!/usr/bin/env python3
"""Comprovació mòbil (paquet C, 1/12/2026): zones de toc de 44 px i lletra mínima de 12 px.

Obre docs/ amb Playwright (file://, adreces externes bloquejades) a 375, 768 i 1200 px i comprova:
  1. cap desbordament horitzontal;
  2. els enllaços del peu (legals, preferències de galetes, enllaç a l'altra web) fan 44 px o més;
  3. cap text visible per sota de 12 px (excepte .vies__soon de /cursos/, decidit el 1/12/2026: no cap a 375 px);
  4. les àrees tàctils dels botons petits de les infografies (passos, número de la ruta, etiquetes, punts del mapa)
     arriben a 44 px: es prova amb elementFromPoint a 21 px del centre.
Ús:  python3 tools/comprova_mobil.py [--docs docs]     (surt amb codi 1 si alguna cosa falla)
Les dues webs porten el mateix script i les mateixes regles (.cat i .org).
"""
import argparse, glob, os, sys
from playwright.sync_api import sync_playwright

CHROME = '/usr/bin/google-chrome'
JS_PAGE = """()=>{const f=[...document.querySelectorAll('.footer__legal a,.footer__legal .footer__prefs,.footer__sister a')].map(e=>e.getBoundingClientRect().height);
 let small=[];const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;
 while(n=w.nextNode()){if(!n.textContent.trim())continue;const p=n.parentElement;const r=p.getBoundingClientRect();const cs=getComputedStyle(p);
  if(r.width>0&&r.height>0&&cs.visibility!=='hidden'&&cs.display!=='none'&&parseFloat(cs.fontSize)<12&&!p.closest('.vies__soon'))small.push(p.className+':'+cs.fontSize)}
 return {sw:document.documentElement.scrollWidth,vw:innerWidth,foot:f,small:small.slice(0,5)}}"""
JS_HIT = """(sel)=>{const bad=[];document.querySelectorAll(sel).forEach(el=>{el.scrollIntoView({block:'center',behavior:'instant'});const r=el.getBoundingClientRect();
 if(r.width===0||getComputedStyle(el).opacity==='0')return;const cx=r.left+r.width/2,cy=r.top+r.height/2;if(cx<22||cx>innerWidth-22)return;
 const miss=[[0,-21],[0,21],[-21,0],[21,0]].map(([dx,dy])=>{const e=document.elementFromPoint(cx+dx,cy+dy);return e&&(e===el||el.contains(e))?0:1});
 if(r.width<44&&miss[2]+miss[3]>0||r.height<44&&miss[0]+miss[1]>0)bad.push((el.textContent||el.className).trim().slice(0,16)+' '+Math.round(r.width)+'x'+Math.round(r.height))});return bad}"""
HITS = ['.espi__dot', '.llegir__n', '.nus__tag', '.barri__dot']

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--docs', default='docs'); a = ap.parse_args()
    root = os.path.abspath(a.docs)
    pages = sorted(glob.glob(root + '/**/index.html', recursive=True))
    fails = []
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
        for W in (375, 768, 1200):
            ctx = b.new_context(viewport={'width': W, 'height': 900}, is_mobile=W < 800, has_touch=W < 800)
            pg = ctx.new_page()
            pg.route('**/*', lambda r: r.abort() if not r.request.url.startswith('file://') else r.continue_())
            for f in pages:
                name = os.path.relpath(f, root).replace('/index.html', '').replace('index.html', '/')
                pg.goto('file://' + f); pg.wait_for_timeout(120)
                r = pg.evaluate(JS_PAGE)
                if r['sw'] > r['vw']: fails.append(f'{W} {name}: desbordament horitzontal ({r["sw"]} > {r["vw"]})')
                if any(h < 43.5 for h in r['foot']): fails.append(f'{W} {name}: enllaç del peu per sota de 44 px {[round(h,1) for h in r["foot"]]}')
                if r['small']: fails.append(f'{W} {name}: text per sota de 12 px {r["small"]}')
                if W == 375:
                    for sel in HITS:
                        if pg.query_selector(sel):
                            if sel in ('.nus__tag', '.barri__dot'): pg.evaluate("(s)=>document.querySelector(s).scrollIntoView({block:'center',behavior:'instant'})", sel); pg.wait_for_timeout(9000)
                            bad = pg.evaluate(JS_HIT, sel)
                            if bad: fails.append(f'375 {name}: àrea tàctil insuficient a {sel}: {bad[:4]}')
            ctx.close()
        b.close()
    print(f'{len(pages)} pàgines a 375, 768 i 1200 px')
    if fails:
        print('✗ FALLA:'); [print('  ' + x) for x in fails[:40]]; sys.exit(1)
    print('✓ PASSA: sense desbordament, peu a 44 px, cap text per sota de 12 px i àrees tàctils de 44 px.')

if __name__ == '__main__': main()
