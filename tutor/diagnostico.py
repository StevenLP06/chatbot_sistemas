"""Diagnóstico de la búsqueda en las diapositivas (no inicia el chat).

Uso, desde la carpeta del proyecto y con el entorno virtual activado:
    python -m tutor.diagnostico "¿Cómo funciona el perceptrón?"

Muestra cuántas diapositivas se leyeron por unidad, qué embeddings se están usando y qué
fragmentos recupera el RAG para la pregunta (con sus puntajes BM25, vectorial y RRF).
"""

import os
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# Lee el .env igual que el agente
_env = RAIZ / '.env'
if _env.exists():
    for linea in _env.read_text(encoding='utf-8').splitlines():
        linea = linea.strip()
        if linea and not linea.startswith('#') and '=' in linea:
            clave, valor = linea.split('=', 1)
            os.environ.setdefault(clave.strip(), valor.strip())

import tutor.ligero  # noqa: E402,F401
from tutor.clasificador import usar_clasificador_ligero  # noqa: E402

usar_clasificador_ligero()

from baf.core.agent import Agent  # noqa: E402

from tutor import conocimiento  # noqa: E402


def main():
    preguntas = sys.argv[1:] or ['¿Cómo funciona el perceptrón?', '¿Qué es una red neuronal?']
    carpeta = RAIZ / 'data' / 'diapositivas'
    pdfs = sorted(carpeta.glob('*.pdf'))
    print(f'PDF encontrados en {carpeta}: {len(pdfs)}')
    for pdf in pdfs:
        print('  -', pdf.name)
    docs = conocimiento.cargar_diapositivas(str(carpeta))
    print('\nDiapositivas leídas por unidad:')
    for unidad, n in Counter(d.metadata['unidad'] for d in docs).items():
        print(f'  {n:4d}  {unidad}')

    agente = Agent('diagnostico')
    rag, _ = conocimiento.crear_rag(agente, 'ninguno', str(carpeta), str(RAIZ / 'data' / 'indice'), '{context} {query}')
    print('\nEmbeddings en uso:', type(rag.vector_store.embedding).__name__,
          '(EmbeddingsHash = respaldo local, menos preciso)')
    for pregunta in preguntas:
        print(f'\n=== {pregunta}')
        for d in rag.run_retrieval(pregunta, k=4):
            r = d.metadata.get('recuperacion', {})
            print(f"  {d.metadata['unidad']}, diapositiva {d.metadata['diapositiva']} | RRF {r.get('rrf')} | "
                  f"BM25 {r.get('bm25')} | vector {r.get('vector')}"
                  + (f" | corregido {r['correcciones']}" if r.get('correcciones') else ''))


if __name__ == '__main__':
    main()
