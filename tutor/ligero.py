"""Permite usar BAF sin instalar sus dependencias pesadas que este proyecto no usa.

BAF importa siempre su interfaz de Streamlit (que arrastra streamlit, pyarrow y psycopg2,
cientos de MB). El Tutor IA tiene su propia página web, así que registramos un módulo vacío
en su lugar antes de importar BAF. Debe importarse antes que cualquier módulo de ``baf``.
"""
import sys
import types

_NOMBRE = 'baf.platforms.websocket.streamlit_ui.streamlit_ui'
if _NOMBRE not in sys.modules:
    sys.modules[_NOMBRE] = types.ModuleType(_NOMBRE)
