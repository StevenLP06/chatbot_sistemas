"""Clasificador de intents liviano para BAF (sin PyTorch).

BAF entrena por defecto una red neuronal pequeña con PyTorch en cada estado. PyTorch pesa
cientos de MB, así que este proyecto la reemplaza por un clasificador de bolsa de palabras:

1. Cada frase de entrenamiento y cada mensaje se normalizan: minúsculas, sin tildes,
   sin palabras vacías ("qué", "la", "un"...) y reducidos a su raíz (stemming Snowball en español).
2. La confianza de un intent es la mejor coincidencia entre el mensaje y sus frases:
   (palabras en común / palabras de la frase) × min(1, 2 / palabras del mensaje).
   Así "menú" o "quiero un quiz" tienen confianza alta, y una pregunta larga que solo
   comparte una palabra con un comando queda por debajo del umbral y se va al RAG.

Se integra con BAF reemplazando la clase que el motor NLP instancia para cada estado.
"""
from baf.nlp.intent_classifier.intent_classifier import IntentClassifier
from baf.nlp.intent_classifier.intent_classifier_prediction import IntentClassifierPrediction

from tutor.conocimiento import tokenizar


class ClasificadorIntentsLigero(IntentClassifier):
    """Clasificador de intents por coincidencia de palabras normalizadas."""

    def __init__(self, nlp_engine, state):
        super().__init__(nlp_engine, state)
        self._frases: dict = {}

    def train(self) -> None:
        self._frases = {
            intent: [set(tokenizar(frase)) for frase in intent.training_sentences if tokenizar(frase)]
            for intent in self._state.intents
        }

    def predict(self, message: str) -> list[IntentClassifierPrediction]:
        palabras = set(tokenizar(message))
        predicciones = []
        for intent in self._state.intents:
            confianza = 0.0
            if palabras:
                for frase in self._frases.get(intent, []):
                    comunes = len(palabras & frase)
                    if comunes:
                        puntaje = (comunes / len(frase)) * min(1.0, 2 / len(palabras))
                        confianza = max(confianza, puntaje)
            predicciones.append(IntentClassifierPrediction(intent, confianza, message, []))
        return predicciones


def usar_clasificador_ligero() -> None:
    """Hace que BAF use este clasificador en lugar del de PyTorch."""
    import sys
    import types
    nombre = 'baf.nlp.intent_classifier.simple_intent_classifier_pytorch'
    modulo = types.ModuleType(nombre)
    modulo.SimpleIntentClassifierTorch = ClasificadorIntentsLigero
    sys.modules[nombre] = modulo
