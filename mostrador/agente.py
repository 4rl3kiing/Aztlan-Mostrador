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
NOMBRE = re.compile(r"\b(?:soy|me llamo|a nombre de|mi nombre es)\s+([a-z]+(?: [a-z]+){0,5})")
NOMBRE_SUELTO = re.compile(r"[a-z]+(?: [a-z]+){0,5}")  # «maria de los angeles lopez»
OTRA = re.compile(r"\b(otr[oa]s?|un[oa]) mas\b|\botr[oa]s? (igual(es)?|\d+)\b|^otr[oa]s?$")
LISTAR = re.compile(r"\bque (tienen|tienes|tiene|hay|venden|vende|manejan)\b|\b(que|cuales) precios\b"
                    r"|\blista de precios\b|\bque productos\b")
INFO = {"horario": re.compile(r"\b(a que hora|horario|abren|cierran|abierto|abiertos)\b"),
        "direccion": re.compile(r"\b(donde (estan|queda|quedan|se ubican)|direccion|ubicacion|como llego)\b"),
        "pagos": re.compile(r"\b(aceptan|reciben|formas? de pago|puedo pagar|pago con|tarjeta|efectivo|transferencia)\b")}
MULTIPLOS = {"docena": 12, "docenas": 12, "par": 2, "pares": 2}
# Palabras tras «de» que no nombran un sabor ni una presentación: «una leche de las grandes», «de a kilo».
_NO_VARIANTE = {"la", "el", "los", "las", "un", "una", "uno", "a", "favor", "por", "mi", "su", "tu", "lo",
                "esa", "ese", "esas", "esos", "esta", "este", "estas", "estos", "aqui", "siempre"}

TIPOS = {"agregar", "elegir", "variante", "listar", "info", "ajustar", "reemplazar", "fraccion", "consultar", "quitar", "ver", "confirmar", "afirmar", "negar",
         "saludo", "despedida", "producto_desconocido", "desconocido"}
TRANSFERIR = "Eso lo tiene que ver una persona de la tienda. Le paso la llamada, un momento por favor."


@dataclass
class Respuesta:
    texto: str
    accion: str = "responder"  # responder | transferir | apartar | colgar | ninguna
    motivo: str = ""


def _cantidad_fraccion(texto: str):
    """«medio» 0.5, «un cuarto» 0.25, «tres cuartos» 0.75, «2 kilos y medio» 2.5, o None."""
    m = re.search(r"\b(?:(\d+|un|una) )?(?:kilos?|litros?) y (medio|media|cuarto)\b", texto)
    if m:
        return float((numero(m.group(1)) if m.group(1) else 1) + (0.25 if m.group(2) == "cuarto" else 0.5))
    if re.search(r"\b3 cuartos\b", texto):
        return 0.75
    if re.search(r"\bcuarto\b", texto):
        return 0.25
    if re.search(r"\b(medio|media)\b", texto):
        return 0.5
    return None


def _cantidad(ventana: list, producto):
    """Cantidad dicha antes del producto: «3», «una docena» 12, «media docena» 6, «un par» 2, o None.

    La docena no multiplica en lo que ya se vende por docena («2 docenas de huevo» son 2).
    """
    for j, palabra in enumerate(ventana):
        if palabra in MULTIPLOS and producto.unidad != "docena":
            antes = [n for n in map(numero, ventana[:j]) if n]
            base = 0.5 if j and ventana[j - 1] == "media" else (antes[-1] if antes else 1)
            return int(base * MULTIPLOS[palabra])
    cantidades = [n for n in map(numero, ventana) if n]
    return cantidades[-1] if cantidades else None


def _variantes(encontrados: list, palabras: list) -> tuple:
    """Separa «refresco de limón» (pide un sabor o tamaño que no hay) de los productos pedidos.

    Devuelve (encontrados sin el producto que solo nombra el sabor, índices de los productos con variante).
    """
    pedidos, con_variante, sabores = [], set(), set()
    for producto, i, largo in encontrados:
        fin = i + largo
        if i in sabores:
            continue
        siguiente = palabras[fin + 1] if fin + 1 < len(palabras) and palabras[fin] == "de" else ""
        if siguiente and not siguiente.isdigit() and siguiente not in _NO_VARIANTE:
            if siguiente in _propias(producto):  # «sopa de fideo»: el mismo producto, no dos
                sabores |= {j for p, j, _ in encontrados if j == fin + 1 and p is producto}
            else:
                con_variante.add(i)
                sabores.add(fin + 1)  # «limón» en «refresco de limón» no es un pedido de limón
        pedidos.append((producto, i))
    return [(p, i) for p, i in pedidos if i not in sabores], con_variante


def _propias(producto) -> set:
    return set(normalizar(" ".join(producto.nombres + [producto.dicho, producto.nombre])).split())


def interpretar(texto: str, tienda) -> dict:
    """Intérprete por reglas, sin servicios externos. Un modelo de lenguaje puede reemplazarlo
    si devuelve el mismo formato; el freno de seguridad corre antes que cualquiera de los dos."""
    palabras = texto.split()
    encontrados, con_variante = _variantes(tienda.buscar(palabras, con_largo=True), palabras)
    items, anterior, cantidad = [], -1, None
    for producto, i in encontrados:
        if i != anterior:  # las variantes de un mismo nombre comparten la cantidad
            cantidad = _cantidad(palabras[max(anterior + 1, i - 3):i], producto)
        items.append((producto, cantidad))
        anterior = i
    if encontrados:
        if QUITAR.search(texto):
            return {"tipo": "quitar", "items": items}
        if CAMBIAR.search(texto) and len(set(i for _, i in encontrados)) >= 2:  # «cámbiame la leche por un arroz»
            return {"tipo": "reemplazar", "items": items}
        indices = [i for _, i in encontrados]
        if len(set(indices)) < len(indices):  # «jabón» sirve para dos productos: que el cliente elija
            return {"tipo": "elegir", "items": items}
        if con_variante:  # «¿tienes refresco de limón?»: se ofrece el que hay, no se anota otro
            return {"tipo": "variante", "items": [it for it, (_, i) in zip(items, encontrados) if i in con_variante],
                    "resto": [it for it, (_, i) in zip(items, encontrados) if i not in con_variante]}
        if FRACCION.search(texto) and not (re.search(r"\bmedia docena\b", texto)  # «media docena» son 6
                                           and all(p.unidad != "docena" for p, _ in items)):
            fraccion = _cantidad_fraccion(texto)
            if len(items) == 1 and items[0][0].granel and fraccion:  # «medio kilo de frijol»
                tipo = "consultar" if CONSULTA.search(texto) and not AGREGAR.search(texto) else "agregar"
                return {"tipo": tipo, "items": [(items[0][0], fraccion)]}
            return {"tipo": "fraccion", "items": items}
        numeros = [n for n in map(numero, palabras) if n]
        if MEJOR.search(texto) and len(items) == 1 and numeros:  # «tres refrescos, mejor no, solo dos»
            return {"tipo": "ajustar", "items": [(items[0][0], numeros[-1])]}
        if AGREGAR.search(texto) or (not CONSULTA.search(texto) and any(c for _, c in items)):
            return {"tipo": "agregar", "items": items}
        return {"tipo": "consultar", "items": items}
    for tema, patron in INFO.items():
        if patron.search(texto):
            return {"tipo": "info", "items": [], "tema": tema}
    for tipo, patron in (("listar", LISTAR), ("ver", VER), ("confirmar", CONFIRMAR), ("negar", NEGATIVA),
                         ("afirmar", AFIRMAR), ("saludo", SALUDO), ("despedida", DESPEDIDA)):
        if patron.search(texto):
            return {"tipo": tipo, "items": []}
    if AGREGAR.search(texto) or CONSULTA.search(texto):
        return {"tipo": "producto_desconocido", "items": []}
    return {"tipo": "desconocido", "items": []}


_DELETREO = {"A": "árbol", "B": "burro", "C": "casa", "D": "dedo", "E": "Elena", "F": "foco", "G": "gato",
             "H": "hotel", "J": "jarra", "K": "kilo", "L": "luna", "M": "mamá", "N": "nube", "P": "papá",
             "Q": "queso", "R": "rosa", "S": "sol", "T": "taza", "U": "uva", "V": "vaca", "W": "Walter",
             "X": "xilófono", "Y": "yegua", "Z": "zapato"}


def deletrear(folio: str) -> str:
    """«Y7KR» -> «Y de yegua, 7, K de kilo, R de rosa»: se entiende por teléfono."""
    return ", ".join(f"{c} de {_DELETREO[c]}" if c in _DELETREO else c for c in folio)


def _pesos(monto: float) -> str:
    """Como se dice en voz alta: «35 pesos con 50 centavos»."""
    pesos, centavos = divmod(round(monto * 100), 100)
    if not pesos and centavos:
        return f"{centavos} centavos"
    texto = f"{pesos:,} {'peso' if pesos == 1 else 'pesos'}"
    return texto + (f" con {centavos} centavos" if centavos else "")


class Agente:
    def __init__(self, tienda, telefono: str = "", interprete=interpretar):
        self.tienda = tienda
        self.telefono = telefono
        self.interprete = interprete
        self.pedido: dict = {}  # clave -> cantidad
        self.sugerido: dict = {}  # lo que consultó y aún no pide
        self.opciones: dict = {}  # variantes ofrecidas: clave -> cantidad que pidió
        self.nombre = ""
        self.estado = "activo"  # activo | esperando_nombre | transferido | cerrado
        self.no_entendidos = 0
        self.turnos = 0
        self.folio = ""
        self.ultimo = ""  # clave del último producto anotado: «otra más», «mejor medio kilo»
        self.tema = ""  # de qué pregunta en una intención «info»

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
        resto = self._validar(intencion.get("resto", [])) if tipo == "variante" else []
        tema = intencion.get("tema") if tipo == "info" else ""
        self.tema = tema if isinstance(tema, str) else ""  # un modelo podría mandar otra cosa
        if not items and tipo in ("desconocido", "producto_desconocido"):
            tipo, items = self._referencia(normal) or (tipo, items)
        if self.estado == "esperando_nombre":
            if tipo == "desconocido" or NOMBRE.search(normal):
                return self._tomar_nombre(normal, texto)
            self.estado = "activo"  # cambió algo antes de dar su nombre
        if tipo != "desconocido":
            self.no_entendidos = 0
        if tipo not in ("afirmar", "negar"):  # un «sí» solo vale justo después de «¿Se lo aparto?»
            self.sugerido = {}
        opciones, self.opciones = self.opciones, {}
        elegido = self._elegido(opciones, items, normal)
        if elegido:  # eligió una de las variantes que le ofrecimos
            return self._agregar([elegido], texto)
        if tipo == "variante":
            return self._variante(items, resto, texto)
        return getattr(self, "_" + tipo)(items, texto)

    def _referencia(self, normal: str):
        """«otra más» u «otras 2» suman al último producto; «mejor medio kilo» corrige su cantidad."""
        producto = self.tienda.productos.get(self.ultimo) if self.ultimo in self.pedido else None
        if producto is None:
            return None
        numeros = [n for n in map(numero, normal.split()) if n]
        if OTRA.search(normal):
            return "agregar", [(producto, numeros[-1] if numeros else 1)]
        if MEJOR.search(normal):
            cantidad = _cantidad_fraccion(normal) if FRACCION.search(normal) else None
            cantidad = cantidad if cantidad is not None else (numeros[-1] if numeros else None)
            if cantidad is None:
                return None
            if not producto.cantidad_valida(cantidad):  # medio refresco: se ofrece la pieza
                return "fraccion", [(producto, None)]
            return "ajustar", [(producto, cantidad)]
        return None

    def _elegido(self, opciones: dict, items: list, normal: str):
        """Reconoce la respuesta a «¿Cuál le aparto?»: «el de ropa», «el primero», «jabón para ropa»."""
        if not opciones:
            return None
        claves = list(opciones)
        if len(items) == 1 and items[0][0].clave in opciones:
            return items[0][0], items[0][1] or opciones[items[0][0].clave]
        for i, ordinal in enumerate(("primer", "segund", "tercer")):
            if i < len(claves) and re.search(rf"\b{ordinal}[oa]?\b", normal):
                return self.tienda.productos[claves[i]], opciones[claves[i]]
        palabras = set(normal.split())
        propias = {c: set(normalizar(" ".join(self.tienda.productos[c].nombres + [self.tienda.productos[c].dicho])).split())
                   for c in claves}
        coinciden = [c for c in claves
                     if palabras & (propias[c] - set().union(*(propias[o] for o in claves if o != c)))]
        if len(coinciden) == 1:
            return self.tienda.productos[coinciden[0]], opciones[coinciden[0]]
        return None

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
            validos.append((producto, cantidad if producto.cantidad_valida(cantidad) else None))
        return validos

    # --- acciones -----------------------------------------------------------

    def _transferir(self, motivo: str, texto: str) -> Respuesta:
        self.estado = "transferido"
        self.tienda.alertar(motivo, texto, self.telefono)
        return Respuesta(TRANSFERIR, "transferir", motivo)

    def _agregar(self, items, texto) -> Respuesta:
        frases, nuevo, ultimo = [], dict(self.pedido), ""
        for producto, cantidad in items:
            cantidad = cantidad or 1
            disponible = producto.existencias - nuevo.get(producto.clave, 0)
            if disponible <= 0:
                frases.append(f"De {producto.dicho} ya no nos queda.")
                continue
            if cantidad > disponible:
                frases.append(f"Solo me quedan {producto.decir(disponible)}, se los aparto.")
                cantidad = disponible
            nuevo[producto.clave] = nuevo.get(producto.clave, 0) + cantidad
            frases.append(f"Anotado: {producto.decir(cantidad)}.")
            ultimo = producto.clave
        motivo = seguridad.revisar_pedido(nuevo, self.tienda.total(nuevo))
        if motivo:
            return self._transferir(motivo, texto)
        if ultimo:
            self.ultimo = ultimo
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
        frases.append("¿Se lo aparto?" if self.sugerido else "¿Busca otra cosa?")
        return Respuesta(" ".join(frases))

    def _variante(self, items, resto, texto) -> Respuesta:
        """Pidió un sabor o tamaño que no hay: ofrece el que sí hay y anota lo demás de la frase."""
        if len(items) > 1:  # «jabón de lavanda»: que elija entre los que hay
            return self._elegir(items, texto)
        frases = []
        if resto:
            respuesta = self._agregar(resto, texto)
            if respuesta.accion != "responder":
                return respuesta
            frases.append(respuesta.texto.removesuffix(" ¿Algo más?"))
        producto, cantidad = items[0]
        if producto.existencias - self.pedido.get(producto.clave, 0) <= 0:
            frases.append(f"De ese no tengo, y de {producto.dicho} ya no nos queda. ¿Busca otra cosa?")
            return Respuesta(" ".join(frases))
        self.sugerido = {producto.clave: cantidad or 1}
        frases.append(f"De ese no tengo; solo tengo {producto.dicho}, a {_pesos(producto.precio)} "
                      f"cada {producto.unidad}. ¿Se lo aparto?")
        return Respuesta(" ".join(frases))

    def _listar(self, items, texto) -> Respuesta:
        """«¿Qué tienen?»: unos cuantos productos con existencias; la lista entera no se lee por teléfono."""
        hay = [p.dicho for p in self.tienda.productos.values() if p.existencias > 0][:5]
        if not hay:
            return Respuesta("Por ahora no tengo nada para apartar. Disculpe.")
        return Respuesta(f"Tenemos {', '.join(hay[:-1])} y {hay[-1]}, entre otras cosas. ¿Qué busca?")

    def _info(self, items, texto) -> Respuesta:
        dato = self.tienda.info.get(self.tema)
        if not dato:
            return Respuesta("Eso no lo tengo a la mano. ¿Le aparto algo?")
        return Respuesta(f"{dato} ¿Le aparto algo?")

    def _elegir(self, items, texto) -> Respuesta:
        hay = [(p, c) for p, c in items if p.existencias > 0]
        if len(hay) == 1:
            return self._consultar(hay, texto)
        if not hay:
            return Respuesta("De eso ya no nos queda. ¿Busca otra cosa?")
        self.opciones = {p.clave: c or 1 for p, c in hay}
        nombres = ", ".join(p.dicho for p, _ in hay[:-1]) + f" y {hay[-1][0].dicho}"
        return Respuesta(f"Tengo {nombres}. ¿Cuál le aparto?")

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
        """«Cámbiame la leche por un arroz»: quita el que lleva y anota los demás.

        Con un nombre de varios productos («el jabón») quita el que está en el pedido y no anota sus variantes.
        """
        if len(items) < 2:
            return self._desconocido(items, texto)
        quitado = next((p for p, _ in items if p.clave in self.pedido), items[0][0])
        nombres = set(quitado.nombres)
        nuevos = [(p, c) for p, c in items if p is not quitado and not nombres & set(p.nombres)]
        if not nuevos:
            return self._desconocido(items, texto)
        anterior = self.pedido.pop(quitado.clave, None)
        respuesta = self._agregar(nuevos, texto)
        if respuesta.accion == "responder" and anterior:
            respuesta.texto = f"Le quité {quitado.dicho}. " + respuesta.texto
        elif anterior:
            self.pedido[quitado.clave] = anterior
        return respuesta

    def _fraccion(self, items, texto) -> Respuesta:
        # Fracción de algo que no se vende a granel (pan, refresco): se ofrece la pieza entera.
        self.sugerido = {p.clave: 1 for p, _ in items if p.existencias > 0}
        nombres = " y ".join(self.tienda.productos[c].decir(1) for c in self.sugerido)
        if not nombres:
            return Respuesta("De eso ya no nos queda. ¿Busca otra cosa?")
        return Respuesta(f"Eso se vende completo, no por fracción. ¿Le aparto {nombres}?")

    def _afirmar(self, items, texto) -> Respuesta:
        if not self.sugerido:
            if self.pedido:  # contesta «sí» a «¿Se lo aparto?» tras despedirse
                return self._confirmar(items, texto)
            return Respuesta("Dígame qué producto le aparto.")
        sugeridos = [(self.tienda.productos[c], n) for c, n in self.sugerido.items()]
        return self._agregar(sugeridos, texto)

    def _quitar(self, items, texto) -> Respuesta:
        quitados = [p for p, _ in items if self.pedido.pop(p.clave, None)]
        if quitados:  # con «el jabón» quita el que lleva y no menciona la otra variante
            frases = [f"Le quité {p.dicho}." for p in quitados]
        else:
            frases = [f"{p.dicho.capitalize()} no estaba en su pedido." for p, _ in items]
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
        if not NOMBRE_SUELTO.fullmatch(nombre):
            return self._desconocido([], texto)
        original = re.search(r"(?i)(?:soy|me llamo|a nombre de|mi nombre es)\s+(.+)", texto)
        self.nombre = re.sub(r"[^\w ]", "", (original.group(1) if original else texto)).strip().title()
        try:
            pedido = self.tienda.apartar(self.pedido, self.nombre, self.telefono)
        except ValueError as error:
            return self._transferir(str(error), texto)
        self.estado, self.folio = "cerrado", pedido.folio
        primer_nombre = self.nombre.split()[0]  # en voz alta basta el primer nombre
        return Respuesta(f"Listo, {primer_nombre}. Su pedido es {pedido.folio}: {deletrear(pedido.folio)}. Queda apartado: {self._resumen()}. "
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
