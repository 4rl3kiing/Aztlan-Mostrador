"""Catálogo, pedidos apartados y alertas de una tienda.

shortcut: todo vive en memoria; el panel del dueño (DeveloperWeek) necesitará guardarlo en disco.
"""
import json
import secrets
from dataclasses import dataclass, field
from datetime import datetime

from . import seguridad
from .texto import normalizar


@dataclass
class Producto:
    clave: str
    nombre: str
    nombres: list
    precio: float
    existencias: int
    unidad: str
    dicho: str = ""  # cómo se dice en voz alta: «leche entera»

    def decir(self, cantidad: int) -> str:
        """«2 litros de leche entera»: lo que lee el texto a voz."""
        unidad = self.unidad if cantidad == 1 else self.unidad + "s"
        return f"{cantidad} {unidad} de {self.dicho or self.nombre}"


@dataclass
class Pedido:
    folio: str
    nombre: str
    telefono: str
    lineas: dict  # clave -> cantidad
    total: float
    hora: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))


@dataclass
class Alerta:
    motivo: str
    texto: str
    telefono: str
    hora: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))


def _variantes(nombre: str):
    """El nombre tal cual y sus plurales simples ('leche' -> 'leches')."""
    base = normalizar(nombre)
    return {base, base + "s", base + "es"}


class Tienda:
    def __init__(self, nombre: str, productos: list):
        self.nombre = nombre
        self.productos = {p.clave: p for p in productos}
        self.pedidos: list[Pedido] = []
        self.alertas: list[Alerta] = []
        # (palabras del nombre, clave), del nombre más largo al más corto
        self._nombres = sorted(
            ((tuple(v.split()), p.clave) for p in productos for n in p.nombres for v in _variantes(n)),
            key=lambda par: -len(par[0]),
        )

    @classmethod
    def cargar(cls, ruta: str) -> "Tienda":
        with open(ruta, encoding="utf-8") as f:
            datos = json.load(f)
        return cls(datos["tienda"], [Producto(**p) for p in datos["productos"]])

    def buscar(self, palabras: list) -> list:
        """Productos mencionados en una frase ya normalizada y partida en palabras.

        Devuelve [(producto, índice de la primera palabra)], sin solapes: gana el nombre más largo.
        Si el mismo nombre es de varios productos («jabón»), salen todos con el mismo índice.
        """
        usadas, tomados, encontrados = set(), {}, []
        for nombre, clave in self._nombres:
            n = len(nombre)
            for i in range(len(palabras) - n + 1):
                tramo = set(range(i, i + n))
                if tuple(palabras[i:i + n]) != nombre:
                    continue
                if not tramo & usadas or tomados.get((i, n)) == nombre:
                    usadas |= tramo
                    tomados[(i, n)] = nombre
                    if (self.productos[clave], i) not in encontrados:
                        encontrados.append((self.productos[clave], i))
        return sorted(encontrados, key=lambda par: par[1])

    def total(self, lineas: dict) -> float:
        return sum(self.productos[c].precio * cant for c, cant in lineas.items())

    def apartar(self, lineas: dict, nombre: str, telefono: str) -> Pedido:
        """Aparta el pedido y descuenta existencias. Falla sin tocar nada si algo no cuadra.

        Repite los límites del freno: la tienda no aparta un pedido grande aunque el agente se equivoque.
        """
        motivo = seguridad.revisar_pedido(lineas, self.total(lineas))
        if motivo:
            raise ValueError(motivo)
        for clave, cant in lineas.items():
            if type(cant) is not int or cant < 1:
                raise ValueError("cantidad no válida")
            if cant > self.productos[clave].existencias:
                raise ValueError("las existencias cambiaron durante la llamada")
        for clave, cant in lineas.items():
            self.productos[clave].existencias -= cant
        pedido = Pedido(self._folio(), nombre, telefono, dict(lineas), self.total(lineas))
        self.pedidos.append(pedido)
        return pedido

    def _folio(self) -> str:
        """Clave corta al azar: no deja adivinar cuántos pedidos hay ni el de otro cliente.

        Sin 0/O ni 1/I para que se entienda por teléfono.
        """
        usados = {p.folio for p in self.pedidos}
        while True:
            folio = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(4))
            if folio not in usados:
                return folio

    def alertar(self, motivo: str, texto: str, telefono: str) -> Alerta:
        alerta = Alerta(motivo, texto, telefono)
        self.alertas.append(alerta)
        return alerta
