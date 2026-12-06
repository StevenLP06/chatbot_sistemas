"""Tutor IA: agente de BESSER Agentic Framework para la asignatura Sistemas Inteligentes.

Ejecutar desde la carpeta del proyecto:  python -m tutor.agente
"""

import logging
import os
from pathlib import Path

# Estos dos imports deben ir antes que BAF: evitan cargar PyTorch y Streamlit (ver cada módulo)
import tutor.ligero  # noqa: F401
from tutor.clasificador import usar_clasificador_ligero

usar_clasificador_ligero()

from baf import nlp  # noqa: E402
from baf.core.agent import Agent  # noqa: E402
from baf.core.session import Session  # noqa: E402
from baf.exceptions.logger import logger as baf_logger  # noqa: E402
from baf.nlp.llm.llm_openrouter import LLMOpenRouter  # noqa: E402
from baf.platforms import websocket  # noqa: E402

from tutor import conocimiento, extras, quiz  # noqa: E402
from tutor.laboratorio import EXPERIMENTOS  # noqa: E402
from tutor.servidor_web import activar_servidor_web  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent

# Carga las variables del archivo .env (si existe) sin sobrescribir las ya definidas
_ARCHIVO_ENV = RAIZ / '.env'
if _ARCHIVO_ENV.exists():
    for _linea in _ARCHIVO_ENV.read_text(encoding='utf-8').splitlines():
        _linea = _linea.strip()
        if _linea and not _linea.startswith('#') and '=' in _linea:
            _clave, _valor = _linea.split('=', 1)
            os.environ.setdefault(_clave.strip(), _valor.strip())
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s')
logger = logging.getLogger('tutor_ia')
baf_logger.setLevel(logging.INFO)

# ======================================================================================
# Configuración
# ======================================================================================
agent = Agent('tutor_ia')
agent.load_properties(str(RAIZ / 'config.yaml'))
# Los valores sensibles o propios del despliegue vienen de variables de entorno
CLAVE_OPENROUTER = os.getenv('OPENROUTER_API_KEY')
if not CLAVE_OPENROUTER:
    logger.warning('Falta OPENROUTER_API_KEY: el tutor funcionará sin LLM (solo fragmentos y banco de preguntas)')
agent.set_property(nlp.OPENROUTER_API_KEY, CLAVE_OPENROUTER or 'sin-clave')
agent.set_property(websocket.WEBSOCKET_HOST, os.getenv('HOST', '0.0.0.0'))
agent.set_property(websocket.WEBSOCKET_PORT, int(os.getenv('PORT', '7860')))

plataforma = agent.use_websocket_platform(use_ui=False)

# LLM principal y de respaldo (modelos gratuitos de OpenRouter)
MODELO_PRINCIPAL = os.getenv('LLM_MODEL', 'nvidia/nemotron-3.5-super-vl:free')
MODELO_RESPALDO = os.getenv('LLM_FALLBACK_MODEL', 'particle-ai/particle-1:free')


class LLMOpenRouterRapido(LLMOpenRouter):
    """LLMOpenRouter de BAF con tiempo límite y un solo reintento, para pasar pronto al modelo de respaldo."""

    def initialize(self) -> None:
        super().initialize()
        self.client = self.client.with_options(timeout=60, max_retries=1)


llm_principal = LLMOpenRouterRapido(agent=agent, name=MODELO_PRINCIPAL, parameters={'temperature': 0.3})
llm_respaldo = LLMOpenRouterRapido(agent=agent, name=MODELO_RESPALDO, parameters={'temperature': 0.3})
LLMS = [llm_principal, llm_respaldo] if MODELO_RESPALDO != MODELO_PRINCIPAL else [llm_principal]

PROMPT_RAG = (
    "Eres Tutor IA, el tutor de la asignatura Sistemas Inteligentes. Responde SIEMPRE en español, "
    "de forma clara y didáctica, usando SOLO la información del contexto (fragmentos de las diapositivas del curso). "
    "La pregunta puede tener errores de ortografía (por ejemplo 'peceptrón' por 'perceptrón'): interprétala. "
    "Si el contexto trata el tema, aunque sea en parte, responde con lo que dice. Solo si no tiene ninguna relación, "
    "di: 'Eso no aparece en el material del curso.' y sugiere un tema relacionado que sí esté. Usa como máximo 6 frases; puedes usar viñetas y negritas en Markdown."
)
rag, _fragmentos = conocimiento.crear_rag(
    agent, llm_name=MODELO_PRINCIPAL,
    carpeta_pdf=str(RAIZ / 'data' / 'diapositivas'),
    carpeta_indice=str(RAIZ / 'data' / 'indice'),
    prompt=PROMPT_RAG,
)
UNIDADES_QUIZ = list(conocimiento.UNIDADES.values()) + ['Todas las unidades']

# ======================================================================================
# Intents (en español; el clasificador de BAF se entrena con estas frases)
# ======================================================================================
# Las frases evitan palabras comunes (qué, es, la, algoritmo, tema...) para que una pregunta normal
# sobre el curso no se confunda con un comando: así cae en "ningún intent" y va al RAG.
intent_saludo = agent.new_intent('saludo', ['hola', 'buenas', 'buenos días', 'hey', 'saludos'])
intent_menu = agent.new_intent('menu', ['menú', 'menu', 'inicio', 'volver', 'regresar', 'salir'])
intent_consultar = agent.new_intent('pedir_explicacion', ['consultar', 'consulta', 'modo consulta', 'duda', 'dudas'])
intent_quiz = agent.new_intent('iniciar_quiz', ['quiz', 'otro quiz', 'evalúame', 'evaluación', 'examen', 'practicar'])
intent_lab = agent.new_intent('iniciar_laboratorio', ['laboratorio', 'experimento', 'otro experimento'])
intent_ayuda = agent.new_intent('ayuda', ['ayuda', 'ayúdame', 'instrucciones'])
intent_despedida = agent.new_intent('despedida', ['adiós', 'chao', 'gracias', 'hasta luego', 'nos vemos'])

# ======================================================================================
# Estados
# ======================================================================================
menu = agent.new_state('menu', initial=True)
ayuda = agent.new_state('ayuda')
despedida = agent.new_state('despedida')
consulta = agent.new_state('consulta')
responder = agent.new_state('responder_rag')
quiz_unidad = agent.new_state('quiz_elegir_unidad')
quiz_pregunta = agent.new_state('quiz_hacer_pregunta')
quiz_corregir = agent.new_state('quiz_corregir')
quiz_resultado = agent.new_state('quiz_mostrar_puntaje')
lab_elegir = agent.new_state('lab_elegir_algoritmo')
lab_ejecutar = agent.new_state('lab_ejecutar')
lab_explicar = agent.new_state('lab_explicar')

OPCIONES_MENU = ['Consultar', 'Quiz', 'Laboratorio', 'Comparar', 'Ayuda']


def texto_usuario(session: Session) -> str:
    return str(getattr(session.event, 'message', '') or '').strip()


def predecir_con_respaldo(prompt: str):
    """Pide una respuesta al LLM principal y, si falla, al de respaldo."""
    for llm in LLMS:
        try:
            return llm.predict(prompt)
        except Exception as error:
            logger.warning('Fallo del LLM %s: %s', llm.name, error)
    return None


# ---------------- Menú, ayuda y despedida ----------------
def menu_body(session: Session):
    if not session.get('bienvenida'):
        session.set('bienvenida', True)
        plataforma.reply_markdown(session, (
            "¡Hola! Soy **Tutor IA**, el tutor de *Sistemas Inteligentes*. 🤖\n\n"
            "Respondo con base en las diapositivas del curso, te pongo a prueba con quizzes y "
            "ejecuto paso a paso algoritmos vistos en clase.\n\n"
            "Puedes escribirme una pregunta directamente o elegir una opción:"
        ))
    else:
        session.reply('¿Qué quieres hacer ahora?')
    plataforma.reply_options(session, OPCIONES_MENU)


def ayuda_body(session: Session):
    plataforma.reply_markdown(session, (
        "**Así funciono:**\n\n"
        "- **Consultar:** pregúntame lo que quieras del curso; busco en las diapositivas y te cito la fuente.\n"
        "- **Quiz:** eliges una unidad y te hago 5 preguntas con corrección inmediata.\n"
        "- **Laboratorio:** ejecuto búsquedas (amplitud, profundidad, A*) y algoritmos genéticos "
        "sobre los problemas de clase y te explico el resultado.\n"
        "- **Comparar:** misma pregunta respondida por el LLM solo y por mí con las diapositivas (RAG).\n\n"
        "Escribe **menú** en cualquier momento para volver al inicio."
    ))


def despedida_body(session: Session):
    session.reply('¡Éxitos en Sistemas Inteligentes! Aquí estaré cuando quieras repasar. 👋')


menu.set_body(menu_body)
ayuda.set_body(ayuda_body)
ayuda.go_to(menu)
despedida.set_body(despedida_body)


# ---------------- Consulta con RAG ----------------
def consulta_body(session: Session):
    session.reply('Escribe tu pregunta sobre cualquier tema del curso. Por ejemplo: '
                  '"¿Qué es una heurística admisible?" o "¿Cómo funciona el perceptrón?"')


def responder_body(session: Session):
    pregunta = texto_usuario(session)
    if not pregunta:
        return
    for llm in LLMS:
        try:
            respuesta = rag.run(pregunta, llm_name=llm.name)
            plataforma.reply_rag(session, respuesta)
            plataforma.reply_html(session, extras.html_panel_rag(pregunta, respuesta.docs))  # [extras] panel RAG
            return
        except Exception as error:
            logger.warning('Fallo del RAG con %s: %s', llm.name, error)
    # Sin LLM disponible: se muestran los fragmentos más relevantes de las diapositivas
    docs = rag.run_retrieval(question=pregunta, k=3)
    if not docs:
        session.reply('No encontré nada sobre eso en las diapositivas del curso.')
        return
    partes = [f"**{d.metadata.get('unidad')}, diapositiva {d.metadata.get('diapositiva')}:**\n> "
              + ' '.join(d.page_content.split('\n', 1)[-1].split())[:500] for d in docs]
    plataforma.reply_markdown(session, 'El modelo de lenguaje no está disponible en este momento. '
                                       'Esto es lo que dicen las diapositivas:\n\n' + '\n\n'.join(partes))
    plataforma.reply_html(session, extras.html_panel_rag(pregunta, docs))  # [extras] panel RAG


consulta.set_body(consulta_body)
responder.set_body(responder_body)


# ---------------- Quiz ----------------
def quiz_unidad_body(session: Session):
    session.set('quiz', None)
    plataforma.reply_options(session, UNIDADES_QUIZ + ['Menú'], label='¿Sobre qué unidad quieres el quiz?')


def _enviar_pregunta(session: Session):
    estado = session.get('quiz')
    p = estado['preguntas'][estado['indice']]
    total = len(estado['preguntas'])
    plataforma.reply_markdown(session, f"**Pregunta {estado['indice'] + 1} de {total}.** {p['pregunta']}")
    plataforma.reply_options(session, quiz.opciones_con_letra(p))


def quiz_pregunta_body(session: Session):
    estado = session.get('quiz')
    if not estado:  # recién elegida la unidad: se generan las preguntas
        elegido = texto_usuario(session)
        unidad = next((u for u in UNIDADES_QUIZ if quiz.normalizar(u) == quiz.normalizar(elegido)), None)
        if unidad is None:
            unidad = next((u for u in UNIDADES_QUIZ if quiz.normalizar(elegido) in quiz.normalizar(u)),
                          'Todas las unidades')
        session.reply(f'Preparando 5 preguntas sobre "{unidad}"...')
        preguntas, origen = quiz.generar_quiz(unidad, rag, LLMS)
        if origen == 'respaldo':
            logger.info('Quiz con banco de respaldo')
        estado = {'unidad': unidad, 'preguntas': preguntas, 'indice': 0, 'aciertos': 0, 'salir': False}
        session.set('quiz', estado)
    _enviar_pregunta(session)


def quiz_corregir_body(session: Session):
    estado = session.get('quiz')
    texto = texto_usuario(session)
    if quiz.normalizar(texto) in ('menu', 'salir', 'volver', 'volver al menu'):
        estado['salir'] = True
        session.set('quiz', estado)
        return
    p = estado['preguntas'][estado['indice']]
    elegida = quiz.interpretar_respuesta(texto, p)
    correcta = p['correcta']
    texto_correcta = f"{quiz.LETRAS[correcta]}) {p['opciones'][correcta]}"
    if elegida == correcta:
        estado['aciertos'] += 1
        plataforma.reply_markdown(session, f"✅ **¡Correcto!** {p['explicacion']}")
    elif elegida is None:
        plataforma.reply_markdown(session, f"No reconocí tu respuesta, la cuento como incorrecta. "
                                           f"La correcta era **{texto_correcta}**. {p['explicacion']}")
    else:
        plataforma.reply_markdown(session, f"❌ **Incorrecto.** La respuesta correcta es **{texto_correcta}**. "
                                           f"{p['explicacion']}")
    estado['indice'] += 1
    session.set('quiz', estado)


def quiz_quedan_preguntas(session: Session) -> bool:
    estado = session.get('quiz')
    return bool(estado) and not estado['salir'] and estado['indice'] < len(estado['preguntas'])


def quiz_terminado(session: Session) -> bool:
    estado = session.get('quiz')
    return bool(estado) and not estado['salir'] and estado['indice'] >= len(estado['preguntas'])


def quiz_abandonado(session: Session) -> bool:
    estado = session.get('quiz')
    return bool(estado) and estado['salir']


def quiz_resultado_body(session: Session):
    estado = session.get('quiz')
    aciertos, total = estado['aciertos'], len(estado['preguntas'])
    nota = 5 * aciertos / total
    mensaje = ('¡Excelente dominio del tema! 🏆' if aciertos == total else
               '¡Muy bien! Repasa las que fallaste.' if aciertos >= total * 0.6 else
               'Te recomiendo repasar esta unidad en modo consulta.')
    plataforma.reply_markdown(session, f"**Resultado del quiz de {estado['unidad']}:** {aciertos} de {total} "
                                       f"correctas (nota {nota:.1f} / 5.0). {mensaje}")
    session.set('quiz', None)
    plataforma.reply_options(session, ['Otro quiz', 'Menú'])


quiz_unidad.set_body(quiz_unidad_body)
quiz_pregunta.set_body(quiz_pregunta_body)
quiz_corregir.set_body(quiz_corregir_body)
quiz_resultado.set_body(quiz_resultado_body)


# ---------------- Laboratorio ----------------
def lab_elegir_body(session: Session):
    plataforma.reply_options(session, list(EXPERIMENTOS) + ['Menú'], label='¿Qué algoritmo quieres ver en acción?')


def lab_ejecutar_body(session: Session):
    elegido = texto_usuario(session)
    nombre = next((n for n in EXPERIMENTOS if quiz.normalizar(n) == quiz.normalizar(elegido)), None)
    if nombre is None:
        nombre = next((n for n in EXPERIMENTOS if quiz.normalizar(elegido) in quiz.normalizar(n)), None)
    if nombre is None:
        session.set('lab', None)
        session.reply('No reconocí ese algoritmo. Elige uno de los botones.')
        return
    resultado = EXPERIMENTOS[nombre]()
    plataforma.reply_markdown(session, resultado['markdown'])
    visual = extras.html_laboratorio(resultado)  # [extras] animación paso a paso (o gráfico SVG)
    if visual:
        plataforma.reply_html(session, visual)
    session.set('lab', {'titulo': resultado['titulo'], 'traza': resultado['traza']})


def lab_explicar_body(session: Session):
    lab = session.get('lab')
    if lab:
        explicacion = predecir_con_respaldo(
            "Eres el tutor de Sistemas Inteligentes. Explica en español, en máximo 5 frases y para un estudiante, "
            "qué hizo el algoritmo y cómo interpretar el resultado. Menciona el número de nodos expandidos o la "
            "aptitud cuando aplique, y una conclusión que conecte con la teoría (por ejemplo, si la solución es "
            f"óptima o no y por qué).\n\nResultado del experimento:\n{lab['traza']}"
        )
        if explicacion:
            plataforma.reply_markdown(session, f"**Explicación:** {explicacion}")
    plataforma.reply_options(session, list(EXPERIMENTOS) + ['Menú'],
                             label='¿Quieres probar otro algoritmo?')


lab_elegir.set_body(lab_elegir_body)
lab_ejecutar.set_body(lab_ejecutar_body)
lab_explicar.set_body(lab_explicar_body)

# ======================================================================================
# Transiciones
# ======================================================================================


def navegacion(estado, incluir_quiz=True, incluir_lab=True):
    """Transiciones comunes: desde estos estados se puede cambiar de modo con un intent."""
    estado.when_intent_matched(intent_menu).go_to(menu)
    estado.when_intent_matched(intent_saludo).go_to(menu)
    estado.when_intent_matched(intent_consultar).go_to(consulta)
    if incluir_quiz:
        estado.when_intent_matched(intent_quiz).go_to(quiz_unidad)
    if incluir_lab:
        estado.when_intent_matched(intent_lab).go_to(lab_elegir)
    estado.when_intent_matched(intent_ayuda).go_to(ayuda)
    estado.when_intent_matched(intent_despedida).go_to(despedida)


# Menú, consulta, respuestas y despedida: cualquier texto libre es una pregunta para el RAG
for estado in (menu, consulta, responder, despedida):
    navegacion(estado)
    estado.when_no_intent_matched().go_to(responder)

# Quiz: en los estados de respuesta no hay intents, así un botón nunca se confunde con un comando
quiz_unidad.when_intent_matched(intent_menu).go_to(menu)
quiz_unidad.when_no_intent_matched().go_to(quiz_pregunta)
quiz_pregunta.when_no_intent_matched().go_to(quiz_corregir)
quiz_corregir.when_condition(quiz_quedan_preguntas).go_to(quiz_pregunta)
quiz_corregir.when_condition(quiz_terminado).go_to(quiz_resultado)
quiz_corregir.when_condition(quiz_abandonado).go_to(menu)
navegacion(quiz_resultado)
quiz_resultado.when_no_intent_matched().go_to(responder)

# Laboratorio: elegir → ejecutar (Python) → explicar (LLM)
lab_elegir.when_intent_matched(intent_menu).go_to(menu)
lab_elegir.when_no_intent_matched().go_to(lab_ejecutar)
lab_ejecutar.go_to(lab_explicar)
navegacion(lab_explicar, incluir_lab=False)
lab_explicar.when_no_intent_matched().go_to(lab_ejecutar)

# [extras] Modo Comparar: LLM solo vs. tutor con RAG
extras.registrar_comparacion(
    agent, plataforma, LLMS, rag, estado_menu=menu, intent_menu=intent_menu,
    estados_origen=(menu, consulta, responder, despedida, quiz_resultado, lab_explicar),
)

if __name__ == '__main__':
    activar_servidor_web()
    puerto = agent.get_property(websocket.WEBSOCKET_PORT)
    logger.info('Tutor IA listo en http://localhost:%s', puerto)
    agent.run()
