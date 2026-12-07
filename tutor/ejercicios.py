"""Ejercicios de aplicación generados y resueltos en Python para el quiz.

Cada generador inventa datos nuevos (población, frontera, árbol, reglas, pesos...) y calcula la
respuesta correcta con código, así que la respuesta SIEMPRE es correcta y cada quiz es distinto.
Las preguntas no hacen referencia a las diapositivas: todo lo necesario viene en el enunciado.
"""
from __future__ import annotations

import random

LETRAS_NODOS = 'ABCDEFGHIJKLMN'


# ---------------------------------------------------------------- utilidades
def _armar(unidad: str, pregunta: str, correcta: str, distractores: list[str], explicacion: str,
           relleno=None, orden: str | None = None) -> dict:
    """Arma la pregunta con la correcta en la posición 0 (quiz._barajar la desordena después).

    Quita distractores repetidos o iguales a la correcta y, si faltan, los pide a `relleno()`.
    """
    opciones = [correcta]
    for d in distractores:
        if d not in opciones:
            opciones.append(d)
        if len(opciones) == 4:
            break
    intentos = 0
    while len(opciones) < 4 and relleno and intentos < 50:
        d = relleno()
        if d not in opciones:
            opciones.append(d)
        intentos += 1
    if len(opciones) < 4:
        raise ValueError('No se pudieron generar 4 opciones distintas')
    return {'unidad': unidad, 'tipo': 'ejercicio', 'pregunta': pregunta, 'opciones': opciones,
            'correcta': 0, 'explicacion': explicacion, 'orden': orden}


def _num(x: float) -> str:
    """Número corto en formato latino (coma decimal), sin ceros sobrantes."""
    texto = f'{x:.2f}'.rstrip('0').rstrip('.')
    return texto.replace('.', ',') if texto not in ('-0',) else '0'


def _p(x) -> str:
    """Número para fórmulas: los negativos van entre paréntesis."""
    texto = _num(x) if isinstance(x, float) else str(x)
    return f'({texto})' if texto.startswith('-') else texto


def _bits(rng: random.Random, n: int) -> str:
    return ''.join(rng.choice('01') for _ in range(n))


# ---------------------------------------------------------------- Algoritmos genéticos
def ag_ruleta(rng: random.Random) -> dict:
    # 4 aptitudes enteras que suman 20, así las probabilidades son múltiplos de 0,05
    while True:
        aptitudes = [rng.randint(2, 8) for _ in range(3)]
        ultimo = 20 - sum(aptitudes)
        if 2 <= ultimo <= 8:
            aptitudes.append(ultimo)
            break
    cromosomas = set()
    while len(cromosomas) < 4:
        cromosomas.add(_bits(rng, 6))
    cromosomas = list(cromosomas)
    probs = [a / 20 for a in aptitudes]
    acumuladas, s = [], 0.0
    for p in probs:
        s += p
        acumuladas.append(round(s, 2))
    elegido = rng.randrange(4)
    bajo = acumuladas[elegido - 1] if elegido else 0.0
    alto = acumuladas[elegido]
    r = round(rng.uniform(bajo + 0.01, alto - 0.01), 2)
    tabla = '\n'.join(f'| I{i + 1} | {cromosomas[i]} | {aptitudes[i]} |' for i in range(4))
    pregunta = (f'Un algoritmo genético usa **selección por ruleta**. Esta es la población actual:\n\n'
                f'| Individuo | Cromosoma | Aptitud |\n|---|---|---|\n{tabla}\n\n'
                f'Si el número aleatorio es **r = {_num(r)}** y la ruleta se recorre en el orden de la tabla '
                f'(probabilidad acumulada), ¿qué individuo se selecciona?')
    nombres = [f'I{i + 1} ({cromosomas[i]})' for i in range(4)]
    explicacion = ('Probabilidad = aptitud / suma de aptitudes (20): '
                   + '; '.join(f'I{i + 1} = {_num(probs[i])}' for i in range(4))
                   + '. Acumuladas: ' + '; '.join(_num(a) for a in acumuladas)
                   + f'. El primer acumulado mayor o igual a {_num(r)} es el de **I{elegido + 1}**.')
    return _armar('Algoritmos genéticos', pregunta, nombres[elegido],
                  [n for i, n in enumerate(nombres) if i != elegido], explicacion, orden='alfabetico')


def ag_torneo(rng: random.Random) -> dict:
    aptitudes = rng.sample(range(2, 30), 4)
    objetivo = rng.choice(['maximizar', 'minimizar'])
    mejor = max if objetivo == 'maximizar' else min
    t1, t2 = (0, 2), (1, 3)
    if rng.random() < 0.5:
        t1, t2 = (0, 3), (1, 2)
    g1 = mejor(t1, key=lambda i: aptitudes[i])
    g2 = mejor(t2, key=lambda i: aptitudes[i])
    p1 = t1[0] if g1 == t1[1] else t1[1]
    p2 = t2[0] if g2 == t2[1] else t2[1]
    lista = ', '.join(f'I{i + 1} = {aptitudes[i]}' for i in range(4))
    pregunta = (f'Se quiere **{objetivo}** la función objetivo y se usa **selección por torneo** de tamaño 2. '
                f'Valores de la función: {lista}. Torneo 1: I{t1[0] + 1} contra I{t1[1] + 1}. '
                f'Torneo 2: I{t2[0] + 1} contra I{t2[1] + 1}. ¿Qué individuos quedan como padres?')
    explicacion = (f'En cada torneo gana el individuo con mejor valor (al {objetivo}, el '
                   f'{"mayor" if objetivo == "maximizar" else "menor"}): I{g1 + 1} y I{g2 + 1}.')
    return _armar('Algoritmos genéticos', pregunta, f'I{g1 + 1} e I{g2 + 1}',
                  [f'I{p1 + 1} e I{p2 + 1}', f'I{g1 + 1} e I{p2 + 1}', f'I{p1 + 1} e I{g2 + 1}'], explicacion)


def ag_cruce(rng: random.Random) -> dict:
    while True:
        padre1, padre2 = _bits(rng, 8), _bits(rng, 8)
        k = rng.randint(2, 6)
        hijo = padre1[:k] + padre2[k:]
        distractores = [padre2[:k] + padre1[k:], padre1[:k - 1] + padre2[k - 1:],
                        padre1[:k + 1] + padre2[k + 1:]]
        if len({hijo, *distractores}) == 4 and hijo not in (padre1, padre2):
            break
    pregunta = (f'Se aplica **cruce de un punto** entre los padres P1 = `{padre1}` y P2 = `{padre2}`, '
                f'con el punto de corte después del gen {k}. ¿Cuál es el hijo que conserva los primeros '
                f'{k} genes de P1?')
    explicacion = (f'El hijo toma los genes 1 a {k} de P1 (`{padre1[:k]}`) y del {k + 1} en adelante de P2 '
                   f'(`{padre2[k:]}`): `{hijo}`.')
    return _armar('Algoritmos genéticos', pregunta, hijo, distractores, explicacion)


def ag_mutacion(rng: random.Random) -> dict:
    while True:
        cromosoma = _bits(rng, 8)
        p = rng.randint(2, 7)
        if p != 9 - p:  # contar desde la derecha debe dar otra posición
            break

    def voltear(c, pos):
        i = pos - 1
        return c[:i] + ('1' if c[i] == '0' else '0') + c[i + 1:]

    mutado = voltear(cromosoma, p)
    posiciones = [9 - p] + [q for q in (p + 1, p - 1, 1, 8) if q not in (p, 9 - p)]
    distractores = [voltear(cromosoma, q) for q in posiciones]
    pregunta = (f'Al cromosoma `{cromosoma}` se le aplica **mutación bit a bit** en el gen {p} '
                f'(contando desde la izquierda, empezando en 1). ¿Cómo queda?')
    explicacion = (f'La mutación binaria invierte el valor del gen elegido (0→1 o 1→0); solo cambia el gen {p}: '
                   f'`{mutado}`.')
    return _armar('Algoritmos genéticos', pregunta, mutado, distractores, explicacion)


# ---------------------------------------------------------------- Búsquedas informadas
def busqueda_frontera(rng: random.Random) -> dict:
    nodos = rng.sample(LETRAS_NODOS[1:10], 4)
    while True:
        g = [rng.randint(1, 9) for _ in range(4)]
        h = [rng.randint(0, 9) for _ in range(4)]
        f = [a + b for a, b in zip(g, h)]
        if (f.count(min(f)) == 1 and h.count(min(h)) == 1 and g.count(min(g)) == 1
                and len({f.index(min(f)), h.index(min(h)), g.index(min(g))}) == 3):
            break
    algoritmo = rng.choice(['a_estrella', 'voraz'])
    lista = '\n'.join(f'- Nodo **{n}**: g = {g[i]}, h = {h[i]}' for i, n in enumerate(nodos))
    if algoritmo == 'a_estrella':
        elegido = f.index(min(f))
        nombre = '**A\\***'
        explicacion = ('A* expande el nodo con menor f(n) = g(n) + h(n): '
                       + '; '.join(f'f({n}) = {g[i]} + {h[i]} = {f[i]}' for i, n in enumerate(nodos))
                       + f'. El menor es **{nodos[elegido]}**.')
    else:
        elegido = h.index(min(h))
        nombre = '**primero el mejor (voraz)**'
        explicacion = (f'La búsqueda voraz solo mira la heurística h(n) e ignora el costo acumulado g(n); '
                       f'el menor h es el de **{nodos[elegido]}** (h = {h[elegido]}).')
    pregunta = (f'En la frontera de una búsqueda hay estos nodos (g = costo acumulado desde el inicio, '
                f'h = estimación hasta la meta):\n\n{lista}\n\n¿Qué nodo expande ahora la búsqueda {nombre}?')
    return _armar('Búsquedas informadas', pregunta, f'Nodo {nodos[elegido]}',
                  [f'Nodo {n}' for i, n in enumerate(nodos) if i != elegido], explicacion, orden='alfabetico')


META_PUZZLE = (1, 2, 3, 8, 0, 4, 7, 6, 5)


def _h1(estado, meta=META_PUZZLE) -> int:
    return sum(1 for i, v in enumerate(estado) if v and v != meta[i])


def _h2(estado, meta=META_PUZZLE) -> int:
    pos = {v: divmod(i, 3) for i, v in enumerate(meta)}
    total = 0
    for i, v in enumerate(estado):
        if v:
            f, c = divmod(i, 3)
            total += abs(f - pos[v][0]) + abs(c - pos[v][1])
    return total


def _mezclar_puzzle(rng: random.Random, pasos: int):
    estado, anterior = list(META_PUZZLE), None
    for _ in range(pasos):
        i = estado.index(0)
        f, c = divmod(i, 3)
        vecinos = [nf * 3 + nc for nf, nc in ((f - 1, c), (f + 1, c), (f, c - 1), (f, c + 1))
                   if 0 <= nf < 3 and 0 <= nc < 3 and nf * 3 + nc != anterior]
        j = rng.choice(vecinos)
        estado[i], estado[j] = estado[j], estado[i]
        anterior = i
    return tuple(estado)


def _tablero(estado) -> list[str]:
    celdas = [str(v) if v else '_' for v in estado]
    return [' '.join(celdas[k:k + 3]) for k in (0, 3, 6)]


def heuristica_8puzzle(rng: random.Random) -> dict:
    while True:
        estado = _mezclar_puzzle(rng, rng.randint(4, 9))
        h1, h2 = _h1(estado), _h2(estado)
        if h1 >= 2 and h2 != h1:
            break
    cual = rng.choice(['h1', 'h2'])
    actual, meta = _tablero(estado), _tablero(META_PUZZLE)
    dibujo = '\n'.join(f'{a}      {m}' for a, m in zip(actual, meta))
    if cual == 'h1':
        descripcion = '**h1 = número de fichas descolocadas** (el hueco no cuenta)'
        correcta, otra = h1, h2
        explicacion = (f'Se cuentan las fichas que no están en su casilla de la meta: {h1}. '
                       f'(La distancia Manhattan, h2, daría {h2}.)')
    else:
        descripcion = '**h2 = suma de distancias Manhattan** de cada ficha a su posición en la meta'
        correcta, otra = h2, h1
        explicacion = (f'Se suman filas + columnas que separan cada ficha de su casilla meta: {h2}. '
                       f'(Contar solo fichas descolocadas, h1, daría {h1}.)')
    pregunta = (f'8-puzle (el _ es el hueco). Estado actual (izquierda) y estado meta (derecha):\n\n'
                f'```\n{dibujo}\n```\n\n¿Cuánto vale {descripcion} para el estado actual?')
    distractores = [str(otra), str(correcta + 1), str(max(correcta - 1, 0)), str(correcta + 2)]
    return _armar('Búsquedas informadas', pregunta, str(correcta), distractores, explicacion, orden='numerico')


# ---------------------------------------------------------------- Búsquedas no informadas
def _arbol(rng: random.Random):
    """Árbol pequeño con letras desordenadas para que el orden alfabético no delate la respuesta."""
    while True:
        letras = list(LETRAS_NODOS[:9])
        raiz = 'A'
        resto = letras[1:]
        rng.shuffle(resto)
        hijos, cola, usados = {raiz: []}, [raiz], 0
        nivel = {raiz: 0}
        while cola and usados < len(resto):
            nodo = cola.pop(0)
            cantidad = rng.choice([2, 2, 3]) if nivel[nodo] == 0 else rng.choice([0, 1, 2, 2])
            if nivel[nodo] >= 2:
                cantidad = 0
            for _ in range(cantidad):
                if usados >= len(resto):
                    break
                h = resto[usados]
                usados += 1
                hijos[nodo].append(h)
                hijos[h] = []
                nivel[h] = nivel[nodo] + 1
                cola.append(h)
        if 6 <= len(hijos) <= 9 and max(nivel.values()) == 2:
            return hijos


def _anchura(hijos, raiz='A', invertir=False):
    orden, cola = [], [raiz]
    while cola:
        n = cola.pop(0)
        orden.append(n)
        cola.extend(reversed(hijos[n]) if invertir else hijos[n])
    return orden


def _profundidad(hijos, raiz='A', invertir=False):
    orden, pila = [], [raiz]
    while pila:
        n = pila.pop()
        orden.append(n)
        pila.extend(hijos[n] if invertir else reversed(hijos[n]))
    return orden


def recorrido_arbol(rng: random.Random) -> dict:
    hijos = _arbol(rng)
    estrategia = rng.choice(['anchura', 'profundidad'])
    descripcion = '\n'.join(f'- {n} → {", ".join(hs)}' for n, hs in hijos.items() if hs)
    bfs, dfs = _anchura(hijos), _profundidad(hijos)
    bfs_inv, dfs_inv = _anchura(hijos, invertir=True), _profundidad(hijos, invertir=True)
    texto = lambda o: ', '.join(o)  # noqa: E731
    if estrategia == 'anchura':
        correcta, distractores = bfs, [dfs, bfs_inv, dfs_inv]
        explicacion = ('Primero en anchura usa una cola FIFO: visita todo un nivel antes de bajar al siguiente '
                       f'(de izquierda a derecha): {texto(bfs)}.')
        nombre = '**primero en anchura (BFS)**'
    else:
        correcta, distractores = dfs, [bfs, dfs_inv, bfs_inv]
        explicacion = ('Primero en profundidad usa una pila LIFO: baja por la rama más a la izquierda hasta el '
                       f'fondo antes de retroceder: {texto(dfs)}.')
        nombre = '**primero en profundidad (DFS)**'
    pregunta = (f'Este es un árbol de búsqueda (los hijos se generan de izquierda a derecha):\n\n{descripcion}\n\n'
                f'Si no hay meta y se recorre todo el árbol desde A, ¿en qué orden visita los nodos la búsqueda '
                f'{nombre}?')

    def relleno():
        o = correcta[1:]
        rng.shuffle(o)
        return texto(['A'] + o)
    return _armar('Búsquedas no informadas', pregunta, texto(correcta), [texto(d) for d in distractores],
                  explicacion, relleno)


# ---------------------------------------------------------------- Sistemas expertos
def encadenamiento_adelante(rng: random.Random) -> dict:
    x, y, z, p, q, w, v = rng.sample('ABCDEFGHJKMPRST', 7)
    reglas = [f'SI {x} y {y} ENTONCES {p}', f'SI {p} ENTONCES {q}',
              f'SI {q} y {z} ENTONCES {w}', f'SI {w} ENTONCES {v}']
    rng.shuffle(reglas)
    lista = '\n'.join(f'- R{i + 1}: {r}' for i, r in enumerate(reglas))
    conj = lambda *h: '{' + ', '.join(sorted(h)) + '}'  # noqa: E731
    pregunta = (f'Un sistema experto tiene estas reglas:\n\n{lista}\n\nLa memoria de trabajo empieza con los '
                f'hechos **{x}** y **{y}**. Si el motor de inferencia aplica **encadenamiento hacia adelante** '
                f'hasta que ninguna regla nueva se pueda disparar, ¿qué hechos quedan en la memoria de trabajo?')
    explicacion = (f'Con {x} y {y} se dispara la regla que concluye {p}; con {p}, la que concluye {q}. '
                   f'La regla que pide {q} y {z} no se dispara porque {z} nunca se cumple, así que tampoco '
                   f'se obtienen {w} ni {v}.')
    return _armar('Sistemas expertos', pregunta, conj(x, y, p, q),
                  [conj(x, y, p), conj(x, y, p, q, w), conj(x, y, p, q, w, v)], explicacion)


REGLAS_DIAGNOSTICO = [
    ('Diagnóstico grave', 10, ('fiebre alta', 'dolor de pecho'), 'y'),
    ('Posible gripe', 7, ('fiebre alta', 'dolor muscular'), 'y'),
    ('Diagnóstico moderado', 5, ('fiebre alta', 'tos'), 'o'),
    ('Posible resfriado', 3, ('tos', 'dolor de garganta'), 'y'),
    ('Diagnóstico leve', 1, (), 'siempre'),
]
SINTOMAS = ['fiebre alta', 'dolor de pecho', 'dolor muscular', 'tos', 'dolor de garganta']


def _activa(regla, sintomas) -> bool:
    _, _, conds, tipo = regla
    if tipo == 'siempre':
        return True
    if tipo == 'y':
        return all(c in sintomas for c in conds)
    return any(c in sintomas for c in conds)


def conflicto_prioridad(rng: random.Random) -> dict:
    while True:
        sintomas = set(rng.sample(SINTOMAS, rng.randint(1, 3)))
        activas = [r for r in REGLAS_DIAGNOSTICO if _activa(r, sintomas)]
        if len(activas) >= 3:
            break
    ganadora = max(activas, key=lambda r: r[1])
    def describir(r):
        if r[3] == 'siempre':
            return f'- **{r[0]}** (prioridad {r[1]}): siempre aplica (regla por defecto)'
        return f'- **{r[0]}** (prioridad {r[1]}): SI {f" {r[3]} ".join(r[2])}'
    lista = '\n'.join(describir(r) for r in REGLAS_DIAGNOSTICO)
    otras = [r[0] for r in REGLAS_DIAGNOSTICO if r is not ganadora]
    no_activas = [r[0] for r in REGLAS_DIAGNOSTICO if r not in activas]
    activas_perdedoras = [r[0] for r in activas if r is not ganadora]
    distractores = activas_perdedoras + no_activas + otras
    pregunta = (f'Un sistema experto médico resuelve los conflictos eligiendo la regla activa de **mayor '
                f'prioridad**. Reglas:\n\n{lista}\n\nUn paciente presenta: **{", ".join(sorted(sintomas))}**. '
                f'¿Qué diagnóstico entrega el sistema?')
    explicacion = (f'Se activan: {", ".join(f"{r[0]} ({r[1]})" for r in activas)}. Entre ellas forman el conjunto '
                   f'conflicto y gana la de mayor prioridad: **{ganadora[0]}**.')
    return _armar('Sistemas expertos', pregunta, ganadora[0], distractores, explicacion)


# ---------------------------------------------------------------- Redes neuronales
def neurona_umbral(rng: random.Random) -> dict:
    while True:
        x = [rng.randint(0, 1) for _ in range(3)]
        w = [rng.choice([-1, 1, 2, 3]) for _ in range(3)]
        umbral = rng.randint(1, 4)
        neta = sum(a * b for a, b in zip(x, w))
        if abs(neta - umbral) <= 2 and sum(x) >= 2:
            break
    salida = 1 if neta >= umbral else 0
    otra = 1 - salida
    pregunta = (f'Una neurona tipo McCulloch-Pitts tiene entradas x = ({", ".join(map(str, x))}), pesos '
                f'w = ({", ".join(map(str, w))}) y umbral θ = {umbral}. Usa función escalón: salida 1 si '
                f'neta ≥ θ, si no 0. ¿Cuál es la neta y la salida?')
    explicacion = (f'neta = Σ wᵢ·xᵢ = ' + ' + '.join(f'{_p(b)}·{_p(a)}' for a, b in zip(x, w))
                   + f' = {neta}. Como {neta} {"≥" if salida else "<"} {umbral}, la salida es {salida}.')
    op = lambda n, s: f'neta = {n}, salida = {s}'  # noqa: E731
    return _armar('Redes neuronales (parte 1)', pregunta, op(neta, salida),
                  [op(neta, otra), op(neta + 1, otra), op(neta - 1, salida), op(sum(w), otra)], explicacion)


COMPUERTAS = [
    ((1, 1), 2, 'AND', 'solo se alcanza el umbral 2 cuando ambas entradas valen 1'),
    ((1, 1), 1, 'OR', 'basta con que una entrada valga 1 para alcanzar el umbral 1'),
    ((-1, -1), -1, 'NAND', 'la neta solo baja de -1 (a -2) cuando ambas entradas valen 1'),
    ((-1, -1), 0, 'NOR', 'la neta solo alcanza 0 cuando ambas entradas valen 0'),
]


def compuerta_logica(rng: random.Random) -> dict:
    (w1, w2), umbral, nombre, razon = rng.choice(COMPUERTAS)
    filas = []
    for a in (0, 1):
        for b in (0, 1):
            filas.append(f'({a},{b})→{1 if a * w1 + b * w2 >= umbral else 0}')
    pregunta = (f'Una neurona de dos entradas binarias tiene pesos w1 = {w1}, w2 = {w2}, umbral θ = {umbral} y '
                f'función escalón (salida 1 si neta ≥ θ). ¿Qué función lógica implementa?')
    explicacion = f'Tabla: {", ".join(filas)}. Es **{nombre}**: {razon}.'
    return _armar('Redes neuronales (parte 1)', pregunta, nombre,
                  ['XOR'] + [c[2] for c in COMPUERTAS if c[2] != nombre], explicacion)


def activacion_salida(rng: random.Random) -> dict:
    while True:
        x = [rng.choice([-2, -1, 1, 2, 3]) for _ in range(2)]
        w = [rng.choice([-1.0, -0.5, 0.5, 1.0, 2.0]) for _ in range(2)]
        b = rng.choice([-1.0, -0.5, 0.0, 0.5, 1.0])
        neta = round(x[0] * w[0] + x[1] * w[1] + b, 2)
        if neta != 0:
            break
    funcion = rng.choice(['escalón', 'lineal', 'ReLU'])
    valores = {'escalón': 1 if neta >= 0 else 0, 'lineal': neta, 'ReLU': max(0.0, neta)}
    correcta = valores[funcion]
    pregunta = (f'Una neurona recibe x = ({x[0]}, {x[1]}) con pesos w = ({_num(w[0])}, {_num(w[1])}) y sesgo '
                f'b = {_num(b)}. Si usa función de activación **{funcion}**, ¿cuál es su salida?')
    explicacion = (f'neta = {_p(w[0])}·{_p(x[0])} + {_p(w[1])}·{_p(x[1])} + {_p(b)} = {_num(neta)}. '
                   + {'escalón': 'El escalón da 1 si neta ≥ 0 y 0 si es negativa',
                      'lineal': 'La lineal devuelve la neta tal cual',
                      'ReLU': 'ReLU devuelve max(0, neta)'}[funcion]
                   + f': **{_num(correcta)}**.')
    distractores = [_num(v) for k, v in valores.items() if k != funcion] + [_num(-neta), _num(neta - b),
                                                                            _num(abs(neta) + 1)]
    return _armar('Redes neuronales (parte 2)', pregunta, _num(correcta), distractores, explicacion,
                  lambda: _num(correcta + rng.choice([-2, -1.5, -1, -0.5, 0.5, 1, 1.5, 2])))


def actualizar_peso(rng: random.Random) -> dict:
    while True:
        w = rng.choice([0.2, 0.3, 0.4, 0.5, 0.6, 0.8, -0.2, -0.4])
        alfa = rng.choice([0.1, 0.2, 0.5])
        x = rng.choice([1, 2, 3])
        d, y = rng.choice([(1, 0), (0, 1)])
        nuevo = round(w + alfa * (d - y) * x, 2)
        signo = round(w - alfa * (d - y) * x, 2)
        sin_alfa = round(w + (d - y) * x, 2)
        if len({nuevo, signo, sin_alfa, w}) == 4:
            break
    pregunta = (f'Se entrena un perceptrón con la regla **wᵢ ← wᵢ + α·(d − y)·xᵢ**. Para un patrón con '
                f'x₁ = {x}, la salida deseada es d = {d} y la red produjo y = {y}. Si w₁ = {_num(w)} y la tasa '
                f'de aprendizaje es α = {_num(alfa)}, ¿cuál es el nuevo w₁?')
    explicacion = (f'Error = d − y = {d - y}. Δw₁ = {_num(alfa)}·({d - y})·{x} = {_num(alfa * (d - y) * x)}, '
                   f'así que w₁ = {_num(w)} + ({_num(alfa * (d - y) * x)}) = **{_num(nuevo)}**. El peso se mueve '
                   f'en la dirección que reduce el error.')
    return _armar('Redes neuronales (parte 2)', pregunta, _num(nuevo),
                  [_num(signo), _num(sin_alfa), _num(w)], explicacion)


# ---------------------------------------------------------------- LLM e IA generativa
ANIMALES = ['perro', 'gato', 'ratón', 'loro']
VERBOS = ['corre', 'duerme', 'come', 'salta']


def cadena_markov(rng: random.Random) -> dict:
    while True:
        frases = [(rng.choice(ANIMALES[:3]), rng.choice(VERBOS[:3])) for _ in range(rng.choice([3, 4, 5]))]
        animales = [a for a, _ in frases]
        objetivo = rng.choice(animales)
        cuenta = animales.count(objetivo)
        total = len(frases)
        if cuenta < total:
            break
    corpus = ' / '.join(f'el {a} {v}' for a, v in frases)
    pregunta = (f'Un generador de texto usa una **cadena de Márkov** de palabras (la siguiente palabra depende '
                f'solo de la actual) entrenada con estas frases: _{corpus}_. ¿Cuál es la probabilidad de que '
                f'después de "el" venga "{objetivo}"?')
    fr = lambda a, b: f'{a}/{b} ({round(100 * a / b)} %)'  # noqa: E731
    correcta = fr(cuenta, total)
    palabras = 3 * total
    otros = [a for a in range(0, total + 1) if a != cuenta]
    rng.shuffle(otros)
    distractores = [fr(cuenta, palabras)] + [fr(a, total) for a in otros[:2]] + [fr(cuenta, total + 1)]
    explicacion = (f'"el" aparece {total} veces y en {cuenta} de ellas le sigue "{objetivo}", así que '
                   f'P({objetivo} | el) = {correcta}.')

    def relleno():
        return fr(rng.randint(0, total), total + rng.randint(1, 3))
    return _armar(rng.choice(['Aplicaciones de los LLM', 'IA generativa y LLM']), pregunta, correcta,
                  distractores, explicacion, relleno)


ESCENARIOS_PARAMETROS = [
    ('Un tutor debe dar respuestas factuales y casi iguales cada vez que se repite la pregunta.',
     'temperature baja (≈0,2)', 'Una temperatura baja reduce la aleatoriedad al elegir el siguiente token.'),
    ('Una app escribe cuentos y poemas y se quiere que cada texto sea creativo y distinto.',
     'temperature alta (≈0,9)', 'Una temperatura alta aumenta la aleatoriedad y la creatividad.'),
    ('En pruebas se quieren respuestas cortas para gastar pocos tokens.',
     'max_tokens pequeño', 'max_tokens limita la longitud máxima de la respuesta.'),
    ('Un ensayo generado repite las mismas frases una y otra vez.',
     'frequency_penalty positivo', 'frequency_penalty penaliza los tokens que ya aparecieron muchas veces.'),
    ('Un chat debe mostrar la respuesta palabra a palabra mientras se genera.',
     'stream = true', 'stream entrega la respuesta por partes a medida que se genera.'),
    ('La generación debe detenerse en cuanto el modelo escriba "Pregunta:".',
     'stop = ["Pregunta:"]', 'stop define cadenas que cortan la generación.'),
]


def parametro_llm(rng: random.Random) -> dict:
    escenario, correcta, razon = rng.choice(ESCENARIOS_PARAMETROS)
    otras = [c for _, c, _ in ESCENARIOS_PARAMETROS if c != correcta]
    rng.shuffle(otras)
    pregunta = f'Al llamar a un LLM por API: {escenario} ¿Qué parámetro ajustarías?'
    return _armar('Aplicaciones de los LLM', pregunta, correcta, otras, razon)


ESCENARIOS_AGENTES = [
    ('Un termostato enciende la calefacción solo cuando la temperatura que mide en ese instante baja de 18 °C; '
     'no guarda nada del pasado.', 'Reactivo simple',
     'Decide solo con la percepción actual mediante reglas condición-acción.'),
    ('Una aspiradora robot cambia de casilla si la actual está limpia y aspira si está sucia, sin recordar '
     'dónde ha estado.', 'Reactivo simple', 'Reacciona solo a lo que percibe en el momento.'),
    ('Un robot aspirador guarda un mapa interno de las zonas ya limpiadas y de los obstáculos que no ve en este '
     'momento para decidir a dónde ir.', 'Reactivo basado en modelos',
     'Mantiene un estado interno (modelo del mundo) que completa lo que no percibe.'),
    ('Un sistema de control de tráfico recuerda cuántos carros han pasado en los últimos minutos para estimar '
     'la congestión que no puede ver directamente.', 'Reactivo basado en modelos',
     'Usa un estado interno construido con percepciones pasadas.'),
    ('Un GPS planifica una secuencia de giros para llegar a la dirección que le indicó el usuario.',
     'Orientado a metas', 'Elige acciones pensando en alcanzar un objetivo concreto.'),
    ('Un robot de bodega planifica los movimientos necesarios para dejar una caja en la estantería indicada.',
     'Orientado a metas', 'Busca la secuencia de acciones que lleva a la meta.'),
    ('Un vehículo autónomo compara varias rutas posibles y elige la que mejor equilibra tiempo, consumo y '
     'seguridad.', 'Orientado a la utilidad',
     'No basta con llegar: mide qué tan buena es cada opción con una función de utilidad.'),
    ('Un agente de inversiones escoge entre portafolios el que maximiza la ganancia esperada con un riesgo '
     'aceptable.', 'Orientado a la utilidad', 'Compara alternativas con una medida de utilidad.'),
]


def tipo_agente(rng: random.Random) -> dict:
    escenario, correcta, razon = rng.choice(ESCENARIOS_AGENTES)
    tipos = ['Reactivo simple', 'Reactivo basado en modelos', 'Orientado a metas', 'Orientado a la utilidad']
    pregunta = f'{escenario} ¿Qué tipo de agente es?'
    return _armar('Agentes inteligentes', pregunta, correcta, [t for t in tipos if t != correcta], razon)


ESCENARIOS_TECNICAS = [
    ('Diagnosticar fallas de un motor a partir de reglas SI-ENTONCES escritas por un mecánico experto.',
     'Sistema experto'),
    ('Reconocer dígitos escritos a mano aprendiendo a partir de miles de ejemplos etiquetados.',
     'Red neuronal artificial'),
    ('Encontrar una buena asignación de horarios entre millones de combinaciones posibles, aceptando una '
     'solución cercana al óptimo.', 'Algoritmo genético'),
    ('Hallar la ruta más corta en un mapa usando la distancia en línea recta al destino como estimación.',
     'Búsqueda A*'),
    ('Controlar un ventilador con reglas como "si la temperatura es ALTA, velocidad RÁPIDA", donde "alta" no '
     'tiene un límite exacto.', 'Lógica difusa'),
    ('Redactar borradores de correos y resúmenes a partir de una instrucción en lenguaje natural.',
     'IA generativa (LLM)'),
]


def tecnica_adecuada(rng: random.Random) -> dict:
    escenario, correcta = rng.choice(ESCENARIOS_TECNICAS)
    otras = [t for _, t in ESCENARIOS_TECNICAS if t != correcta]
    rng.shuffle(otras)
    pregunta = f'¿Qué técnica de inteligencia artificial es la más adecuada para este problema? {escenario}'
    explicacion = {
        'Sistema experto': 'El conocimiento ya está en reglas de un experto: base de conocimiento + motor de inferencia.',
        'Red neuronal artificial': 'Las redes neuronales aprenden patrones a partir de ejemplos.',
        'Algoritmo genético': 'Es un problema de optimización enorme donde basta una solución cercana al óptimo: '
                              'metaheurística evolutiva.',
        'Búsqueda A*': 'A* combina el costo recorrido g(n) con una heurística h(n) para hallar el camino óptimo.',
        'Lógica difusa': 'La lógica difusa maneja conceptos vagos con grados de pertenencia.',
        'IA generativa (LLM)': 'Los LLM generan contenido nuevo en lenguaje natural a partir de un prompt.',
    }[correcta]
    return _armar('Introducción a la inteligencia artificial', pregunta, correcta, otras, explicacion)


ESCENARIOS_RAG = [
    ('Una universidad quiere un chatbot que responda con sus reglamentos, que cambian cada semestre, y que '
     'cite de dónde sacó la respuesta.', 'RAG (recuperar documentos y dárselos al LLM)',
     'RAG busca los fragmentos relevantes en cada consulta, así que basta actualizar los documentos.'),
    ('Se necesita que un modelo adopte de forma permanente un estilo de escritura muy particular y se tienen '
     'miles de ejemplos de ese estilo.', 'Fine-tuning (reentrenar el modelo)',
     'El fine-tuning ajusta los pesos del modelo con ejemplos para cambiar su comportamiento.'),
    ('Un LLM inventa datos cuando le preguntan por los productos internos de una empresa.',
     'RAG (recuperar documentos y dárselos al LLM)',
     'Darle al modelo la información correcta en el contexto reduce las alucinaciones.'),
    ('Se quiere que el modelo resuelva mejor una tarea indicándole paso a paso cómo razonar y dándole un par '
     'de ejemplos en la misma petición, sin reentrenarlo.', 'Ingeniería de prompts',
     'Instrucciones claras y ejemplos en el prompt mejoran la respuesta sin cambiar el modelo.'),
]


def estrategia_llm(rng: random.Random) -> dict:
    escenario, correcta, razon = rng.choice(ESCENARIOS_RAG)
    opciones = ['RAG (recuperar documentos y dárselos al LLM)', 'Fine-tuning (reentrenar el modelo)',
                'Ingeniería de prompts', 'Subir la temperatura del modelo']
    pregunta = f'{escenario} ¿Qué enfoque es el más adecuado?'
    return _armar('IA generativa y LLM', pregunta, correcta, [o for o in opciones if o != correcta], razon)


# ---------------------------------------------------------------- registro por unidad
GENERADORES = {
    'Introducción a la inteligencia artificial': [tecnica_adecuada],
    'Búsquedas no informadas': [recorrido_arbol],
    'Búsquedas informadas': [busqueda_frontera, heuristica_8puzzle],
    'Algoritmos genéticos': [ag_ruleta, ag_torneo, ag_cruce, ag_mutacion],
    'Sistemas expertos': [encadenamiento_adelante, conflicto_prioridad],
    'Agentes inteligentes': [tipo_agente],
    'Aplicaciones de los LLM': [cadena_markov, parametro_llm],
    'IA generativa y LLM': [estrategia_llm, cadena_markov],
    'Redes neuronales (parte 1)': [neurona_umbral, compuerta_logica],
    'Redes neuronales (parte 2)': [actualizar_peso, activacion_salida],
}


def generar(unidad: str, cantidad: int, rng: random.Random) -> list[dict]:
    """Devuelve `cantidad` ejercicios de la unidad (o de unidades variadas si es 'Todas las unidades')."""
    if unidad in GENERADORES:
        pares = [(unidad, g) for g in GENERADORES[unidad]]
    else:
        pares = [(u, g) for u, gs in GENERADORES.items() for g in gs]
    rng.shuffle(pares)
    ejercicios, usados = [], set()
    intentos = 0
    while len(ejercicios) < cantidad and intentos < cantidad * 6:
        _, generador = pares[intentos % len(pares)]
        intentos += 1
        # Primero se usan generadores distintos; si la unidad tiene pocos, se repiten con otros datos
        if generador in usados and len(usados) < len(pares):
            continue
        try:
            e = generador(rng)
        except Exception:  # un generador defectuoso nunca debe tumbar el quiz
            continue
        if e['pregunta'] not in {x['pregunta'] for x in ejercicios}:
            ejercicios.append(e)
            usados.add(generador)
    return ejercicios
