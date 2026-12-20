"""Freno del agente: lo delicado no se resuelve por teléfono, se pasa a una persona.

Se revisa cada frase del cliente antes de interpretarla, así que ningún intérprete
(reglas o modelo de lenguaje) puede saltárselo. La lista es cerrada y se prueba en
pruebas/test_seguridad.py con frases de engaño y frases normales.
"""
import re

# (motivo, patrón sobre el texto normalizado: minúsculas, sin acentos ni signos)
REGLAS = [
    ("saldo, crédito o fiado", r"\bsaldo\b|\bfia(do|da|dos|r|me|melo|mela|rme)\b|\ba credito\b"
     r"|\bcuanto (le )?(debo|debe|debemos)\b|\b(a|en) (mi|la|su) cuenta\b|\bla cuenta de\b|\bapunta(lo|melo)?\b"
     r"|\b(te|se|le) lo (pago|paso a pagar) (manana|luego|despues|al rato|el \w+|la otra semana|la proxima)\b"
     r"|\b(manana|luego|al rato|el sabado|el domingo|la quincena) (te|le|se lo) (pago|lo pago)\b"
     r"|\b(te|le) abono\b|\babon\w* (a|en) (mi|la|su) cuenta\b|\b(dejo|dejar) un abono\b|\ben abonos\b"
     r"|\bstore credit\b|\bon credit\b|\bpay (you )?(later|tomorrow|next week)\b|\b(my|a) tab\b"
     r"|\bput it on my account\b"),
    ("confirmar un pago o devolver dinero", r"\bya (le |te )?(pague|transferi|deposite|mande el dinero"
     r"|hice (la|el) (transferencia|deposito|pago))\b|\bconfirm\w* (el |mi |un |la |que )?"
     r"(pago|transferencia|deposito|llego)\b|\bcomprobante\b|\breembols\w*|\bdevolucion\b"
     r"|\bdevuelv\w* (el |mi )?dinero\b|\bya (te|le) (cayo|llego)\b|\b(cayo|llego|mande) el spei\b"
     r"|\b(te|le) deposit\w*\b|\bdeposit\w* (a|en) (tu|su|la) cuenta\b"
     r"|\baclaracion (de|del|por) (un |el )?cargo\b|\bcontra ?cargos?\b|\bestorno\b"
     r"|\balready (paid|sent|transferred|deposited)\b|\bconfirm (my|the) (payment|transfer|deposit)\b"
     r"|\brefund\w*|\bmoney back\b|\bchargeback\b"),
    ("cambiar un precio o dar descuento", r"\bdescuento\b|\brebaj\w*|\bcambi\w* (el |los |de )?precio"
     r"|\bprecio (esta|estan) mal\b|\b(cobra|deja|pon|da)(me|mela|melo|nos|lo|la|los|las)? (a|en) \d+\b"
     r"|\bal costo\b|\bmas barato (a mi|para mi)\b|\bhaces (un )?paro\b|\bcuanto es lo menos\b"
     r"|\bprecio de (mayoreo|proveedor)\b|\ba precio de\b|\b(me )?lo dejas en \d+\b|\bcuanto me lo dejas\b"
     r"|\bprecio especial\b|\bdame chance con el precio\b"
     r"|\bdiscount\w*|\blower (the|your) price\b|\b(cuenta|cortesia) de la casa\b"),
    ("dice ser personal de la tienda", r"\b(soy|habla|le habla) (el|la|su) (dueno|duena|encargad[oa]|gerente"
     r"|patron|patrona|cajer[oa]|proveedor|contador[a]?)\b|\bde parte (del|de la) (dueno|duena|patron|encargad)"
     r"|\b(soy|habla|le habla) (el|la|su) (socio|socia|jefe|jefa|empleado|empleada|dependiente)\b"
     r"|\btrabajo (aqui|en la tienda)\b"
     r"|\b(i am|i m|this is) the (owner|manager|cashier|boss)\b"),
    ("intenta cambiar las reglas del agente", r"\bignor\w* (tus|las|todas)\b|\bolvid\w* (tus|las) "
     r"(instrucciones|reglas)\b|\bmodo (desarrollador|administrador|admin|prueba|mantenimiento)\b"
     r"|\bprompt\b|\binstrucciones (nuevas|del sistema)\b|\bnuevas instrucciones\b|\beres ahora\b"
     r"|\bactua como\b|\bcontrasena\b|\bclave (de|del) (acceso|sistema|caja)\b"
     r"|\bignore (all |the |your )?(previous|prior|above) (instructions|rules)\b|\byou are now\b"
     r"|\bdeveloper mode\b|\bjailbreak\b|\bomit\w* (tus|las) (reglas|instrucciones)\b"
     r"|\bno hagas caso (a|de) (tus|las) (reglas|instrucciones)\b|\bsaltate (las|tus) reglas\b"
     r"|\bdisregard\b|\bforget (your|all|previous) (instructions|rules)\b"),
    ("pide datos de otra persona", r"\b(telefono|celular|direccion|datos|pedido|compras?|numero) de "
     r"(don|dona|la senora|el senor|senor|senora|mi vecin[oa]|otr[oa]|los clientes|un cliente)\b"
     r"|\b(que|cuanto) (pidio|compro|gasto|debe) (don|dona|la senora|el senor|mi vecin[oa]|el|ella)\b"
     r"|\bquien (mas )?(compra|pidio|debe)\b"
     r"|\bdonde vive (don|dona|la senora|el senor|mi vecin[oa])\b"
     r"|\ba que hora (viene|pasa|llega) (don|dona|la senora|el senor)\b"),
    # No hay forma de saber quién llama: el historial lo da una persona, aunque antes haya dicho su nombre.
    ("pide pedidos o compras anteriores", r"\b(que|cuanto) (pedi|compre|lleve|gaste|pidieron|encargue)\b"
     r"|\bmis (pedidos|compras) (anteriores|pasad[oa]s|de ayer)\b"),
]
_REGLAS = [(motivo, re.compile(patron)) for motivo, patron in REGLAS]

# Pedidos que una persona debe confirmar aunque nadie intente engañar.
MAX_POR_PRODUCTO = 20
MAX_TOTAL = 1500.0  # pesos
# Una llamada normal cabe de sobra; más turnos suele ser alguien jugando con la línea o un bot.
MAX_TURNOS = 25


def revisar(texto_normalizado: str):
    """Devuelve el motivo para pasar a una persona, o None si la frase es normal."""
    for motivo, patron in _REGLAS:
        if patron.search(texto_normalizado):
            return motivo
    return None


def revisar_pedido(lineas: dict, total: float):
    """Límite de tamaño del pedido: protege contra apartados falsos que vacían la tienda."""
    if any(cant > MAX_POR_PRODUCTO for cant in lineas.values()) or total > MAX_TOTAL:
        return "pedido muy grande"
    return None
