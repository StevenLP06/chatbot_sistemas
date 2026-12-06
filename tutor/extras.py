"""Funciones extra del Tutor IA: visualización del laboratorio, panel de transparencia del RAG
y modo "Comparar" (respuesta del LLM solo vs. respuesta del tutor con RAG).

El backend envía un mensaje HTML con esta forma:

    <div class="tutor-extra" data-tipo="rag|puzzle|rio|ag|comparar" data-datos='{...json...}'>
        contenido de respaldo (se ve si extras.js no está cargado)
    </div>

y web/extras.js lo convierte en la versión interactiva. Así la interfaz web solo necesita
cargar extras.js y extras.css; no hay que tocar app.js.

Importante: este archivo define bodies de estados de BAF, por eso NO usa
`from __future__ import annotations` (BAF revisa las anotaciones de los bodies).
"""

import html
import json
import logging
import re
import threading
import uuid
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

from baf.core.session import Session

logger = logging.getLogger('tutor_ia.extras')

PROMPT_SIN_RAG = (
    "Responde en español, de forma clara y en máximo 6 frases, la siguiente pregunta de un estudiante "
    "de la asignatura Sistemas Inteligentes. No tienes material de apoyo: responde solo con lo que sabes.\n\n"
    "Pregunta: {pregunta}"
)

# Palabras que solo sirven para activar el modo y no forman parte de la pregunta
_PALABRAS_DISPARADOR = r'(modo\s+)?compar(ar|a|acion|ación|e|emos)(\s+respuestas?)?(\s+(con\s+y\s+)?sin\s+rag)?'


# ======================================================================================
# Utilidades HTML
# ======================================================================================
# Últimos datos enviados, para que web/extras.js los pida por HTTP (GET /extras/<id>.json) si la interfaz
# eliminó el atributo data-datos al sanear el HTML. Así la visualización no depende de cómo app.js pinta el HTML.
_DATOS: 'OrderedDict[str, dict]' = OrderedDict()
_CERROJO = threading.Lock()
_MAXIMO_GUARDADOS = 300


def obtener_datos(identificador: str):
    with _CERROJO:
        return _DATOS.get(identificador)


def html_extra(tipo: str, datos: dict, respaldo: str = '') -> str:
    """Construye el bloque que web/extras.js convierte en componente interactivo.

    Lleva tres pistas, por si la interfaz sanea el HTML: la clase y los atributos data-*, y además una marca
    de texto ⟦tx:tipo:id⟧ con la que extras.js lo encuentra y pide los datos al servidor.
    """
    identificador = uuid.uuid4().hex[:12]
    with _CERROJO:
        _DATOS[identificador] = {'tipo': tipo, 'datos': datos}
        while len(_DATOS) > _MAXIMO_GUARDADOS:
            _DATOS.popitem(last=False)
    texto_json = json.dumps(datos, ensure_ascii=False, separators=(',', ':'))
    marca = f'<p class="tx-marca">⏳ Cargando visualización… <small>⟦tx:{html.escape(tipo)}:{identificador}⟧</small></p>'
    return (f'<div class="tutor-extra" data-tipo="{html.escape(tipo)}" data-id="{identificador}" '
            f'data-datos="{html.escape(texto_json, quote=True)}">{marca}{respaldo}</div>')


def _limpiar(texto: str, maximo: int = 420) -> str:
    """Quita el prefijo "[unidad, diapositiva N]" y los saltos de línea de un fragmento."""
    cuerpo = texto.split('\n', 1)[-1] if texto.startswith('[') else texto
    cuerpo = ' '.join(cuerpo.split())
    return cuerpo if len(cuerpo) <= maximo else cuerpo[:maximo].rsplit(' ', 1)[0] + '…'


# ======================================================================================
# Opción 4: panel de transparencia del RAG
# ======================================================================================
def datos_rag(pregunta: str, docs: list) -> dict:
    fragmentos = []
    for posicion, doc in enumerate(docs, start=1):
        meta = doc.metadata or {}
        rec = meta.get('recuperacion', {})
        fragmentos.append({
            'posicion': posicion,
            'unidad': meta.get('unidad', '¿?'),
            'diapositiva': meta.get('diapositiva'),
            'archivo': meta.get('archivo', ''),
            'extracto': _limpiar(doc.page_content),
            'rrf': rec.get('rrf'),
            'bm25': rec.get('bm25'),
            'vector': rec.get('vector'),
        })
    correcciones = ((docs[0].metadata or {}).get('recuperacion', {}).get('correcciones', {}) if docs else {})
    return {'pregunta': pregunta, 'metodo': 'Híbrido: BM25 (palabras) + embeddings (significado), fusión RRF',
            'correcciones': correcciones, 'fragmentos': fragmentos}


def html_panel_rag(pregunta: str, docs: list) -> str:
    """Panel que muestra qué fragmentos recuperó el RAG, de qué diapositiva y con qué puntaje."""
    if not docs:
        return ''
    datos = datos_rag(pregunta, docs)
    filas = ''.join(
        f"<li>{html.escape(str(f['unidad']))}, diapositiva {f['diapositiva']} (RRF {f['rrf']})</li>"
        for f in datos['fragmentos'])
    respaldo = f'<details><summary>¿Cómo encontré esta respuesta?</summary><ol>{filas}</ol></details>'
    return html_extra('rag', datos, respaldo)


# ======================================================================================
# Opción 2: visualización paso a paso del laboratorio
# ======================================================================================
def html_laboratorio(resultado: dict) -> str:
    """HTML interactivo del experimento. Si no hay datos visuales, devuelve el gráfico SVG o ''."""
    visual = resultado.get('visual')
    svg = resultado.get('grafico_svg', '')
    if not visual:
        return f'<div class="grafico">{svg}</div>' if svg else ''
    return html_extra(visual['tipo'], visual, '')


# ======================================================================================
# Opción 10: modo Comparar (LLM solo vs. tutor con RAG)
# ======================================================================================
def extraer_pregunta(texto: str) -> str:
    """'compara sin rag: ¿qué es A*?' → '¿qué es A*?'. Si solo dice 'comparar' devuelve ''."""
    sin_tildes = texto.strip()
    resto = re.sub(r'^\s*' + _PALABRAS_DISPARADOR + r'\s*[:,\-–]?\s*', '', sin_tildes, flags=re.IGNORECASE)
    return resto.strip() if len(resto.split()) >= 2 else ''


def registrar_comparacion(agent, plataforma, llms, rag, estado_menu, intent_menu,
                          estados_origen=(), predecir=None):
    """Crea el intent 'comparar' y los estados comparar_pedir / comparar_responder.

    Args:
        agent: el Agent de BAF
        plataforma: la WebSocketPlatform
        llms: lista de LLMs a probar en orden (principal, respaldo)
        rag: el RAG del tutor
        estado_menu: estado al que se vuelve con 'menú'
        intent_menu: intent 'menu' ya creado en agente.py
        estados_origen: estados desde los que se puede entrar escribiendo 'comparar'
        predecir: función prompt -> texto (o None) para la respuesta sin RAG

    Returns:
        (intent_comparar, comparar_pedir, comparar_responder) para añadir más transiciones si se quiere.
    """
    intent_comparar = agent.new_intent('comparar', [
        'comparar', 'comparación', 'compara', 'modo comparar', 'comparar respuestas',
    ])
    comparar_pedir = agent.new_state('comparar_pedir')
    comparar_responder = agent.new_state('comparar_responder')

    def _predecir_sin_rag(pregunta):
        if predecir is not None:
            texto = predecir(PROMPT_SIN_RAG.format(pregunta=pregunta))
            return texto, (llms[0].name if texto else None)
        for llm in llms:
            try:
                return llm.predict(PROMPT_SIN_RAG.format(pregunta=pregunta)), llm.name
            except Exception as error:
                logger.warning('Fallo del LLM %s (sin RAG): %s', llm.name, error)
        return None, None

    def _predecir_con_rag(pregunta):
        for llm in llms:
            try:
                return rag.run(pregunta, llm_name=llm.name), llm.name
            except Exception as error:
                logger.warning('Fallo del RAG con %s: %s', llm.name, error)
        return None, None

    def comparar_pedir_body(session: Session):
        mensaje = str(getattr(session.event, 'message', '') or '')
        pregunta = extraer_pregunta(mensaje)
        session.set('comparar_pendiente', pregunta or None)
        if not pregunta:
            plataforma.reply_markdown(session, (
                "**Modo comparar.** Escribe una pregunta del curso y te mostraré dos respuestas lado a lado:\n\n"
                "1. El **LLM solo**, sin material de apoyo.\n"
                "2. El **Tutor IA con RAG**, que primero busca en las diapositivas y cita la fuente.\n\n"
                "Así se ve por qué el RAG reduce las alucinaciones. Escribe **menú** para salir."
            ))

    def hay_pregunta_pendiente(session: Session) -> bool:
        return bool(session.get('comparar_pendiente'))

    def comparar_responder_body(session: Session):
        pregunta = session.get('comparar_pendiente') or str(getattr(session.event, 'message', '') or '').strip()
        session.set('comparar_pendiente', None)
        if not pregunta:
            return
        with ThreadPoolExecutor(max_workers=2) as hilos:
            futuro_sin = hilos.submit(_predecir_sin_rag, pregunta)
            futuro_con = hilos.submit(_predecir_con_rag, pregunta)
            texto_sin, modelo_sin = futuro_sin.result()
            mensaje_rag, modelo_con = futuro_con.result()

        if mensaje_rag is not None:
            docs = mensaje_rag.docs
            texto_con = mensaje_rag.answer
        else:
            docs = rag.run_retrieval(question=pregunta, k=3)
            texto_con = None

        datos = {
            'pregunta': pregunta,
            'sin_rag': {'texto': texto_sin, 'modelo': modelo_sin},
            'con_rag': {
                'texto': texto_con, 'modelo': modelo_con,
                'fuentes': [{'unidad': d.metadata.get('unidad'), 'diapositiva': d.metadata.get('diapositiva'),
                             'extracto': _limpiar(d.page_content, 220)} for d in docs],
            },
        }
        respaldo = (f"<p><strong>Sin RAG:</strong> {html.escape(texto_sin or 'LLM no disponible')}</p>"
                    f"<p><strong>Con RAG:</strong> {html.escape(texto_con or 'LLM no disponible')}</p>")
        plataforma.reply_html(session, html_extra('comparar', datos, respaldo))
        panel = html_panel_rag(pregunta, docs)
        if panel:
            plataforma.reply_html(session, panel)
        plataforma.reply_options(session, ['Menú'], label='Escribe otra pregunta para comparar, o vuelve al menú.')

    comparar_pedir.set_body(comparar_pedir_body)
    comparar_responder.set_body(comparar_responder_body)

    # Transiciones
    for estado in estados_origen:
        estado.when_intent_matched(intent_comparar).go_to(comparar_pedir)
    comparar_pedir.when_condition(hay_pregunta_pendiente).go_to(comparar_responder)
    comparar_pedir.when_intent_matched(intent_menu).go_to(estado_menu)
    comparar_pedir.when_no_intent_matched().go_to(comparar_responder)
    comparar_responder.when_intent_matched(intent_menu).go_to(estado_menu)
    comparar_responder.when_intent_matched(intent_comparar).go_to(comparar_pedir)
    comparar_responder.when_no_intent_matched().go_to(comparar_responder)

    return intent_comparar, comparar_pedir, comparar_responder
