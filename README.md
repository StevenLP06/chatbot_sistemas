---
title: Tutor IA
emoji: 🤖
colorFrom: indigo
colorTo: green
sdk: docker
app_port: 7860
pinned: false
---

# Tutor IA · Sistemas Inteligentes

Chatbot tutor de la asignatura **Sistemas Inteligentes**, construido con
[BESSER Agentic Framework (BAF)](https://github.com/BESSER-PEARL/BESSER-Agentic-Framework).

- **Consultar:** responde preguntas del curso con RAG sobre las diapositivas en PDF y cita la diapositiva de origen.
- **Quiz:** genera 5 preguntas de opción múltiple por unidad, corrige y da una nota.
- **Laboratorio:** ejecuta los algoritmos de clase (misioneros y caníbales con amplitud y profundidad,
  8-puzle con A* y primero el mejor, algoritmos genéticos) y un LLM explica el resultado.

> El bloque entre `---` al inicio de este archivo es la configuración que necesita Hugging Face Spaces. No lo borres.

## Estructura

```
tutor-ia/
├── tutor/
│   ├── agente.py          # Agente BAF: intents, estados y transiciones (punto de entrada)
│   ├── conocimiento.py    # Carga de PDF, embeddings y RAG híbrido (vectores + BM25)
│   ├── clasificador.py    # Clasificador de intents liviano (reemplaza al de PyTorch de BAF)
│   ├── ligero.py          # Evita cargar la interfaz Streamlit de BAF, que no se usa
│   ├── quiz.py            # Generación y corrección de quizzes
│   ├── laboratorio.py     # Algoritmos de búsqueda y genéticos
│   └── servidor_web.py    # Sirve la página web en el mismo puerto del WebSocket
├── web/                   # Interfaz del chat (HTML, CSS, JavaScript)
├── data/diapositivas/     # PDF del curso (base de conocimiento)
├── config.yaml            # Configuración de BAF (idioma, umbral de intents, puerto)
├── requirements.txt
├── Dockerfile
└── .env.example           # Plantilla de variables de entorno
```

## Requisitos

- Python **3.10, 3.11 o 3.12** (BAF no soporta 3.13 todavía). Recomendado: 3.11.
- Una clave gratuita de [OpenRouter](https://openrouter.ai/keys).
- Unos 300 MB libres en disco. La instalación descarga cerca de 60 MB.

## Instalación local

1. **Descargar el proyecto**

   ```bash
   git clone <URL-del-repositorio> tutor-ia
   cd tutor-ia
   ```

2. **Crear y activar un entorno virtual**

   Todas las dependencias se instalan dentro de `.venv`. Si ves `ModuleNotFoundError: No module named 'baf'`,
   es porque el entorno no está activado o las dependencias no se instalaron en él.

   | Terminal | Crear el entorno | Activarlo |
   | --- | --- | --- |
   | Windows, Git Bash | `py -3.11 -m venv .venv` | `source .venv/Scripts/activate` |
   | Windows, PowerShell | `py -3.11 -m venv .venv` | `.venv\Scripts\Activate.ps1` |
   | Windows, CMD | `py -3.11 -m venv .venv` | `.venv\Scripts\activate.bat` |
   | macOS o Linux | `python3.11 -m venv .venv` | `source .venv/bin/activate` |

   Al activarlo, la línea de la terminal empieza con `(.venv)`. Comprueba que sea la versión correcta:

   ```bash
   python --version   # debe decir 3.10, 3.11 o 3.12
   ```

   Si `py -3.11` no funciona, instala Python 3.11 desde [python.org](https://www.python.org/downloads/release/python-3119/)
   (marca "Add python.exe to PATH") o usa la versión 3.10 o 3.12 que tengas.

   **Windows y OneDrive:** evita crear el proyecto dentro de una carpeta sincronizada con OneDrive, porque
   la sincronización bloquea archivos de `.venv` y la instalación puede fallar. Usa una carpeta
   como `C:\proyectos\tutor-ia`.

3. **Instalar dependencias** (con el entorno activado)

   ```bash
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   python -m pip install --no-deps besser-agentic-framework==4.6.1
   python -c "import nltk; nltk.download('punkt_tab')"
   python -c "import baf; print('BAF instalado correctamente')"
   ```

   BAF se instala con `--no-deps` a propósito: por defecto arrastra PyTorch, Streamlit y otras librerías
   que suman más de 1 GB y que este proyecto no usa. `requirements.txt` trae solo lo necesario.
   Con internet lento, si una descarga se corta por tiempo, agrega `--timeout 120 --retries 10` al comando
   y vuelve a ejecutarlo: pip reutiliza lo que ya descargó.

4. **Configurar la clave de OpenRouter**

   Copia `.env.example` como `.env` y escribe tu clave en `OPENROUTER_API_KEY`.
   El archivo `.env` está en `.gitignore`: nunca lo subas al repositorio.

5. **Ejecutar**

   ```bash
   python -m tutor.agente
   ```

   Ejecútalo desde la carpeta que contiene `tutor/` y `requirements.txt`, con el entorno activado.
   Arranca en segundos. La primera vez, con clave, calcula los embeddings de las diapositivas
   (menos de un minuto) y los guarda en `data/indice/` para no repetirlo.
   Cuando el registro muestre `server listening on 0.0.0.0:7860`, abre **http://localhost:7860**.

### Probar sin clave ni internet

```bash
EMBEDDINGS=hash python -m tutor.agente
```

Sin clave, el tutor sigue funcionando: muestra los fragmentos de diapositivas más relevantes en lugar de una
respuesta redactada, usa un banco de preguntas de respaldo en el quiz y el laboratorio funciona completo.

## Despliegue público en Hugging Face Spaces (gratis)

1. Crea una cuenta en [huggingface.co](https://huggingface.co) y luego **New Space**.
2. Elige un nombre (por ejemplo `tutor-ia`), **SDK: Docker**, plantilla **Blank**, hardware **CPU basic (free)**,
   visibilidad **Public**.
3. En el Space, ve a **Settings → Variables and secrets → New secret** y crea `OPENROUTER_API_KEY` con tu clave.
4. Sube el código al Space. La forma más simple es desde el navegador: en el Space abre
   **Files → + Contribute → Upload files**, arrastra el contenido de la carpeta del proyecto
   (`Dockerfile`, `README.md`, `config.yaml`, `requirements.txt` y las carpetas `tutor/`, `web/` y `data/diapositivas/`)
   y pulsa **Commit changes to main**. No subas `.env`, `.venv/` ni `data/indice/`.
   Los PDF se suben sin configurar nada (Hugging Face los guarda como archivos grandes automáticamente).

   Alternativa por consola (también maneja los PDF sola):

   ```bash
   pip install huggingface_hub
   hf auth login                       # pega un token con permiso de escritura (Settings → Access Tokens)
   hf upload <tu-usuario>/tutor-ia . . --repo-type=space --exclude ".env" ".venv/*" "data/indice/*" "application.log"
   ```

   Con `git push` normal Hugging Face rechaza los PDF por ser binarios; por eso se recomiendan las dos opciones anteriores.
5. El Space construye la imagen con el `Dockerfile` (5 a 10 minutos la primera vez). Sigue el progreso en la
   pestaña **Logs**; cuando diga `Tutor IA listo` queda publicado en `https://<tu-usuario>-tutor-ia.hf.space`.
6. **Código QR para la diapositiva final:** abre esa dirección y pulsa el botón **📱 QR** (abajo a la izquierda).
   Muestra el QR del sitio y permite descargarlo en PNG. Si quieres que el QR apunte a otra dirección, agrega en
   el `<head>` de `web/index.html`: `<meta name="tutor-qr-url" content="https://<tu-usuario>-tutor-ia.hf.space">`.

Un Space gratuito se suspende tras un tiempo sin visitas. **Ábrelo unos minutos antes de la sustentación**
para que esté despierto.

### Con Docker en cualquier servidor

```bash
docker build -t tutor-ia .
docker run -p 7860:7860 --env-file .env tutor-ia
```

## Funciones para la sustentación

| Función | Cómo se usa | Dónde está el código |
| --- | --- | --- |
| Laboratorio paso a paso | Laboratorio → elige un algoritmo; usa ▶ Reproducir, ◀ ▶ o la barra | `tutor/laboratorio.py` (datos `visual`), `web/extras.js` |
| Panel "¿Cómo encontré esta respuesta?" | Aparece bajo cada respuesta de Consultar | `tutor/conocimiento.py` (puntajes), `tutor/extras.py`, `web/extras.js` |
| Con RAG vs. sin RAG | Botón **Comparar** o escribe `compara: <pregunta>` | `tutor/extras.py` (estados `comparar_*`), `web/extras.js` |
| Código QR | Botón **📱 QR** en la página | `web/extras.js`, `web/vendor/qrcode.js` |

## Configuración

| Variable | Valor por defecto | Para qué sirve |
| --- | --- | --- |
| `OPENROUTER_API_KEY` | (ninguno) | Clave de OpenRouter para el LLM y los embeddings |
| `LLM_MODEL` | `nvidia/nemotron-3.5-super-vl:free` | Modelo principal |
| `LLM_FALLBACK_MODEL` | `particle-ai/particle-1:free` | Modelo que se usa si el principal falla |
| `EMBEDDINGS` | `openrouter` | `openrouter`, o `hash` para embeddings locales sin internet |
| `EMBEDDINGS_MODEL` | `nvidia/nemotron-3.5-embed-1b:free` | Modelo de embeddings |
| `PORT` | `7860` | Puerto de la página y del WebSocket |

Si cambias el modelo de embeddings, borra la carpeta `data/indice/` para que el índice se reconstruya.

## Por qué es liviano

BAF instalado completo ocupa más de 1 GB porque incluye PyTorch (clasificador de intents),
Streamlit (su interfaz de chat) y otras integraciones. Este proyecto usa BAF igual (agente, estados,
intents, transiciones, LLM, RAG y plataforma WebSocket) pero cambia tres piezas internas:

| Pieza de BAF | Reemplazo en el Tutor IA | Ahorro |
| --- | --- | --- |
| Clasificador de intents con PyTorch | `tutor/clasificador.py`: bolsa de palabras con stemming en español | PyTorch |
| Interfaz Streamlit | Página web propia en `web/` | Streamlit, pyarrow, psycopg2 |
| Base vectorial Chroma | Almacén en memoria de LangChain guardado en `data/indice/` | ChromaDB, onnxruntime |

## Cómo agregar o cambiar material

Copia los PDF en `data/diapositivas/`, borra `data/indice/` y reinicia. Si agregas una unidad nueva,
añade su nombre en el diccionario `UNIDADES` de `tutor/conocimiento.py` para que aparezca en el quiz.

## Problemas frecuentes

| Síntoma | Solución |
| --- | --- |
| `ModuleNotFoundError: No module named 'baf'` | Activa el entorno (`source .venv/Scripts/activate` en Git Bash) e instala `requirements.txt` dentro de él |
| `Resource punkt_tab not found` | Ejecuta `python -c "import nltk; nltk.download('punkt_tab')"` |
| El tutor responde "El modelo de lenguaje no está disponible" | Revisa la clave y los límites diarios de los modelos gratuitos de OpenRouter |
| La página queda en "Conectando…" | Revisa que el agente siga corriendo en la terminal y recarga |
| `ReadTimeoutError` durante `pip install` | Internet lento: repite con `--timeout 120 --retries 10` |
