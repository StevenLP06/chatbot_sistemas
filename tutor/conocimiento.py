"""Base de conocimiento del Tutor IA: carga las diapositivas en PDF y arma el RAG de BAF."""
from __future__ import annotations

import difflib
import hashlib
import logging
import math
import os
import re
import unicodedata
from collections import Counter
from pathlib import Path

import snowballstemmer

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

logger = logging.getLogger('tutor_ia')

# Nombre de cada unidad según el archivo PDF (se usa en el quiz y para citar fuentes)
UNIDADES = {
    '1_': 'Introducción a la inteligencia artificial',
    '2_': 'Búsquedas no informadas',
    '3_': 'Búsquedas informadas',
    '4_': 'Algoritmos genéticos',
    '5_': 'Sistemas expertos',
    '6_Agentes': 'Agentes inteligentes',
    '6_AplicacionesLLM': 'Aplicaciones de los LLM',
    '6_IAGenera': 'IA generativa y LLM',
    '7_RedesNeuronales_Parte1': 'Redes neuronales (parte 1)',
    '7_RedesNeuronales_Parte2': 'Redes neuronales (parte 2)',
}


def nombre_unidad(archivo: str) -> str:
    """Devuelve el nombre legible de la unidad a partir del nombre del archivo."""
    base = Path(archivo).stem
    # Se prueban primero los prefijos más largos para no confundir los 6_ y 7_
    for prefijo in sorted(UNIDADES, key=len, reverse=True):
        if base.startswith(prefijo):
            return UNIDADES[prefijo]
    return base.replace('_', ' ')


def _limpiar(texto: str) -> str:
    texto = texto.replace(' ', ' ')
    texto = re.sub(r'[ \t]+', ' ', texto)
    texto = re.sub(r'\n\s*\n+', '\n', texto)
    return texto.strip()


_STOPWORDS = set("""a al algo algunas algunos ante antes como con contra cual cuales cuando de del desde donde
dos el ella ellas ellos en entre era es esa esas ese eso esos esta estas este esto estos fue ha hay la las le les lo
los mas me mi mis muy no nos o otra otro para pero por porque que quien se sea ser si sin sobre son su sus tambien
te tiene tienen tu un una uno unos y ya yo cómo qué cuál funciona explica explicame dime""".split())


def _sin_tildes(texto: str) -> str:
    texto = unicodedata.normalize('NFD', texto)
    return ''.join(ch for ch in texto if unicodedata.category(ch) != 'Mn')


def tokenizar(texto: str) -> list[str]:
    """Tokenizador en español para BM25: minúsculas, sin tildes, sin palabras vacías y con raíz (stemming)."""
    texto = _sin_tildes(texto.lower())
    texto = re.sub(r'\ba\s?\*', ' aestrella ', texto)  # "A*" no debe perderse como la palabra vacía "a"
    palabras = [p for p in re.findall(r'[a-z0-9]+', texto) if p not in _STOPWORDS and len(p) > 1]
    return _STEMMER.stemWords(palabras)


_STEMMER = snowballstemmer.stemmer('spanish')


def cargar_diapositivas(carpeta: str) -> list[Document]:
    """Lee cada PDF de la carpeta y crea un documento por diapositiva con su fuente y número."""
    documentos = []
    for pdf in sorted(Path(carpeta).glob('*.pdf')):
        unidad = nombre_unidad(pdf.name)
        lector = PdfReader(str(pdf))
        for numero, pagina in enumerate(lector.pages, start=1):
            texto = _limpiar(pagina.extract_text() or '')
            if len(texto) < 40:  # diapositivas que son solo imagen o título
                continue
            documentos.append(Document(
                page_content=f"[{unidad}, diapositiva {numero}]\n{texto}",
                metadata={'unidad': unidad, 'archivo': pdf.name, 'diapositiva': numero},
            ))
    logger.info('Diapositivas con texto cargadas: %d', len(documentos))
    return documentos


class EmbeddingsOpenRouter(Embeddings):
    """Embeddings gratuitos de OpenRouter (API compatible con OpenAI)."""

    def __init__(self, api_key: str, modelo: str, lote: int = 32):
        from openai import OpenAI
        self.cliente = OpenAI(api_key=api_key, base_url='https://openrouter.ai/api/v1')
        self.modelo = modelo
        self.lote = lote

    def embed_documents(self, textos: list[str]) -> list[list[float]]:
        vectores = []
        for i in range(0, len(textos), self.lote):
            respuesta = self.cliente.embeddings.create(model=self.modelo, input=textos[i:i + self.lote])
            vectores.extend(d.embedding for d in respuesta.data)
        return vectores

    def embed_query(self, texto: str) -> list[float]:
        return self.embed_documents([texto])[0]


class EmbeddingsHash(Embeddings):
    """Embeddings locales muy simples (bolsa de palabras con hashing).

    No necesitan internet ni clave. Sirven para pruebas y como respaldo: la recuperación
    por palabras clave (BM25) del RAG híbrido compensa su menor calidad.
    """

    def __init__(self, dimension: int = 512):
        self.dimension = dimension

    def _vector(self, texto: str) -> list[float]:
        v = [0.0] * self.dimension
        for palabra in re.findall(r'\w+', texto.lower()):
            h = int(hashlib.md5(palabra.encode()).hexdigest(), 16)
            v[h % self.dimension] += 1.0
        norma = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / norma for x in v]

    def embed_documents(self, textos: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in textos]

    def embed_query(self, texto: str) -> list[float]:
        return self._vector(texto)


def crear_embeddings() -> Embeddings:
    """Elige el modelo de embeddings según la variable EMBEDDINGS (openrouter o hash)."""
    tipo = os.getenv('EMBEDDINGS', 'openrouter').lower()
    clave = os.getenv('OPENROUTER_API_KEY')
    if tipo == 'openrouter' and clave:
        modelo = os.getenv('EMBEDDINGS_MODEL', 'nvidia/nemotron-3.5-embed-1b:free')
        logger.info('Embeddings: OpenRouter %s', modelo)
        return EmbeddingsOpenRouter(clave, modelo)
    logger.warning('Embeddings: usando hashing local (sin clave de OpenRouter o EMBEDDINGS=hash)')
    return EmbeddingsHash()


class BuscadorBM25:
    """Búsqueda por palabras clave (BM25) con el tokenizador en español."""

    def __init__(self, fragmentos: list[Document]):
        from rank_bm25 import BM25Okapi
        self.fragmentos = fragmentos
        self.bm25 = BM25Okapi([tokenizar(f.page_content) or ['_'] for f in fragmentos])
        # Vocabulario del curso (palabra sin tildes -> forma escrita más común) para corregir erratas
        formas = Counter()
        for f in fragmentos:
            formas.update(p.lower() for p in re.findall(r'[^\W\d_]{4,}', f.page_content))
        self.vocabulario = {}
        for forma, _ in formas.most_common():
            self.vocabulario.setdefault(_sin_tildes(forma), forma)

    def corregir(self, pregunta: str) -> tuple[str, dict]:
        """Corrige erratas comparando cada palabra con el vocabulario de las diapositivas.

        'Cómo funciona el peceptrón?' -> 'Cómo funciona el perceptrón?'. Solo cambia palabras de 5 o más
        letras que no aparecen en el curso y que se parecen mucho (>= 80 %) a una que sí aparece.
        """
        cambios = {}

        def reemplazar(m):
            palabra = m.group(0)
            base = _sin_tildes(palabra.lower())
            if len(base) < 5 or base in self.vocabulario or base in _STOPWORDS:
                return palabra
            parecidas = difflib.get_close_matches(base, self.vocabulario.keys(), n=1, cutoff=0.8)
            if not parecidas:
                return palabra
            cambios[palabra] = self.vocabulario[parecidas[0]]
            return cambios[palabra]

        return re.sub(r'[^\W\d_]+', reemplazar, pregunta), cambios

    def buscar_con_puntaje(self, pregunta: str, k: int) -> list[tuple[Document, float]]:
        pregunta, _ = self.corregir(pregunta)
        puntajes = self.bm25.get_scores(tokenizar(pregunta) or ['_'])
        orden = sorted(range(len(puntajes)), key=lambda i: puntajes[i], reverse=True)
        return [(self.fragmentos[i], float(puntajes[i])) for i in orden[:k] if puntajes[i] > 0]

    def buscar(self, pregunta: str, k: int) -> list[Document]:
        return [doc for doc, _ in self.buscar_con_puntaje(pregunta, k)]


def _crear_almacen(fragmentos: list[Document], embeddings: Embeddings, carpeta_indice: str):
    """Almacén vectorial en memoria de LangChain, guardado en disco para no recalcular embeddings."""
    from langchain_core.vectorstores import InMemoryVectorStore

    Path(carpeta_indice).mkdir(parents=True, exist_ok=True)
    archivo = Path(carpeta_indice) / f"{type(embeddings).__name__.lower()}_{len(fragmentos)}.json"
    if archivo.exists():
        logger.info('Índice vectorial cargado de %s', archivo.name)
        return InMemoryVectorStore.load(str(archivo), embedding=embeddings)
    logger.info('Construyendo el índice vectorial con %d fragmentos (solo la primera vez)...', len(fragmentos))
    almacen = InMemoryVectorStore(embedding=embeddings)
    almacen.add_documents(fragmentos)
    almacen.dump(str(archivo))
    return almacen


def crear_rag(agent, llm_name: str, carpeta_pdf: str, carpeta_indice: str, prompt: str):
    """Crea el RAG de BAF sobre las diapositivas con recuperación híbrida (vectores + BM25)."""
    from langchain_text_splitters import RecursiveCharacterTextSplitter as Divisor
    from baf.nlp.rag.rag import RAG

    class RAGHibrido(RAG):
        """RAG de BAF que combina búsqueda semántica y BM25 con fusión de rankings (RRF)."""

        def __init__(self, *args, buscador_bm25: BuscadorBM25, peso_bm25: float = 0.6, **kwargs):
            super().__init__(*args, **kwargs)
            self.buscador_bm25 = buscador_bm25
            self.peso_bm25 = peso_bm25

        def run_retrieval(self, question: str, k: int = None) -> list[Document]:
            """Fusiona los rankings con RRF y guarda en cada fragmento sus puntajes (para el panel de transparencia)."""
            k = k or self.k
            consulta, cambios = self.buscador_bm25.corregir(question)  # tolera erratas: peceptrón -> perceptrón
            if cambios:
                logger.info('Consulta corregida: %s', cambios)
            listas = [('bm25', self.buscador_bm25.buscar_con_puntaje(consulta, k * 2), self.peso_bm25)]
            try:
                listas.append(('vector', self.vector_store.similarity_search_with_score(consulta, k=k * 2),
                               1 - self.peso_bm25))
            except Exception as error:  # sin embeddings disponibles se usa solo BM25
                logger.warning('Búsqueda vectorial no disponible: %s', error)
            puntajes, documentos, detalle = {}, {}, {}
            for nombre, lista, peso in listas:
                for posicion, (doc, puntaje) in enumerate(lista):
                    clave = doc.page_content
                    documentos[clave] = doc
                    puntajes[clave] = puntajes.get(clave, 0.0) + peso / (60 + posicion)
                    detalle.setdefault(clave, {})[nombre] = {'puesto': posicion + 1, 'puntaje': round(puntaje, 4)}
            mejores = sorted(puntajes, key=puntajes.get, reverse=True)[:k]
            resultado = []
            for clave in mejores:
                original = documentos[clave]
                metadatos = dict(original.metadata)
                metadatos['recuperacion'] = {'rrf': round(puntajes[clave], 5), **detalle[clave]}
                if cambios:
                    metadatos['recuperacion']['correcciones'] = cambios
                resultado.append(Document(page_content=original.page_content, metadata=metadatos))
            return resultado

    documentos = cargar_diapositivas(carpeta_pdf)
    divisor = Divisor(chunk_size=1000, chunk_overlap=100)
    fragmentos = divisor.split_documents(documentos)
    try:
        almacen = _crear_almacen(fragmentos, crear_embeddings(), carpeta_indice)
    except Exception as error:  # p. ej. sin internet o límite de la API: se usan embeddings locales
        logger.warning('No se pudieron calcular los embeddings remotos (%s); se usan embeddings locales', error)
        almacen = _crear_almacen(fragmentos, EmbeddingsHash(), carpeta_indice)

    rag = RAGHibrido(
        agent=agent,
        vector_store=almacen,
        splitter=divisor,
        llm_name=llm_name,
        llm_prompt=prompt,
        k=4,
        buscador_bm25=BuscadorBM25(fragmentos),
    )
    return rag, fragmentos
