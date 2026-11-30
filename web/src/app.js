/* Rentalytica · interacciones de la web (sin librerías) */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  var r2 = function (x) { return Math.round((x + 1e-9) * 100) / 100; };
  var eur = function (x, dec) {
    var d = dec === undefined ? 2 : dec;
    return (x < 0 ? '−' : '') + Math.abs(x).toLocaleString('es-ES', { minimumFractionDigits: d, maximumFractionDigits: d }) + ' €';
  };
  var int = function (x) { return Math.round(x).toLocaleString('es-ES'); };

  /* ---------- menú móvil ---------- */
  var mb = $('menu-btn'), nav = $('nav');
  if (mb) mb.addEventListener('click', function () {
    var o = nav.classList.toggle('open'); mb.setAttribute('aria-expanded', o);
  });

  /* ---------- contador animado (empieza en el valor final si no hay animación) ---------- */
  function countUp(el) {
    var to = parseFloat(el.dataset.to), fmt = el.dataset.fmt, t0 = null, dur = 1400;
    var show = function (v) {
      el.textContent = fmt === 'int' ? int(v) : fmt === 'pct' ? v.toLocaleString('es-ES', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + ' %'
        : fmt === 'eur' ? Math.round(v) + ' €' : Math.round(v) + ' min';
    };
    if (reduce) return show(to);
    var step = function (ts) { if (!t0) t0 = ts; var p = Math.min((ts - t0) / dur, 1); show(to * (1 - Math.pow(1 - p, 3))); if (p < 1) requestAnimationFrame(step); };
    requestAnimationFrame(step);
  }
  var counters = document.querySelectorAll('.count');
  if (counters.length && 'IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) { countUp(e.target); io.unobserve(e.target); } }); }, { threshold: .5 });
    counters.forEach(function (c) { io.observe(c); });
  }

  /* ---------- portada: del CSV al informe ---------- */
  var csv = $('csv'), flow = $('flow');
  if (csv && flow) {
    var lines = [['02/10', 'Reserva · Larios 1', '412,00'], ['03/10', 'Reserva · Merced', '389,50'], ['05/10', 'Limpieza · Larios 1', '70,00'],
      ['06/10', 'Reserva · Larios 3', '615,20'], ['08/10', 'Ajuste resolución', '−45,00'], ['09/10', 'Tarifa servicio', '−63,86'],
      ['11/10', 'Reserva · Merced', '702,00'], ['13/10', 'Limpieza · Merced', '70,00'], ['14/10', 'Reserva · Larios 1', '538,40'],
      ['17/10', 'Tarifa servicio', '−83,45'], ['19/10', 'Reserva · Larios 3', '1.120,00'], ['21/10', 'Limpieza · Larios 3', '70,00'],
      ['24/10', 'Reserva · Merced', '455,30'], ['27/10', 'Reserva · Larios 1', '876,00'], ['30/10', 'Tarifa servicio', '−139,96']];
    csv.innerHTML = lines.map(function (l) { return '<div class="csv-row"><span>' + l[0] + '</span><span>' + l[1] + '</span><span>' + l[2] + '</span></div>'; }).join('');
    var rows = document.querySelectorAll('#rows li'), neto = $('neto'), crow = csv.querySelectorAll('.csv-row');
    if (!reduce) {
      flow.classList.add('run');
      var i = 0;
      var tick = function () {
        crow.forEach(function (r, k) { r.classList.toggle('hot', k === i % crow.length); });
        csv.scrollTop = Math.max(0, (i % crow.length - 4) * 31);
        if (i % crow.length === 0) { rows.forEach(function (r) { r.classList.add('wait'); }); neto.classList.remove('flash'); }
        var shown = Math.min(rows.length, Math.floor((i % crow.length) / 2) + 1);
        rows.forEach(function (r, k) { if (k < shown) r.classList.remove('wait'); });
        if (i % crow.length === crow.length - 1) neto.classList.add('flash');
        i++;
      };
      tick(); setInterval(tick, 900);
    }
  }

  /* ---------- portada: el chat se va escribiendo ---------- */
  var chat = document.querySelector('.photo-chat .chat');
  if (chat && !reduce && 'IntersectionObserver' in window) {
    var typing = chat.querySelector('.typing');
    var msgs = [].slice.call(chat.querySelectorAll('.msg')).filter(function (m) { return getComputedStyle(m).display !== 'none'; });
    var texts = msgs.map(function (m) { var n = m.firstChild; return n && n.nodeType === 3 ? n.nodeValue : null; });
    var running = false, visible = false, timer;
    var wait = function (ms) { return new Promise(function (r) { timer = setTimeout(r, ms); }); };
    var typeText = function (m, txt) {
      return new Promise(function (res) {
        var node = m.firstChild, i = 0;
        var step = function () { i += 2; node.nodeValue = txt.slice(0, i); if (i < txt.length) setTimeout(step, 28); else { node.nodeValue = txt; res(); } };
        node.nodeValue = ''; step();
      });
    };
    var play = async function () {
      if (running) return; running = true;
      chat.style.minHeight = chat.offsetHeight + 'px';
      while (visible) {
        msgs.forEach(function (m) { m.classList.add('pending'); });
        typing.classList.remove('out');
        for (var k = 0; k < msgs.length && visible; k++) {
          var m = msgs[k];
          typing.classList.toggle('out', m.classList.contains('out'));
          chat.insertBefore(typing, m);
          typing.hidden = false;
          await wait(k === 0 ? 700 : 1100);
          typing.hidden = true;
          m.classList.remove('pending'); m.classList.add('pop');
          if (texts[k]) await typeText(m, texts[k]); else await wait(300);
          setTimeout(function (el) { el.classList.remove('pop'); }, 400, m);
          await wait(650);
        }
        typing.classList.remove('out'); chat.appendChild(typing); typing.hidden = false;
        await wait(5000);
      }
      msgs.forEach(function (m, k) { m.classList.remove('pending'); if (texts[k]) m.firstChild.nodeValue = texts[k]; });
      typing.classList.remove('out'); chat.appendChild(typing); typing.hidden = false;
      running = false;
    };
    new IntersectionObserver(function (es) {
      visible = es[0].isIntersecting;
      if (visible) play(); else clearTimeout(timer);
    }, { threshold: .4 }).observe(chat);
  }

  /* ---------- portada: calculadora rápida ---------- */
  var tc = $('t-com');
  if (tc) {
    var bars = $('t-bar').children, leg = $('t-leg');
    var upd = function () {
      var p = +tc.value / 100, fee = 15.5, com = r2(84.5 * p), iva = r2(com * .21), n = r2(84.5 - com - iva);
      $('t-com-v').textContent = tc.value + ' %'; $('t-neto').textContent = eur(n);
      var parts = [n, com, iva, fee];
      parts.forEach(function (v, k) { bars[k].style.flexGrow = v; });
      leg.innerHTML = '<span><i style="background:var(--green)"></i>Propietario ' + eur(n) + '</span><span><i style="background:var(--red-soft)"></i>Gestión ' + eur(com) +
        '</span><span><i style="background:color-mix(in srgb,var(--red) 55%,var(--red-soft))"></i>IVA ' + eur(iva) + '</span><span><i style="background:var(--ink)"></i>Airbnb 15,50 €</span>';
    };
    tc.addEventListener('input', upd); upd();
  }

  /* ---------- producto: panel de ejemplo ---------- */
  var DATA = {"2026-08":[["Larios 1",27,31,4874.19,4],["Larios 2",31,31,4177.41,0],["Merced",25,31,5255.66,0],["Malagueta mar",29,31,5706.05,2],["Malagueta terraza",31,31,6002.32,0],["Soho 1",31,31,4466.89,0],["Soho ático",30,31,6043.31,1],["Lagunillas",24,31,3521.86,1],["Pedregalejo",31,31,6659.7,0],["El Palo",27,31,4686.73,2],["Teatinos",18,31,2049.48,0],["Huelin 1",31,31,4016.67,0],["Huelin 2",27,31,3177.02,0],["Trinidad",29,31,4062.42,2]],"2026-09":[["Larios 1",24,30,3830.11,3],["Larios 2",20,30,2361.75,0],["Merced",26,30,4714.6,0],["Malagueta mar",26,30,4503.56,1],["Malagueta terraza",29,30,4464.32,1],["Soho 1",18,30,2388.94,0],["Soho ático",28,30,4971.25,2],["Lagunillas",27,30,3726.5,3],["Pedregalejo",27,30,4997.33,3],["El Palo",29,30,4509.13,1],["Teatinos",15,30,1385.37,0],["Huelin 1",21,30,2298.99,0],["Huelin 2",30,30,2984.36,0],["Trinidad",23,30,2748.5,1],["Perchel",13,16,1748.18,0]],"2026-10":[["Larios 1",25,31,3363.47,0],["Larios 2",17,31,1796.45,0],["Merced",14,31,2147.42,0],["Malagueta mar",20,31,2911.2,0],["Malagueta terraza",31,31,3596.0,0],["Soho 1",25,31,2659.81,2],["Soho ático",16,31,2495.38,0],["Lagunillas",24,31,2663.82,0],["Pedregalejo",28,31,4177.01,0],["El Palo",21,31,2816.6,0],["Teatinos",9,31,732.02,2],["Huelin 1",28,31,2752.53,0],["Huelin 2",28,31,2461.14,0],["Trinidad",25,31,2484.09,0],["Perchel",27,31,3050.4,1]]};
  var MES = { '2026-08': 'agosto 2026', '2026-09': 'septiembre 2026', '2026-10': 'octubre 2026' };
  var app = $('app');
  if (app) {
    var months = Object.keys(DATA), cur = '2026-10', sel = 'Pedregalejo';
    var tot = function (m) {
      var r = DATA[m], ing = 0, v = 0, d = 0, h = 0;
      r.forEach(function (x) { v += x[1]; d += x[2]; ing += x[3]; h += x[4]; });
      return { ing: ing, occ: 100 * v / d, adr: ing / v, h: h };
    };
    var delta = function (el, a, b, fmt) {
      if (b === null) { el.textContent = 'primer mes'; el.className = ''; return; }
      var d = (a - b) / b * 100;
      el.textContent = (d >= 0 ? '+' : '−') + Math.abs(d).toFixed(0) + ' % vs. mes anterior'; el.className = d >= 0 ? 'up' : 'down';
      if (fmt === 'inv') el.className = d <= 0 ? 'up' : 'down';
    };
    var animNum = function (el, to, f) {
      var from = parseFloat(el.dataset.v || 0), t0 = null;
      el.dataset.v = to;
      if (reduce) { el.textContent = f(to); return; }
      var s = function (ts) { if (!t0) t0 = ts; var p = Math.min((ts - t0) / 600, 1), e = 1 - Math.pow(1 - p, 3); el.textContent = f(from + (to - from) * e); if (p < 1) requestAnimationFrame(s); };
      requestAnimationFrame(s);
    };
    var renderDetail = function () {
      var r = DATA[cur].filter(function (x) { return x[0] === sel; })[0];
      if (!r) { sel = DATA[cur][0][0]; r = DATA[cur][0]; }
      var occ = 100 * r[1] / r[2], C = 2 * Math.PI * 48;
      $('d-name').textContent = r[0];
      var ring = $('d-ring');
      ring.setAttribute('stroke-dasharray', (C * occ / 100).toFixed(1) + ' ' + C.toFixed(1));
      ring.style.stroke = occ < 50 ? 'var(--red)' : 'var(--green)';
      $('d-occ').textContent = Math.round(occ) + ' %';
      $('d-n').textContent = r[1] + ' de ' + r[2];
      $('d-adr').textContent = eur(r[3] / r[1]);
      $('d-ing').textContent = eur(r[3]);
      var note = $('d-note');
      if (occ < 50) { note.className = 'note-pill'; note.textContent = 'Ocupación baja: revisa el precio o la estancia mínima de este piso.'; }
      else if (r[4] > 0) { note.className = 'note-pill'; note.textContent = r[4] + (r[4] === 1 ? ' noche suelta' : ' noches sueltas') + ' sin vender entre reservas este mes.'; }
      else { note.className = 'note-pill ok'; note.textContent = 'Sin alertas este mes.'; }
      document.querySelectorAll('.hb').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.n === sel); });
    };
    var render = function () {
      var rows = DATA[cur].slice().sort(function (a, b) { return b[3] - a[3]; }), max = rows[0][3];
      var hb = $('hbars');
      if (!hb.children.length || hb.dataset.m !== cur) {
        hb.innerHTML = rows.map(function (r) {
          var occ = 100 * r[1] / r[2];
          return '<button type="button" class="hb' + (occ < 50 ? ' low' : '') + '" data-n="' + r[0] + '"><span>' + r[0] + '</span><span class="t"><i style="width:0"></i></span><span class="v">' + eur(r[3], 0) + '</span></button>';
        }).join('');
        hb.dataset.m = cur;
        requestAnimationFrame(function () { requestAnimationFrame(function () {
          hb.querySelectorAll('.hb').forEach(function (b, k) { b.querySelector('i').style.width = (rows[k][3] / max * 100) + '%'; });
        }); });
        hb.querySelectorAll('.hb').forEach(function (b) { b.addEventListener('click', function () { sel = b.dataset.n; renderDetail(); }); });
      }
      var t = tot(cur), i = months.indexOf(cur), p = i > 0 ? tot(months[i - 1]) : null;
      animNum($('k-ing'), t.ing, function (v) { return eur(v, 0); }); delta($('k-ing-d'), t.ing, p && p.ing);
      animNum($('k-occ'), t.occ, function (v) { return Math.round(v) + ' %'; }); delta($('k-occ-d'), t.occ, p && p.occ);
      animNum($('k-adr'), t.adr, function (v) { return eur(v); }); delta($('k-adr-d'), t.adr, p && p.adr);
      animNum($('k-orf'), t.h, function (v) { return Math.round(v); }); delta($('k-orf-d'), t.h, p && p.h, 'inv');
      $('app-mes').textContent = MES[cur];
      document.querySelectorAll('.tabs button').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.m === cur); });
      renderDetail(); trend();
    };
    var trend = function () {
      var vals = months.map(function (m) { return tot(m).ing; }), mx = Math.max.apply(null, vals) * 1.1;
      var X = function (k) { return 40 + k * 120; }, Y = function (v) { return 100 - v / mx * 82; };
      var pts = vals.map(function (v, k) { return X(k) + ',' + Y(v).toFixed(1); }).join(' ');
      var s = '<line x1="30" x2="300" y1="100" y2="100" stroke="var(--line)"/>';
      s += '<polygon points="' + X(0) + ',100 ' + pts + ' ' + X(2) + ',100" fill="var(--green)" opacity=".12"/>';
      s += '<polyline points="' + pts + '" fill="none" stroke="var(--green)" stroke-width="2.5" stroke-linejoin="round"/>';
      vals.forEach(function (v, k) {
        var on = months[k] === cur;
        s += '<circle cx="' + X(k) + '" cy="' + Y(v).toFixed(1) + '" r="' + (on ? 6 : 4) + '" fill="' + (on ? 'var(--green)' : 'var(--surface)') + '" stroke="var(--green)" stroke-width="2"/>';
        s += '<text x="' + X(k) + '" y="117" text-anchor="middle">' + MES[months[k]].split(' ')[0] + '</text>';
        s += '<text x="' + X(k) + '" y="' + (Y(v) - 11).toFixed(1) + '" text-anchor="middle" style="fill:var(--ink);font-weight:600">' + Math.round(v / 1000) + ' mil €</text>';
      });
      $('trend').innerHTML = s;
    };
    document.querySelectorAll('.tabs button').forEach(function (b) { b.addEventListener('click', function () { cur = b.dataset.m; render(); }); });
    render();
  }

  /* ---------- calendario de ejemplo (noviembre 2026 empieza en domingo) ---------- */
  var cal = $('cal');
  if (cal) {
    var orphan = [5, 19, 27], libre = [12, 13, 14];
    var html = ['L', 'M', 'X', 'J', 'V', 'S', 'D'].map(function (d) { return '<div class="dw">' + d + '</div>'; }).join('');
    for (var k = 0; k < 6; k++) html += '<div class="d x"></div>';
    for (var d = 1; d <= 30; d++) html += '<div class="d ' + (orphan.indexOf(d) > -1 ? 'o' : libre.indexOf(d) > -1 ? '' : 'b') + '">' + d + '</div>';
    cal.innerHTML = html;
  }

  /* ---------- calculadora completa ---------- */
  var cf = $('calc-form');
  if (cf) {
    var num = function (el) { var v = parseFloat(String(el.value).replace(',', '.')); return isFinite(v) && v > 0 ? v : 0; };
    var calc = function () {
      var alo = num($('c-res')), lim = num($('c-lim'));
      var rate = parseFloat(document.querySelector('input[name=fee]:checked').value);
      var pct = Math.min(num($('c-com')), 100) / 100, base = document.querySelector('input[name=base]:checked').value;
      var total = r2(alo + lim), fee = r2(total * rate), cobrado = r2(total - fee);
      var ret = $('c-ret').checked ? lim : 0, limNeta = r2(lim * (1 - rate));
      var baseCom = base === 'total' ? cobrado : r2(cobrado - limNeta);
      var com = r2(baseCom * pct), iva = $('c-iva').checked ? r2(com * .21) : 0, neto = r2(cobrado - ret - com - iva);
      var rows = [['Pago del huésped', total, 'total'], ['Airbnb', -fee, 'minus']];
      if (ret > 0) rows.push(['Limpieza', -ret, 'minus']);
      rows.push(['Gestión', -com, 'minus']); if (iva > 0) rows.push(['IVA gestión', -iva, 'minus']);
      rows.push(['Propietario', neto, 'final']);
      var max = total || 1, level = 0, out = '';
      rows.forEach(function (r) {
        var left, width;
        if (r[2] === 'total') { left = 0; width = r[1]; level = r[1]; }
        else if (r[2] === 'minus') { level += r[1]; left = level; width = -r[1]; }
        else { left = 0; width = Math.max(r[1], 0); }
        out += '<div class="fall-row ' + r[2] + '"><span>' + r[0] + '</span><div class="track"><div class="seg-bar" style="left:' + (left / max * 100) + '%;width:' + Math.max(width / max * 100, .6) + '%"></div></div><span class="v">' + eur(r[1]) + '</span></div>';
      });
      var fall = $('fall');
      if (fall.children.length === rows.length) {   // anima las barras existentes
        rows.forEach(function (r, k) { var tmp = document.createElement('div'); tmp.innerHTML = out; var nb = tmp.children[k];
          fall.children[k].className = nb.className; fall.children[k].children[0].textContent = r[0];
          var sb = fall.children[k].querySelector('.seg-bar'); sb.style.left = nb.querySelector('.seg-bar').style.left; sb.style.width = nb.querySelector('.seg-bar').style.width;
          fall.children[k].querySelector('.v').textContent = eur(r[1]); });
      } else fall.innerHTML = out;
      $('neto').textContent = eur(neto);
      var n = Math.max(1, Math.round(num($('c-n')) || 1));
      $('y-own').textContent = eur(neto * n, 0); $('y-me').textContent = eur((com + ret) * n, 0); $('y-ab').textContent = eur(fee * n, 0);
      var p = total ? Math.round(neto / total * 100) : 0;
      $('pct-note').textContent = 'Al propietario le llega el ' + p + ' % de lo que paga el huésped. Cálculo orientativo: no incluye impuestos que Airbnb pueda añadir a su tarifa ni tasas turísticas.';
    };
    cf.addEventListener('input', calc); cf.addEventListener('change', calc); calc();
  }

  /* ---------- precios: coste por piso ---------- */
  var en = $('e-n');
  if (en) {
    var up = function () {
      var n = +en.value, fee = n <= 15 ? 90 : 150;
      $('e-n-v').textContent = n;
      $('e-plan').textContent = (n <= 15 ? 'Plan hasta 15 pisos' : 'Plan de 16 a 40 pisos') + ' · ' + fee + ' € al mes';
      $('e-per').textContent = eur(fee / n);
    };
    en.addEventListener('input', up); up();
  }

  /* ---------- piloto: barras del calendario al aparecer ---------- */
  var gantt = document.querySelector('.gantt');
  if (gantt && 'IntersectionObserver' in window) {
    var go = new IntersectionObserver(function (es) { if (es[0].isIntersecting) { gantt.classList.add('in'); go.disconnect(); } }, { threshold: .4 });
    go.observe(gantt);
  }

  /* ---------- formulario del piloto ---------- */
  var form = $('apply');
  if (form) {
    var ok = $('apply-ok');
    var real = /rentalytica\.(com|es)$/.test(location.hostname) || /netlify\.app$/.test(location.hostname);
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      if (!form.reportValidity()) return;
      ok.hidden = false;
      if (!real) { ok.textContent = 'Esto es una vista previa. Cuando la web esté publicada, este formulario enviará tu solicitud.'; return; }
      fetch('/', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams(new FormData(form)).toString() })
        .then(function (r) { if (!r.ok) throw 0; ok.textContent = 'Solicitud recibida. Te respondemos en 48 horas como máximo.'; form.reset(); })
        .catch(function () { ok.textContent = 'No se ha podido enviar. Escríbenos por Instagram o LinkedIn y te respondemos igual.'; });
    });
  }
})();
