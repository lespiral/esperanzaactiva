// Caminos de Esperanza [Activa] · menú del mòbil, enllaços directes a seccions i desplegables per anar a una ciutat o un districte
(function () {
  var bar = document.querySelector('.topbar');
  var btn = document.querySelector('.menu-btn');
  if (bar && btn) {
    btn.addEventListener('click', function () {
      var open = bar.classList.toggle('is-open');
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      btn.setAttribute('aria-label', open ? 'Cerrar el menú' : 'Abrir el menú');
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && bar.classList.contains('is-open')) { btn.click(); btn.focus(); }
    });
  }

  // Si l'adreça porta a una ruta (p. ex. /vic/#quan-el-mon-ruta-5), obre el desplegable que la conté
  function openTarget() {
    var id = decodeURIComponent(location.hash.slice(1));
    if (!id) return;
    var el = document.getElementById(id);
    if (!el) return;
    var d = el.closest('details');
    // Enllaç a un grup de pobles (p. ex. /baix-llobregat/#collbato-esparreguera-i-1-municipi-mes): obre el primer poble
    if (!d && el.classList && el.classList.contains('group')) d = el.querySelector('details.routes');
    var opened = false;
    while (d) { if (!d.open) { d.open = true; opened = true; } d = d.parentElement && d.parentElement.closest('details'); }
    if (el.tagName === 'DETAILS' && !el.open) { el.open = true; opened = true; }
    if (opened) el.scrollIntoView();
  }
  window.addEventListener('hashchange', openTarget);
  openTarget();

  // Desplegables «Vés directament a…»: porten a la ciutat, el districte o el mapa triat, dins la mateixa pàgina
  Array.prototype.forEach.call(document.querySelectorAll('select[data-jump]'), function (sel) {
    sel.addEventListener('change', function () {
      var id = sel.value;
      var el = id && document.getElementById(id);
      if (!el) return;
      if (decodeURIComponent(location.hash.slice(1)) === id) el.scrollIntoView();
      else location.hash = id;
      // El focus va al lloc triat (a l'enllaç de la ciutat, si n'hi ha), perquè el teclat i els lectors de pantalla continuïn des d'allà
      var f = el.querySelector('.card__link') || el;
      if (f === el) { el.setAttribute('tabindex', '-1'); el.setAttribute('data-jump-target', ''); }
      try { f.focus({ preventScroll: true }); } catch (e) { f.focus(); }
      sel.value = '';
    });
  });

  // Desplegables que porten a una altra pàgina (p. ex. «Ve directamente a tu pueblo»)
  Array.prototype.forEach.call(document.querySelectorAll('select[data-go]'), function (sel) {
    sel.addEventListener('change', function () {
      if (sel.value) location.href = sel.value;
    });
  });

  // Menú «Tria on vols caminar», per nivells (a la .cat, província › comarca › poble o ciutat).
  // Al mòbil es va pas a pas, amb el camí a dalt; a l'ordinador es veuen totes les columnes alhora.
  function each(list, fn) { Array.prototype.forEach.call(list, fn); }
  function fold(s) {
    s = String(s || '');
    if (s.normalize) s = s.normalize('NFD').replace(/[̀-ͯ]/g, '');
    return s.replace(/[’`´]/g, "'").replace(/·/g, '').toLowerCase().trim();
  }
  each(document.querySelectorAll('[data-placenav]'), function (nav) {
    var L = JSON.parse(nav.getAttribute('data-labels'));
    var box = nav.querySelector('.placenav__box');
    var title = nav.querySelector('.placenav__title');
    var crumbs = nav.querySelector('.placenav__crumbs ol');
    var input = nav.querySelector('.placenav__input');
    var results = nav.querySelector('.placenav__results');
    var resTitle = nav.querySelector('.placenav__restitle');
    var resList = nav.querySelector('.placenav__reslist');
    var none = nav.querySelector('.placenav__none');
    var cols = nav.querySelectorAll('.placenav__col');
    var lists = nav.querySelectorAll('ul[data-list]');
    var btns = nav.querySelectorAll('button[data-open]');
    var towns = nav.querySelectorAll('ul[data-list] a');
    var path = [];  // les llistes obertes sota la primera, p. ex. ["barcelona", "barcelona--baix-llobregat"]

    function list(id) { return nav.querySelector('ul[data-list="' + id + '"]'); }
    function crumb(text, upto, here) {
      var li = document.createElement('li');
      var el = document.createElement(here ? 'span' : 'button');
      el.textContent = text;
      if (here) {
        el.className = 'placenav__here';
        el.setAttribute('aria-current', 'location');
      } else {
        el.type = 'button';
        el.className = 'placenav__crumb';
        el.addEventListener('click', function () { go(path.slice(0, upto)); });
      }
      li.appendChild(el);
      crumbs.appendChild(li);
    }
    function render() {
      var level = path.length;
      nav.setAttribute('data-level', level);
      each(lists, function (u) {
        var d = +u.getAttribute('data-depth');
        u.classList.toggle('is-open', d === 0 || path[d - 1] === u.getAttribute('data-list'));
      });
      each(btns, function (b) {
        var on = path.indexOf(b.getAttribute('data-open')) !== -1;
        b.classList.toggle('is-current', on);
        b.setAttribute('aria-expanded', on ? 'true' : 'false');
      });
      each(cols, function (c) {
        var d = +c.getAttribute('data-depth');
        c.classList.toggle('is-active', d === level);
        var hint = c.querySelector('.placenav__hint');
        if (hint) hint.classList.toggle('is-shown', d > level);
      });
      title.textContent = L.levels[level];
      crumbs.textContent = '';
      crumb(L.root, 0, level === 0);
      path.forEach(function (id, k) { crumb(list(id).getAttribute('data-name'), k + 1, k === level - 1); });
    }
    function go(p) {
      path = p;
      render();
      // Pas a pas, la llista nova substitueix l'anterior: es torna a dalt del quadre i el focus va al títol del pas
      if (nav.classList.contains('is-steps')) {
        if (box.getBoundingClientRect().top < 0) box.scrollIntoView();
        try { title.focus({ preventScroll: true }); } catch (e) { title.focus(); }
      }
    }
    each(btns, function (b) {
      b.addEventListener('click', function () {
        var d = +b.closest('ul').getAttribute('data-depth');
        go(path.slice(0, d).concat(b.getAttribute('data-open')));
      });
    });
    // Columnes si hi caben (uns 240 px cada una); si no, pas a pas
    function fit() { nav.classList.toggle('is-steps', nav.clientWidth / cols.length < 240); }
    fit();
    window.addEventListener('resize', fit);

    // Cercador: pobles i ciutats pel nom o per la comarca i la província
    function search() {
      var raw = input.value.trim();
      var q = fold(raw);
      nav.classList.toggle('is-searching', !!q);
      results.hidden = !q;
      if (!q) return;
      resTitle.textContent = L.results.replace('{q}', raw);
      resList.textContent = '';
      var found = [];
      each(towns, function (a) {
        var name = fold(a.querySelector('.placenav__name').textContent);
        var where = a.getAttribute('data-where');
        if (name.indexOf(q) === -1 && fold(where).indexOf(q) === -1) return;
        var key = name.replace(/^(el|la|els|les|los|las|l') ?/, '');
        var rank = key.indexOf(q) === 0 || name.indexOf(q) === 0 ? 0 : (name.indexOf(q) !== -1 ? 1 : 2);
        found.push({ a: a, where: where, key: key, rank: rank });
      });
      // Primer els que es diuen així (Tarragona) i després els de la comarca o la província; en ordre alfabètic, sense l'article
      found.sort(function (x, y) { return x.rank - y.rank || (x.key < y.key ? -1 : (x.key > y.key ? 1 : 0)); });
      found.forEach(function (f) {
        var c = f.a.cloneNode(true);
        var sub = c.querySelector('.placenav__sub');
        sub.textContent = f.where + ' · ' + sub.textContent;
        var li = document.createElement('li');
        li.appendChild(c);
        resList.appendChild(li);
      });
      none.hidden = resList.children.length > 0;
    }
    input.addEventListener('input', search);
    input.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') {
        var first = resList.querySelector('a');
        if (first) { e.preventDefault(); location.href = first.href; }
      } else if (e.key === 'Escape' && input.value) {
        input.value = '';
        search();
      }
    });
    nav.querySelector('.placenav__clear').addEventListener('click', function () {
      input.value = '';
      search();
      input.focus();
    });
    render();
    search();
  });
})();

// Cerca per ubicació o adreça: mostra, per curs, les rutes que comencen més a prop (dades a assets/rutas.json)
(function () {
  var box = document.querySelector('[data-nearby]');
  if (!box) return;
  var L = JSON.parse(box.getAttribute('data-labels'));
  var root = box.getAttribute('data-root') || '';
  var only = box.getAttribute('data-course');
  var max = parseInt(box.getAttribute('data-max'), 10) || 3;
  var locBtn = box.querySelector('.nearby__locate');
  var form = box.querySelector('.nearby__addr');
  var input = box.querySelector('.nearby__input');
  var status = box.querySelector('.nearby__status');
  var out = box.querySelector('.nearby__results');
  var lang = document.documentElement.lang || 'es';
  var data = null, loading = null;
  // Avís quan no hi ha rutes del curs a prop (només al cercador dels cursos, data-warn):
  // a més de NEAR km, l'avís surt abans de la ruta; a més de FAR km, no es llista cap ruta (només l'avís).
  var warn = box.hasAttribute('data-warn'), NEAR = 5, FAR = 40;
  var places = null, placesLoading = null;
  // Canvi 15 (pàgines de ciutat): desplegable de tipus de lloc de sortida; la cerca recorda l'última ubicació per refer-se en canviar-lo
  var c15 = box.classList.contains('nearby--c15');
  var tipusSel = c15 ? box.querySelector('[data-tipus]') : null;
  var last = null;

  function load() {
    if (data) return Promise.resolve(data);
    if (!loading) loading = fetch(box.getAttribute('data-src')).then(function (r) { if (!r.ok) throw new Error('rutas'); return r.json(); }).then(function (d) { data = d; return d; });
    return loading;
  }
  function km(lat1, lon1, lat2, lon2) {
    var r = Math.PI / 180, dl = (lat2 - lat1) * r, dn = (lon2 - lon1) * r;
    var a = Math.sin(dl / 2) * Math.sin(dl / 2) + Math.cos(lat1 * r) * Math.cos(lat2 * r) * Math.sin(dn / 2) * Math.sin(dn / 2);
    return 12742 * Math.asin(Math.sqrt(a));
  }
  function fmt(d) {
    var t = d < 1 ? (Math.max(10, Math.round(d * 100) * 10)) + ' m' : (d < 10 ? d.toFixed(1) : String(Math.round(d))) + ' km';
    return t.replace('.', ',');
  }
  function say(t) { status.textContent = t || ''; }
  function fold(s) { return String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim(); }
  // «Veure les rutes de Vic», «d'Olot», «del Prat»: la preposició segons el nom (en català «d'» davant de vocal; en les dues llengües «del» i «de la»)
  function de(name) {
    var ca = lang.indexOf('ca') === 0;
    if (/^el /i.test(name)) return 'del ' + name.slice(3);
    if (/^els /i.test(name)) return ca ? 'dels ' + name.slice(4) : 'de ' + name;
    if (/^(la|les|las|los) /i.test(name)) return 'de ' + name.charAt(0).toLowerCase() + name.slice(1);
    if (/^l['\u2019]/i.test(name)) return 'de l' + name.slice(1);
    return ca && /^[aeiouhàèéíòóú]/i.test(name) ? "d'" + name : 'de ' + name;
  }
  function loadPlaces() {
    if (places) return Promise.resolve(places);
    if (!placesLoading) placesLoading = fetch(root + 'assets/llocs.json').then(function (r) { if (!r.ok) throw new Error('llocs'); return r.json(); }).then(function (d) { places = d; return d; });
    return placesLoading;
  }
  // La pàgina que ja existeix del lloc de la persona (poble o ciutat, comarca o província); sense adreça o sense pàgina, la de ciutats
  function placeLink(addr) {
    var generic = { text: L.warn_generic, href: root + L.cities_path };
    try { if (new URL(generic.href, location.href).pathname === location.pathname && document.getElementById('tria-lloc')) generic.href = '#tria-lloc'; } catch (e) {}
    if (!addr) return Promise.resolve(generic);
    return loadPlaces().then(function (d) {
      var keys = [['t', ['city', 'town', 'village', 'municipality', 'hamlet', 'city_district']], ['c', ['county', 'state_district']], ['p', ['province', 'county', 'state_district']]];
      for (var i = 0; i < keys.length; i++) {
        for (var j = 0; j < keys[i][1].length; j++) {
          var v = addr[keys[i][1][j]], hit = v && d[keys[i][0]][fold(v)];
          if (hit) return { text: L.warn_link.replace('{de_where}', de(hit[0])), href: root + hit[1] };
        }
      }
      return generic;
    }).catch(function () { return generic; });
  }
  function warnEl(link) {
    var p = el('p', 'nearby__far');
    p.appendChild(document.createTextNode(L.warn_before + ' '));
    var a = el('a', null, link.text); a.href = link.href; p.appendChild(a);
    p.appendChild(document.createTextNode('. ' + L.warn_after));
    return p;
  }
  function busy(on) { box.classList.toggle('is-busy', on); locBtn.disabled = on; }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }

  function show(lat, lon, where, addr) {
    last = { lat: lat, lon: lon, where: where, addr: addr };
    load().then(function (d) {
      // L'enllaç de l'avís només es busca si cal (i només amb l'adreça escrita: la ubicació del navegador no surt del dispositiu)
      var need = warn && d.courses.some(function (c, ci) {
        if (!c.t || (only && c.k !== only)) return false;
        return !d.routes.some(function (r) { return r[2] === ci && Math.round(km(lat, lon, r[0], r[1]) * 10) / 10 <= NEAR; });
      });
      return (need ? placeLink(addr) : Promise.resolve(null)).then(function (link) { return [d, link]; });
    }).then(function (res) {
      var d = res[0], link = res[1];
      out.textContent = '';
      var head = el('h4', 'nearby__restitle', L.results.replace('{where}', where));
      head.tabIndex = -1;
      out.appendChild(head);
      var catIdx = -1, catName = '', inCity = {};
      if (c15) {
        d.routes.forEach(function (r) { inCity[r[2]] = true; });
        if (tipusSel && tipusSel.value) d.cats.forEach(function (c, i) { if (c.k === tipusSel.value) { catIdx = i; catName = c.t; } });
      }
      d.courses.forEach(function (c, ci) {
        if (only && c.k !== only) return;
        var list = [];
        d.routes.forEach(function (r) { if (r[2] === ci && (catIdx < 0 || r[8] === catIdx)) list.push({ r: r, d: km(lat, lon, r[0], r[1]) }); });
        var isWarn = warn && c.t;
        if (c15 && !list.length && inCity[ci]) {   // el curs té rutes a la ciutat, però cap d'aquest tipus
          var es = el('section', 'nearby__course');
          es.appendChild(el('h5', 'nearby__coursename', c.t));
          var ep = el('p', 'nearby__far', L.tipus_none + ' ' + L.tipus_try);
          es.appendChild(ep);
          var eb = el('button', 'btn btn--outline', L.tipus_btn); eb.type = 'button';
          eb.addEventListener('click', function () { tipusSel.value = ''; tipusSel.dispatchEvent(new Event('change')); var tb = box.querySelector('.tsel__btn'); (tb || tipusSel).focus(); });
          es.appendChild(eb);
          out.appendChild(es);
          return;
        }
        if (!list.length && !isWarn) return;
        list.sort(function (a, b) { return a.d - b.d; });
        var sec = el('section', 'nearby__course');
        if (c15) {
          var h5 = el('h5', 'nearby__coursename', c.t);
          var n = Math.min(max, list.length);
          h5.appendChild(el('small', 'nearby__count', (n === 1 ? L.near_n[0] : L.near_n[1]).replace('{n}', n) + (catIdx >= 0 ? ' · ' + catName.toLowerCase() : '')));
          sec.appendChild(h5);
        } else if (c.t) {
          var h = el('h5', 'nearby__coursename');
          var ca = el('a', null, c.t); ca.href = root + c.s + '/';
          h.appendChild(ca); sec.appendChild(h);
        }
        if (isWarn) {
          // (es compara amb la distància arrodonida a 0,1 km, la que es veu: «a 5,0 km» no porta avís)
          if (!list.length || Math.round(list[0].d * 10) / 10 > NEAR) sec.appendChild(warnEl(link));
          if (!list.length || list[0].d > FAR) { out.appendChild(sec); return; }
        } else if (list[0].d > 40) sec.appendChild(el('p', 'nearby__far', L.far.replace('{d}', fmt(list[0].d))));
        var ul = el('ul', 'nearby__list');
        list.slice(0, max).forEach(function (x) {
          var r = x.r, li = el('li', 'nearby__item');
          var body = el('div', 'nearby__body');
          if (c15) li.appendChild(el('span', 'nearby__dist', fmt(x.d)));
          body.appendChild(el('strong', 'nearby__name', r[6]));
          if (c15) body.appendChild(el('span', 'nearby__meta', d.cats[r[8]].t));
          else body.appendChild(el('span', 'nearby__meta', r[4] + ' · ' + L.away.replace('{d}', fmt(x.d))));
          li.appendChild(body);
          var links = el('div', 'nearby__links');
          var a1 = el('a', 'nearby__link', L.go); a1.href = root + r[3] + '/#' + r[5]; links.appendChild(a1);
          if (c15 && r[9]) { var aw = el('a', 'nearby__link nearby__link--wl', L.wikiloc); aw.href = r[9]; aw.target = '_blank'; aw.rel = 'noopener'; links.appendChild(aw); }
          if (r[7]) { var a2 = el('a', 'nearby__link nearby__link--map', L.map); a2.href = 'https://www.google.com/maps/d/viewer?mid=' + encodeURIComponent(r[7]); a2.target = '_blank'; a2.rel = 'noopener'; links.appendChild(a2); }
          li.appendChild(links);
          ul.appendChild(li);
        });
        sec.appendChild(ul);
        out.appendChild(sec);
      });
      out.appendChild(el('p', 'nearby__note', L.note));
      out.hidden = false;
      say('');
      busy(false);
      head.focus({ preventScroll: true });
      if (head.scrollIntoView) head.scrollIntoView({ block: 'nearest' });
    }).catch(function () { busy(false); say(L.network); });
  }

  if (tipusSel) tipusSel.addEventListener('change', function () { if (last) show(last.lat, last.lon, last.where, last.addr); });

  locBtn.addEventListener('click', function () {
    if (!navigator.geolocation) { say(L.unsupported); return; }
    busy(true); say(L.locating);
    load();
    navigator.geolocation.getCurrentPosition(function (p) {
      show(p.coords.latitude, p.coords.longitude, L.here);
    }, function () { busy(false); say(L.denied); }, { enableHighAccuracy: false, timeout: 15000, maximumAge: 300000 });
  });

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var q = input.value.trim();
    if (!q) { input.focus(); return; }
    busy(true); say(L.searching);
    load();
    fetch('https://nominatim.openstreetmap.org/search?format=jsonv2&limit=1&addressdetails=1&countrycodes=es&accept-language=' + encodeURIComponent(lang) + '&q=' + encodeURIComponent(q))
      .then(function (r) { if (!r.ok) throw new Error('geo'); return r.json(); })
      .then(function (res) {
        if (!res || !res.length) { busy(false); say(L.notfound); return; }
        var where = String(res[0].display_name || q).split(', ').slice(0, 3).join(', ');
        show(parseFloat(res[0].lat), parseFloat(res[0].lon), where, res[0].address || null);
      })
      .catch(function () { busy(false); say(L.network); });
  });
})();

// Canvi 17: menú propi del «Tipus de lloc de sortida» (rol listbox; teclat: fletxes, Inici/Fi, Retorn/Espai, Escape; tàctil: toc)
(function () {
  Array.prototype.forEach.call(document.querySelectorAll('[data-tsel]'), function (box) {
    var sel = box.querySelector('select'), btn = box.querySelector('.tsel__btn'), panel = box.querySelector('.tsel__panel');
    var val = box.querySelector('.tsel__val'), ic = btn.querySelector('.tsel__ic');
    var opts = Array.prototype.slice.call(panel.querySelectorAll('[role=option]')), cur = 0;
    function mark() {
      opts.forEach(function (o, i) { o.classList.toggle('is-cur', i === cur); });
      panel.setAttribute('aria-activedescendant', opts[cur].id);
      opts[cur].scrollIntoView({ block: 'nearest' });
    }
    function sync() {   // etiqueta, icona i marca de la triada segons el valor del <select> amagat
      var v = sel.value; opts.forEach(function (o, i) { var on = o.getAttribute('data-value') === v; o.setAttribute('aria-selected', on ? 'true' : 'false'); if (on) { val.textContent = o.querySelector('.tsel__t').textContent; ic.innerHTML = o.querySelector('.tsel__ic').innerHTML; cur = i; } });
    }
    function open() {
      panel.hidden = false; btn.setAttribute('aria-expanded', 'true'); box.classList.add('is-open');
      sync(); mark(); panel.focus({ preventScroll: true });
      // Que el panell quedi sencer a la vista: per sota de la barra de dalt i per sobre del bàner de consentiment (fix al peu), si hi és
      var tb = document.querySelector('.topbar'), cb = document.querySelector('.consent:not([hidden])');
      var topL = (tb ? tb.offsetHeight : 0) + 8, botL = window.innerHeight - (cb ? cb.offsetHeight + 24 : 12);
      panel.style.maxHeight = '';
      var r = panel.getBoundingClientRect(), br = btn.getBoundingClientRect();
      if (r.bottom > botL) { var d = Math.max(0, Math.min(r.bottom - botL, br.top - topL)); if (d) window.scrollBy({ top: d, left: 0, behavior: 'instant' }); }
      r = panel.getBoundingClientRect();
      if (r.bottom > botL) panel.style.maxHeight = Math.max(160, botL - r.top) + 'px';
    }
    function close(back) { panel.hidden = true; btn.setAttribute('aria-expanded', 'false'); box.classList.remove('is-open'); if (back) btn.focus(); }
    function choose(i) { var v = opts[i].getAttribute('data-value'); if (sel.value !== v) { sel.value = v; sel.dispatchEvent(new Event('change')); } sync(); close(true); }
    btn.addEventListener('click', function () { if (panel.hidden) open(); else close(true); });
    btn.addEventListener('keydown', function (e) { if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); if (panel.hidden) open(); } });
    panel.addEventListener('keydown', function (e) {
      var k = e.key;
      if (k === 'ArrowDown') { e.preventDefault(); cur = Math.min(opts.length - 1, cur + 1); mark(); }
      else if (k === 'ArrowUp') { e.preventDefault(); cur = Math.max(0, cur - 1); mark(); }
      else if (k === 'Home') { e.preventDefault(); cur = 0; mark(); }
      else if (k === 'End') { e.preventDefault(); cur = opts.length - 1; mark(); }
      else if (k === 'Enter' || k === ' ') { e.preventDefault(); choose(cur); }
      else if (k === 'Escape') { e.preventDefault(); close(true); }
      else if (k === 'Tab') { close(false); }
    });
    opts.forEach(function (o, i) {
      o.addEventListener('click', function () { choose(i); });
      o.addEventListener('mousemove', function () { if (cur !== i) { cur = i; mark(); } });
    });
    document.addEventListener('click', function (e) { if (!panel.hidden && !box.contains(e.target)) close(false); });
    document.addEventListener('focusin', function (e) { if (!panel.hidden && !box.contains(e.target)) close(false); });
    sel.addEventListener('change', sync);
    sync();
  });
})();

// Canvi 15: el desplegable «Tipus de lloc de sortida» també filtra els blocs de cada curs (pàgines de ciutat)
(function () {
  var sel = document.querySelector('[data-tipus]');
  if (!sel) return;
  var status = document.querySelector('.tipus__status');
  var blocks = Array.prototype.slice.call(document.querySelectorAll('details.tb'));
  function apply() {
    var v = sel.value, shown = 0;
    blocks.forEach(function (d) {
      var ok = !v || (' ' + d.getAttribute('data-cats') + ' ').indexOf(' ' + v + ' ') >= 0;
      d.hidden = !ok;
    });
    Array.prototype.forEach.call(document.querySelectorAll('[data-tb-empty]'), function (e) {
      var panel = e.closest('.block');
      var vis = panel ? panel.querySelectorAll('details.tb:not([hidden])').length : 1;
      e.hidden = !(v && !vis);
    });
    if (status) {
      status.hidden = !v;
      status.textContent = v ? status.getAttribute('data-text').replace('{tipus}', sel.options[sel.selectedIndex].text) : '';
    }
  }
  sel.addEventListener('change', apply);
  Array.prototype.forEach.call(document.querySelectorAll('[data-tb-all]'), function (b) {
    b.addEventListener('click', function () { sel.value = ''; apply(); sel.dispatchEvent(new Event('change')); });
  });
  // Un enllaç a una ruta o a un bloc que el filtre amaga: es torna a «Tots els llocs»
  function reveal() {
    var id = decodeURIComponent(location.hash.slice(1));
    var t = id && document.getElementById(id);
    if (t && t.closest('details.tb[hidden]')) { sel.value = ''; apply(); }
  }
  window.addEventListener('hashchange', reveal);
  reveal();
})();

// Filtre d'entitats (subpàgines amb moltes rutes): amaga les rutes que no coincideixen amb el text
(function () {
  Array.prototype.forEach.call(document.querySelectorAll('[data-rfilter]'), function (box) {
    var input = box.querySelector('.rfilter__input'), status = box.querySelector('.rfilter__status');
    var section = box.closest('section') || document;
    var tpl = box.getAttribute('data-count') || '{n}', empty = box.getAttribute('data-empty') || '';
    function norm(s) { return String(s).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase(); }
    var items = Array.prototype.map.call(section.querySelectorAll('li.route'), function (li) {
      var n = li.querySelector('.route__name');
      return { li: li, t: norm(n ? n.textContent.replace(/^Ruta \d+:\s*/, '') : li.textContent) };
    });
    var groups = Array.prototype.map.call(section.querySelectorAll('.group'), function (g) {
      return { g: g, d: g.querySelector('details.routes'), open: g.querySelector('details.routes') && g.querySelector('details.routes').open, items: items.filter(function (x) { return g.contains(x.li); }) };
    });
    function run() {
      var q = norm(input.value.trim()), total = 0;
      groups.forEach(function (g) {
        var hits = 0;
        g.items.forEach(function (x) { var ok = !q || x.t.indexOf(q) !== -1; x.li.hidden = !ok; if (ok) hits++; });
        total += hits;
        g.g.hidden = !!q && !hits;
        if (g.d) g.d.open = q ? hits > 0 : g.open;
      });
      status.textContent = q ? (total ? tpl.replace('{n}', total >= 10000 ? String(total).replace(/\B(?=(\d{3})+$)/g, '.') : total) : empty) : '';
    }
    input.addEventListener('input', run);
  });
})();

/* Lletres: l'ona dels títols s'obre en arribar-hi i el títol de la capçalera surt paraula a paraula */
(function () {
  var hs = document.querySelectorAll('main h2[id^="h-"], .health__h2');
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('is-in'); io.unobserve(e.target); } }); }, { threshold: .6 });
    Array.prototype.forEach.call(hs, function (h) { io.observe(h); });
  } else Array.prototype.forEach.call(hs, function (h) { h.classList.add('is-in'); });
  var h1 = document.querySelector('.pagehead h1');
  if (h1 && !(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches)) {
    var words = h1.textContent.trim().split(/\s+/);
    h1.textContent = '';
    words.forEach(function (w, i) {
      var sp = document.createElement('span'); sp.className = 'w'; sp.style.setProperty('--i', i); sp.textContent = w;
      h1.appendChild(sp); if (i < words.length - 1) h1.appendChild(document.createTextNode(' '));
    });
    h1.classList.add('is-split');
  }
})();

/* Mapes de Google My Maps: només es carreguen si la persona ho accepta (es recorda al navegador) */
(function () {
  var KEY = 'ea-consent-mapes', st = null;
  try { st = localStorage.getItem(KEY); } catch (e) {}
  var banner = document.getElementById('consent');
  var frames = document.querySelectorAll('iframe[data-src]');
  function save(v) { try { localStorage.setItem(KEY, v); } catch (e) {} }
  function load() {
    Array.prototype.forEach.call(frames, function (f) {
      if (!f.getAttribute('src')) { f.setAttribute('loading', 'lazy'); f.setAttribute('src', f.getAttribute('data-src')); }
      var c = f.parentNode.querySelector('.map__consent'); if (c) c.hidden = true;
    });
  }
  document.addEventListener('click', function (e) {
    var b = e.target.closest ? e.target.closest('[data-consent]') : null;
    if (!b) return;
    var a = b.getAttribute('data-consent');
    if (a === 'accept') { save('yes'); st = 'yes'; load(); if (banner) banner.hidden = true; }
    else if (a === 'reject') { var was = st === 'yes'; save('no'); st = 'no'; if (banner) banner.hidden = true; if (was) location.reload(); }
    else if (a === 'open' && banner) { banner.hidden = false; }
  });
  if (st === 'yes') load();
  else if (st === null && frames.length && banner) banner.hidden = false;
})();

// Centres educatius de fora de Catalunya: filtre per municipi o per centre (obre els municipis amb coincidències)
(function () {
  var box = document.querySelector('[data-cfilter]');
  if (!box) return;
  var input = box.querySelector('.rfilter__input'), status = box.querySelector('.rfilter__status');
  var tpl = box.getAttribute('data-count') || '{n}', empty = box.getAttribute('data-empty') || '';
  function norm(s) { return String(s).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase(); }
  var towns = Array.prototype.map.call(document.querySelectorAll('details.cmu'), function (d) {
    return {
      d: d, sec: d.closest('.cprov'), t: norm(d.querySelector('summary strong').textContent),
      rows: Array.prototype.map.call(d.querySelectorAll('li.crow'), function (li) { return { li: li, t: norm(li.querySelector('.crow__name').textContent) }; })
    };
  });
  var secs = Array.prototype.map.call(document.querySelectorAll('.cprov'), function (s) { return { s: s, tw: towns.filter(function (m) { return m.sec === s; }) }; });
  function run() {
    var q = norm(input.value.trim()), total = 0;
    towns.forEach(function (m) {
      var hit = !!q && m.t.indexOf(q) !== -1, n = 0;
      m.rows.forEach(function (r) { var ok = !q || hit || r.t.indexOf(q) !== -1; r.li.hidden = !ok; if (ok) n++; });
      total += n;
      m.d.hidden = !!q && !n;
      m.d.open = !!q && n > 0 && n <= 30;
    });
    secs.forEach(function (x) { x.s.hidden = !!q && !x.tw.some(function (m) { return !m.d.hidden; }); });
    status.textContent = q ? (total ? tpl.replace('{n}', total >= 10000 ? String(total).replace(/\B(?=(\d{3})+$)/g, '.') : total) : empty) : '';
  }
  input.addEventListener('input', run);
})();

// Carrusel de les targetes de curs de la portada (mòbil): punts indicadors, amb teclat i amb «reduir moviment»
(function () {
  Array.prototype.forEach.call(document.querySelectorAll('[data-carousel]'), function (c) {
    var list = c.querySelector('.carousel__track');
    var cards = Array.prototype.slice.call(c.querySelectorAll('[data-card]'));
    if (!list || cards.length < 2) return;
    var dots = document.createElement('div');
    dots.className = 'carousel__dots';
    var btns = cards.map(function (card, i) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'carousel__dot';
      b.setAttribute('aria-label', card.getAttribute('data-title') || String(i + 1));
      b.addEventListener('click', function () {
        var calm = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        card.scrollIntoView({ behavior: calm ? 'auto' : 'smooth', inline: 'start', block: 'nearest' });
      });
      dots.appendChild(b);
      return b;
    });
    c.appendChild(dots);
    var raf = 0;
    function update() {
      raf = 0;
      var pad = parseFloat(getComputedStyle(list.querySelector('ul')).paddingLeft) || 0;
      var best = 0, dist = Infinity;
      cards.forEach(function (card, i) {
        var d = Math.abs(card.offsetLeft - pad - list.scrollLeft);
        if (d < dist) { dist = d; best = i; }
      });
      if (list.scrollLeft + list.clientWidth >= list.scrollWidth - 4) best = cards.length - 1;
      btns.forEach(function (b, i) { b.setAttribute('aria-current', i === best ? 'true' : 'false'); });
    }
    list.addEventListener('scroll', function () { if (!raf) raf = requestAnimationFrame(update); }, { passive: true });
    window.addEventListener('resize', update);
    update();
  });
})();

// Formulari de contacte (data/site.json › contact_form). Sense JavaScript queda amagat i es veuen el telèfon i el correu.
(function () {
  var form = document.getElementById('cform');
  if (!form || !window.fetch || !window.URLSearchParams) return;
  var T = JSON.parse(form.getAttribute('data-texts'));
  var start = Date.now();
  var status = form.querySelector('.cform__status');
  var button = form.querySelector('button[type="submit"]');
  var label = button.textContent;
  var done = form.parentNode.querySelector('.cform__done');
  var sending = false;
  var fields = [
    ['nom', function (el) { return el.value.trim() !== ''; }, T.err_name],
    ['email', function (el) { return /^[^@\s]+@[^@\s]+\.[^@\s]{2,}$/.test(el.value.trim()); }, T.err_email],
    ['telefon', function (el) {
      // De 9 a 15 xifres; admet espais, +, guions, punts i parèntesis
      var v = el.value.trim(), digits = v.replace(/\D/g, '').length;
      return /^[0-9 +().-]+$/.test(v) && digits >= 9 && digits <= 15;
    }, function (el) { return el.value.trim() === '' ? T.err_phone : T.err_phone_bad; }],
    ['missatge', function (el) { return el.value.trim() !== ''; }, T.err_message],
    ['privacitat', function (el) { return el.checked; }, T.privacitat]
  ];
  form.hidden = false;

  // Posa el text amb {phone} i {email} com a enllaços
  function say(box, text) {
    box.textContent = '';
    text.split(/(\{phone\}|\{email\})/).forEach(function (part) {
      if (part !== '{phone}' && part !== '{email}') { box.appendChild(document.createTextNode(part)); return; }
      var a = document.createElement('a');
      var phone = part === '{phone}';
      a.href = phone ? 'tel:' + form.getAttribute('data-phone-tel') : 'mailto:' + form.getAttribute('data-email');
      a.textContent = form.getAttribute(phone ? 'data-phone' : 'data-email');
      box.appendChild(a);
    });
  }
  function mark(name, message) {
    var el = form.elements[name];
    var err = document.getElementById('cf-' + name + '-err');
    err.textContent = message || '';
    err.hidden = !message;
    var help = document.getElementById('cf-' + name + '-help');
    var described = [help && help.id, message && err.id].filter(Boolean).join(' ');
    if (message) el.setAttribute('aria-invalid', 'true'); else el.removeAttribute('aria-invalid');
    if (described) el.setAttribute('aria-describedby', described); else el.removeAttribute('aria-describedby');
  }
  function text(f) { return typeof f[2] === 'function' ? f[2](form.elements[f[0]]) : f[2]; }
  function validate() {
    var first = null;
    fields.forEach(function (f) {
      var ok = f[1](form.elements[f[0]]);
      mark(f[0], ok ? '' : text(f));
      if (!ok && !first) first = form.elements[f[0]];
    });
    return first;
  }
  fields.forEach(function (f) {
    var el = form.elements[f[0]];
    el.addEventListener(el.type === 'checkbox' ? 'change' : 'input', function () {
      if (el.getAttribute('aria-invalid')) mark(f[0], f[1](el) ? '' : text(f));
    });
  });
  function fail(code) {
    sending = false;
    button.disabled = false;
    button.textContent = label;
    say(status, code === 'dades' ? T.dades : code === 'privacitat' ? T.privacitat : code === 'limit' ? T.limit : T.fail);
    status.classList.add('is-error');
  }
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (sending) return;
    status.textContent = '';
    status.classList.remove('is-error');
    var bad = validate();
    if (bad) { say(status, bad.name === 'privacitat' ? T.privacitat : T.dades); status.classList.add('is-error'); bad.focus(); return; }
    sending = true;
    button.disabled = true;
    button.textContent = T.sending;
    // El servei ignora els enviaments de menys de 3 segons
    setTimeout(function () {
      form.elements.t.value = String(Math.floor((Date.now() - start) / 1000));
      var email = form.elements.email.value.trim();
      var control = window.AbortController ? new AbortController() : null;
      var limit = control && setTimeout(function () { control.abort(); }, 20000);
      fetch(form.getAttribute('data-endpoint'), { method: 'POST', body: new URLSearchParams(new FormData(form)), signal: control ? control.signal : undefined })
        .then(function (r) { return r.json(); })
        .then(function (data) {
          clearTimeout(limit);
          if (!data || data.ok !== true) { fail(data && data.error); return; }
          form.hidden = true;
          done.textContent = T.ok.replace('{sender}', function () { return email; });
          // Butlletí (casella opcional): només el correu, al formulari públic de Brevo, i només si el missatge s'ha enviat bé.
          // no-cors: no es pot llegir la resposta; Brevo envia el correu per confirmar l'alta. Sense galetes ni clau API.
          var news = document.getElementById('cf-butlleti');
          var brevo = news && news.getAttribute('data-brevo');
          if (news && news.checked && brevo && brevo.indexOf('https://') === 0) {
            fetch(brevo, { method: 'POST', mode: 'no-cors', credentials: 'omit', keepalive: true,
              body: new URLSearchParams({ EMAIL: email, OPT_IN: '1', email_address_check: '', locale: 'en' }) }).catch(function () {});
            done.textContent += ' ' + T.newsletter_ok;
          }
          done.hidden = false;
          done.focus();
        })
        .catch(function () { clearTimeout(limit); fail(); });
    }, Math.max(0, 3200 - (Date.now() - start)));
  });
})();

// Bloc de butlletí (/cursos/ i /preguntes/): només el correu, al formulari públic de Brevo (contact_form.brevo_url), i només en prémer el botó.
// Res de Brevo es carrega abans (cap script, iframe, imatge ni preconnexió). no-cors: no es pot llegir la resposta, així que mai es diu «ja estàs apuntat»:
// Brevo envia un correu per confirmar l'alta. Sense galetes ni clau API; no es desa res al navegador.
(function () {
  var form = document.getElementById('nlform');
  if (!form || !window.fetch || !window.URLSearchParams) return;
  var T = JSON.parse(form.getAttribute('data-texts'));
  var brevo = form.getAttribute('data-brevo') || '';
  if (brevo.indexOf('https://') !== 0) return;
  var card = form.parentNode;
  var email = form.elements.email, check = form.elements.acord;
  var status = form.querySelector('.nl__status');
  var button = form.querySelector('.nl__send');
  var label = button.textContent;
  var done = card.querySelector('.nl__done');
  var sending = false;
  card.querySelector('.nl__nojs').hidden = true;
  form.hidden = false;

  function mark(el, ok, msg) {
    var err = document.getElementById(el.id + '-err');
    if (ok) { el.removeAttribute('aria-invalid'); err.hidden = true; err.textContent = ''; }
    else { el.setAttribute('aria-invalid', 'true'); err.textContent = msg; err.hidden = false; }
    return ok;
  }
  function checkEmail() { return mark(email, /^[^@\s]+@[^@\s]+\.[^@\s]{2,}$/.test(email.value.trim()), T.err_email); }
  function checkBox() { return mark(check, check.checked, T.err_check); }
  email.addEventListener('input', function () { if (email.getAttribute('aria-invalid')) checkEmail(); });
  check.addEventListener('change', function () { if (check.getAttribute('aria-invalid')) checkBox(); });

  function fail() {
    sending = false;
    button.disabled = false;
    button.textContent = label;
    status.textContent = T.fail + ' ';
    var a = document.createElement('a');
    a.href = brevo; a.target = '_blank'; a.rel = 'noopener noreferrer'; a.textContent = T.fail_link;
    status.appendChild(a);
    status.hidden = false;
  }
  function success(mail) {
    form.hidden = true;
    var sec = card.parentNode;
    while (sec && !/(^| )nl( |$)/.test(sec.className)) sec = sec.parentNode;
    if (sec) sec.className += ' nl--done';
    var t = done.querySelector('.nl__done-t');
    t.textContent = T.done_title;
    done.querySelector('.nl__done-p').textContent = T.done_text.replace('{correu}', function () { return mail; });
    done.hidden = false;
    t.focus();
  }
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (sending) return;
    status.hidden = true;
    var okEmail = checkEmail(), okBox = checkBox();
    if (!okEmail) { email.focus(); return; }
    if (!okBox) { check.focus(); return; }
    var mail = email.value.trim();
    // Camp trampa: si un robot l'omple, es fa veure que ha anat bé i no s'envia res
    if (form.elements.empresa.value !== '') { success(mail); return; }
    sending = true;
    button.disabled = true;
    button.textContent = T.sending;
    var control = window.AbortController ? new AbortController() : null;
    var limit = control && setTimeout(function () { control.abort(); }, 15000);
    fetch(brevo, { method: 'POST', mode: 'no-cors', credentials: 'omit', keepalive: true, signal: control ? control.signal : undefined,
      body: new URLSearchParams({ EMAIL: mail, OPT_IN: '1', email_address_check: '', locale: 'en' }) })
      .then(function () { clearTimeout(limit); success(mail); })
      .catch(function () { clearTimeout(limit); fail(); });
  });
})();
