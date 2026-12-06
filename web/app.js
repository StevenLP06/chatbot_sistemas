// Cliente web del Tutor IA: habla con el agente BAF por WebSocket.
// La capa visual usa Motion para las animaciones y degrada con elegancia si no está.
(() => {
  'use strict';

  // ---------- Configuración ----------
  const parametros = new URLSearchParams(location.search);
  const protocolo = location.protocol === 'https:' ? 'wss' : 'ws';
  const DIRECCION_WS = parametros.get('ws') || `${protocolo}://${location.host}/ws`;
  const inicioArranque = performance.now();

  const MotionAPI = window.Motion;
  const prefiereQuieto = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const sinMotion = !MotionAPI || prefiereQuieto;
  const curva = [0.22, 1, 0.36, 1];

  // ---------- Elementos ----------
  const mensajes = document.getElementById('mensajes');
  const formulario = document.getElementById('formulario');
  const entrada = document.getElementById('texto');
  const botonEnviar = document.getElementById('enviar');
  const escribiendo = document.getElementById('escribiendo');
  const estado = document.getElementById('estado');
  const chat = document.getElementById('chat');
  const esqueleto = document.getElementById('chat-esqueleto');
  const vacio = document.getElementById('chat-vacio');
  const botonBajar = document.getElementById('bajar-chat');
  const cargador = document.getElementById('cargador');
  const temaBoton = document.getElementById('tema');
  const botonReiniciar = document.getElementById('reiniciar');
  const aviso = document.getElementById('aviso');

  // Cada pestaña conserva su sesión mientras esté abierta
  let idSesion = sessionStorage.getItem('tutor-ia-sesion');
  if (!idSesion) {
    idSesion = (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random());
    sessionStorage.setItem('tutor-ia-sesion', idSesion);
  }

  let ws = null;
  let reintentos = 0;
  let temporizadorEscribiendo = null;
  let temporizadorVacio = null;
  let temporizadorAviso = null;
  let huboMensajes = false;
  let alFinal = true;
  let interfazRevelada = false;

  // ---------- Animación ----------
  function animar(elementos, fotogramas, opciones = {}) {
    if (sinMotion || !elementos) return null;
    const base = opciones.type === 'spring' ? {} : { duration: 0.55, easing: curva };
    try {
      return MotionAPI.animate(elementos, fotogramas, { ...base, ...opciones });
    } catch (error) {
      return null;
    }
  }

  function animarEntrada(elemento, quien) {
    if (!elemento || sinMotion) return;
    MotionAPI.animate(elemento, {
      opacity: [0, 1],
      y: [quien === 'usuario' ? 10 : 14, 0],
      scale: [0.985, 1],
    }, { type: 'spring', stiffness: 380, damping: 30 });
  }

  function limpiarTransformacion(elementos) {
    if (!elementos) return;
    const lista = typeof elementos === 'string'
      ? document.querySelectorAll(elementos)
      : elementos instanceof Element ? [elementos] : elementos;
    Array.from(lista).forEach((el) => {
      if (el && el.style) {
        el.style.transform = '';
        el.style.willChange = '';
      }
    });
  }

  function alTerminar(animacion, callback, respaldo = 1400) {
    if (animacion && animacion.finished && typeof animacion.finished.then === 'function') {
      animacion.finished.then(callback).catch(callback);
    } else {
      setTimeout(callback, respaldo);
    }
  }

  // ---------- Utilidades ----------
  const markdown = (texto) => {
    const crudo = String(texto ?? '');
    try {
      return DOMPurify.sanitize(marked.parse(crudo, { breaks: true }));
    } catch (error) {
      return DOMPurify ? DOMPurify.sanitize(crudo) : crudo;
    }
  };

  function bajar(forzar = false) {
    // alFinal se actualiza con el scroll del usuario: si se alejó, no lo arrastramos.
    if (!forzar && !alFinal) return;
    requestAnimationFrame(() => {
      mensajes.scrollTop = mensajes.scrollHeight;
      alFinal = true;
      if (botonBajar) botonBajar.hidden = true;
    });
  }

  function mostrarEscribiendo(visible) {
    escribiendo.hidden = !visible;
    clearTimeout(temporizadorEscribiendo);
    if (visible) {
      animar(escribiendo, { opacity: [0, 1], y: [8, 0], scale: [0.96, 1] }, {
        type: 'spring', stiffness: 420, damping: 28,
      });
      temporizadorEscribiendo = setTimeout(() => { escribiendo.hidden = true; }, 120000);
      bajar();
    }
  }

  function ponerEstado(clase, texto) {
    estado.className = 'estado ' + clase;
    const etiqueta = estado.querySelector('span');
    if (etiqueta) etiqueta.textContent = texto;
    if (chat) {
      chat.dataset.estado = clase === 'conectado'
        ? 'conectado'
        : clase === 'desconectado' ? 'desconectado' : 'conectando';
    }
    const activo = clase === 'conectado';
    entrada.disabled = !activo;
    botonEnviar.disabled = !activo;
    document.querySelectorAll('[data-enviar]').forEach((boton) => {
      boton.setAttribute('aria-disabled', activo ? 'false' : 'true');
    });
  }

  function avisar(texto) {
    if (!aviso) return;
    aviso.textContent = texto;
    aviso.hidden = false;
    animar(aviso, { opacity: [0, 1], y: [-10, 0], scale: [0.96, 1] }, {
      type: 'spring', stiffness: 400, damping: 26,
    });
    clearTimeout(temporizadorAviso);
    temporizadorAviso = setTimeout(() => { aviso.hidden = true; }, 2800);
  }

  function ocultarEsqueleto() {
    clearTimeout(temporizadorVacio);
    if (!esqueleto || esqueleto.hidden) return;
    if (sinMotion) {
      esqueleto.hidden = true;
      return;
    }
    MotionAPI.animate(esqueleto, { opacity: [1, 0], y: [0, -6] }, { duration: 0.25 }).finished
      .then(() => { esqueleto.hidden = true; })
      .catch(() => { esqueleto.hidden = true; });
  }

  function mostrarVacio() {
    if (!vacio || huboMensajes || !vacio.hidden) return;
    vacio.hidden = false;
    animar(vacio, { opacity: [0, 1], scale: [0.96, 1] }, {
      type: 'spring', stiffness: 300, damping: 26,
    });
  }

  // ---------- Tipos de respuesta del agente ----------
  function agregarBurbuja(quien, html) {
    const div = document.createElement('div');
    div.className = `msg ${quien}`;
    div.innerHTML = html;
    mensajes.appendChild(div);
    animarEntrada(div, quien);
    bajar();
    return div;
  }

  function mostrarOpciones(mensaje) {
    const datos = typeof mensaje === 'string' ? JSON.parse(mensaje) : mensaje;
    const grupo = document.createElement('div');
    grupo.className = 'opciones';
    if (datos.label) {
      const etiqueta = document.createElement('span');
      etiqueta.className = 'etiqueta-op';
      etiqueta.textContent = datos.label;
      grupo.appendChild(etiqueta);
    }
    const claves = Object.keys(datos).filter((k) => k !== 'label').sort((a, b) => a - b);
    claves.forEach((k) => {
      const boton = document.createElement('button');
      boton.type = 'button';
      boton.textContent = datos[k];
      boton.addEventListener('click', () => {
        grupo.querySelectorAll('button').forEach((b) => (b.disabled = true));
        boton.classList.add('elegida');
        enviar(datos[k]);
      });
      grupo.appendChild(boton);
    });
    mensajes.appendChild(grupo);
    // Se anima el grupo completo para no tocar el transform de cada botón
    // (así el hover y los estados :disabled siguen funcionando).
    animar(grupo, { opacity: [0, 1], y: [10, 0], scale: [0.985, 1] }, {
      type: 'spring', stiffness: 380, damping: 28,
    });
    bajar();
  }

  function mostrarRag(mensaje) {
    const datos = typeof mensaje === 'string' ? JSON.parse(mensaje) : mensaje;
    let html = markdown(datos.answer);
    const docs = datos.docs || [];
    if (docs.length) {
      const vistos = new Set();
      const items = docs.filter((d) => {
        const clave = `${d.metadata?.unidad}-${d.metadata?.diapositiva}`;
        if (vistos.has(clave)) return false;
        vistos.add(clave);
        return true;
      }).map((d) => {
        const texto = String(d.content || '').split('\n').slice(1).join(' ').slice(0, 220);
        const unidad = DOMPurify.sanitize(d.metadata?.unidad || 'Diapositivas');
        const diapositiva = Number(d.metadata?.diapositiva) || '?';
        return `<li><strong>${unidad}</strong>, diapositiva ${diapositiva}` +
               `<div class="extracto">${DOMPurify.sanitize(texto)}…</div></li>`;
      });
      html += `<details class="fuentes"><summary>📎 Fuentes en las diapositivas (${items.length})</summary><ol>${items.join('')}</ol></details>`;
    }
    agregarBurbuja('agente', html);
  }

  function recibir(evento) {
    let carga;
    try { carga = JSON.parse(evento.data); } catch { return; }

    huboMensajes = true;
    ocultarEsqueleto();
    if (vacio) vacio.hidden = true;
    mostrarEscribiendo(false);

    const { action, message } = carga;
    switch (action) {
      case 'agent_reply_str':
      case 'agent_reply_markdown':
        agregarBurbuja('agente', markdown(message));
        break;
      case 'agent_reply_html':
        agregarBurbuja('agente', DOMPurify.sanitize(message));
        break;
      case 'agent_reply_options':
        mostrarOpciones(message);
        break;
      case 'agent_reply_rag':
        mostrarRag(message);
        break;
      default:
        console.debug('Mensaje no mostrado:', carga);
    }
  }

  // ---------- Conexión ----------
  function conectar() {
    ponerEstado('', 'Conectando…');
    const url = `${DIRECCION_WS}${DIRECCION_WS.includes('?') ? '&' : '?'}session_id=${encodeURIComponent(idSesion)}`;

    try {
      ws = new WebSocket(url);
    } catch (error) {
      ponerEstado('desconectado', 'Sin conexión, reintentando…');
      reintentos += 1;
      setTimeout(conectar, Math.min(10000, 1000 * reintentos));
      return;
    }

    ws.addEventListener('open', () => {
      reintentos = 0;
      ponerEstado('conectado', 'En línea');
      if (window.innerWidth > 1040 && window.matchMedia('(pointer: fine)').matches) entrada.focus();

      clearTimeout(temporizadorVacio);
      temporizadorVacio = setTimeout(() => {
        if (!huboMensajes) {
          ocultarEsqueleto();
          mostrarVacio();
        }
      }, 1500);
    });

    ws.addEventListener('message', recibir);

    ws.addEventListener('close', () => {
      ponerEstado('desconectado', 'Reconectando…');
      mostrarEscribiendo(false);
      if (!huboMensajes) {
        const linea = esqueleto && esqueleto.querySelector('.esq-estado');
        if (linea) linea.innerHTML = '<span class="esq-spinner"></span> Sin conexión. Reintentando…';
      }
      reintentos += 1;
      setTimeout(conectar, Math.min(10000, 1000 * reintentos));
    });

    ws.addEventListener('error', () => {
      // El evento close se encarga del reintento.
    });
  }

  function enviar(texto) {
    texto = String(texto || '').trim();
    if (!texto) return false;
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      avisar('Aún conectando con el tutor…');
      return false;
    }
    agregarBurbuja('usuario', DOMPurify.sanitize(texto).replace(/\n/g, '<br>'));
    ws.send(JSON.stringify({ action: 'user_message', message: texto }));
    mostrarEscribiendo(true);
    bajar(true);
    return true;
  }

  // ---------- Eventos ----------
  formulario.addEventListener('submit', (e) => {
    e.preventDefault();
    if (enviar(entrada.value)) entrada.value = '';
    if (!entrada.disabled) entrada.focus();
  });

  document.querySelectorAll('[data-enviar]').forEach((boton) => {
    boton.addEventListener('click', () => {
      const enviado = enviar(boton.dataset.enviar);
      if (enviado && window.matchMedia('(max-width: 1040px)').matches) {
        chat.scrollIntoView({ behavior: prefiereQuieto ? 'auto' : 'smooth', block: 'start' });
      }
    });
  });

  botonReiniciar.addEventListener('click', () => {
    sessionStorage.removeItem('tutor-ia-sesion');
    const icono = botonReiniciar.querySelector('svg');
    if (sinMotion) {
      location.reload();
      return;
    }
    MotionAPI.animate(icono, { rotate: [0, 360] }, { duration: 0.5, easing: 'ease-in-out' });
    setTimeout(() => location.reload(), 340);
  });

  mensajes.addEventListener('scroll', () => {
    const distancia = mensajes.scrollHeight - mensajes.scrollTop - mensajes.clientHeight;
    alFinal = distancia < 110;
    if (botonBajar) botonBajar.hidden = alFinal;
  }, { passive: true });

  if (botonBajar) {
    botonBajar.addEventListener('click', () => {
      bajar(true);
      botonBajar.hidden = true;
    });
  }

  // ---------- Tema claro / oscuro ----------
  function temaActual() {
    return document.documentElement.dataset.tema === 'light' ? 'light' : 'dark';
  }

  function actualizarBotonTema() {
    const claro = temaActual() === 'light';
    const etiqueta = claro ? 'Activar tema oscuro' : 'Activar tema claro';
    temaBoton.setAttribute('aria-label', etiqueta);
    temaBoton.title = etiqueta;
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', claro ? '#f2f3fb' : '#06070f');
  }

  temaBoton.addEventListener('click', () => {
    const nuevo = temaActual() === 'light' ? 'dark' : 'light';
    document.documentElement.dataset.tema = nuevo;
    try { localStorage.setItem('tutor-ia-tema', nuevo); } catch (error) { /* modo privado */ }
    actualizarBotonTema();
    const animacionTema = animar(temaBoton, { scale: [0.8, 1] }, { type: 'spring', stiffness: 500, damping: 16 });
    if (!sinMotion) {
      alTerminar(animacionTema, () => limpiarTransformacion(temaBoton), 600);
    }
  });

  actualizarBotonTema();

  // Sigue el tema del sistema solo si el usuario no eligió uno.
  const consultaSistema = window.matchMedia('(prefers-color-scheme: light)');
  consultaSistema.addEventListener?.('change', (e) => {
    let guardado = null;
    try { guardado = localStorage.getItem('tutor-ia-tema'); } catch (error) { /* nada */ }
    if (!guardado) {
      document.documentElement.dataset.tema = e.matches ? 'light' : 'dark';
      actualizarBotonTema();
    }
  });

  // ---------- Cursor personalizado ----------
  const cursor = document.getElementById('cursor');
  const punteroFino = window.matchMedia('(pointer: fine)').matches;

  if (cursor && punteroFino) {
    const raiz = document.documentElement;
    raiz.classList.add('cursor-personalizado');

    const INTERACTIVO = 'a, button, input, textarea, select, summary, label, [role="button"], [contenteditable="true"]';
    const factorHalo = prefiereQuieto ? 1 : 0.18;

    let destinoX = -100;
    let destinoY = -100;
    let haloX = -100;
    let haloY = -100;
    let frameHalo = null;

    function animarHalo() {
      frameHalo = null;
      haloX += (destinoX - haloX) * factorHalo;
      haloY += (destinoY - haloY) * factorHalo;
      cursor.style.setProperty('--halo-x', `${haloX.toFixed(2)}px`);
      cursor.style.setProperty('--halo-y', `${haloY.toFixed(2)}px`);
      if (Math.abs(destinoX - haloX) > 0.2 || Math.abs(destinoY - haloY) > 0.2) {
        frameHalo = requestAnimationFrame(animarHalo);
      }
    }

    function alMoverPuntero(evento) {
      destinoX = evento.clientX;
      destinoY = evento.clientY;
      cursor.style.setProperty('--x', `${destinoX}px`);
      cursor.style.setProperty('--y', `${destinoY}px`);

      if (!cursor.classList.contains('visible')) {
        haloX = destinoX;
        haloY = destinoY;
        cursor.style.setProperty('--halo-x', `${haloX}px`);
        cursor.style.setProperty('--halo-y', `${haloY}px`);
        cursor.classList.add('visible');
      }
      if (!frameHalo) frameHalo = requestAnimationFrame(animarHalo);
    }

    window.addEventListener('pointermove', alMoverPuntero, { passive: true });

    document.addEventListener('pointerover', (evento) => {
      const objetivo = evento.target instanceof Element ? evento.target : null;
      cursor.classList.toggle('sobre', !!(objetivo && objetivo.closest(INTERACTIVO)));
    }, { passive: true });

    window.addEventListener('pointerdown', () => cursor.classList.add('presionado'), { passive: true });
    window.addEventListener('pointerup', () => cursor.classList.remove('presionado'), { passive: true });
    window.addEventListener('pointercancel', () => cursor.classList.remove('presionado'), { passive: true });

    const ocultarCursor = () => cursor.classList.remove('visible');
    document.addEventListener('mouseleave', ocultarCursor);
    window.addEventListener('blur', ocultarCursor);

    // Si el dispositivo deja de tener puntero fino, se recupera el cursor nativo.
    const consultaPuntero = window.matchMedia('(pointer: fine)');
    consultaPuntero.addEventListener?.('change', (evento) => {
      if (!evento.matches) {
        raiz.classList.remove('cursor-personalizado');
        cursor.classList.remove('visible', 'sobre', 'presionado');
      }
    });
  }

  // ---------- Luz que sigue al cursor ----------
  if (window.matchMedia('(pointer: fine)').matches && !prefiereQuieto) {
    let pendiente = false;
    let x = window.innerWidth * 0.5;
    let y = window.innerHeight * 0.18;
    window.addEventListener('pointermove', (e) => {
      x = e.clientX;
      y = e.clientY;
      if (pendiente) return;
      pendiente = true;
      requestAnimationFrame(() => {
        document.documentElement.style.setProperty('--mx', `${x}px`);
        document.documentElement.style.setProperty('--my', `${y}px`);
        pendiente = false;
      });
    }, { passive: true });
  }

  // ---------- Tilt 3D + spotlight en las tarjetas ----------
  if (window.matchMedia('(hover: hover) and (pointer: fine)').matches && !prefiereQuieto) {
    document.querySelectorAll('.modo').forEach((tarjeta) => {
      // Motion puede dejar un transform inline al terminar el stagger; se limpia al entrar
      // para que el tilt y el lift del hover siempre se apliquen.
      tarjeta.addEventListener('pointerenter', () => limpiarTransformacion(tarjeta));

      tarjeta.addEventListener('pointermove', (e) => {
        const caja = tarjeta.getBoundingClientRect();
        const px = Math.min(1, Math.max(0, (e.clientX - caja.left) / caja.width));
        const py = Math.min(1, Math.max(0, (e.clientY - caja.top) / caja.height));
        tarjeta.style.setProperty('--cx', `${(px * 100).toFixed(1)}%`);
        tarjeta.style.setProperty('--cy', `${(py * 100).toFixed(1)}%`);
        tarjeta.style.setProperty('--rx', `${((0.5 - py) * 7).toFixed(2)}deg`);
        tarjeta.style.setProperty('--ry', `${((px - 0.5) * 7).toFixed(2)}deg`);
      }, { passive: true });

      tarjeta.addEventListener('pointerleave', () => {
        tarjeta.style.setProperty('--rx', '0deg');
        tarjeta.style.setProperty('--ry', '0deg');
      });
    });
  }

  // ---------- Revelado inicial y esqueleto ----------
  function revelarInterfaz() {
    if (interfazRevelada) return;
    interfazRevelada = true;
    document.documentElement.classList.add('cargado');
    setTimeout(() => { if (cargador) cargador.remove(); }, 800);

    if (sinMotion) return;
    MotionAPI.animate('.barra-cristal', { opacity: [0, 1], y: [-16, 0] }, {
      duration: 0.7, easing: curva,
    });
    MotionAPI.animate('.presentacion .revelar', { opacity: [0, 1], y: [20, 0] }, {
      duration: 0.68, delay: MotionAPI.stagger(0.07), easing: curva,
    });
    MotionAPI.animate('.presentacion h1 .linea', {
      opacity: [0, 1],
      y: [22, 0],
      filter: ['blur(9px)', 'blur(0px)'],
    }, {
      duration: 0.7, delay: MotionAPI.stagger(0.09), easing: curva,
    });
    const animacionTarjetas = MotionAPI.animate('.modos .modo', { opacity: [0, 1], y: [24, 0], scale: [0.97, 1] }, {
      duration: 0.6, delay: MotionAPI.stagger(0.08), easing: curva,
    });
    const limpiarTarjetas = () => limpiarTransformacion('.modos .modo');
    // Se limpia al terminar y de nuevo un instante después: Motion escribe el
    // transform final de la última tarjeta justo tras resolver `finished`.
    alTerminar(animacionTarjetas, () => {
      limpiarTarjetas();
      setTimeout(limpiarTarjetas, 400);
    }, 1500);
    MotionAPI.animate('.chat', { opacity: [0, 1], y: [30, 0], scale: [0.985, 1] }, {
      duration: 0.85, delay: 0.12, easing: curva,
    });
  }

  function programarRevelado() {
    const espera = Math.max(0, 520 - (performance.now() - inicioArranque));
    setTimeout(revelarInterfaz, espera);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', programarRevelado, { once: true });
  } else {
    programarRevelado();
  }

  // ---------- Arranque ----------
  conectar();
})();
