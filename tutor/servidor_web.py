"""Sirve la página web del tutor en el mismo puerto que el WebSocket de BAF.

Así basta un solo puerto público (por ejemplo en Hugging Face Spaces o Render):
- Las peticiones normales (GET /, /app.js, ...) reciben los archivos de la carpeta web/.
- Las peticiones con cabecera "Upgrade: websocket" siguen hacia el agente BAF.
"""
from __future__ import annotations

import functools
import json
import mimetypes
from http import HTTPStatus
from pathlib import Path

from websockets.datastructures import Headers
from websockets.http11 import Response

CARPETA_WEB = Path(__file__).resolve().parent.parent / 'web'


def _respuesta(estado: HTTPStatus, cuerpo: bytes, tipo: str) -> Response:
    cabeceras = Headers([
        ('Content-Type', tipo),
        ('Content-Length', str(len(cuerpo))),
        ('Cache-Control', 'no-cache'),
        ('Access-Control-Allow-Origin', '*'),  # por si la página se abre desde otro servidor (p. ej. Live Server)
    ])
    return Response(estado.value, estado.phrase, cabeceras, cuerpo)


def servir_estaticos(connection, request):
    """Hook ``process_request`` de websockets: devuelve un archivo o None para seguir con el WebSocket."""
    if request.headers.get('Upgrade', '').lower() == 'websocket':
        return None
    ruta = request.path.split('?', 1)[0]
    if ruta in ('', '/'):
        ruta = '/index.html'
    if ruta == '/salud':
        return _respuesta(HTTPStatus.OK, b'ok', 'text/plain; charset=utf-8')
    if ruta.startswith('/extras/') and ruta.endswith('.json'):  # datos de las visualizaciones (tutor/extras.py)
        from tutor.extras import obtener_datos
        datos = obtener_datos(ruta[len('/extras/'):-len('.json')])
        if datos is None:
            return _respuesta(HTTPStatus.NOT_FOUND, b'{}', 'application/json; charset=utf-8')
        cuerpo = json.dumps(datos, ensure_ascii=False).encode('utf-8')
        return _respuesta(HTTPStatus.OK, cuerpo, 'application/json; charset=utf-8')
    archivo = (CARPETA_WEB / ruta.lstrip('/')).resolve()
    if CARPETA_WEB not in archivo.parents or not archivo.is_file():
        return _respuesta(HTTPStatus.NOT_FOUND, 'No encontrado'.encode(), 'text/plain; charset=utf-8')
    tipo = mimetypes.guess_type(archivo.name)[0] or 'application/octet-stream'
    if tipo.startswith('text/') or tipo in ('application/javascript', 'application/json'):
        tipo += '; charset=utf-8'
    return _respuesta(HTTPStatus.OK, archivo.read_bytes(), tipo)


def activar_servidor_web() -> None:
    """Hace que el servidor WebSocket de BAF también entregue la página web."""
    import baf.platforms.websocket.websocket_platform as plataforma
    plataforma.serve = functools.partial(plataforma.serve, process_request=servir_estaticos)
