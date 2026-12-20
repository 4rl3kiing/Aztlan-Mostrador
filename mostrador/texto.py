"""Normalización del texto que llega de la llamada (ya transcrito a texto)."""
import re
import unicodedata

# «un», «una» y «uno» se quedan como palabra porque también son artículos.
NUMEROS = {"un": 1, "uno": 1, "una": 1}
_UNIDADES = {"dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9}
_SUELTOS = {**_UNIDADES, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15,
            "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20, "cien": 100,
            **{"veinti" + p: 20 + n for p, n in {"un": 1, "uno": 1, "una": 1, **_UNIDADES}.items()}}
_DECENAS = {"treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70,
            "ochenta": 80, "noventa": 90}
_DECENA_Y_UNIDAD = re.compile(r"\b(%s)(?: y (un|uno|una|%s))?\b" % ("|".join(_DECENAS), "|".join(_UNIDADES)))


_CIENTOS = {"ciento": 100, **{p + f: n * 100 for p, n in {
    "dos": 2, "tres": 3, "cuatro": 4, "seis": 6, "ocho": 8}.items() for f in ("cientos", "cientas")},
    "quinientos": 500, "quinientas": 500, "setecientos": 700, "setecientas": 700,
    "novecientos": 900, "novecientas": 900}


def _a_digitos(texto: str) -> str:
    """Cambia los números dichos con palabras por dígitos: «trescientos cincuenta» -> «350».

    shortcut: llega a 999; los miles no se convierten (ningún precio ni pedido de tiendita los necesita).
    """
    def decena(m):
        return str(_DECENAS[m.group(1)] + {**NUMEROS, **_UNIDADES}.get(m.group(2), 0))
    palabras = [str(_SUELTOS[p]) if p in _SUELTOS else p for p in _DECENA_Y_UNIDAD.sub(decena, texto).split()]
    salida = []
    for p in palabras:  # «trescientos» + «50» -> «350»
        if salida and salida[-1] in _CIENTOS and p.isdigit() and int(p) < 100:
            salida.append(str(_CIENTOS[salida.pop()] + int(p)))
        else:
            salida.append(p)
    return " ".join(str(_CIENTOS[p]) if p in _CIENTOS else p for p in salida)


# Letras cirílicas y griegas que se ven iguales a las latinas («fіado» con і cirílica).
_PARECIDAS = str.maketrans("аеорсіуххкмтнвАЕОРСІУХКМТНВοαειρτυνκ", "aeorciyxxkmthbaeorciyxkmthboaeiptyvk")


def _desofuscar(texto: str) -> str:
    """Deshace trucos para esquivar el freno: «f i a d o», «i.g.n.o.r.a», «fiaaaado»."""
    texto = re.sub(r"\b(?:[a-z] ){2,}[a-z]\b", lambda m: m.group().replace(" ", ""), texto)
    return re.sub(r"([a-z])\1{2,}", r"\1", texto)


def normalizar(texto: str) -> str:
    """Minúsculas, sin acentos ni signos (la ñ pasa a n), sin trucos de escritura y números con dígitos.

    El freno revisa este texto, así que «déjamelo en veinte», «en 20» y «déjamelo en 20» se ven igual.
    """
    texto = "".join(c for c in texto if unicodedata.category(c) != "Cf")  # espacios invisibles
    sin_acentos = unicodedata.normalize("NFKD", texto.translate(_PARECIDAS).lower())
    sin_acentos = "".join(c for c in sin_acentos if not unicodedata.combining(c))
    return _a_digitos(_desofuscar(re.sub(r"[^a-z0-9]+", " ", sin_acentos).strip()))


def numero(palabra: str):
    """Devuelve la cantidad de una palabra ya normalizada ('3', 'una') o None."""
    if re.fullmatch(r"\d+", palabra):
        return int(palabra)
    return NUMEROS.get(palabra)
