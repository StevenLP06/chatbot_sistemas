// Cliente web del Tutor IA: habla con el agente BAF por WebSocket.
(() => {
  'use strict';

  // Dirección del agente: mismo servidor que la página, o ?ws=wss://... para apuntar a otro.
  const parametros = new URLSearchParams(location.search);
  const protocolo = location.protocol === 'https:' ? 'wss' : 'ws';
  const DIRECCION_WS = parametros.get('ws') || `${protocolo}://${location.host}/ws`;

  const mensajes = document.getElementById('mensajes');
  const formulario = document.getElementById('formulario');
  const entrada = document.getElementById('texto');
  const botonEnviar = document.getElementById('enviar');
  const escribiendo = document.getElementById('escribiendo');
  const estado = document.getElementById('estado');

  // Cada pestaña conserva su sesión mientras esté abierta
  let idSesion = sessionStorage.getItem('tutor-ia-sesion');
  if (!idSesion) {
    idSesion = (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random());
    sessionStorage.setItem('tutor-ia-sesion', idSesion);
  }

  let ws = null;
  let reintentos = 0;
  let temporizadorEscribiendo = null;

  // ---------- Utilidades ----------
  const markdown = (texto) => DOMPurify.sanitize(marked.parse(String(texto ?? ''), { breaks: true }));

  function bajar() { mensajes.scrollTop = mensajes.scrollHeight; }

  function mostrarEscribiendo(visible) {
    escribiendo.hidden = !visible;
    clearTimeout(temporizadorEscribiendo);
    if (visible) temporizadorEscribiendo = setTimeout(() => (escribiendo.hidden = true), 60000);
    bajar();
  }

  function ponerEstado(clase, texto) {
    estado.className = 'estado ' + clase;
    estado.querySelector('span').textContent = texto;
    const activo = clase === 'conectado';
    entrada.disabled = !activo;
    botonEnviar.disabled = !activo;
  }

  function agregarBurbuja(quien, html) {
    const div = document.createElement('div');
    div.className = `msg ${quien}`;
    div.innerHTML = html;
    mensajes.appendChild(div);
    bajar();
    return div;
  }

  // ---------- Tipos de respuesta del agente ----------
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
    Object.keys(datos).filter((k) => k !== 'label').sort((a, b) => a - b).forEach((k) => {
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
        return `<li><strong>${unidad}</strong>, diapositiva ${Number(d.metadata?.diapositiva) || '?'}` +
               `<div class="extracto">${DOMPurify.sanitize(texto)}…</div></li>`;
      });
      html += `<details class="fuentes"><summary>📎 Fuentes en las diapositivas (${items.length})</summary><ol>${items.join('')}</ol></details>`;
    }
    agregarBurbuja('agente', html);
  }

  function recibir(evento) {
    let carga;
    try { carga = JSON.parse(evento.data); } catch { return; }
    const { action, message } = carga;
    mostrarEscribiendo(false);
    switch (action) {
      case 'agent_reply_str': agregarBurbuja('agente', markdown(message)); break;
      case 'agent_reply_markdown': agregarBurbuja('agente', markdown(message)); break;
      case 'agent_reply_html': agregarBurbuja('agente', DOMPurify.sanitize(message)); break;
      case 'agent_reply_options': mostrarOpciones(message); break;
      case 'agent_reply_rag': mostrarRag(message); break;
      default: console.debug('Mensaje no mostrado:', carga);
    }
  }

  // ---------- Conexión ----------
  function conectar() {
    ponerEstado('', 'Conectando…');
    const url = `${DIRECCION_WS}${DIRECCION_WS.includes('?') ? '&' : '?'}session_id=${encodeURIComponent(idSesion)}`;
    ws = new WebSocket(url);
    ws.addEventListener('open', () => { reintentos = 0; ponerEstado('conectado', 'En línea'); if (innerWidth > 900) entrada.focus(); });
    ws.addEventListener('message', recibir);
    ws.addEventListener('close', () => {
      ponerEstado('desconectado', 'Desconectado, reintentando…');
      mostrarEscribiendo(false);
      reintentos += 1;
      setTimeout(conectar, Math.min(10000, 1000 * reintentos));
    });
  }

  function enviar(texto) {
    texto = String(texto || '').trim();
    if (!texto || !ws || ws.readyState !== WebSocket.OPEN) return;
    agregarBurbuja('usuario', DOMPurify.sanitize(texto).replace(/\n/g, '<br>'));
    ws.send(JSON.stringify({ action: 'user_message', message: texto }));
    mostrarEscribiendo(true);
  }

  formulario.addEventListener('submit', (e) => {
    e.preventDefault();
    enviar(entrada.value);
    entrada.value = '';
  });

  document.querySelectorAll('[data-enviar]').forEach((boton) => {
    boton.addEventListener('click', () => enviar(boton.dataset.enviar));
  });

  document.getElementById('reiniciar').addEventListener('click', () => {
    sessionStorage.removeItem('tutor-ia-sesion');
    location.reload();
  });

  conectar();
})();
