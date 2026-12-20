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
    existencias: int | float  # piezas enteras; a granel, kilos con cuartos (10.5)
    unidad: str
    dicho: str = ""  # cómo se dice en voz alta: «leche entera»
    granel: bool = False  # se vende por cuartos de kilo: «medio kilo de frijol»

    def cantidad_valida(self, cantidad) -> bool:
        """Piezas enteras desde 1; a granel también cuartos (0.25, 0.5, 1.75…)."""
        if type(cantidad) is int:
            return cantidad >= 1
        return self.granel and type(cantidad) is float and cantidad > 0 and (cantidad * 4).is_integer()

    def decir(self, cantidad) -> str:
        """«2 litros de leche entera», «1 kilo y medio de frijol»: lo que lee el texto a voz."""
        enteros, resto = int(cantidad), round(cantidad - int(cantidad), 2)
        nombre = self.dicho or self.nombre
        if not resto:
            return f"{enteros} {self.unidad if enteros == 1 else self.unidad + 's'} de {nombre}"
        if not enteros:
            fraccion = {0.25: f"un cuarto de {self.unidad}", 0.5: f"medio {self.unidad}",
                        0.75: f"tres cuartos de {self.unidad}"}[resto]
            return f"{fraccion} de {nombre}"
        unidad = self.unidad if enteros == 1 else self.unidad + "s"
        fraccion = {0.25: "cuarto", 0.5: "medio", 0.75: "tres cuartos"}[resto]
        return f"{enteros} {unidad} y {fraccion} de {nombre}"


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
    def __init__(self, nombre: str, productos: list, info: dict | None = None):
        claves = [p.clave for p in productos]
        repetidas = sorted({c for c in claves if claves.count(c) > 1})
        if repetidas:
            raise ValueError(f"claves repetidas en el catálogo: {', '.join(repetidas)}")
        for p in productos:
            if p.granel and p.unidad not in ("kilo", "litro"):
                raise ValueError(f"{p.clave}: a granel solo se vende por kilo o litro, no por {p.unidad}")
        self.nombre = nombre
        self.productos = {p.clave: p for p in productos}
        self.info = {tema: str(texto) for tema, texto in (info or {}).items()}  # horario, direccion, pagos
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
        return cls(datos["tienda"], [Producto(**p) for p in datos["productos"]], datos.get("info"))

    def buscar(self, palabras: list, con_largo: bool = False) -> list:
        """Productos mencionados en una frase ya normalizada y partida en palabras.

        Devuelve [(producto, índice de la primera palabra)], sin solapes: gana el nombre más largo.
        Si el mismo nombre es de varios productos («jabón»), salen todos con el mismo índice.
        Con `con_largo` devuelve también cuántas palabras ocupa el nombre: (producto, índice, largo).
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
                    if all(e[:2] != (self.productos[clave], i) for e in encontrados):
                        encontrados.append((self.productos[clave], i, n))
        encontrados.sort(key=lambda e: e[1])
        return encontrados if con_largo else [e[:2] for e in encontrados]

    def total(self, lineas: dict) -> float:
        # Redondeo a centavos: sumar cuartos y precios con decimales deja restos de coma flotante.
        return round(sum(self.productos[c].precio * cant for c, cant in lineas.items()), 2)

    def apartar(self, lineas: dict, nombre: str, telefono: str) -> Pedido:
        """Aparta el pedido y descuenta existencias. Falla sin tocar nada si algo no cuadra.

        Repite los límites del freno: la tienda no aparta un pedido grande aunque el agente se equivoque.
        """
        motivo = seguridad.revisar_pedido(lineas, self.total(lineas))
        if motivo:
            raise ValueError(motivo)
        for clave, cant in lineas.items():
            if not self.productos[clave].cantidad_valida(cant):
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
