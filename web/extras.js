/* Tutor IA · extras.js
 * Convierte los mensajes <div class="tutor-extra" data-tipo="..." data-datos='{json}'> que envía el
 * backend (tutor/extras.py) en componentes interactivos:
 *   - puzzle   → 8-puzle animado (solución y orden de exploración con g, h, f)
 *   - rio      → misioneros y caníbales animado
 *   - ag       → algoritmo genético generación por generación (gráfico + población + ruleta)
 *   - rag      → panel de transparencia: fragmentos recuperados, diapositiva y puntajes
 *   - comparar → respuesta del LLM solo vs. Tutor IA con RAG
 * Además agrega un botón flotante "QR" con el enlace público del sitio.
 *
 * No depende de app.js: observa el DOM y actúa cuando aparece un .tutor-extra nuevo.
 * Requiere (opcional) marked y DOMPurify para el markdown, y vendor/qrcode.min.js para el QR.
 */
(() => {
  'use strict';

  // ---------------------------------------------------------------- utilidades
  const esc = (t) => String(t ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const md = (t) => {
    const texto = String(t ?? '');
    if (window.marked && window.DOMPurify) return DOMPurify.sanitize(marked.parse(texto, { breaks: true }));
    return esc(texto).replace(/\n/g, '<br>');
  };
  const el = (etiqueta, clase, html) => {
    const n = document.createElement(etiqueta);
    if (clase) n.className = clase;
    if (html !== undefined) n.innerHTML = html;
    return n;
  };
  const fmt = (x, d = 2) => (x === null || x === undefined ? '—' : Number(x).toFixed(d).replace(/\.?0+$/, ''));

  /** Contenedor con scroll más cercano (la lista de mensajes del chat). */
  function contenedorScroll(nodo) {
    for (let n = nodo.parentElement; n; n = n.parentElement) {
      const s = getComputedStyle(n).overflowY;
      if ((s === 'auto' || s === 'scroll') && n.scrollHeight > n.clientHeight) return n;
    }
    return null;
  }
  function bajarScroll(nodo) {
    const c = contenedorScroll(nodo);
    if (c) c.scrollTop = c.scrollHeight;
  }

  /** Controles de reproducción reutilizables: ⏮ ◀ ▶/⏸ ▶ ⏭ + barra. */
  function reproductor(total, pintar, opciones = {}) {
    const caja = el('div', 'tx-controles');
    caja.innerHTML = `
      <button type="button" data-a="inicio" title="Inicio" aria-label="Inicio">⏮</button>
      <button type="button" data-a="atras" title="Paso anterior" aria-label="Paso anterior">◀</button>
      <button type="button" data-a="play" class="tx-play" title="Reproducir" aria-label="Reproducir">▶ Reproducir</button>
      <button type="button" data-a="adelante" title="Paso siguiente" aria-label="Paso siguiente">▶</button>
      <button type="button" data-a="fin" title="Final" aria-label="Final">⏭</button>
      <input type="range" min="0" max="${Math.max(0, total - 1)}" value="0" aria-label="Paso">
      <span class="tx-contador"></span>
      <select aria-label="Velocidad"><option value="1400">Lento</option><option value="800" selected>Normal</option><option value="300">Rápido</option></select>`;
    const barra = caja.querySelector('input');
    const botonPlay = caja.querySelector('.tx-play');
    const velocidad = caja.querySelector('select');
    const contador = caja.querySelector('.tx-contador');
    let i = 0;
    let temporizador = null;
    const ir = (n) => {
      i = Math.max(0, Math.min(total - 1, n));
      barra.value = i;
      contador.textContent = `${opciones.etiqueta || 'Paso'} ${i + (opciones.base ?? 0)} de ${total - 1 + (opciones.base ?? 0)}`;
      pintar(i);
    };
    const parar = () => { clearInterval(temporizador); temporizador = null; botonPlay.textContent = '▶ Reproducir'; };
    const reproducir = () => {
      if (i >= total - 1) ir(0);
      botonPlay.textContent = '⏸ Pausa';
      temporizador = setInterval(() => { if (i >= total - 1) parar(); else ir(i + 1); }, Number(velocidad.value));
    };
    caja.addEventListener('click', (e) => {
      const a = e.target.closest('button')?.dataset.a;
      if (!a) return;
      if (a !== 'play') parar();
      if (a === 'inicio') ir(0);
      if (a === 'atras') ir(i - 1);
      if (a === 'adelante') ir(i + 1);
      if (a === 'fin') ir(total - 1);
      if (a === 'play') (temporizador ? parar() : reproducir());
    });
    barra.addEventListener('input', () => { parar(); ir(Number(barra.value)); });
    velocidad.addEventListener('change', () => { if (temporizador) { parar(); reproducir(); } });
    caja.ir = ir;
    caja.parar = parar;
    return caja;
  }

  // ---------------------------------------------------------------- 8-puzle
  function tablero(meta) {
    const t = el('div', 'tx-tablero');
    const fichas = {};
    for (let v = 1; v <= 8; v++) { fichas[v] = el('div', 'tx-ficha', String(v)); t.appendChild(fichas[v]); }
    t.pintar = (estado) => {
      estado.forEach((v, pos) => {
        if (!v) return;
        const f = fichas[v];
        f.style.transform = `translate(${(pos % 3) * 100}%, ${Math.floor(pos / 3) * 100}%)`;
        f.classList.toggle('ok', meta && meta[pos] === v);
      });
    };
    return t;
  }

  function puzzle(raiz, d) {
    const sol = d.solucion || [];
    const exp = d.expandidos || [];
    raiz.innerHTML = `
      <div class="tx-titulo">🧩 ${esc(d.titulo)}</div>
      <div class="tx-resumen"><span>Algoritmo: <b>${esc(d.algoritmo)}</b></span><span>Heurística: <b>${esc(d.heuristica)}</b></span>
        <span>Evaluación: <b>${esc(d.evaluacion)}</b></span><span>Nodos expandidos: <b>${esc(d.expandidos_total)}</b></span>
        <span>Movimientos: <b>${Math.max(0, sol.length - 1)}</b></span></div>
      <div class="tx-pestanas" role="tablist">
        <button type="button" class="activa" data-p="sol" role="tab">Camino solución</button>
        <button type="button" data-p="exp" role="tab">Orden de exploración</button>
      </div>
      <div class="tx-puzzle">
        <div class="tx-lado"><div class="tx-zona-tablero"></div><div class="tx-meta-mini"><small>Meta</small></div></div>
        <div class="tx-info"><div class="tx-accion"></div><div class="tx-ghf"></div><div class="tx-chips"></div></div>
      </div>`;
    const zona = raiz.querySelector('.tx-zona-tablero');
    const t = tablero(d.meta);
    zona.appendChild(t);
    const mini = tablero(d.meta);
    mini.classList.add('mini');
    mini.pintar(d.meta);
    raiz.querySelector('.tx-meta-mini').appendChild(mini);
    const accion = raiz.querySelector('.tx-accion');
    const ghf = raiz.querySelector('.tx-ghf');
    const chips = raiz.querySelector('.tx-chips');
    const usaG = d.evaluacion && d.evaluacion.includes('g');
    const valores = (g, h) => `<span>g = <b>${g}</b></span><span>h = <b>${h}</b></span><span>f = <b>${usaG ? g + h : h}</b></span>`;

    let control = null;
    const modo = (cual) => {
      if (control) { control.parar(); control.remove(); }
      raiz.querySelectorAll('.tx-pestanas button').forEach((b) => b.classList.toggle('activa', b.dataset.p === cual));
      chips.innerHTML = '';
      if (cual === 'sol') {
        control = reproductor(sol.length, (i) => {
          const p = sol[i];
          t.pintar(p.estado);
          accion.textContent = p.accion;
          ghf.innerHTML = valores(p.g, p.h);
        }, { etiqueta: 'Movimiento' });
      } else {
        const lista = exp.map((n, k) => {
          const c = el('span', 'tx-chip' + (n.en_solucion ? ' camino' : ''), String(k + 1));
          c.title = `Nodo ${k + 1}: g=${n.g}, h=${n.h}, f=${n.f}`;
          chips.appendChild(c);
          return c;
        });
        const nota = exp.length < (d.expandidos_total || 0) ? ` (se muestran los primeros ${exp.length})` : '';
        chips.insertAdjacentHTML('afterbegin', `<div class="tx-leyenda"><i class="camino"></i> en el camino solución <i></i> explorado y descartado${esc(nota)}</div>`);
        control = reproductor(exp.length, (i) => {
          const n = exp[i];
          t.pintar(n.estado);
          accion.innerHTML = `Expande el nodo <b>${i + 1}</b> ${n.en_solucion ? '✅ (está en la solución)' : '↩️ (no lleva a la solución)'}`;
          ghf.innerHTML = valores(n.g, n.h);
          lista.forEach((c, k) => { c.classList.toggle('visto', k <= i); c.classList.toggle('actual', k === i); });
        }, { etiqueta: 'Nodo', base: 1 });
      }
      raiz.appendChild(control);
      control.ir(0);
    };
    raiz.querySelector('.tx-pestanas').addEventListener('click', (e) => { const p = e.target.closest('button')?.dataset.p; if (p) modo(p); });
    modo('sol');
  }

  // ---------------------------------------------------------------- misioneros y caníbales
  function rio(raiz, d) {
    const pasos = d.pasos || [];
    raiz.innerHTML = `
      <div class="tx-titulo">⛵ ${esc(d.titulo)}</div>
      <div class="tx-resumen"><span>Nodos expandidos: <b>${esc(d.expandidos)}</b></span><span>Cruces: <b>${Math.max(0, pasos.length - 1)}</b></span>
        <span>Regla: donde hay caníbales, los misioneros no pueden ser menos</span></div>
      <div class="tx-rio"><div class="tx-orilla izq"></div><div class="tx-agua"><div class="tx-bote">🚣</div></div><div class="tx-orilla der"></div></div>
      <div class="tx-accion"></div>`;
    const izq = raiz.querySelector('.izq');
    const der = raiz.querySelector('.der');
    const bote = raiz.querySelector('.tx-bote');
    const accion = raiz.querySelector('.tx-accion');
    const personas = (m, c) => '<span class="tx-m" title="Misionero">M</span>'.repeat(m) + '<span class="tx-c" title="Caníbal">C</span>'.repeat(c);
    const control = reproductor(pasos.length, (i) => {
      const p = pasos[i];
      izq.innerHTML = personas(p.m, p.c);
      der.innerHTML = personas(d.total_m - p.m, d.total_c - p.c);
      bote.classList.toggle('derecha', p.bote === 'der');
      accion.textContent = p.accion;
    }, { etiqueta: 'Cruce' });
    raiz.appendChild(control);
    control.ir(0);
  }

  // ---------------------------------------------------------------- algoritmo genético
  function graficoAG(gens, hasta) {
    const W = 520, H = 200, ml = 40, mr = 12, mt = 12, mb = 28;
    const maxY = Math.max(...gens.map((g) => g.mejor)) * 1.1 || 1;
    const x = (i) => ml + (gens.length > 1 ? (i / (gens.length - 1)) * (W - ml - mr) : 0);
    const y = (v) => mt + (1 - v / maxY) * (H - mt - mb);
    const linea = (clave) => gens.slice(0, hasta + 1).map((g, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(g[clave]).toFixed(1)}`).join('');
    let ejes = '';
    for (let k = 0; k <= 4; k++) {
      const v = (maxY / 4) * k;
      ejes += `<line x1="${ml}" x2="${W - mr}" y1="${y(v)}" y2="${y(v)}" class="tx-rejilla"/><text x="${ml - 6}" y="${y(v) + 4}" text-anchor="end">${fmt(v, 1)}</text>`;
    }
    gens.forEach((g, i) => { if (i % Math.ceil(gens.length / 10) === 0) ejes += `<text x="${x(i)}" y="${H - 8}" text-anchor="middle">${g.g}</text>`; });
    const actual = gens[hasta];
    return `<svg viewBox="0 0 ${W} ${H}" class="tx-grafico" role="img" aria-label="Aptitud por generación">${ejes}
      <path d="${linea('promedio')}" class="tx-l-prom"/><path d="${linea('mejor')}" class="tx-l-mejor"/>
      <circle cx="${x(hasta)}" cy="${y(actual.mejor)}" r="4" class="tx-p-mejor"/><circle cx="${x(hasta)}" cy="${y(actual.promedio)}" r="4" class="tx-p-prom"/>
      <text x="${W - mr}" y="${H - 8}" text-anchor="end" class="tx-eje" dy="-12">generación →</text></svg>`;
  }

  function ag(raiz, d) {
    const gens = d.generaciones || [];
    const p = d.parametros || {};
    const colores = ['#6366f1', '#0ea5a4', '#f59e0b', '#ef4444', '#22c55e', '#a855f7', '#ec4899', '#14b8a6', '#eab308', '#3b82f6'];
    raiz.innerHTML = `
      <div class="tx-titulo">🧬 ${esc(d.titulo)}</div>
      <div class="tx-desc">${esc(d.descripcion)}</div>
      <div class="tx-resumen"><span>Población: <b>${esc(p.poblacion)}</b></span><span>P. cruce: <b>${esc(p.p_cruce)}</b></span>
        <span>P. mutación: <b>${esc(p.p_mutacion)}</b></span><span>Generaciones: <b>${gens.length - 1}</b></span></div>
      <div class="tx-leyenda"><i class="mejor"></i> mejor aptitud <i class="prom"></i> aptitud promedio</div>
      <div class="tx-zona-grafico"></div>
      <div class="tx-ag"><div class="tx-ruleta" title="Ruleta: probabilidad de selección de cada individuo"></div><table class="tx-poblacion"></table></div>`;
    const zona = raiz.querySelector('.tx-zona-grafico');
    const ruleta = raiz.querySelector('.tx-ruleta');
    const tabla = raiz.querySelector('.tx-poblacion');
    const control = reproductor(gens.length, (i) => {
      const g = gens[i];
      zona.innerHTML = graficoAG(gens, i);
      let acumulado = 0;
      const sectores = g.poblacion.map((ind, k) => {
        const desde = acumulado; acumulado += ind.p * 360;
        return `${colores[k % colores.length]} ${desde}deg ${acumulado}deg`;
      });
      ruleta.style.background = `conic-gradient(${sectores.join(',')})`;
      ruleta.innerHTML = `<span>Gen ${g.g}<br><small>mejor ${fmt(g.mejor)}<br>prom. ${fmt(g.promedio)}</small></span>`;
      const mejor = Math.max(...g.poblacion.map((x) => x.z));
      tabla.innerHTML = '<tr><th></th><th>Cromosoma</th><th>Aptitud Z</th><th>Prob. selección</th></tr>' + g.poblacion.map((ind, k) => `
        <tr class="${ind.z === mejor ? 'mejor' : ''}"><td><i style="background:${colores[k % colores.length]}"></i></td>
        <td class="tx-bits">${[...String(ind.c)].map((b) => `<b class="b${b}">${b}</b>`).join('')}</td>
        <td>${fmt(ind.z)}</td><td><div class="tx-barra"><span style="width:${(ind.p * 100).toFixed(1)}%"></span></div>${(ind.p * 100).toFixed(1)}%</td></tr>`).join('');
    }, { etiqueta: 'Generación' });
    raiz.appendChild(control);
    control.ir(0);
  }

  // ---------------------------------------------------------------- panel de transparencia del RAG
  function rag(raiz, d) {
    const fr = d.fragmentos || [];
    const maxBm25 = Math.max(0.0001, ...fr.map((f) => f.bm25?.puntaje || 0));
    const maxRrf = Math.max(0.0001, ...fr.map((f) => f.rrf || 0));
    const barra = (clase, etiqueta, valor, max, puesto) => valor === undefined || valor === null
      ? `<div class="tx-punt"><span>${etiqueta}</span><div class="tx-barra vacia"></div><em>no lo encontró</em></div>`
      : `<div class="tx-punt"><span>${etiqueta}</span><div class="tx-barra ${clase}"><span style="width:${Math.max(3, Math.min(100, (valor / max) * 100)).toFixed(0)}%"></span></div><em>${fmt(valor, 3)}${puesto ? ` · #${puesto}` : ''}</em></div>`;
    const items = fr.map((f) => `
      <li><div class="tx-frag-cab"><b>#${f.posicion}</b> ${esc(f.unidad)} · diapositiva ${esc(f.diapositiva)}${f.archivo ? `<small>${esc(f.archivo)}</small>` : ''}</div>
        ${barra('bm25', 'BM25', f.bm25?.puntaje, maxBm25, f.bm25?.puesto)}
        ${barra('vector', 'Vectorial', f.vector?.puntaje, 1, f.vector?.puesto)}
        ${barra('rrf', 'RRF final', f.rrf, maxRrf)}
        <details><summary>Ver texto recuperado</summary><blockquote>${esc(f.extracto)}</blockquote></details></li>`).join('');
    raiz.innerHTML = `
      <details class="tx-rag"><summary>🔎 ¿Cómo encontré esta respuesta? <small>${fr.length} fragmentos recuperados</small></summary>
        <p class="tx-desc">${esc(d.metodo)}. <b>BM25</b> premia las palabras exactas de tu pregunta; la búsqueda <b>vectorial</b> compara el significado;
        <b>RRF</b> fusiona ambos rankings (1 / (60 + puesto)). Estos fragmentos son el contexto que recibió el LLM.</p>
        ${Object.keys(d.correcciones || {}).length ? `<p class="tx-correccion">✏️ Corregí la búsqueda: ${Object.entries(d.correcciones).map(([a, b]) => `«${esc(a)}» → «${esc(b)}»`).join(', ')}</p>` : ''}
        <ol>${items}</ol></details>`;
    raiz.querySelector('details').addEventListener('toggle', () => bajarScroll(raiz));
  }

  // ---------------------------------------------------------------- comparar con / sin RAG
  function comparar(raiz, d) {
    const sin = d.sin_rag || {};
    const con = d.con_rag || {};
    const fuentes = (con.fuentes || []).map((f) => `<span class="tx-fuente" title="${esc(f.extracto)}">📎 ${esc(f.unidad)}, diap. ${esc(f.diapositiva)}</span>`).join('');
    const cuerpoCon = con.texto
      ? md(con.texto)
      : '<p class="tx-nodisp">El LLM no está disponible ahora. Fragmentos que recibiría como contexto:</p>' +
        (con.fuentes || []).map((f) => `<blockquote>${esc(f.extracto)}</blockquote>`).join('');
    raiz.innerHTML = `
      <div class="tx-titulo">⚖️ Comparación: «${esc(d.pregunta)}»</div>
      <div class="tx-comparar">
        <section class="tx-col sin"><header>🧠 LLM solo <small>sin RAG${sin.modelo ? ' · ' + esc(sin.modelo) : ''}</small></header>
          <div class="tx-cuerpo">${sin.texto ? md(sin.texto) : '<p class="tx-nodisp">El LLM no está disponible en este momento.</p>'}</div>
          <footer>Responde solo con lo que aprendió en su entrenamiento: puede inventar o salirse del enfoque del curso.</footer></section>
        <section class="tx-col con"><header>📚 Tutor IA <small>con RAG${con.modelo ? ' · ' + esc(con.modelo) : ''}</small></header>
          <div class="tx-cuerpo">${cuerpoCon}</div>
          <div class="tx-fuentes">${fuentes}</div>
          <footer>Primero busca en las diapositivas y responde con ese contexto: es verificable y cita la fuente.</footer></section>
      </div>`;
  }

  // ---------------------------------------------------------------- hidratación
  const RENDERERS = { puzzle, rio, ag, rag, comparar };

  function hidratar(nodo) {
    if (nodo.dataset.listo) return;
    nodo.dataset.listo = '1';
    const render = RENDERERS[nodo.dataset.tipo];
    if (!render) return;
    let datos;
    try { datos = JSON.parse(nodo.dataset.datos || '{}'); } catch (e) { console.warn('[extras] JSON inválido', e); return; }
    const respaldo = nodo.innerHTML;
    try {
      nodo.classList.add('tx', 'tx-tipo-' + nodo.dataset.tipo);
      nodo.closest('.msg, .burbuja, .mensaje')?.classList.add('tx-ancho');
      render(nodo, datos);
      requestAnimationFrame(() => bajarScroll(nodo));
    } catch (e) {
      console.error('[extras] Error al dibujar', nodo.dataset.tipo, e);
      nodo.innerHTML = respaldo;
    }
  }

  function revisar(raiz) {
    if (raiz.nodeType !== 1) return;
    if (raiz.matches('.tutor-extra')) hidratar(raiz);
    raiz.querySelectorAll('.tutor-extra:not([data-listo])').forEach(hidratar);
  }

  new MutationObserver((cambios) => cambios.forEach((c) => c.addedNodes.forEach(revisar)))
    .observe(document.documentElement, { childList: true, subtree: true });

  // ---------------------------------------------------------------- botón QR (sustentación)
  function urlPublica() {
    const meta = document.querySelector('meta[name="tutor-qr-url"]')?.content;
    return meta || (location.origin + location.pathname.replace(/index\.html$/, ''));
  }

  function dibujarQR(canvas, texto, lado = 320) {
    const qr = window.qrcode(0, 'M');
    qr.addData(texto);
    qr.make();
    const n = qr.getModuleCount();
    const margen = 4;
    const celda = Math.floor(lado / (n + margen * 2));
    canvas.width = canvas.height = celda * (n + margen * 2);
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#fff';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = '#111';
    for (let f = 0; f < n; f++) for (let c = 0; c < n; c++) if (qr.isDark(f, c)) ctx.fillRect((c + margen) * celda, (f + margen) * celda, celda, celda);
  }

  function botonQR() {
    if (!window.qrcode || document.querySelector('.tx-qr-boton')) return;
    const boton = el('button', 'tx-qr-boton', '📱 QR');
    boton.type = 'button';
    boton.title = 'Mostrar código QR para abrir el tutor en el celular';
    const modal = el('div', 'tx-qr-modal');
    modal.hidden = true;
    modal.innerHTML = `<div class="tx-qr-caja" role="dialog" aria-modal="true" aria-label="Código QR">
        <button type="button" class="tx-qr-cerrar" aria-label="Cerrar">✕</button>
        <h3>Prueba el Tutor IA desde tu celular</h3><canvas></canvas><p class="tx-qr-url"></p>
        <a class="tx-qr-descargar" download="tutor-ia-qr.png">Descargar PNG</a></div>`;
    const canvas = modal.querySelector('canvas');
    boton.addEventListener('click', () => {
      const url = urlPublica();
      dibujarQR(canvas, url);
      modal.querySelector('.tx-qr-url').textContent = url;
      modal.querySelector('.tx-qr-descargar').href = canvas.toDataURL('image/png');
      modal.hidden = false;
    });
    modal.addEventListener('click', (e) => { if (e.target === modal || e.target.closest('.tx-qr-cerrar')) modal.hidden = true; });
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape') modal.hidden = true; });
    document.body.append(boton, modal);
  }

  const iniciar = () => { revisar(document.body); botonQR(); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', iniciar);
  else iniciar();
})();
