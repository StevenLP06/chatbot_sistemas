"""Laboratorio de algoritmos del Tutor IA.

Cada función ejecuta un algoritmo visto en clase y devuelve un diccionario con:
- ``titulo``: nombre del experimento
- ``markdown``: resultado listo para mostrar en el chat
- ``traza``: resumen en texto plano que el LLM usa para explicar el resultado
- ``grafico_svg`` (opcional): gráfico en SVG
- ``visual`` (opcional): datos para la animación paso a paso de ``web/extras.js``

Los problemas están tomados de las diapositivas del curso:
- Misioneros y caníbales (2 y 2, bote de 2): búsquedas no informadas.
- 8-puzle con heurísticas h1 y h2: búsquedas informadas.
- Maximizar Z = 4x1² + 6(x2+x3)^(1/3) + x4 + x5·x6 y la mochila: algoritmos genéticos.
"""
from __future__ import annotations

import heapq
import random
from collections import deque

# --------------------------------------------------------------------------------------
# Misioneros y caníbales (versión del curso)
# --------------------------------------------------------------------------------------
# Estado: (misioneros en la orilla izquierda, caníbales en la orilla izquierda, orilla del bote)
# Restricción del curso: en una orilla con caníbales, los misioneros no pueden ser más que
# los caníbales (si no, "los evangelizan").

MOVIMIENTOS_BOTE = [(1, 0), (2, 0), (0, 1), (0, 2), (1, 1)]


def _estado_valido(m: int, c: int, total_m: int, total_c: int) -> bool:
    if not (0 <= m <= total_m and 0 <= c <= total_c):
        return False
    m_der, c_der = total_m - m, total_c - c
    if c > 0 and m > c:
        return False
    if c_der > 0 and m_der > c_der:
        return False
    return True


def _sucesores_misioneros(estado, total_m, total_c):
    m, c, bote = estado
    signo = -1 if bote == 'izq' else 1
    for dm, dc in MOVIMIENTOS_BOTE:
        nm, nc = m + signo * dm, c + signo * dc
        if _estado_valido(nm, nc, total_m, total_c):
            nuevo_bote = 'der' if bote == 'izq' else 'izq'
            accion = f"Cruzan {dm} misionero(s) y {dc} caníbal(es) hacia la orilla {'derecha' if bote == 'izq' else 'izquierda'}"
            yield (nm, nc, nuevo_bote), accion


def _describir_estado(estado, total_m, total_c) -> str:
    m, c, bote = estado
    izq = f"{'M' * m}{'C' * c}" or '—'
    der = f"{'M' * (total_m - m)}{'C' * (total_c - c)}" or '—'
    barca = '🚣 ' if bote == 'izq' else ''
    barca_der = ' 🚣' if bote == 'der' else ''
    return f"{barca}{izq} ≈≈≈ {der}{barca_der}"


def misioneros_canibales(estrategia: str = 'amplitud', total_m: int = 2, total_c: int = 2) -> dict:
    """Resuelve misioneros y caníbales con búsqueda en amplitud o en profundidad."""
    inicio = (total_m, total_c, 'izq')
    meta = (0, 0, 'der')
    frontera = deque([(inicio, [])])
    visitados = {inicio}
    expandidos = 0
    orden_expansion = []
    solucion = None
    while frontera:
        estado, camino = frontera.popleft() if estrategia == 'amplitud' else frontera.pop()
        expandidos += 1
        orden_expansion.append(estado)
        if estado == meta:
            solucion = camino
            break
        for sucesor, accion in _sucesores_misioneros(estado, total_m, total_c):
            if sucesor not in visitados:
                visitados.add(sucesor)
                frontera.append((sucesor, camino + [(accion, sucesor)]))

    nombre = 'búsqueda en amplitud' if estrategia == 'amplitud' else 'búsqueda en profundidad'
    titulo = f"Misioneros y caníbales ({total_m} y {total_c}) con {nombre}"
    if solucion is None:
        return {'titulo': titulo, 'markdown': f"**{titulo}**\n\nNo se encontró solución.",
                'traza': f"{titulo}: sin solución tras expandir {expandidos} nodos."}

    filas = [f"| 0 | Estado inicial | {_describir_estado(inicio, total_m, total_c)} |"]
    for i, (accion, est) in enumerate(solucion, start=1):
        filas.append(f"| {i} | {accion} | {_describir_estado(est, total_m, total_c)} |")
    markdown = (
        f"**{titulo}**\n\n"
        f"Estado = (misioneros a la izquierda, caníbales a la izquierda, orilla del bote). "
        f"Restricción: en una orilla con caníbales no puede haber más misioneros que caníbales.\n\n"
        f"| Paso | Acción | Orillas (izquierda ≈≈≈ derecha) |\n|---|---|---|\n" + "\n".join(filas) +
        f"\n\n- **Pasos de la solución:** {len(solucion)}\n"
        f"- **Nodos expandidos:** {expandidos}\n"
        f"- **Estados distintos generados:** {len(visitados)}"
    )
    visual = {
        'tipo': 'rio', 'titulo': titulo, 'total_m': total_m, 'total_c': total_c, 'expandidos': expandidos,
        'pasos': [{'m': inicio[0], 'c': inicio[1], 'bote': inicio[2], 'accion': 'Estado inicial'}] +
                 [{'m': e[0], 'c': e[1], 'bote': e[2], 'accion': a} for a, e in solucion],
        'orden_expansion': [list(e) for e in orden_expansion],
    }
    traza = (
        f"{titulo}. Solución de {len(solucion)} pasos; nodos expandidos: {expandidos}; "
        f"estados generados: {len(visitados)}. Orden de expansión: {orden_expansion}. "
        f"Acciones: {[a for a, _ in solucion]}"
    )
    return {'titulo': titulo, 'markdown': markdown, 'traza': traza, 'visual': visual}


# --------------------------------------------------------------------------------------
# 8-puzle con primero el mejor y A*
# --------------------------------------------------------------------------------------
PUZZLE_INICIAL = (2, 8, 3, 1, 6, 4, 7, 0, 5)  # 0 es el hueco
PUZZLE_META = (1, 2, 3, 8, 0, 4, 7, 6, 5)
# Caso más difícil para comparar algoritmos: A* encuentra 9 movimientos; primero el mejor, una solución más larga
PUZZLE_DEMO = (8, 1, 3, 0, 7, 2, 6, 5, 4)


def h1_descolocadas(estado, meta=PUZZLE_META) -> int:
    """Heurística 1 del curso: número de piezas descolocadas."""
    return sum(1 for i, v in enumerate(estado) if v != 0 and v != meta[i])


def h2_manhattan(estado, meta=PUZZLE_META) -> int:
    """Heurística 2 del curso: suma de distancias Manhattan."""
    pos_meta = {v: divmod(i, 3) for i, v in enumerate(meta)}
    total = 0
    for i, v in enumerate(estado):
        if v == 0:
            continue
        f, c = divmod(i, 3)
        fm, cm = pos_meta[v]
        total += abs(f - fm) + abs(c - cm)
    return total


def _sucesores_puzzle(estado):
    i = estado.index(0)
    f, c = divmod(i, 3)
    for nombre, df, dc in (('arriba', -1, 0), ('abajo', 1, 0), ('izquierda', 0, -1), ('derecha', 0, 1)):
        nf, nc = f + df, c + dc
        if 0 <= nf < 3 and 0 <= nc < 3:
            j = nf * 3 + nc
            lista = list(estado)
            lista[i], lista[j] = lista[j], lista[i]
            yield tuple(lista), f"Mover el hueco hacia {nombre}"


def _tablero(estado) -> str:
    celdas = [str(v) if v else '·' for v in estado]
    return ' / '.join(' '.join(celdas[k:k + 3]) for k in (0, 3, 6))


def ocho_puzzle(algoritmo: str = 'a_estrella', heuristica: str = 'manhattan',
                inicial=PUZZLE_INICIAL, meta=PUZZLE_META, limite: int = 20000) -> dict:
    """Resuelve el 8-puzle con A* (f = g + h) o primero el mejor (f = h)."""
    h = h2_manhattan if heuristica == 'manhattan' else h1_descolocadas
    contador = 0
    frontera = [(h(inicial, meta), contador, inicial, [])]
    mejor_g = {inicial: 0}
    expandidos = 0
    solucion = None
    registro = []  # orden de expansión con g, h y f de cada nodo (para la animación)
    while frontera and expandidos < limite:
        f_nodo, _, estado, camino = heapq.heappop(frontera)
        expandidos += 1
        if len(registro) < 400:
            registro.append({'estado': list(estado), 'g': len(camino), 'h': h(estado, meta), 'f': f_nodo})
        if estado == meta:
            solucion = camino
            break
        g = len(camino)
        for sucesor, accion in _sucesores_puzzle(estado):
            ng = g + 1
            if sucesor in mejor_g and mejor_g[sucesor] <= ng:
                continue
            mejor_g[sucesor] = ng
            f = ng + h(sucesor, meta) if algoritmo == 'a_estrella' else h(sucesor, meta)
            contador += 1
            heapq.heappush(frontera, (f, contador, sucesor, camino + [(accion, sucesor)]))

    nombre_alg = 'A*' if algoritmo == 'a_estrella' else 'primero el mejor'
    nombre_h = 'distancia Manhattan (h2)' if heuristica == 'manhattan' else 'piezas descolocadas (h1)'
    titulo = f"8-puzle con {nombre_alg} y {nombre_h}"
    if solucion is None:
        return {'titulo': titulo, 'markdown': f"**{titulo}**\n\nNo se encontró solución en {limite} expansiones.",
                'traza': f"{titulo}: sin solución tras {expandidos} expansiones."}

    filas = [f"| 0 | Estado inicial | `{_tablero(inicial)}` | {h(inicial, meta)} |"]
    for k, (accion, est) in enumerate(solucion, start=1):
        filas.append(f"| {k} | {accion} | `{_tablero(est)}` | {h(est, meta)} |")
    markdown = (
        f"**{titulo}**\n\n"
        f"Estado inicial `{_tablero(inicial)}` → meta `{_tablero(meta)}` (· es el hueco, filas separadas por /).\n\n"
        f"| Paso | Acción | Tablero | h |\n|---|---|---|---|\n" + "\n".join(filas) +
        f"\n\n- **Movimientos de la solución:** {len(solucion)}\n"
        f"- **Nodos expandidos:** {expandidos}\n"
        f"- **Función de evaluación:** {'f(n) = g(n) + h(n)' if algoritmo == 'a_estrella' else 'f(n) = h(n)'}"
    )
    camino_estados = {tuple(inicial)} | {tuple(e) for _, e in solucion}
    for nodo in registro:
        nodo['en_solucion'] = tuple(nodo['estado']) in camino_estados
    visual = {
        'tipo': 'puzzle', 'titulo': titulo, 'algoritmo': nombre_alg, 'heuristica': nombre_h,
        'evaluacion': 'f = g + h' if algoritmo == 'a_estrella' else 'f = h',
        'meta': list(meta), 'expandidos_total': expandidos, 'expandidos': registro,
        'solucion': [{'estado': list(inicial), 'accion': 'Estado inicial', 'g': 0, 'h': h(inicial, meta)}] +
                    [{'estado': list(e), 'accion': a, 'g': k, 'h': h(e, meta)}
                     for k, (a, e) in enumerate(solucion, start=1)],
    }
    traza = (
        f"{titulo}. f(n) = {'g+h' if algoritmo == 'a_estrella' else 'h'}. Solución de {len(solucion)} movimientos, "
        f"{expandidos} nodos expandidos. h inicial = {h(inicial, meta)}. "
        f"Acciones: {[a for a, _ in solucion]}"
    )
    return {'titulo': titulo, 'markdown': markdown, 'traza': traza, 'visual': visual}


# --------------------------------------------------------------------------------------
# Algoritmo genético (ejemplos de clase)
# --------------------------------------------------------------------------------------

def grafico_aptitud_svg(historial: list[dict]) -> str:
    """Dibuja en SVG la evolución del mejor Z y del Z promedio por generación (sin librerías externas)."""
    ancho, alto, izq, der, arriba, abajo = 560, 260, 44, 16, 34, 36
    gens = [h['generacion'] for h in historial]
    valores = [h['mejor'] for h in historial] + [h['promedio'] for h in historial]
    y_min, y_max = min(valores), max(valores)
    if y_max == y_min:
        y_max = y_min + 1
    margen = (y_max - y_min) * 0.1
    y_min, y_max = y_min - margen, y_max + margen
    x = lambda g: izq + (g - gens[0]) / max(1, gens[-1] - gens[0]) * (ancho - izq - der)
    y = lambda v: arriba + (y_max - v) / (y_max - y_min) * (alto - arriba - abajo)

    partes = [f'<svg viewBox="0 0 {ancho} {alto}" width="100%" role="img" aria-label="Evolución de la aptitud" '
              f'xmlns="http://www.w3.org/2000/svg" font-family="Inter, sans-serif" font-size="11">',
              f'<text x="{izq}" y="18" font-size="13" font-weight="600" fill="#1b1f3b">Evolución de la aptitud (Z)</text>']
    for i in range(5):  # líneas guía y valores del eje Y
        v = y_min + (y_max - y_min) * i / 4
        partes.append(f'<line x1="{izq}" x2="{ancho - der}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="#e3e6f0"/>')
        partes.append(f'<text x="{izq - 6}" y="{y(v) + 4:.1f}" text-anchor="end" fill="#5b6185">{v:.1f}</text>')
    paso = max(1, len(gens) // 10)
    for g in gens[::paso]:
        partes.append(f'<text x="{x(g):.1f}" y="{alto - abajo + 16}" text-anchor="middle" fill="#5b6185">{g}</text>')
    partes.append(f'<text x="{(izq + ancho - der) / 2}" y="{alto - 4}" text-anchor="middle" fill="#5b6185">Generación</text>')
    for clave, color, nombre, ly in (('mejor', '#4f46e5', 'Mejor Z', 14), ('promedio', '#ef4444', 'Z promedio', 28)):
        puntos = ' '.join(f'{x(h["generacion"]):.1f},{y(h[clave]):.1f}' for h in historial)
        partes.append(f'<polyline points="{puntos}" fill="none" stroke="{color}" stroke-width="2"/>')
        for h in historial:
            partes.append(f'<circle cx="{x(h["generacion"]):.1f}" cy="{y(h[clave]):.1f}" r="2.5" fill="{color}"/>')
        partes.append(f'<rect x="{ancho - 110}" y="{ly - 8}" width="10" height="3" fill="{color}"/>')
        partes.append(f'<text x="{ancho - 96}" y="{ly - 4}" fill="#1b1f3b">{nombre}</text>')
    partes.append('</svg>')
    return ''.join(partes)


def _z_clase(x) -> float:
    """Z = 4x1² + 6(x2+x3)^(1/3) + x4 + x5·x6, con xi en {0, 1}."""
    x1, x2, x3, x4, x5, x6 = x
    return 4 * x1 ** 2 + 6 * (x2 + x3) ** (1 / 3) + x4 + x5 * x6


UTILIDADES_MOCHILA = (4, 5, 6, 3)
PESOS_MOCHILA = (7, 6, 8, 2)
CAPACIDAD_MOCHILA = 15


def _z_mochila(x) -> float:
    """Z = 4x1 + 5x2 + 6x3 + 3x4 con penalización si el peso supera 15."""
    utilidad = sum(u * xi for u, xi in zip(UTILIDADES_MOCHILA, x))
    peso = sum(p * xi for p, xi in zip(PESOS_MOCHILA, x))
    exceso = max(0, peso - CAPACIDAD_MOCHILA)
    return max(0.0, utilidad - 3 * exceso)


def _ruleta(poblacion, aptitudes, rng):
    total = sum(aptitudes)
    if total == 0:
        return rng.choice(poblacion)
    r = rng.uniform(0, total)
    acumulado = 0.0
    for individuo, apt in zip(poblacion, aptitudes):
        acumulado += apt
        if acumulado >= r:
            return individuo
    return poblacion[-1]


def algoritmo_genetico(problema: str = 'clase', tam_poblacion: int = 6, generaciones: int = 20,
                       p_cruce: float = 0.98, p_mutacion: float = 0.1, semilla: int = 7) -> dict:
    """AG binario con selección por ruleta, cruce de un punto, mutación bit a bit y elitismo de 1."""
    rng = random.Random(semilla)
    if problema == 'mochila':
        n_genes, aptitud = 4, _z_mochila
        titulo = "Algoritmo genético: problema de la mochila (capacidad 15)"
        descripcion = ("Maximizar Z = 4x1 + 5x2 + 6x3 + 3x4 con peso 7x1 + 6x2 + 8x3 + 2x4 ≤ 15. "
                       "Las soluciones que exceden el peso se penalizan.")
    else:
        n_genes, aptitud = 6, _z_clase
        titulo = "Algoritmo genético: ejemplo de clase"
        descripcion = "Maximizar Z = 4x1² + 6(x2+x3)^(1/3) + x4 + x5·x6, con cada xi en {0, 1}."

    poblacion = [tuple(rng.randint(0, 1) for _ in range(n_genes)) for _ in range(tam_poblacion)]
    historial = []
    mejor_global = None
    for gen in range(generaciones + 1):
        aptitudes = [aptitud(ind) for ind in poblacion]
        mejor_idx = max(range(len(poblacion)), key=lambda i: aptitudes[i])
        mejor = (poblacion[mejor_idx], aptitudes[mejor_idx])
        if mejor_global is None or mejor[1] > mejor_global[1]:
            mejor_global = (mejor[0], mejor[1], gen)
        total_apt = sum(aptitudes) or 1
        historial.append({'generacion': gen, 'mejor': mejor[1], 'promedio': sum(aptitudes) / len(aptitudes),
                          'cromosoma': ''.join(map(str, mejor[0])),
                          'poblacion': [{'c': ''.join(map(str, ind)), 'z': round(apt, 2),
                                         'p': round(apt / total_apt, 3)} for ind, apt in zip(poblacion, aptitudes)]})
        if gen == generaciones:
            break
        nueva = [mejor[0]]  # elitismo: el mejor pasa directo
        while len(nueva) < tam_poblacion:
            padre1, padre2 = _ruleta(poblacion, aptitudes, rng), _ruleta(poblacion, aptitudes, rng)
            if rng.random() < p_cruce:
                punto = rng.randint(1, n_genes - 1)
                hijo1 = padre1[:punto] + padre2[punto:]
                hijo2 = padre2[:punto] + padre1[punto:]
            else:
                hijo1, hijo2 = padre1, padre2
            for hijo in (hijo1, hijo2):
                hijo = tuple(1 - g if rng.random() < p_mutacion else g for g in hijo)
                if len(nueva) < tam_poblacion:
                    nueva.append(hijo)
        poblacion = nueva

    filas = "\n".join(
        f"| {h['generacion']} | `{h['cromosoma']}` | {h['mejor']:.2f} | {h['promedio']:.2f} |" for h in historial
    )
    cromosoma, valor, gen_mejor = mejor_global
    markdown = (
        f"**{titulo}**\n\n{descripcion}\n\n"
        f"Parámetros: población {tam_poblacion}, {generaciones} generaciones, probabilidad de cruce {p_cruce}, "
        f"probabilidad de mutación {p_mutacion}, selección por ruleta, cruce de un punto, elitismo.\n\n"
        f"| Generación | Mejor cromosoma | Mejor Z | Z promedio |\n|---|---|---|---|\n{filas}\n\n"
        f"- **Mejor solución:** `{''.join(map(str, cromosoma))}` con Z = {valor:.2f} (generación {gen_mejor})"
    )
    traza = (
        f"{titulo}. {descripcion} Mejor cromosoma {''.join(map(str, cromosoma))} con Z={valor:.2f} en la "
        f"generación {gen_mejor}. Evolución del mejor Z: {[round(h['mejor'], 2) for h in historial]}. "
        f"Promedio: {[round(h['promedio'], 2) for h in historial]}."
    )
    visual = {
        'tipo': 'ag', 'titulo': titulo, 'descripcion': descripcion,
        'parametros': {'poblacion': tam_poblacion, 'p_cruce': p_cruce, 'p_mutacion': p_mutacion},
        'generaciones': [{'g': h['generacion'], 'mejor': round(h['mejor'], 2), 'promedio': round(h['promedio'], 2),
                          'poblacion': h['poblacion']} for h in historial],
    }
    resultado = {'titulo': titulo, 'markdown': markdown, 'traza': traza,
                 'grafico_svg': grafico_aptitud_svg(historial), 'visual': visual}
    return resultado


# Catálogo que usa el agente: texto del botón -> función que ejecuta el experimento
EXPERIMENTOS = {
    'Misioneros y caníbales (amplitud)': lambda: misioneros_canibales('amplitud'),
    'Misioneros y caníbales (profundidad)': lambda: misioneros_canibales('profundidad'),
    '8-puzle con A* (Manhattan)': lambda: ocho_puzzle('a_estrella', 'manhattan', inicial=PUZZLE_DEMO),
    '8-puzle con primero el mejor (descolocadas)': lambda: ocho_puzzle('primero_mejor', 'descolocadas',
                                                                       inicial=PUZZLE_DEMO),
    'Algoritmo genético (ejemplo de clase)': lambda: algoritmo_genetico('clase'),
    'Algoritmo genético (mochila)': lambda: algoritmo_genetico('mochila'),
}
