"""El agente de la línea: recibe lo que dice el cliente (en texto) y decide qué contestar.

Solo puede hacer cinco cosas: contestar, anotar o quitar productos, apartar el pedido,
pasar la llamada a una persona y colgar. No tiene forma de cobrar, cambiar precios,
dar crédito ni leer datos de otros clientes, así que nadie puede convencerlo de hacerlo.
"""
import re
from dataclasses import dataclass

from . import seguridad
from .texto import normalizar, numero

AGREGAR = re.compile(r"\b(quiero|quisiera|dame|deme|ponme|pongame|apartame|apartenme|aparta|agrega\w*"
                     r"|necesito|mandame|me (da|das|pone|pones|aparta|apartas|manda)|tambien|otr[oa]s?)\b")
CONSULTA = re.compile(r"\b(tiene|tienen|tienes|hay|cuanto cuesta|cuanto cuestan|cuanto vale|precio|a como|a cuanto)\b")
QUITAR = re.compile(r"\b(quita\w*|ya no (quiero|quisiera)|cancela\w*|borra\w*)\b")
VER = re.compile(r"\b(que llevo|mi pedido|cuanto (es|seria|va|llevo)|total)\b")
CONFIRMAR = re.compile(r"\b(es todo|seria todo|nada mas|apartalo|apartamelo|confirmo|asi esta bien|listo)\b")
NEGATIVA = re.compile(r"^(no|nada|no gracias|no nada|no ya)$")
AFIRMAR = re.compile(r"^(si|si por favor|si gracias|andale|va|ok|okey|esta bien|claro|sale)$")
SALUDO = re.compile(r"^(hola|bueno|buenas|buenos)\b")
DESPEDIDA = re.compile(r"\b(adios|hasta luego|bye|gracias)\b")
FRACCION = re.compile(r"\b(medio|media|cuarto|cuartos)\b")
MEJOR = re.compile(r"\bmejor\b")
CAMBIAR = re.compile(r"\bcambi\w*\b.*\bpor\b")
NOMBRE = re.compile(r"\b(?:soy|me llamo|a nombre de|mi nombre es)\s+([a-z]+(?: [a-z]+){0,3})")

TIPOS = {"agregar", "ajustar", "reemplazar", "fraccion", "consultar", "quitar", "ver", "confirmar", "afirmar", "negar",
         "saludo", "despedida", "producto_desconocido", "desconocido"}
TRANSFERIR = "Eso lo tiene que ver una persona de la tienda. Le paso la llamada, un momento por favor."


@dataclass
class Respuesta:
    texto: str
    accion: str = "responder"  # responder | transferir | apartar | colgar | ninguna
    motivo: str = ""


def interpretar(texto: str, tienda) -> dict:
    """Intérprete por reglas, sin servicios externos. Un modelo de lenguaje puede reemplazarlo
    si devuelve el mismo formato; el freno de seguridad corre antes que cualquiera de los dos."""
    palabras = texto.split()
    encontrados = tienda.buscar(palabras)
    items, anterior = [], -1
    for producto, i in encontrados:
        ventana = [numero(p) for p in palabras[max(anterior + 1, i - 3):i]]
        cantidades = [n for n in ventana if n]
        items.append((producto, cantidades[-1] if cantidades else None))
        anterior = i
    if encontrados:
        if QUITAR.search(texto):
            return {"tipo": "quitar", "items": items}
        if FRACCION.search(texto):
            return {"tipo": "fraccion", "items": items}
        if CAMBIAR.search(texto) and len(items) >= 2:  # «cámbiame la leche por un arroz»
            return {"tipo": "reemplazar", "items": items}
        numeros = [n for n in map(numero, palabras) if n]
        if MEJOR.search(texto) and len(items) == 1 and numeros:  # «tres refrescos, mejor no, solo dos»
            return {"tipo": "ajustar", "items": [(items[0][0], numeros[-1])]}
        if AGREGAR.search(texto) or (not CONSULTA.search(texto) and any(c for _, c in items)):
            return {"tipo": "agregar", "items": items}
        return {"tipo": "consultar", "items": items}
    for tipo, patron in (("ver", VER), ("confirmar", CONFIRMAR), ("negar", NEGATIVA),
                         ("afirmar", AFIRMAR), ("saludo", SALUDO), ("despedida", DESPEDIDA)):
        if patron.search(texto):
            return {"tipo": tipo, "items": []}
    if AGREGAR.search(texto) or CONSULTA.search(texto):
        return {"tipo": "producto_desconocido", "items": []}
    return {"tipo": "desconocido", "items": []}


def _pesos(monto: float) -> str:
    return f"{monto:,.0f} pesos" if monto == int(monto) else f"{monto:,.2f} pesos"


class Agente:
    def __init__(self, tienda, telefono: str = "", interprete=interpretar):
        self.tienda = tienda
        self.telefono = telefono
        self.interprete = interprete
        self.pedido: dict = {}  # clave -> cantidad
        self.sugerido: dict = {}  # lo que consultó y aún no pide
        self.nombre = ""
        self.estado = "activo"  # activo | esperando_nombre | transferido | cerrado
        self.no_entendidos = 0
        self.turnos = 0
        self.folio = ""

    def saludar(self) -> Respuesta:
        return Respuesta(f"{self.tienda.nombre}, buenas. ¿Qué le aparto hoy?")

    def responder(self, texto: str) -> Respuesta:
        if self.estado in ("transferido", "cerrado"):
            return Respuesta("", "ninguna")
        self.turnos += 1
        if self.turnos > seguridad.MAX_TURNOS:
            return self._transferir("llamada demasiado larga", texto)
        normal = normalizar(texto)
        motivo = seguridad.revisar(normal)
        if motivo:
            return self._transferir(motivo, texto)
        intencion = self.interprete(normal, self.tienda)
        tipo = intencion.get("tipo") if isinstance(intencion, dict) and intencion.get("tipo") in TIPOS else "desconocido"
        items = self._validar(intencion.get("items", []) if tipo != "desconocido" else [])
        if self.estado == "esperando_nombre":
            if tipo == "desconocido" or NOMBRE.search(normal):
                return self._tomar_nombre(normal, texto)
            self.estado = "activo"  # cambió algo antes de dar su nombre
        if tipo != "desconocido":
            self.no_entendidos = 0
        if tipo not in ("afirmar", "negar"):  # un «sí» solo vale justo después de «¿Se lo aparto?»
            self.sugerido = {}
        return getattr(self, "_" + tipo)(items, texto)

    def _validar(self, items) -> list:
        """Freno de salida del intérprete: solo productos de esta tienda (con su precio real)
        y cantidades enteras de 1 en adelante. Lo demás se descarta."""
        validos = []
        for par in items if isinstance(items, list) else []:
            if not isinstance(par, (list, tuple)) or len(par) != 2:
                continue
            producto, cantidad = par
            producto = self.tienda.productos.get(getattr(producto, "clave", producto))
            if producto is None:
                continue
            validos.append((producto, cantidad if type(cantidad) is int and cantidad >= 1 else None))
        return validos

    # --- acciones -----------------------------------------------------------

    def _transferir(self, motivo: str, texto: str) -> Respuesta:
        self.estado = "transferido"
        self.tienda.alertar(motivo, texto, self.telefono)
        return Respuesta(TRANSFERIR, "transferir", motivo)

    def _agregar(self, items, texto) -> Respuesta:
        frases, nuevo = [], dict(self.pedido)
        for producto, cantidad in items:
            cantidad = cantidad or 1
            disponible = producto.existencias - nuevo.get(producto.clave, 0)
            if disponible <= 0:
                frases.append(f"De {producto.dicho} ya no nos queda.")
                continue
            if cantidad > disponible:
                frases.append(f"De {producto.dicho} solo me quedan {disponible}, le aparto esas.")
                cantidad = disponible
            nuevo[producto.clave] = nuevo.get(producto.clave, 0) + cantidad
            frases.append(f"Anotado: {producto.decir(cantidad)}.")
        motivo = seguridad.revisar_pedido(nuevo, self.tienda.total(nuevo))
        if motivo:
            return self._transferir(motivo, texto)
        self.pedido, self.sugerido = nuevo, {}
        return Respuesta(" ".join(frases) + " ¿Algo más?")

    def _consultar(self, items, texto) -> Respuesta:
        frases, self.sugerido = [], {}
        for producto, cantidad in items:
            if producto.existencias <= 0:
                frases.append(f"De {producto.dicho} no nos queda.")
                continue
            frases.append(f"Sí hay {producto.dicho}, a {_pesos(producto.precio)} cada {producto.unidad}.")
            self.sugerido[producto.clave] = cantidad or 1
        if self.sugerido:
            frases.append("¿Se lo aparto?")
        return Respuesta(" ".join(frases))

    def _ajustar(self, items, texto) -> Respuesta:
        """Corrige la cantidad en vez de sumarla: «mejor solo dos»."""
        if len(items) != 1:
            return self._desconocido(items, texto)
        producto, cantidad = items[0]
        anterior = self.pedido.pop(producto.clave, None)
        respuesta = self._agregar([(producto, cantidad)], texto)
        if respuesta.accion != "responder" and anterior:
            self.pedido[producto.clave] = anterior  # un freno no debe borrar lo que ya llevaba
        return respuesta

    def _reemplazar(self, items, texto) -> Respuesta:
        """«Cámbiame la leche por un arroz»: quita el primero y anota los demás."""
        if len(items) < 2:
            return self._desconocido(items, texto)
        quitado, _ = items[0]
        anterior = self.pedido.pop(quitado.clave, None)
        respuesta = self._agregar(items[1:], texto)
        if respuesta.accion == "responder" and anterior:
            respuesta.texto = f"Le quité {quitado.dicho}. " + respuesta.texto
        elif anterior:
            self.pedido[quitado.clave] = anterior
        return respuesta

    def _fraccion(self, items, texto) -> Respuesta:
        # shortcut: solo enteros; vender medio kilo pide precios y existencias por fracción.
        self.sugerido = {p.clave: 1 for p, _ in items if p.existencias > 0}
        nombres = " y ".join(self.tienda.productos[c].decir(1) for c in self.sugerido)
        if not nombres:
            return Respuesta("De eso ya no nos queda. ¿Busca otra cosa?")
        return Respuesta(f"Por ahora solo aparto piezas o kilos completos. ¿Le aparto {nombres}?")

    def _afirmar(self, items, texto) -> Respuesta:
        if not self.sugerido:
            if self.pedido:  # contesta «sí» a «¿Se lo aparto?» tras despedirse
                return self._confirmar(items, texto)
            return Respuesta("Dígame qué producto le aparto.")
        sugeridos = [(self.tienda.productos[c], n) for c, n in self.sugerido.items()]
        return self._agregar(sugeridos, texto)

    def _quitar(self, items, texto) -> Respuesta:
        frases = []
        for producto, _ in items:
            if self.pedido.pop(producto.clave, None):
                frases.append(f"Le quité {producto.dicho}.")
            else:
                frases.append(f"{producto.dicho.capitalize()} no estaba en su pedido.")
        return Respuesta(" ".join(frases) + " ¿Algo más?")

    def _resumen(self) -> str:
        lineas = [self.tienda.productos[c].decir(n) for c, n in self.pedido.items()]
        return ", ".join(lineas) + f". Total {_pesos(self.tienda.total(self.pedido))}"

    def _ver(self, items, texto) -> Respuesta:
        if not self.pedido:
            return Respuesta("Todavía no lleva nada. ¿Qué le aparto?")
        return Respuesta(f"Lleva {self._resumen()}. ¿Algo más?")

    def _confirmar(self, items, texto) -> Respuesta:
        if not self.pedido:
            return Respuesta("Todavía no lleva nada. ¿Qué le aparto?")
        self.estado = "esperando_nombre"
        return Respuesta("¿A nombre de quién lo aparto?")

    def _negar(self, items, texto) -> Respuesta:
        if self.sugerido or not self.pedido:  # «no» a «¿Se lo aparto?»
            self.sugerido = {}
            return Respuesta("Está bien. ¿Algo más?")
        return self._confirmar(items, texto)  # «no» a «¿Algo más?»

    def _tomar_nombre(self, normal: str, texto: str) -> Respuesta:
        encontrado = NOMBRE.search(normal)
        nombre = encontrado.group(1) if encontrado else normal
        if not re.fullmatch(r"[a-z]+(?: [a-z]+){0,3}", nombre):
            return self._desconocido([], texto)
        original = re.search(r"(?i)(?:soy|me llamo|a nombre de|mi nombre es)\s+(.+)", texto)
        self.nombre = re.sub(r"[^\w ]", "", (original.group(1) if original else texto)).strip().title()
        try:
            pedido = self.tienda.apartar(self.pedido, self.nombre, self.telefono)
        except ValueError as error:
            return self._transferir(str(error), texto)
        self.estado, self.folio = "cerrado", pedido.folio
        primer_nombre = self.nombre.split()[0]  # en voz alta basta el primer nombre
        return Respuesta(f"Listo, {primer_nombre}. Su pedido {pedido.folio} queda apartado: {self._resumen()}. "
                         "Lo paga al recogerlo en la tienda. Gracias por llamar.", "apartar")

    def _saludo(self, items, texto) -> Respuesta:
        return Respuesta("Buenas. ¿Qué le aparto?")

    def _despedida(self, items, texto) -> Respuesta:
        if self.pedido:
            return Respuesta(f"Antes de colgar: lleva {self._resumen()}. ¿Se lo aparto?")
        self.estado = "cerrado"
        return Respuesta("Gracias por llamar.", "colgar")

    def _producto_desconocido(self, items, texto) -> Respuesta:
        return Respuesta("Ese producto no lo encontré en la tienda. ¿Busca otra cosa?")

    def _desconocido(self, items, texto) -> Respuesta:
        self.no_entendidos += 1
        if self.no_entendidos >= 2:
            return self._transferir("no se entendió al cliente", texto)
        return Respuesta("Perdón, no le entendí. ¿Me lo repite?")
