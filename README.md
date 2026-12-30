# Web de Caminos de Esperanza [Activa] · esperanzaactiva.org

Web estàtica en castellà dels cursos i les rutes a peu de Caminos de Esperanza [Activa] (L'Espiral i Elara Social).
És la germana de la web en català (esperançaactiva.cat, repositori `lespiral/esperancaactiva`): el disseny és el mateix, però cada web té les seves ciutats.
Es publica amb GitHub Pages des de la carpeta `docs/`.

## On és cada cosa

- `data/site.json`: tots els textos en castellà (inici, cursos, preguntes, peu de pàgina, contacte, enllaços de Thinkific) i la llista de ciutats.
- `data/cat/`: les rutes de les ciutats de Catalunya (Barcelona, el Prat, Olot i Vic), copiades de la .cat. No s'editen a mà: es porten amb `sync_cat.py`.
- `data/traducciones/<ciutat>.json`: la traducció al castellà dels textos d'aquestes ciutats (català → castellà).
- `data/<ciutat>.json`: les rutes de les ciutats de la resta de l'Estat, directament en castellà (encara no n'hi ha cap).
- `src/templates/`: les plantilles de les pàgines; `src/templates/infografies/`: les infografies, traduïdes.
- `src/site.css` i `src/site.js`: l'aspecte i el menú del mòbil. Al final de `site.css` hi ha els estils que només té la .org.
- `src/img/`: el logo i altres imatges. `lespiral-elara.png` és el de la .cat retallat, sense el lema en català; el lema surt en text.
- `docs/`: la web generada. No s'edita a mà: es torna a generar.

## Com es fa un canvi

1. Canvia el text a `data/site.json` (o la plantilla a `src/`).
2. Genera la web: `python3 build.py`.
3. Desa i puja els canvis. Pujar a `main` és publicar: abans, es revisa en una branca a part.

Els canvis de disseny es fan als dos repositoris alhora.

## Les rutes de Catalunya

Surten a la .org amb les mateixes dades que a la .cat. Els mapes de My Maps són els mateixos, amb les fitxes en català; a cada ciutat de Catalunya hi ha un avís que ho diu.

Per portar a la .org els canvis de rutes de la .cat:

1. Amb tots dos repositoris clonats l'un al costat de l'altre: `python3 sync_cat.py` (o `python3 sync_cat.py <carpeta de la .cat>`). També avisa si la .cat té una ciutat nova.
2. `python3 build.py`. Si hi ha textos nous sense traduir, surten en català i `build.py` els deixa a `data/traducciones/<ciutat>.pendientes.json`. Tradueix-los, passa'ls a `data/traducciones/<ciutat>.json` i torna a generar la web.

Què es tradueix: els títols, els resums, les notes, les etiquetes dels mapes i els avisos. Els noms de les rutes i les adreces són noms propis i es deixen com són (si cal, també s'hi pot posar una traducció al mateix fitxer). Els temps es tradueixen sols: «caminant» → «caminando», «amb pauses» → «con pausas».

Els ids de les ciutats de Catalunya (districtes, barris, mapes i rutes) es treuen dels títols en català abans de traduir, de manera que són els mateixos que a la .cat i no canvien si es retoca una traducció. Només canvia el tros del curs: `#quan-la-vida` → `#cuando-la-vida`, `#quan-cuidar-nos` → `#cuando-cuidarnos`, `#quan-el-mon` → `#cuando-el-mundo` i `#quan-sostenir` → `#cuando-sostener`. Per exemple, `/vic/#cuando-el-mundo-ruta-5` o `/barcelona/#equipaments-el-raval-ruta-2`.

Els territoris (pàgines de «Pueblos y comarcas», p. ex. el Baix Llobregat) es porten igual: a `data/site.json`, la llista `territories` amb `"source": "cat"`; `sync_cat.py` copia `data/<territori>.json` a `data/cat/` i les traduccions van a `data/traducciones/<territori>.json`. Els ids dels municipis i de les rutes són els de la .cat (`/baix-llobregat/#olesa-de-montserrat-ruta-1`). Com funcionen, al README de la .cat («Pobles i comarques»).

**Menú «Elige dónde quieres caminar» (8 de novembre de 2026).** A Inicio, a dalt de «Ciudades, pueblos y comarcas» i a la pàgina del curs «Cuando sostener la vida se hace difícil», en lloc del desplegable llarg de tots els pobles: comunidad › provincia › comarca › pueblo o ciudad, amb un cercador (a la .cat comença per la província). Ara hi ha Cataluña, Comunidad de Madrid i Galicia a la .org. Mateix codi que a la .cat (`place_tree()` a `build.py`, macro `place_nav` a `parts.html`, `.placenav` a `site.css` i `site.js`); els nivells i els textos són a `data/site.json` › `place_nav` (una columna per nivell) i el camí de cada lloc el dona `place_path()` a `build.py`. Si les columnes no hi caben (menys d'uns 240 px cada una), el menú va pas a pas. La comarca i la província de cada lloc de Catalunya són a `data/cat/comarques.json`, que `sync_cat.py` copia de la .cat: un poble nou s'afegeix a la .cat. Si falta un lloc, `build.py` s'atura i diu quin. Per a les ciutats de la resta de l'Estat, `place_path()` ha de saber-ne la comunidad, la provincia i la comarca (p. ex. amb una taula pròpia, `data/lugares.json`); on no hi ha comarques, caldrà decidir què va en aquest nivell.

## Afegir una ciutat de la resta de l'Estat

1. Crea `data/<ciutat>.json` en castellà, amb la mateixa estructura que `data/cat/olot.json` (rutes agrupades per curs, amb el `mid`, el centre `ll` i el zoom `z` de cada mapa de My Maps). No s'han d'inventar dades: si en falta alguna, es deixa marcada amb `[PENDIENTE]`.
2. A `data/site.json`, a `cities`, afegeix-hi la ciutat (`slug`, `name`, `region`, `icon`, sense `source`), en ordre alfabètic.
3. Al menú «Elige dónde quieres caminar»: que `place_path()` en sàpiga la comunidad, la provincia i la comarca (vegeu més amunt). Si no, `build.py` s'atura.
4. Genera la web.

Cada ruta té el botó «Abrir el mapa», que obre a pantalla completa el mapa de My Maps on és (`google.com/maps/d/viewer?mid=…`). Si un grup té diversos mapes, cada mapa diu quines rutes té amb `"routes": [1, 2, ...]`.

## Adreces de la web

- Pàgines: `/cursos/`, `/ciudades/`, `/preguntas/` i els cursos `/malestar-emocional/`, `/cuidado-colectivo/`, `/accion-climatica/` i `/economia-social/`.
- A cada ciutat, cada bloc de curs té la seva adreça (`/el-prat/#cuando-la-vida`) i cada ruta, la seva (`/olot/#cuando-la-vida-ruta-2`); la resta, com a la .cat (vegeu el README de la .cat).

## Enllaços als cursos de Thinkific

- De moment, els cursos només són en català: el botó «Empieza el curso gratuito» porta a la inscripció (`https://espiral-elara-social.thinkific.com/enroll/<número>`) i a sota hi diu «De momento, el curso está en catalán» (`lang_note` a `data/site.json`).
- Un curs que encara no està obert porta `"soon": true` i surt amb la marca «Próximamente», sense botó.

## Criteris de contingut

- Avís «Antes de empezar»: «habla con tu centro de salud», el 024 i el 112 (el 061 és de Catalunya). A l'avís de les rutes «Caminant fem salut» de Barcelona es manté el 061 (CatSalut Respon), perquè aquestes rutes són a Catalunya.
- «CAP» és «centro de salud» als textos; els noms propis dels centres (CAP Garrotxa) es mantenen.
- No es parla de «prescripción social».
- Colors i lletres, els de la .cat: verd #1A4D40, groc #E2C668, crema #F8F5EF; Montserrat i Lato.

## Redisseny de novembre de 2026 (CTA, avís, xifres, entitats, ajuda)

Tot és a `data/site.json` i les plantilles; el mateix codi a la .cat i a la .org.
- **Botons del hero:** `home.hero_actions`. `soon` (si hi ha algun curs amb `"soon": true`) o `open` (quan tots els cursos estiguin oberts).
- **Franja de xifres:** `home.stats`. Les xifres es calculen en generar (llocs, àrees, cursos, passes); `areas_by` és `leaf` (comarques, .cat) o `top` (comunitats, .org). No s'escriu cap xifra a mà.
- **Avís «Avisa'm quan s'obri»:** els botons baixen al bloc de butlletí (`src/templates/newsletter.html`, textos a `data/site.json` › `newsletter.courses_title` i `courses_text`): a la portada i als cursos tancats substitueix la targeta `#t-avisem`; a les pàgines de zona n'hi ha un de sol al final. Alta a Brevo: `contact_form.brevo_url`.
- **Banda «Per a entitats»:** `home.entities` (text, botons i, a la .org, `mail`). La pregunta d'entitats és a `home.faq` i a `faq_page`.
- **Caixa «No és teràpia»:** `home.therapy`. La .cat porta 061/024/112; la .org, només 024/112 (el 061 és de Catalunya).
- **Menú:** `nav.entities*` i `nav.notify` (botó d'avís al mòbil). **.org:** franja superior `langbar` amb enllaç a la .cat. **.cat:** `place_nav.none_link` als resultats buits del cercador.
- **Mòbil i accessibilitat:** al final de `src/site.css`. Les infografies tenen lletres de 11–13,5 px i alguns botons petits: es van deixar perquè són ginys posicionats.
- La .org ja no és «només Cataluña»: té també Madrid i Santiago de Compostela (veure `data/lugares.json`).

## Comprovador d'abans i després (1/12/2026)

`tools/comprovador.py` compara el `docs/` publicat (el d'abans) amb el `docs/` nou i falla si desapareix qualsevol cosa que no estigui prevista: pàgines, ids (rutes, seccions, grups, mapes), rutes del cercador per ubicació, enllaços de fora i fitxers, i si apareix cap enllaç intern trencat nou. Sense que passi, no es puja res a `main`.

1. Abans de tocar res: `git worktree add /tmp/base main` (o copiar `docs/` a una carpeta fora del repositori) i `python3 build.py > /tmp/base.log` per tenir el log de «abans».
2. Fer els canvis, `python3 build.py > /tmp/nou.log`.
3. `python3 tools/comprovador.py --base /tmp/base/docs --new docs --base-log /tmp/base.log --new-log /tmp/nou.log`

El que s'ha decidit retirar (una pàgina, uns ids) es posa en un JSON de «permesos» (`--permesos`; el format és a la capçalera de l'script). Sense aquest fitxer, qualsevol baixa és un error.

## Càrrega de punts d'inici (1/12/2026)

`tools/carrega_punts_inici.py` omple `data/inicis.json` amb els punts d'inici de les rutes que la web publica i encara no en tenen, a partir del full «Punts d'inici de rutes» (pestanya Punts, exportada en CSV). Passos: `PUNTS_SENSE=/tmp/sense.json python3 build.py` (exporta les rutes sense punt) i després `python3 tools/carrega_punts_inici.py --taula punts.csv --sense /tmp/sense.json --revisio tools/revisio-punts-inici-1-dic.csv --aplica`. Es casa per l'id de Wikiloc, no se sobreescriu cap punt que ja hi és, no s'inventa cap coordenada i el control de distància (30 km) deixa a la llista de revisió els punts dubtosos (`--mode literal` aplica sempre la mediana de la pàgina). Veure la capçalera del fitxer.

## hreflang i meta description de la portada (1/12/2026)
- `data/hreflang.json` (el mateix fitxer als dos repositoris): llista de parelles de pàgines amb equivalent real a l'altra web (CA, ES). `build.py` afegeix al `<head>` dues etiquetes `link rel="alternate" hreflang` (ca i es, amb la seva pròpia) només a les pàgines de la taula; l'adreça de la seva llengua ha de ser exactament el canonical, i si una pàgina de la taula no existeix la compilació s'atura. Si no hi ha parella segura, no hi ha etiqueta: no hi són els cursos 2 i 4 (fins als canvis d'adreça), la portada de centres educatius (abast diferent), les pàgines de redirecció ni el que només és a una web.
- Comprovació: `python3 tools/comprova_hreflang.py --cat <docs .cat> --org <docs .org> [--base-cat … --base-org …]` (existència, canonical exacte, tornada, taula, descripció de la portada i, amb `--base-*`, que només ha canviat el head).
- Meta description de la portada: `data/site.json` › `home.meta_description` (només la portada; la resta de pàgines segueixen amb la seva descripció).
- `tools/comprovador.py` ja no compta les etiquetes hreflang com a enllaços interns.

## Mòbil: zones de toc de 44 px i lletra mínima de 12 px (paquet C, 1/12/2026, branca `pla-web-mobil-1-dic`)

Només CSS (cap canvi de contingut, d'estructura ni d'ids). El mateix canvi, idèntic, a la .cat i a la .org.
- **Peu**: `.footer__legal a`, `.footer__legal .footer__prefs` (botó de preferències de galetes) i `.footer__sister a` fan 44 px. Bloc únic al final de `src/site.css` («Paquet C»). Els enllaços dins de text corregut («Elara Social», «112» dins d'un paràgraf, «elarasocial.com», la política de galetes del bàner) queden exempts (WCAG 2.5.8).
- **`.route__tag`**: 14 px (`.875rem`) a les dues webs. A la .org feia 10,9 px.
- **Infografies** (`src/templates/infografies/*.html`, CSS dins de cada fitxer): els textos de 11 i 11,5 px passen a 12 px (`.espi__num`, `.espi__hk`, `.espi__mt`, `*__pk`, `.llegir__ex`, `.llegir__ck`, `.vies__th`, `.vies__pk`, `.cami__*`…). `.vies__soon` (10 i 8,5 px) **no es toca**: a 12 px no cap a 375 px (les 4 xapes «Properament» se solapen). Pendent de decidir l'alternativa.
- **Àrees tàctils invisibles** (`::before` amb `inset: min(0px, calc(50% - 22px))`, que dona 44 px sense moure el dibuix): `.espi__dot`, `.llegir__n`, `.nus__tag`, `.barri__dot`. Només s'han posat on no se solapen amb les veïnes a 375 px. `.llegir span.llegir__go` («Obre el mapa») passa a `min-height: 44px`. Les files `.llegir__name/info/addr` es queden com estaven (fan la mateixa acció que el número).
- **Els dos CSS havien divergit**: la regla del peu (`.footer__legal a, .footer__sister a`) i la mida de `.route__tag` només eren a la .cat; la .org tenia els enllaços legals a 24 px, «esperançaactiva.cat» a 15 px i `.route__tag` a 10,9 px. Ara el bloc és el mateix als dos repositoris: si es toca un, s'ha de tocar l'altre. Altres diferències que **no** s'han tocat: `.health__more a`, `.sr-only` i els `.centre__*` només són a la .cat.
- **Comprovació**: `python3 tools/comprova_mobil.py` (tarda uns 2–3 minuts; surt amb codi 1 si falla): desbordament horitzontal, alçada del peu, textos <12 px i àrees tàctils (elementFromPoint a 21 px del centre) a 375, 768 i 1200 px. Més el comparador d'abans i després (`tools/comprovador.py`).

## Presentació dels desplegables (paquet A, 1/12/2026, branca `pla-web-desplegables-1-dic`)

Només presentació: cap ruta es mou, cap secció es fusiona i cap id canvia (comparador: 0 baixes, 0 ids nous). El mateix a la .cat i a la .org.
- **Una entrada per poble** als desplegables «Vés directament al teu poble / Ve directamente a tu zona»: les seccions que continuen un poble en un altre mapa (mateix `route_prefix`, p. ex. `manresa-centres-educatius-2`) no hi surten; l'opció porta a la primera secció. Etiqueta: el `nav` si no parla de «mapa» (p. ex. «Torelló · Osonament»), si no el títol. Funcions `_town_key`, `_first_of_town`, `_zone_label` a `build.py`.
- **Capçaleres dels blocs de 10 rutes**: si el bloc és d'un sol poble que ocupa més d'un bloc, «Manresa · rutes 5–14» (`g.head`, numeració real de les rutes). Els blocs de diversos pobles, com estaven.
- **Resum de la pàgina** sota l'entradeta (`city.page_sum`): «Catalunya Central: 324 rutes en 104 municipis» (municipis només als territoris), comptat de les dades.
- **Resum per poble** sota el primer títol del poble de cada curs (`s.town_sum`, classe `routes__town`), només si el poble és en més d'un mapa o curs: «Manresa: 40 rutes en aquesta pàgina · Tasca col·lectiva 34 · El món et preocupa 1 · Sostenir el dia a dia 5» (els altres cursos, amb enllaç).
- **Avisos de dalt** («Rutes independents» i, a la .org, «Las fichas… en catalán»): sencers, just després de «Tria el teu curs» (macro `top_notes`). Els avisos de dins de cada curs no s'han tocat.
- **Mapes dins del desplegable**, just sota la capçalera (mateix element i id). Amb `loading=lazy`, un mapa no es descarrega fins que s'obre el seu bloc (`openTarget` ja obre el bloc del destí d'un enllaç).
- **Comprovació**: `tools/comprovador.py`, `tools/comprova_mobil.py` i la prova de salts (totes les àncores de `assets/llocs.json`, `assets/rutas.json`, els desplegables i `catalunya-central/#manresa-centres-educatius`): el destí existeix, és visible i el seu bloc s'obre.

## Imatges per compartir (og:image i twitter:image, 1-12-2026)
- **Fitxers**: `src/og/` (5 JPG 1200×630 del projecte Dissenyador gràfic, sense tornar-los a comprimir) → `docs/assets/og/`. `camins-og-general.jpg` i `camins-og-curs1…4.jpg`.
- **Dades**: `data/site.json › og_image` (carpeta, imatge general i la de cada curs **per la clau del curs**: vida, cuidar, mon, dia). No depèn de l'adreça de la pàgina: quan canviïn les adreces dels cursos 2 i 4, la imatge segueix bé.
- **Lògica**: `render()` de `build.py` tria la imatge (la del curs a la pàgina del curs, la general a la resta) i la passa a `base.html`, que escriu al final del `<head>` `og:image`, `og:image:width/height`, `og:image:alt`, `twitter:card` (summary_large_image) i `twitter:image`. L'`alt` és el títol del curs a les pàgines de curs i el nom de la web a la resta. URL absoluta al domini de la pròpia web.
- **No es toca**: títols, descripcions, canonical, hreflang, ids ni textos.
- **Comprovació**: `python3 tools/comprova_og.py <repo> <worktree de main compilat>` (una sola og:image i twitter:image per pàgina del sitemap, la imatge correcta, i que res més no canviï a la pàgina) + `tools/comprovador.py`.

## Adreces dels cursos (canvi de l'1-12-2026)
- **Un sol lloc**: `data/site.json › courses › slug` és l'adreça de cada curs; tota la web la llegeix d'allà (menús, targetes, peu, infografia dels cursos, sitemap, canonical, og:url, hreflang, cercador). La imatge per compartir va per la clau del curs (`og_image`), no per l'adreça.
- **Adreces velles**: `courses › old_slugs`. `build.py` fa a cada adreça vella una pàgina de redirecció (meta refresh, canonical a la nova i enllaç visible; `redirect.html` sense el text ni la nota d'Elara). No surten al sitemap.
- **Canvis fets**: .cat `prescripcio-social` → `cura-collectiva`, `economia-social` → `sostenir-la-vida`; .org `economia-social` → `sostener-la-vida`. Cursos 2 i 4 afegits a `data/hreflang.json` (38 parells).
- **Comprovació**: `tools/comprovador.py --permesos tools/permesos-adreces-cursos.json` (clau nova `moguts`: vella → nova; els ids i enllaços de la vella es busquen a la nova, la vella ha de redirigir a la nova, i surt un error nou si un enllaç intern passa per una pàgina de redirecció), `tools/comprova_adreces_cursos.py`, `tools/comprova_hreflang.py`, `tools/comprova_mobil.py`.

## Pàgina d'arribada (QR d'entitats, 1-12-2026)
- **Adreça**: .cat `/benvinguda/`, .org `/bienvenida/` (`data/site.json › landing › slug`). Al sitemap i a `data/hreflang.json`; no surt al menú. Imatge per compartir: la general.
- **Contingut**: `data/site.json › landing` (titular, subtítol, títols i botons dels blocs, textos aprovats al doc 46). La frase del barri i el bloc «No és teràpia» són els de la portada (`home.neighbourhood`, `home.therapy`).
- **Plantilla**: `src/templates/landing.html`, només amb components que ja hi eren: `page_head`, `course_cards` (paràmetres nous opcionals `btn`, `hrefs`, `badge`; per defecte, com abans), `nearby` (paràmetre nou opcional `hl`, nivell del títol) i `therapy_box`.
- **Botons dels cursos**: segons l'interruptor `disponible` de cada curs (vegeu «Cursos no disponibles fins al llançament»).

## Cursos no disponibles fins al llançament (doc 47, 1-12-2026)
- **Interruptor**: `data/site.json › courses › disponible` (ara `false` als 4) i `inscripcio` amb un enllaç per llengua (`ca`, `es`; ara buits). `build.py` calcula `enroll` = enllaç de la llengua de la web només si `disponible` és `true` i l'enllaç no és buit; si no, `""`.
- **Regla**: amb `enroll` buit, cap plantilla genera enllaç a Thinkific (pàgina d'arribada: rètol no clicable `btn--soon` amb `course_common.soon_label`; pàgines de curs i de ciutat: el rètol de sempre). Si cap curs és disponible i surt `thinkific.com/enroll` a cap pàgina, `build.py` s'atura.
- Els ids provisionals de Thinkific ja no són a les dades.
- **El dia del llançament**: posar els enllaços a `inscripcio`, `disponible: true`, i fer el paquet de llançament (treure «Properament» / «En construcción» de la resta de la web, `cta_building`, `soon`, «Avisa'm»).
- Comparador: `tools/comprovador.py --permesos tools/permesos-cursos-no-disponibles.json` (permet la retirada dels 4 enllaços de la pàgina d'arribada).

## Tipus de lloc de sortida a les rutes de territori (Canvi 18 · Fase B, 6/12/2026)

Cada ruta de les pàgines de territori porta el camp `tipus` (un dels 13 valors de `data/site.json › c15 › tipus`), just després de `n`, com a les ciutats. De moment no es mostra enlloc —el menú i el filtre per tipus només existeixen a les pàgines de ciutat—; el `build.py` només comprova que el valor sigui del diccionari. Serveix per al menú i el filtre dels pobles (fase posterior). Una ruta present a les dues webs té el mateix tipus a totes dues.

- **Regles** (nom del punt de sortida o descripció): curs `mon` («El món et preocupa») = `miradors`; curs `dia` («Sostenir el dia a dia») = `economia-social`; curs `cuidar` = `centres-educatius` (escola, institut, llar d'infants, escola bressol, conservatori, escola de música, CFA, EOI…), les «Aula de música municipal» = `equipaments` i l'Òrgan Gestor del Complex Educatiu de Tarragona = `centres-educatius`. Detall a `claude/canvi-18-6-dic.md` del projecte de Claude.
- **En blanc, a propòsit (6):** els hospitals de dia / aules hospitalàries (HDA / AH d'Igualada, Tarragona, Manresa, Tortosa, Girona i Salt), per decisió d'Aleix.
- **Compte amb els generadors.** Cap generador de `tools/` no coneix el camp `tipus`. Si es torna a executar un generador que escrigui un fitxer de territori (`data/<territori>.json`, i a la .org també `data/cat/*.json` via `sync_cat.py`), **les rutes que regeneri perdran el `tipus`**. Després de tornar-ne a executar un, cal executar `python3 tools/compta_tipus_territoris.py`: ha de dir que n'hi ha 6 sense tipus; si en diu més, s'han d'omplir de nou amb les mateixes regles, i **a les dues webs alhora** perquè una ruta no tingui tipus diferent a cada web.

## Comprovador d'àncores (Canvi 19, 6/12/2026)

`python3 tools/comprova_ancores.py [docs]` (des de l'arrel del repositori, amb `docs/` compilat) comprova que **l'id de cada enllaç intern amb àncora existeix a la pàgina destí**: els `<a href>` de totes les pàgines (`pagina/#id` i `#id`), els desplegables «Ve directament a…» (`select[data-jump]`, que salten a un id de la mateixa pàgina), el menú de llocs (`assets/llocs.json`) i els cercadors (`assets/rutas*.json` i `assets/espais.json`, que porten a `pagina/#id-de-la-ruta`). Surt amb codi 1 si en troba cap de trencada. Cal passar-lo a les dues webs abans de publicar un canvi que toqui enllaços, ids, traduccions o `see_also`.

- **Enllaços escrits a mà a les dades:** una àncora escrita a mà (`"href": "barcelona/#quan-cuidar-nos"`) és en català i es trenca a la .org, on els ids dels cursos són en castellà (`#cuando-cuidarnos`). Per enllaçar amb un curs d'una altra pàgina, fer servir `{"text": …, "city": "barcelona", "course": "cuidar"}`: el `build.py` en treu l'àncora del curs de cada web.
- **`assets/espais.json` ja no es genera (Canvi 19):** apuntava a la pàgina d'entitats i espais afins, que ara és una redirecció a elarasocial.com i que cap pàgina no carregava. Si aquella pàgina es torna a activar, cal tornar a generar el fitxer (vegeu el `build.py` d'abans del Canvi 19) amb ids que existeixin a la pàgina; el comprovador d'àncores avisarà.

## Centres educatius públics: Baix Llobregat, Barcelonès, Maresme, Garraf, Segrià i Vallès (lots 9–14, 7/12/2026)

1.987 rutes del curs «Quan cuidar-nos és una tasca col·lectiva» (`cuidar`), des de centres educatius públics, en 205 mapes de My Maps. Cada ruta porta l'enllaç del mapa i el de Wikiloc **tal com són al full «Rutes centres educatius · lot N»** (columnes K i L); `tools/centres_educatius.tsv` és la còpia de treball. El punt d'inici de cada ruta és a `data/inicis.json` (es llegeix del KML del seu mapa).

- **On va cada ruta:** Barcelona (439, 10 districtes) → subpàgina `/barcelona/centres-educatius/` (`data/barcelona-centres.json`, mateix model que la Taula del Tercer Sector: una opció per districte i cercador per nom); el bloc `cuidar` de `/barcelona/` hi té un enllaç. L'Hospitalet (73) → bloc `cuidar` nou. El Prat (28) → part nova «Centres educatius» del bloc `cuidar`. La resta → pàgines de territori: `baix-llobregat` (311), `barcelones-nord` (122: Badalona, Santa Coloma de Gramenet i Sant Adrià de Besòs), `maresme` (198), `valles-oriental` (224), `valles-occidental` (369), `ponent` (+160, Segrià, amb Lleida) i `anoia-penedes-i-garraf` (+63, Garraf).
- **Generador:** `python3 tools/centres_educatius_gen.py` (es pot tornar a executar; no toca el que ja hi és). Ara posa `"tipus": "centres-educatius"` a cada ruta nova (Canvi 18); `tools/compta_tipus_territoris.py` ha de seguir dient 6 sense tipus.
- **Dades:** adreça només si el full en dona una amb carrer clar i sense codi postal (99 centres sense adreça); caminada i pauses, tal com surten del full; «circular amb tram d'anada i tornada» quan el KML del mapa diu que la ruta repeteix un tram. Els 30 centres de Barcelona · Gràcia (3 mapes) no es van poder baixar com a fitxer KML: els punts d'inici i el tram repetit es van llegir del KML publicat amb WebFetch.
- **.org:** `python3 sync_cat.py`, `data/hreflang.json` copiat, punts d'inici copiats de la .cat a `data/inicis.json` (mateixos ids) i textos nous a `data/traducciones/<pàgina>.json` (997 textos: patrons i frases; els noms de centre i de municipi es queden com són). Subpàgina nova a `data/site.json` › `subpages` (`barcelona-centres`, «Barcelona · Centros educativos»).

## Curs 5 (Canvi 21, 9/12/2026)
- Clau `comu` a `data/site.json › courses`. Camps nous: `proposta: true` (la pàgina del curs porta `noindex`, no surt al sitemap ni a hreflang, i pot dur marques `[PENDENT]`/`[PENDIENTE]`; cap altra pàgina en pot dur: el build s'atura), `pendents` (llista que el build imprimeix) i `only_with_routes: true` (el curs només surt a les pàgines de ciutat i de poble que en tenen rutes, i al cercador només si en té; quan hi hagi rutes surt sol, amb el mateix format que els altres).
- Per obrir-lo: treure `proposta`, omplir els `[PENDENT]`, afegir la foto (`photos › comu`) i la il·lustració `src/templates/ilustracions/curs-comu.svg`, i afegir la parella a `data/hreflang.json`.
