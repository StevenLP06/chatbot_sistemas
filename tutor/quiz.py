"""Generación y corrección de quizzes a partir de las diapositivas."""
from __future__ import annotations

import json
import logging
import random
import re
import unicodedata

logger = logging.getLogger('tutor_ia')

LETRAS = ['A', 'B', 'C', 'D']
NUM_PREGUNTAS = 5

PROMPT_QUIZ = """Eres el tutor de la asignatura Sistemas Inteligentes. Con base ÚNICAMENTE en el siguiente
material de clase, escribe {n} preguntas de opción múltiple en español sobre "{unidad}".

Reglas:
- Cada pregunta tiene exactamente 4 opciones y una sola correcta.
- Las opciones deben ser cortas (máximo 15 palabras).
- Incluye una explicación breve (máximo 2 frases) de por qué la respuesta es correcta.
- Responde SOLO con un arreglo JSON, sin texto adicional, con este formato:
[{{"pregunta": "...", "opciones": ["...", "...", "...", "..."], "correcta": 0, "explicacion": "..."}}]
donde "correcta" es el índice (0 a 3) de la opción correcta.

Material de clase:
{contexto}
"""

# Preguntas de respaldo si el LLM no está disponible (basadas en las diapositivas)
BANCO_RESPALDO = [
    {'unidad': 'Búsquedas informadas',
     'pregunta': '¿Qué mide la heurística h1 del 8-puzle vista en clase?',
     'opciones': ['El número de piezas descolocadas', 'La suma de distancias Manhattan',
                  'El número de movimientos ya hechos', 'La profundidad del árbol'],
     'correcta': 0, 'explicacion': 'h1 cuenta cuántas piezas no están en su posición final.'},
    {'unidad': 'Búsquedas informadas',
     'pregunta': '¿Qué nodos expande primero la búsqueda "primero el mejor"?',
     'opciones': ['Los de heurística más baja', 'Los más profundos', 'Los más antiguos', 'Los de mayor costo'],
     'correcta': 0, 'explicacion': 'Analiza preferentemente los estados con heurística más baja (búsqueda voraz).'},
    {'unidad': 'Búsquedas informadas',
     'pregunta': 'Según las diapositivas, ¿qué NO garantizan los métodos heurísticos?',
     'opciones': ['Encontrar una solución aunque exista', 'Usar una función h(n)',
                  'Evaluar estados', 'Explorar un espacio de estados'],
     'correcta': 0, 'explicacion': 'Los métodos heurísticos no garantizan encontrar solución aunque exista.'},
    {'unidad': 'Algoritmos genéticos',
     'pregunta': '¿En qué se basa la búsqueda de los algoritmos genéticos?',
     'opciones': ['En la selección natural y la genética', 'En el enfriamiento de sólidos',
                  'En reglas SI-ENTONCES', 'En la distancia Manhattan'],
     'correcta': 0, 'explicacion': 'Los AG buscan con base en la mecánica de la selección natural y la genética.'},
    {'unidad': 'Algoritmos genéticos',
     'pregunta': 'En la selección por ruleta, ¿qué determina la porción de cada individuo?',
     'opciones': ['Su aptitud', 'Su edad', 'Su posición en la población', 'Un valor fijo igual para todos'],
     'correcta': 0, 'explicacion': 'Cada individuo recibe una porción proporcional a su aptitud.'},
    {'unidad': 'Algoritmos genéticos',
     'pregunta': '¿Qué tipo de método de optimización es un algoritmo genético?',
     'opciones': ['Metaheurístico', 'Exacto', 'De búsqueda ciega', 'Analítico'],
     'correcta': 0, 'explicacion': 'Es metaheurístico: se acerca al óptimo en tiempo razonable sin garantizarlo.'},
    {'unidad': 'Sistemas expertos',
     'pregunta': '¿Cómo llega un sistema experto a una conclusión como "se va a formar una tormenta"?',
     'opciones': ['Encadenando reglas con el motor de inferencia', 'Entrenando una red neuronal',
                  'Con búsqueda en amplitud', 'Por selección natural'],
     'correcta': 0, 'explicacion': 'El motor de inferencia aplica reglas sobre la memoria de trabajo en cadena.'},
    {'unidad': 'Sistemas expertos',
     'pregunta': '¿Qué lenguaje de programación lógica se menciona en la unidad de sistemas expertos?',
     'opciones': ['Prolog', 'Python', 'Java', 'C++'],
     'correcta': 0, 'explicacion': 'Prolog fue creado a inicios de los años 70 por Colmerauer en Marsella.'},
    {'unidad': 'Búsquedas no informadas',
     'pregunta': '¿Qué incluye formular un problema en el enfoque de resolución de problemas?',
     'opciones': ['Estado inicial, meta, acciones y costos', 'Solo el estado final',
                  'Solo la función heurística', 'Los pesos de la red'],
     'correcta': 0, 'explicacion': 'Formular el problema es definir estado inicial, meta, acciones y costos.'},
    {'unidad': 'Búsquedas no informadas',
     'pregunta': 'En misioneros y caníbales, ¿cuál es la capacidad del bote en el ejemplo de clase?',
     'opciones': ['Dos personas', 'Una persona', 'Tres personas', 'Cuatro personas'],
     'correcta': 0, 'explicacion': 'La capacidad máxima del bote es de dos personas.'},
]


def normalizar(texto: str) -> str:
    texto = unicodedata.normalize('NFD', texto.lower().strip())
    return ''.join(c for c in texto if unicodedata.category(c) != 'Mn')


def _barajar(pregunta: dict, rng: random.Random) -> dict:
    """Desordena las opciones para que la correcta no quede siempre en la misma posición."""
    opciones = list(enumerate(pregunta['opciones']))
    rng.shuffle(opciones)
    return {
        'pregunta': pregunta['pregunta'],
        'opciones': [texto for _, texto in opciones],
        'correcta': [i for i, _ in opciones].index(pregunta['correcta']),
        'explicacion': pregunta.get('explicacion', ''),
    }


def _extraer_json(texto: str) -> list[dict]:
    coincidencia = re.search(r'\[.*\]', texto, re.S)
    if not coincidencia:
        raise ValueError('La respuesta del LLM no contiene un arreglo JSON')
    datos = json.loads(coincidencia.group(0))
    validas = []
    for p in datos:
        if (isinstance(p, dict) and isinstance(p.get('opciones'), list) and len(p['opciones']) == 4
                and isinstance(p.get('correcta'), int) and 0 <= p['correcta'] <= 3 and p.get('pregunta')):
            validas.append(p)
    if not validas:
        raise ValueError('El JSON no contiene preguntas válidas')
    return validas


def generar_quiz(unidad: str, rag, llms: list, n: int = NUM_PREGUNTAS) -> tuple[list[dict], str]:
    """Genera n preguntas sobre la unidad. Devuelve (preguntas, origen)."""
    rng = random.Random()
    consulta = unidad if unidad != 'Todas las unidades' else 'conceptos principales de sistemas inteligentes'
    try:
        docs = rag.run_retrieval(question=consulta, k=6)
        if unidad != 'Todas las unidades':
            docs = [d for d in docs if d.metadata.get('unidad') == unidad] or docs
        contexto = '\n\n'.join(d.page_content for d in docs)[:6000]
        prompt = PROMPT_QUIZ.format(n=n, unidad=unidad, contexto=contexto)
        for llm in llms:
            try:
                preguntas = _extraer_json(llm.predict(prompt))
                return [_barajar(p, rng) for p in preguntas[:n]], 'llm'
            except Exception as error:  # se prueba con el siguiente modelo
                logger.warning('No se pudo generar el quiz con %s: %s', llm.name, error)
    except Exception as error:
        logger.warning('Fallo al recuperar contexto para el quiz: %s', error)

    banco = [p for p in BANCO_RESPALDO if unidad in ('Todas las unidades', p['unidad'])] or BANCO_RESPALDO
    rng.shuffle(banco)
    return [_barajar(p, rng) for p in banco[:n]], 'respaldo'


def opciones_con_letra(pregunta: dict) -> list[str]:
    return [f"{LETRAS[i]}) {texto}" for i, texto in enumerate(pregunta['opciones'])]


def interpretar_respuesta(texto: str, pregunta: dict) -> int | None:
    """Convierte lo que escribió o pulsó el estudiante en el índice de la opción (o None)."""
    t = normalizar(texto)
    coincidencia = re.match(r'^\(?([abcd])\b[\).:]?', t)
    if coincidencia:
        return 'abcd'.index(coincidencia.group(1))
    for i, opcion in enumerate(pregunta['opciones']):
        if normalizar(opcion) == t or (len(t) > 3 and t in normalizar(opcion)):
            return i
    return None
