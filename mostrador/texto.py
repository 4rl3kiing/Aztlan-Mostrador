"""Normalización del texto que llega de la llamada (ya transcrito a texto)."""
import re
import unicodedata

NUMEROS = {
    "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
    "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11,
    "doce": 12, "quince": 15, "veinte": 20,
}


def normalizar(texto: str) -> str:
    """Minúsculas, sin acentos ni signos; la ñ pasa a n. Los números se conservan."""
    sin_acentos = unicodedata.normalize("NFKD", texto.lower())
    sin_acentos = "".join(c for c in sin_acentos if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", sin_acentos).strip()


def numero(palabra: str):
    """Devuelve la cantidad de una palabra ('3', 'tres') o None."""
    if re.fullmatch(r"\d+", palabra):
        return int(palabra)
    return NUMEROS.get(palabra)
