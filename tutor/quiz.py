"""Generación y corrección de quizzes por temas.

Cada quiz mezcla dos clases de preguntas:
- Ejercicios de aplicación generados y resueltos en Python (tutor/ejercicios.py): ruleta, torneo, cruce,
  A*, BFS/DFS, encadenamiento de reglas, perceptrón... La respuesta correcta se calcula con código.
- Preguntas de concepto, funcionamiento, aplicación o comparación escritas por el LLM a partir de un
  temario por unidad. Las diapositivas solo se usan como referencia para que el contenido sea fiel al
  curso; se prohíbe citarlas y se descartan las preguntas que lo hagan.
Si el LLM no está disponible o falla, se completa con un banco de preguntas conceptuales.
"""
from __future__ import annotations

import json
import logging
import random
import re
import unicodedata

from tutor import ejercicios

logger = logging.getLogger('tutor_ia')

LETRAS = ['A', 'B', 'C', 'D']
NUM_PREGUNTAS = 5
NUM_EJERCICIOS = 2  # de las 5 preguntas, cuántas son ejercicios calculados en Python

# Temario por unidad: guía al LLM hacia los temas (no hacia diapositivas concretas)
TEMARIO = {
    'Introducción a la inteligencia artificial': [
        'qué es la inteligencia artificial y las cuatro categorías de definiciones (pensar/actuar como humanos o racionalmente)',
        'la prueba de Turing y los CAPTCHA',
        'ramas de la IA y para qué sirve cada una: sistemas expertos, PLN, visión artificial, redes neuronales, algoritmos genéticos, agentes, planificación',
        'lógica difusa frente a lógica bivaluada',
        'inteligencia computacional: qué tipo de problemas aborda',
    ],
    'Búsquedas no informadas': [
        'formulación de un problema: estado inicial, meta, acciones (función sucesor) y costo del camino',
        'espacio de estados en problemas como el mundo de la aspiradora o misioneros y caníbales',
        'búsqueda primero en anchura: cola FIFO, completitud, camino más corto y consumo de memoria',
        'búsqueda primero en profundidad: pila LIFO, ventajas en memoria y riesgo de caminos infinitos',
        'búsqueda de costo uniforme y búsqueda de profundidad iterativa',
        'diferencia entre búsqueda ciega (no informada) e informada',
    ],
    'Búsquedas informadas': [
        'qué es una función heurística h(n) y qué garantizan o no los métodos heurísticos',
        'heurísticas del 8-puzle: fichas descolocadas y distancia Manhattan',
        'búsqueda primero el mejor (voraz): criterio de expansión y por qué puede no ser óptima',
        'algoritmo A*: f(n) = g(n) + h(n), significado de cada término y cómo elige el nodo a expandir',
        'comparación entre búsqueda voraz y A* en calidad de la solución y nodos expandidos',
    ],
    'Algoritmos genéticos': [
        'métodos exactos frente a metaheurísticos de optimización',
        'otras metaheurísticas: recocido simulado, búsqueda tabú, GRASP',
        'representación: cromosoma, gen, codificación binaria y población',
        'función de aptitud y su papel en la evolución',
        'selección por ruleta, por torneo y elitismo',
        'operadores de cruce y de mutación: para qué sirve cada uno',
        'parámetros (tamaño de población, probabilidades de cruce y mutación) y criterio de parada',
        'individuos no factibles y penalización; problema de la mochila',
    ],
    'Sistemas expertos': [
        'componentes de un sistema experto: base de conocimiento, memoria de trabajo y motor de inferencia',
        'reglas SI-ENTONCES y encadenamiento de reglas para llegar a una conclusión',
        'resolución de conflictos: prioridad, especificidad, recencia, no repetición',
        'Prolog y la programación lógica',
        'representación del conocimiento en reglas (lenguaje estructurado, diccionarios, JSON, YAML)',
    ],
    'Agentes inteligentes': [
        'definición de agente y de agente racional; sensores y actuadores',
        'tipos de agentes: reactivo simple, basado en modelos, orientado a metas, orientado a la utilidad',
        'sistemas multiagente: cooperación, coordinación, comunicación (KQML, FIPA-ACL)',
        'Agentic AI frente a IA generativa',
        'componentes de un agente basado en LLM: modelo, herramientas, orquestador, memoria y guardrails',
    ],
    'Aplicaciones de los LLM': [
        'generación de texto con cadenas de Márkov y sus limitaciones',
        'idea del mecanismo de atención y de los embeddings',
        'parámetros de un LLM: temperature, top_p, max_tokens, frequency/presence penalty, stop, stream',
        'roles de los mensajes (system, user, assistant) al usar una API de chat',
        'RAG: recuperar información y dársela al modelo',
        'modelos preentrenados para tareas como análisis de sentimiento',
    ],
    'IA generativa y LLM': [
        'tareas de PLN: tokenización, stop words, stemming, lematización, bolsa de palabras/TF-IDF, embeddings',
        'modelos generativos frente a discriminativos',
        'GAN: generador y discriminador',
        'transformers y mecanismo de atención; diferencias entre GPT y BERT',
        'alucinaciones de los LLM y cómo mitigarlas',
        'ingeniería de prompts, RAG y fine-tuning: cuándo usar cada uno',
    ],
    'Redes neuronales (parte 1)': [
        'neurona biológica frente a neurona artificial; características como generalización y tolerancia a fallos',
        'modelo de McCulloch-Pitts: entradas, pesos, umbral y función escalón',
        'cálculo de la neta (suma ponderada) y de la salida de una neurona',
        'funciones de activación: escalón, lineal, sigmoidal, tangente hiperbólica',
        'el perceptrón simple',
    ],
    'Redes neuronales (parte 2)': [
        'entrenamiento del perceptrón: error, tasa de aprendizaje y actualización de pesos',
        'perceptrón multicapa y retropropagación (backpropagation)',
        'funciones de activación sigmoide, tangente hiperbólica y ReLU',
        'conjuntos de entrenamiento, validación y prueba; validación cruzada',
        'sobreajuste (overfitting) y cómo evitarlo; formas de mejorar un modelo',
    ],
}

TIPOS = {
    'concepto': 'qué es algo, para qué sirve o qué lo caracteriza',
    'funcionamiento': 'cómo opera un algoritmo o técnica, sus pasos o por qué se comporta así',
    'aplicacion': 'un caso concreto y breve (con datos si hace falta) en el que hay que razonar qué pasa, '
                  'qué técnica conviene o qué resultado se obtiene',
    'comparacion': 'diferencias, ventajas o desventajas entre dos técnicas o variantes',
}

PROMPT_QUIZ = """Eres profesor de la asignatura Sistemas Inteligentes. Quieres comprobar si un estudiante
ENTIENDE los temas, no si memorizó la presentación de clase.

Escribe exactamente {n} preguntas de opción múltiple en español, una por cada línea de este plan:
{plan}

Significado de cada tipo:
{tipos}

Reglas obligatorias:
- El estudiante NO tiene el material de clase. Nunca menciones diapositivas, láminas, páginas, "el material",
  "el texto", "la presentación", "la clase", "el profesor", ni ejemplos que solo conoce quien vio la presentación.
  No uses expresiones como "según...", "de acuerdo con..." ni "se menciona".
- Nada de memorización: no preguntes fechas, autores, nombres propios, cifras exactas ni listas para recitar.
- Cada pregunta se responde razonando con el conocimiento general del tema. Si planteas un caso con datos,
  inclúyelos todos en el enunciado y verifica el resultado antes de escribirlo.
- 4 opciones, una sola correcta e indiscutible; los distractores son errores típicos de comprensión.
  Prohibido "todas las anteriores" y "ninguna de las anteriores".
- Opciones cortas (máximo 20 palabras). Explicación breve (máximo 2 frases) que enseñe el porqué.

Buen estilo:
- "¿Qué representa g(n) en la función f(n) = g(n) + h(n) de A*?"
- "Las acciones de un problema tienen costos distintos y se busca la ruta de menor costo total sin usar heurística. ¿Qué búsqueda conviene?"
- "¿Por qué un algoritmo genético necesita el operador de mutación además del cruce?"
Estilo PROHIBIDO:
- "¿Qué dice la diapositiva 35?", "Según el material, ¿qué capacidad tiene el bote en el ejemplo?",
  "¿Qué lenguaje se menciona en la unidad?"

Material de referencia del curso (úsalo solo para que el contenido sea fiel; NO lo cites):
{contexto}

Responde SOLO con un arreglo JSON, sin texto adicional:
[{{"pregunta": "...", "opciones": ["...", "...", "...", "..."], "correcta": 0, "explicacion": "..."}}]
donde "correcta" es el índice (0 a 3) de la opción correcta.
"""

# Preguntas que se descartan porque dependen del material y no del tema
PATRON_PROHIBIDO = re.compile(
    r'diapositiva|l[aá]mina|\bslides?\b|p[aá]gina \d|presentaci[oó]n|\b(el|del|al) material\b|'
    r'\b(el|este) (texto|fragmento) (anterior|de referencia|dado)|'
    r'(seg[uú]n|de acuerdo (con|a)) (el|la|los|las|lo) (diapositiva|material|texto|clase|curso|presentaci|'
    r'profesor|unidad|lectura|documento|visto|explicado|mencionado)|'
    r'(vist[oa]s?|mencionad[oa]s?|presentad[oa]s?|explicad[oa]s?) en (la )?(clase|unidad)|'
    r'en (la|esta) clase|del curso|se menciona|el profesor|todas las anteriores|ninguna de las anteriores',
    re.I)

# Banco de respaldo: conceptos y casos por tema, sin referencias a diapositivas (correcta = índice 0)
BANCO_RESPALDO = [
    # Introducción
    {'unidad': 'Introducción a la inteligencia artificial',
     'pregunta': '¿Qué evalúa la prueba de Turing?',
     'opciones': ['Si una máquina puede conversar sin que un humano la distinga de una persona',
                  'La velocidad de cálculo de un computador', 'Si un programa no tiene errores',
                  'La cantidad de datos que puede almacenar una máquina'],
     'correcta': 0, 'explicacion': 'Un evaluador humano conversa a ciegas; si no distingue a la máquina de una persona, la prueba se supera.'},
    {'unidad': 'Introducción a la inteligencia artificial',
     'pregunta': '¿En qué se diferencia un CAPTCHA de la prueba de Turing clásica?',
     'opciones': ['La prueba la controla una máquina para distinguir humanos de bots',
                  'La aplica un juez humano a una máquina', 'Mide la inteligencia de las personas',
                  'Solo sirve para entrenar redes neuronales'],
     'correcta': 0, 'explicacion': 'Es una "prueba de Turing inversa": una máquina decide si quien responde es humano.'},
    {'unidad': 'Introducción a la inteligencia artificial',
     'pregunta': '¿Qué permite la lógica difusa que no permite la lógica bivaluada?',
     'opciones': ['Grados de pertenencia parcial, como "temperatura algo alta"',
                  'Trabajar solo con valores verdadero o falso', 'Eliminar por completo la incertidumbre',
                  'Entrenar pesos con ejemplos'],
     'correcta': 0, 'explicacion': 'En lógica difusa un elemento pertenece a un conjunto con un grado entre 0 y 1, lo que modela conceptos vagos.'},
    {'unidad': 'Introducción a la inteligencia artificial',
     'pregunta': 'Un sistema que elige siempre la acción que maximiza el logro de sus objetivos con la información que tiene, ¿en qué enfoque de IA encaja?',
     'opciones': ['Actuar racionalmente', 'Pensar como humanos', 'Actuar como humanos', 'Pensar racionalmente'],
     'correcta': 0, 'explicacion': 'El enfoque de agente racional busca hacer lo correcto según sus metas, no imitar a las personas.'},
    # Búsquedas no informadas
    {'unidad': 'Búsquedas no informadas',
     'pregunta': '¿Qué elementos hay que definir para formular un problema de búsqueda?',
     'opciones': ['Estado inicial, meta, acciones y costo del camino', 'Solo el estado final',
                  'La función heurística y los pesos', 'La población y la función de aptitud'],
     'correcta': 0, 'explicacion': 'Con esos elementos queda definido el espacio de estados que se va a explorar.'},
    {'unidad': 'Búsquedas no informadas',
     'pregunta': '¿Por qué la búsqueda primero en anchura encuentra la solución con menos pasos?',
     'opciones': ['Porque explora todos los nodos de un nivel antes de pasar al siguiente',
                  'Porque usa una heurística admisible', 'Porque siempre baja por la rama más profunda',
                  'Porque descarta los nodos repetidos al azar'],
     'correcta': 0, 'explicacion': 'Al avanzar nivel por nivel (cola FIFO), la primera meta encontrada es la más superficial.'},
    {'unidad': 'Búsquedas no informadas',
     'pregunta': '¿Cuál es el principal riesgo de la búsqueda primero en profundidad?',
     'opciones': ['Perderse en un camino infinito y no hallar solución',
                  'Gastar demasiada memoria guardando cada nivel', 'Necesitar una heurística',
                  'Encontrar siempre la solución más corta'],
     'correcta': 0, 'explicacion': 'Al seguir una rama hasta el fondo puede no regresar nunca si la rama es infinita; además, su solución no siempre es la más corta.'},
    {'unidad': 'Búsquedas no informadas',
     'pregunta': 'Las acciones tienen costos distintos y se quiere el camino de menor costo total sin usar heurística. ¿Qué búsqueda conviene?',
     'opciones': ['Costo uniforme', 'Primero en profundidad', 'Primero el mejor (voraz)', 'Profundidad limitada'],
     'correcta': 0, 'explicacion': 'Costo uniforme expande siempre el nodo con menor costo acumulado g(n).'},
    {'unidad': 'Búsquedas no informadas',
     'pregunta': '¿Qué combina la búsqueda de profundidad iterativa?',
     'opciones': ['El poco consumo de memoria de profundidad con la completitud de anchura',
                  'La heurística de A* con la ruleta', 'Reglas SI-ENTONCES con búsqueda en anchura',
                  'Dos búsquedas que avanzan desde el inicio y la meta'],
     'correcta': 0, 'explicacion': 'Repite búsquedas en profundidad con límite creciente: usa poca memoria y encuentra la solución más superficial.'},
    # Búsquedas informadas
    {'unidad': 'Búsquedas informadas',
     'pregunta': '¿Qué representa g(n) en la función f(n) = g(n) + h(n) de A*?',
     'opciones': ['El costo real del camino desde el inicio hasta n', 'La estimación del costo de n a la meta',
                  'La profundidad máxima del árbol', 'El número de hijos de n'],
     'correcta': 0, 'explicacion': 'g(n) es lo ya recorrido; h(n) es la estimación de lo que falta.'},
    {'unidad': 'Búsquedas informadas',
     'pregunta': '¿Por qué la búsqueda voraz (primero el mejor) puede devolver una solución que no es óptima?',
     'opciones': ['Porque solo mira h(n) e ignora el costo ya recorrido',
                  'Porque explora todos los nodos por niveles', 'Porque no usa ninguna información del problema',
                  'Porque siempre expande el nodo más profundo'],
     'correcta': 0, 'explicacion': 'Se guía solo por lo que "parece" cerca de la meta, sin considerar g(n).'},
    {'unidad': 'Búsquedas informadas',
     'pregunta': 'En el 8-puzle, ¿por qué la distancia Manhattan suele guiar mejor la búsqueda que contar fichas descolocadas?',
     'opciones': ['Porque además mide qué tan lejos está cada ficha de su lugar',
                  'Porque siempre vale cero', 'Porque no necesita conocer el estado meta',
                  'Porque cuenta los movimientos ya realizados'],
     'correcta': 0, 'explicacion': 'Manhattan da una estimación más informada (y sigue sin sobreestimar), así que se expanden menos nodos.'},
    {'unidad': 'Búsquedas informadas',
     'pregunta': '¿Qué NO garantiza, en general, un método heurístico?',
     'opciones': ['Encontrar la solución óptima', 'Usar información del problema para orientarse',
                  'Evaluar qué tan prometedor es un estado', 'Reducir la exploración en muchos casos'],
     'correcta': 0, 'explicacion': 'Las heurísticas aceleran la búsqueda, pero en general no aseguran optimalidad ni siquiera encontrar solución.'},
    # Algoritmos genéticos
    {'unidad': 'Algoritmos genéticos',
     'pregunta': '¿En qué se inspiran los algoritmos genéticos para buscar soluciones?',
     'opciones': ['En la selección natural y la genética', 'En el enfriamiento de los metales',
                  'En reglas SI-ENTONCES de un experto', 'En la forma de las neuronas'],
     'correcta': 0, 'explicacion': 'Los más aptos sobreviven y se reproducen; sus características se propagan entre generaciones.'},
    {'unidad': 'Algoritmos genéticos',
     'pregunta': '¿Para qué sirve el operador de mutación en un algoritmo genético?',
     'opciones': ['Para introducir diversidad y evitar estancarse en óptimos locales',
                  'Para elegir a los padres más aptos', 'Para calcular la aptitud de cada individuo',
                  'Para detener el algoritmo'],
     'correcta': 0, 'explicacion': 'Pequeños cambios aleatorios exploran zonas nuevas del espacio que el cruce solo no alcanzaría.'},
    {'unidad': 'Algoritmos genéticos',
     'pregunta': '¿Qué hace el elitismo en un algoritmo genético?',
     'opciones': ['Copia a los mejores individuos sin cambios a la siguiente generación',
                  'Elimina a los mejores para ganar diversidad', 'Muta a todos los individuos',
                  'Escoge a los padres totalmente al azar'],
     'correcta': 0, 'explicacion': 'Así la mejor solución encontrada nunca se pierde.'},
    {'unidad': 'Algoritmos genéticos',
     'pregunta': '¿Por qué un algoritmo genético se considera un método metaheurístico?',
     'opciones': ['Busca soluciones cercanas al óptimo en tiempo razonable, sin garantizar el óptimo',
                  'Siempre encuentra el óptimo global', 'Recorre todas las soluciones posibles',
                  'Solo funciona con funciones lineales'],
     'correcta': 0, 'explicacion': 'A diferencia de los métodos exactos, cambia garantía de optimalidad por eficiencia.'},
    {'unidad': 'Algoritmos genéticos',
     'pregunta': 'En la selección por ruleta, ¿qué determina la probabilidad de que un individuo sea elegido?',
     'opciones': ['Su aptitud dividida entre la suma de todas las aptitudes', 'Su posición en la población',
                  'Su número de genes en 1', 'Un valor igual para todos'],
     'correcta': 0, 'explicacion': 'Cada individuo ocupa una porción de la ruleta proporcional a su aptitud.'},
    # Sistemas expertos
    {'unidad': 'Sistemas expertos',
     'pregunta': '¿Qué función cumple el motor de inferencia en un sistema experto?',
     'opciones': ['Aplicar las reglas sobre los hechos para deducir conclusiones',
                  'Almacenar los hechos del caso actual', 'Entrenar los pesos del sistema',
                  'Dibujar la interfaz de usuario'],
     'correcta': 0, 'explicacion': 'El motor de inferencia decide qué reglas disparar y agrega sus conclusiones a la memoria de trabajo.'},
    {'unidad': 'Sistemas expertos',
     'pregunta': '¿Qué contiene la memoria de trabajo de un sistema experto?',
     'opciones': ['Los hechos del caso actual y las conclusiones que se van deduciendo',
                  'Todas las reglas del experto', 'El código del motor de inferencia', 'Los pesos de una red'],
     'correcta': 0, 'explicacion': 'La base de conocimiento guarda las reglas; la memoria de trabajo, los hechos del problema en curso.'},
    {'unidad': 'Sistemas expertos',
     'pregunta': 'Si varias reglas se pueden disparar a la vez, ¿cómo se llama ese conjunto y qué se hace con él?',
     'opciones': ['Conjunto conflicto; se elige una regla con una estrategia como prioridad o especificidad',
                  'Base de conocimiento; se borran todas', 'Memoria de trabajo; se disparan al azar sin criterio',
                  'Población; se cruzan entre sí'],
     'correcta': 0, 'explicacion': 'La resolución de conflictos decide qué regla se ejecuta primero.'},
    {'unidad': 'Sistemas expertos',
     'pregunta': 'Con la estrategia de especificidad, ¿qué regla se prefiere?',
     'opciones': ['La que tiene más condiciones en su antecedente', 'La que se escribió primero',
                  'La que tiene menos condiciones', 'Una al azar'],
     'correcta': 0, 'explicacion': 'Una regla con más condiciones describe un caso más concreto, así que se considera más específica.'},
    # Agentes
    {'unidad': 'Agentes inteligentes',
     'pregunta': '¿Qué hace que un agente sea racional?',
     'opciones': ['Elegir la mejor acción posible según lo que ha percibido',
                  'Tener una red neuronal interna', 'Comunicarse en lenguaje natural', 'Nunca equivocarse'],
     'correcta': 0, 'explicacion': 'Un agente racional actúa para maximizar su desempeño con la información disponible.'},
    {'unidad': 'Agentes inteligentes',
     'pregunta': '¿Qué distingue a un sistema multiagente de un agente individual?',
     'opciones': ['Varios agentes interactúan, cooperan o compiten para resolver el problema',
                  'Usa un solo sensor', 'No necesita comunicación', 'Siempre es un robot físico'],
     'correcta': 0, 'explicacion': 'Los SMA se basan en organización, coordinación y comunicación entre agentes.'},
    {'unidad': 'Agentes inteligentes',
     'pregunta': 'En un agente basado en LLM, ¿para qué sirven las herramientas (tools)?',
     'opciones': ['Para que el agente actúe fuera del modelo: buscar en la web, consultar bases de datos, etc.',
                  'Para entrenar el modelo desde cero', 'Para reemplazar al modelo de lenguaje',
                  'Para dibujar la interfaz del chat'],
     'correcta': 0, 'explicacion': 'El LLM decide qué herramienta llamar; las herramientas ejecutan las acciones concretas.'},
    {'unidad': 'Agentes inteligentes',
     'pregunta': '¿Qué diferencia a la Agentic AI de la IA generativa usada como simple chat?',
     'opciones': ['Persigue metas de forma autónoma planificando y ejecutando varios pasos',
                  'Solo genera imágenes', 'No usa modelos de lenguaje', 'Responde únicamente a una instrucción a la vez'],
     'correcta': 0, 'explicacion': 'Un agente es proactivo y orientado a metas; la IA generativa por sí sola reacciona a cada instrucción.'},
    # Aplicaciones de los LLM
    {'unidad': 'Aplicaciones de los LLM',
     'pregunta': '¿Cuál es la limitación principal de generar texto con una cadena de Márkov de palabras?',
     'opciones': ['Solo tiene en cuenta la palabra actual, no el contexto largo',
                  'Necesita miles de GPU', 'No puede generar palabras nuevas del vocabulario', 'Siempre genera la misma frase'],
     'correcta': 0, 'explicacion': 'La siguiente palabra depende solo de la actual, así que el texto pierde coherencia en frases largas.'},
    {'unidad': 'Aplicaciones de los LLM',
     'pregunta': '¿Para qué sirve el mensaje con rol "system" al llamar a un LLM?',
     'opciones': ['Para fijar el comportamiento, tono o reglas del asistente',
                  'Para enviar la pregunta del usuario', 'Para guardar la respuesta del modelo', 'Para medir los tokens'],
     'correcta': 0, 'explicacion': 'El mensaje de sistema da instrucciones generales que el modelo sigue en toda la conversación.'},
    {'unidad': 'Aplicaciones de los LLM',
     'pregunta': '¿Qué hace un sistema RAG antes de pedirle la respuesta al LLM?',
     'opciones': ['Busca los fragmentos de documentos más relevantes para la pregunta',
                  'Reentrena el modelo con la pregunta', 'Traduce la pregunta a inglés', 'Sube la temperatura'],
     'correcta': 0, 'explicacion': 'Recupera información y la pone en el prompt para que el modelo responda con esa base.'},
    # IA generativa y LLM
    {'unidad': 'IA generativa y LLM',
     'pregunta': 'En una GAN, ¿qué papel cumple el discriminador?',
     'opciones': ['Distinguir las muestras reales de las generadas', 'Crear muestras nuevas',
                  'Tokenizar el texto de entrada', 'Elegir la temperatura del modelo'],
     'correcta': 0, 'explicacion': 'Generador y discriminador compiten: uno crea, el otro detecta falsificaciones, y ambos mejoran.'},
    {'unidad': 'IA generativa y LLM',
     'pregunta': '¿Qué aporta el mecanismo de atención de los transformers?',
     'opciones': ['Relacionar cada palabra con todas las demás para entender el contexto',
                  'Procesar las palabras estrictamente una por una', 'Eliminar las stop words',
                  'Garantizar que el modelo no alucine'],
     'correcta': 0, 'explicacion': 'La atención pondera qué otras palabras son relevantes para cada una, y lo hace en paralelo.'},
    {'unidad': 'IA generativa y LLM',
     'pregunta': '¿Qué es una alucinación en un LLM?',
     'opciones': ['Una respuesta convincente pero falsa o inventada', 'Un error de conexión con la API',
                  'Una respuesta demasiado corta', 'Un prompt mal escrito por el usuario'],
     'correcta': 0, 'explicacion': 'El modelo genera texto plausible aunque no tenga base real; RAG y verificación ayudan a mitigarlo.'},
    {'unidad': 'IA generativa y LLM',
     'pregunta': '¿Qué diferencia a un modelo generativo de uno discriminativo?',
     'opciones': ['El generativo crea datos nuevos; el discriminativo clasifica o separa datos',
                  'El discriminativo crea imágenes y el generativo no', 'Son exactamente lo mismo',
                  'El generativo no necesita datos de entrenamiento'],
     'correcta': 0, 'explicacion': 'Uno aprende a producir ejemplos parecidos a los datos; el otro, a distinguir entre clases.'},
    {'unidad': 'IA generativa y LLM',
     'pregunta': '¿Qué es un embedding en PLN?',
     'opciones': ['Un vector numérico que representa el significado de una palabra o texto',
                  'Una lista de stop words', 'Un tipo de red adversaria', 'El nombre de un modelo de OpenAI'],
     'correcta': 0, 'explicacion': 'Textos con significado parecido quedan cerca en el espacio vectorial.'},
    # Redes neuronales (parte 1)
    {'unidad': 'Redes neuronales (parte 1)',
     'pregunta': '¿Qué es la "neta" de una neurona artificial?',
     'opciones': ['La suma de cada entrada multiplicada por su peso', 'La salida después de la activación',
                  'El número de neuronas de la capa', 'El error de la red'],
     'correcta': 0, 'explicacion': 'neta = Σ wᵢ·xᵢ (más el sesgo, si lo hay); luego la función de activación produce la salida.'},
    {'unidad': 'Redes neuronales (parte 1)',
     'pregunta': '¿Qué característica tenía la neurona de McCulloch-Pitts original?',
     'opciones': ['Pesos y umbral fijados a mano, sin aprendizaje', 'Aprendía sus pesos con retropropagación',
                  'Usaba activación ReLU', 'Tenía muchas capas ocultas'],
     'correcta': 0, 'explicacion': 'Era un modelo lógico con salida binaria; el aprendizaje de pesos llegó después con el perceptrón.'},
    {'unidad': 'Redes neuronales (parte 1)',
     'pregunta': '¿Qué significa que una red neuronal generalice bien?',
     'opciones': ['Da salidas razonables para entradas que no vio en el entrenamiento',
                  'Memoriza todos los ejemplos', 'Tiene muchísimas neuronas', 'Nunca cambia sus pesos'],
     'correcta': 0, 'explicacion': 'Generalizar es aplicar lo aprendido a casos nuevos.'},
    {'unidad': 'Redes neuronales (parte 1)',
     'pregunta': '¿Para qué sirve la función de activación en una neurona?',
     'opciones': ['Transformar la neta en la salida de la neurona', 'Elegir qué datos de entrenamiento usar',
                  'Inicializar los pesos', 'Medir el tiempo de entrenamiento'],
     'correcta': 0, 'explicacion': 'Funciones como escalón, sigmoide o tanh deciden la salida a partir de la neta.'},
    # Redes neuronales (parte 2)
    {'unidad': 'Redes neuronales (parte 2)',
     'pregunta': '¿Qué es el sobreajuste (overfitting)?',
     'opciones': ['El modelo se ajusta tanto al entrenamiento que falla con datos nuevos',
                  'El modelo no aprende nada de los datos', 'El entrenamiento es demasiado rápido',
                  'La red tiene muy pocas neuronas'],
     'correcta': 0, 'explicacion': 'Aprende particularidades de los ejemplos en lugar de patrones generales.'},
    {'unidad': 'Redes neuronales (parte 2)',
     'pregunta': '¿Para qué se separa un conjunto de validación además del de entrenamiento?',
     'opciones': ['Para controlar el aprendizaje y detectar sobreajuste con datos no vistos',
                  'Para tener más datos de entrenamiento', 'Para inicializar los pesos', 'Para elegir la función de activación al azar'],
     'correcta': 0, 'explicacion': 'Si el error de validación sube mientras el de entrenamiento baja, el modelo está sobreajustando.'},
    {'unidad': 'Redes neuronales (parte 2)',
     'pregunta': '¿Qué hace el algoritmo de retropropagación (backpropagation)?',
     'opciones': ['Propaga el error desde la salida hacia atrás para ajustar los pesos de todas las capas',
                  'Elige la mejor arquitectura automáticamente', 'Genera nuevos datos de entrenamiento',
                  'Calcula la salida sin modificar los pesos'],
     'correcta': 0, 'explicacion': 'Usa el gradiente del error para saber cuánto contribuyó cada peso y corregirlo.'},
    {'unidad': 'Redes neuronales (parte 2)',
     'pregunta': 'Si la tasa de aprendizaje es demasiado grande, ¿qué suele pasar?',
     'opciones': ['Los pesos oscilan o divergen y el error no baja de forma estable',
                  'El entrenamiento se vuelve más preciso', 'La red deja de tener sesgo', 'No cambia nada'],
     'correcta': 0, 'explicacion': 'Pasos muy grandes "saltan" por encima del mínimo del error.'},
]


def normalizar(texto: str) -> str:
    texto = unicodedata.normalize('NFD', texto.lower().strip())
    return ''.join(c for c in texto if unicodedata.category(c) != 'Mn')


def _barajar(pregunta: dict, rng: random.Random) -> dict:
    """Desordena las opciones para que la correcta no quede siempre en la misma posición."""
    opciones = list(enumerate(pregunta['opciones']))
    if pregunta.get('orden') == 'numerico':  # p. ej. valores de una heurística: de menor a mayor
        opciones.sort(key=lambda par: float(par[1].replace(',', '.')))
    elif pregunta.get('orden') == 'alfabetico':  # p. ej. I1..I4 o nodos A..J: en su orden natural
        opciones.sort(key=lambda par: par[1])
    else:
        rng.shuffle(opciones)
    return {
        'pregunta': pregunta['pregunta'],
        'opciones': [texto for _, texto in opciones],
        'correcta': [i for i, _ in opciones].index(pregunta['correcta']),
        'explicacion': pregunta.get('explicacion', ''),
    }


def _es_valida(p) -> bool:
    if not (isinstance(p, dict) and isinstance(p.get('pregunta'), str) and p['pregunta'].strip()
            and isinstance(p.get('opciones'), list) and len(p['opciones']) == 4
            and isinstance(p.get('correcta'), int) and 0 <= p['correcta'] <= 3):
        return False
    opciones = [str(o).strip() for o in p['opciones']]
    if any(not o for o in opciones) or len({normalizar(o) for o in opciones}) < 4:
        return False
    texto = ' '.join([p['pregunta'], *opciones, str(p.get('explicacion', ''))])
    return not PATRON_PROHIBIDO.search(texto)


def _extraer_json(texto: str) -> list[dict]:
    coincidencia = re.search(r'\[.*\]', texto, re.S)
    if not coincidencia:
        raise ValueError('La respuesta del LLM no contiene un arreglo JSON')
    datos = json.loads(coincidencia.group(0))
    validas = []
    for p in datos if isinstance(datos, list) else []:
        if _es_valida(p):
            p['opciones'] = [str(o).strip() for o in p['opciones']]
            validas.append(p)
        else:
            logger.info('Pregunta del LLM descartada: %s', str(p)[:160])
    if not validas:
        raise ValueError('El JSON no contiene preguntas válidas')
    return validas


def _limpiar_fragmento(texto: str) -> str:
    """Quita la cabecera "[Unidad, diapositiva N]" para que el LLM no la copie en las preguntas."""
    return re.sub(r'^\[[^\]]*diapositiva[^\]]*\]\s*', '', texto.strip(), flags=re.I)


def _plan(unidad: str, n: int, rng: random.Random) -> list[tuple[str, str, str]]:
    """Elige (unidad, subtema, tipo) para cada pregunta del LLM, variando temas y tipos."""
    unidades = [unidad] * n if unidad in TEMARIO else rng.sample(list(TEMARIO), n)
    tipos = ['concepto', 'funcionamiento', 'aplicacion', 'comparacion']
    rng.shuffle(tipos)
    # Siempre al menos una pregunta de aplicación
    if 'aplicacion' not in tipos[:n]:
        tipos[0] = 'aplicacion'
    plan, usados = [], set()
    for i, u in enumerate(unidades):
        candidatos = [s for s in TEMARIO[u] if s not in usados] or TEMARIO[u]
        subtema = rng.choice(candidatos)
        usados.add(subtema)
        plan.append((u, subtema, tipos[i % len(tipos)]))
    return plan


def _contexto(plan, rag) -> str:
    partes, vistos = [], set()
    for u, subtema, _ in plan:
        try:
            docs = rag.run_retrieval(question=f'{u}: {subtema}', k=4)
        except Exception as error:
            logger.warning('Fallo al recuperar contexto para el quiz: %s', error)
            continue
        docs = [d for d in docs if d.metadata.get('unidad') == u] or docs
        for d in docs[:2]:
            texto = _limpiar_fragmento(d.page_content)
            if texto and texto not in vistos:
                vistos.add(texto)
                partes.append(texto[:1200])
    return '\n---\n'.join(partes)[:6000]


def _preguntas_llm(unidad: str, n: int, rag, llms: list, rng: random.Random) -> list[dict]:
    if n <= 0 or not llms:
        return []
    plan = _plan(unidad, n, rng)
    texto_plan = '\n'.join(f'{i + 1}. Tipo: {tipo}. Unidad: {u}. Tema: {subtema}.'
                           for i, (u, subtema, tipo) in enumerate(plan))
    texto_tipos = '\n'.join(f'- {k}: {v}' for k, v in TIPOS.items())
    prompt = PROMPT_QUIZ.format(n=n, plan=texto_plan, tipos=texto_tipos,
                                contexto=_contexto(plan, rag) or '(sin material: usa tu conocimiento del tema)')
    for llm in llms:
        try:
            return _extraer_json(llm.predict(prompt))[:n]
        except Exception as error:  # se prueba con el siguiente modelo
            logger.warning('No se pudo generar el quiz con %s: %s', getattr(llm, 'name', llm), error)
    return []


def _del_banco(unidad: str, n: int, rng: random.Random, excluir: set[str]) -> list[dict]:
    banco = [p for p in BANCO_RESPALDO if p['pregunta'] not in excluir]
    rng.shuffle(banco)
    if unidad == 'Todas las unidades':  # una pregunta por unidad distinta, para variar temas
        elegidas, unidades = [], set()
        for p in banco:
            if p['unidad'] not in unidades:
                elegidas.append(p)
                unidades.add(p['unidad'])
        return elegidas[:n]
    propias = [p for p in banco if p['unidad'] == unidad]
    return (propias + [p for p in banco if p['unidad'] != unidad])[:n]


def generar_quiz(unidad: str, rag, llms: list, n: int = NUM_PREGUNTAS) -> tuple[list[dict], str]:
    """Genera n preguntas sobre la unidad. Devuelve (preguntas, origen).

    origen es 'llm' si el LLM aportó preguntas, o 'respaldo' si solo se usaron ejercicios y banco.
    """
    rng = random.Random()
    preguntas = ejercicios.generar(unidad, min(NUM_EJERCICIOS, n), rng)
    conceptuales = _preguntas_llm(unidad, n - len(preguntas), rag, llms, rng)
    origen = 'llm' if conceptuales else 'respaldo'
    faltan = n - len(preguntas) - len(conceptuales)
    if faltan > 0:
        conceptuales += _del_banco(unidad, faltan, rng, {p['pregunta'] for p in conceptuales})
    faltan = n - len(preguntas) - len(conceptuales)
    if faltan > 0:  # último recurso: más ejercicios
        preguntas += ejercicios.generar(unidad, faltan, rng)
    # Orden: se intercalan preguntas conceptuales y ejercicios (empezando por una conceptual)
    mezcla = []
    while conceptuales or preguntas:
        if conceptuales:
            mezcla.append(conceptuales.pop(0))
        if preguntas:
            mezcla.append(preguntas.pop(0))
    return [_barajar(p, rng) for p in mezcla[:n]], origen


def opciones_con_letra(pregunta: dict) -> list[str]:
    # Los botones muestran texto plano: se quitan marcas de Markdown que pueda traer el LLM
    return [f"{LETRAS[i]}) {re.sub(r'[`*_]', '', texto)}" for i, texto in enumerate(pregunta['opciones'])]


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
