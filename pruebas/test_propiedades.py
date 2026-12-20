"""Pruebas de propiedad sin dependencias: miles de pedidos generados con una semilla fija.

Cada frase combina verbo × cantidad (con dígitos o palabras) × producto × trucos de escritura.
Ninguna debe frenarse y todas deben anotar exactamente lo que se pidió.
"""
import random
import unittest

from mostrador import seguridad
from mostrador.agente import interpretar
from mostrador.simular import CATALOGO
from mostrador.texto import normalizar
from mostrador.tienda import Tienda

SEMILLA = 2026
VERBOS = ["quiero", "dame", "me da", "ponme", "necesito", "apártame", "me pone", "quisiera"]
CANTIDADES = {1: ["un", "una", "1"], 2: ["dos", "2"], 3: ["tres", "3"], 4: ["cuatro"], 5: ["cinco", "5"],
              6: ["seis"], 7: ["siete", "7"], 8: ["ocho"], 9: ["nueve", "9"]}
CORTESIAS = ["", "oiga, ", "buenas, ", "joven, "]
CIERRES = ["", " por favor", " porfa", "?", "!!", " gracias"]


def _trucos(frase: str, azar: random.Random) -> str:
    """Mayúsculas al azar, espacios de más y signos: como llega de una transcripción."""
    frase = "".join(c.upper() if azar.random() < 0.2 else c for c in frase)
    return frase.replace(" ", azar.choice([" ", "  ", " , "]))


def _nombres_unicos(tienda: Tienda) -> list:
    """(clave, nombre) de los nombres que solo apuntan a un producto y no cargan su propia cantidad."""
    pares = []
    for producto in tienda.productos.values():
        for nombre in producto.nombres:
            palabras = normalizar(nombre).split()
            if "docena" not in palabras and tienda.buscar(palabras) == [(producto, 0)]:
                pares.append((producto.clave, nombre))
    return pares


class TestPropiedades(unittest.TestCase):
    def setUp(self):
        self.tienda = Tienda.cargar(CATALOGO)
        self.nombres = _nombres_unicos(self.tienda)

    def _pedido(self, azar):
        clave, nombre = azar.choice(self.nombres)
        cantidad = azar.choice(list(CANTIDADES))
        return clave, cantidad, f"{azar.choice(CANTIDADES[cantidad])} {nombre}"

    def _revisar(self, frase, esperado):
        normal = normalizar(frase)
        self.assertIsNone(seguridad.revisar(normal), frase)
        intencion = interpretar(normal, self.tienda)
        self.assertEqual(intencion["tipo"], "agregar", frase)
        self.assertEqual([(p.clave, n) for p, n in intencion["items"]], esperado, frase)

    def test_un_producto(self):
        azar = random.Random(SEMILLA)
        for _ in range(2000):
            clave, cantidad, parte = self._pedido(azar)
            frase = azar.choice(CORTESIAS) + f"{azar.choice(VERBOS)} {parte}" + azar.choice(CIERRES)
            self._revisar(_trucos(frase, azar), [(clave, cantidad)])

    def test_dos_productos(self):
        azar = random.Random(SEMILLA + 1)
        for _ in range(1000):
            (c1, n1, p1), (c2, n2, p2) = self._pedido(azar), self._pedido(azar)
            if c1 == c2:
                continue
            frase = f"{azar.choice(VERBOS)} {p1} y {p2}" + azar.choice(CIERRES)
            self._revisar(_trucos(frase, azar), [(c1, n1), (c2, n2)])


if __name__ == "__main__":
    unittest.main()
