# Imagen del Tutor IA: sirve la página web y el agente BAF en el puerto 7860
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    NLTK_DATA=/app/nltk_data \
    PORT=7860

WORKDIR /app

# Dependencias livianas y luego BAF sin sus dependencias pesadas (PyTorch, Streamlit...)
COPY requirements.txt .
RUN pip install -r requirements.txt \
 && pip install --no-deps besser-agentic-framework==4.6.1 \
 && python -c "import nltk; nltk.download('punkt_tab', download_dir='/app/nltk_data')"

COPY . .
# El índice vectorial se crea al arrancar; la carpeta debe poder escribirse (Hugging Face usa el usuario 1000)
RUN mkdir -p data/indice && chmod -R 777 data

EXPOSE 7860
CMD ["python", "-m", "tutor.agente"]
