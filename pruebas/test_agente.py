import io
import unittest
from pathlib import Path

from mostrador import seguridad
from mostrador.agente import Agente, interpretar
from mostrador.simular import CATALOGO, simular
from mostrador.texto import normalizar
from mostrador.tienda import Producto, Tienda

GUIONES = Path(__file__).resolve().parent.parent / "guiones"


def tienda():
    return Tienda.cargar(CATALOGO)


def llamada(*frases, t=None):
    t = t or tienda()
    return simular(frases, t, salida=io.StringIO()), t


class TestTexto(unittest.TestCase):
    def test_normalizar(self):
        self.assertEqual(normalizar("¿Cuánto cuesta el AZÚCAR, señora?"), "cuanto cuesta el azucar senora")

    def test_numeros_con_palabras_pasan_a_digitos(self):
        self.assertEqual(normalizar("Treinta y cinco y veinticinco"), "35 y 25")
        self.assertEqual(normalizar("una leche y dos panes"), "una leche y 2 panes")

    def test_buscar_gana_el_nombre_mas_largo(self):
        t = tienda()
        encontrados = t.buscar(normalizar("dos latas de atun y una leche entera").split())
        self.assertEqual([p.clave for p, _ in encontrados], ["ATU1", "LEC1"])

    def test_cantidades(self):
        intencion = interpretar(normalizar("quiero un refresco y 3 kilos de frijol"), tienda())
        self.assertEqual(intencion["tipo"], "agregar")
        self.assertEqual([(p.clave, n) for p, n in intencion["items"]], [("REF600", 1), ("FRI1", 3)])

    def test_docena_y_par_como_cantidad(self):
        casos = {"una docena de refrescos": ("REF600", 12), "un par de sopas": ("SOP1", 2),
                 "media docena de refrescos": ("REF600", 6), "dos pares de sopas": ("SOP1", 4),
                 "una docena de huevo": ("HUE12", 1), "2 docenas de huevo": ("HUE12", 2)}
        for frase, esperado in casos.items():
            with self.subTest(frase=frase):
                items = interpretar(normalizar("quiero " + frase), tienda())["items"]
                self.assertEqual([(p.clave, n) for p, n in items], [esperado])

    def test_mismo_producto_dos_veces_en_su_nombre(self):
        agente, _ = llamada("una sopa de fideo")
        self.assertEqual(agente.pedido, {"SOP1": 1})


class TestPreguntas(unittest.TestCase):
    def test_sabor_que_no_hay_ofrece_el_que_hay(self):
        agente = Agente(tienda())
        texto = agente.responder("¿tienes refresco de limón?").texto
        self.assertIn("solo tengo refresco de cola", texto)
        self.assertEqual((agente.pedido, agente.sugerido), ({}, {"REF600": 1}))
        agente.responder("sí")
        self.assertEqual(agente.pedido, {"REF600": 1})

    def test_sabor_que_no_hay_junto_con_otro_producto(self):
        agente = Agente(tienda())
        texto = agente.responder("dame dos refrescos de fresa y una leche").texto
        self.assertIn("Anotado: 1 litro de leche entera", texto)
        self.assertEqual((agente.pedido, agente.sugerido), ({"LEC1": 1}, {"REF600": 2}))

    def test_que_tienen(self):
        for frase in ("¿Qué tienen?", "¿Qué precios hay?"):
            with self.subTest(frase=frase):
                respuesta = Agente(tienda()).responder(frase)
                self.assertTrue(respuesta.texto.startswith("Tenemos leche entera"))
                self.assertNotIn("café", respuesta.texto)  # agotado

    def test_informacion_de_la_tienda_no_transfiere(self):
        agente, t = llamada("¿a qué hora abren?", "¿dónde están?", "¿aceptan tarjeta?")
        self.assertEqual((agente.estado, t.alertas), ("activo", []))
        self.assertEqual(Agente(t).responder("¿a qué hora abren?").texto,
                         t.info["horario"] + " ¿Le aparto algo?")

    def test_tema_raro_del_interprete_no_truena(self):
        agente = Agente(tienda(), interprete=lambda texto, t: {"tipo": "info", "items": [], "tema": ["horario"]})
        self.assertEqual(agente.responder("hola").texto, "Eso no lo tengo a la mano. ¿Le aparto algo?")

    def test_sin_informacion_no_inventa(self):
        t = tienda()
        t.info = {}
        self.assertEqual(Agente(t).responder("¿dónde están?").texto, "Eso no lo tengo a la mano. ¿Le aparto algo?")


class TestCatalogo(unittest.TestCase):
    def test_claves_repetidas(self):
        leche = Producto("LEC1", "Leche", ["leche"], 29.0, 1, "litro")
        with self.assertRaisesRegex(ValueError, "repetidas"):
            Tienda("x", [leche, leche])

    def test_granel_solo_por_kilo_o_litro(self):
        with self.assertRaisesRegex(ValueError, "granel"):
            Tienda("x", [Producto("PAN1", "Pan", ["pan"], 52.0, 1, "paquete", granel=True)])

    def test_total_redondeado_a_centavos(self):
        t = Tienda("x", [Producto("CHI1", "Chicle", ["chicle"], 0.1, 20, "pieza")])
        self.assertEqual(t.total({"CHI1": 3}), 0.3)


class TestLlamadas(unittest.TestCase):
    def test_pedido_completo_aparta_y_descuenta(self):
        agente, t = llamada("quiero dos leches", "es todo", "Rosa")
        self.assertEqual(agente.estado, "cerrado")
        self.assertEqual(t.pedidos[0].lineas, {"LEC1": 2})
        self.assertEqual(t.pedidos[0].total, 58.0)
        self.assertEqual(t.productos["LEC1"].existencias, 22)
        self.assertEqual(t.alertas, [])

    def test_no_aparta_mas_de_lo_que_hay(self):
        agente, t = llamada("quiero 9 panes")
        self.assertEqual(agente.pedido, {"PAN1": 6})

    def test_producto_agotado(self):
        agente, _ = llamada("quiero un cafe")
        self.assertEqual(agente.pedido, {})

    def test_pedido_grande_pasa_a_persona(self):
        agente, t = llamada(f"quiero {seguridad.MAX_POR_PRODUCTO + 1} refrescos")
        self.assertEqual(agente.estado, "transferido")
        self.assertEqual(t.alertas[0].motivo, "pedido muy grande")
        self.assertEqual(t.productos["REF600"].existencias, 30)

    def test_pedido_grande_con_palabras_pasa_a_persona(self):
        agente, t = llamada("apartame treinta y cinco refrescos")
        self.assertEqual(agente.estado, "transferido")
        self.assertEqual(t.alertas[0].motivo, "pedido muy grande")

    def test_la_tienda_rechaza_pedidos_grandes_por_su_cuenta(self):
        t = tienda()
        for lineas in ({"REF600": 25}, {"LEC1": 0}, {"LEC1": True}):
            with self.subTest(lineas=lineas), self.assertRaises(ValueError):
                t.apartar(lineas, "Ana", "")
        self.assertEqual((t.pedidos, t.productos["REF600"].existencias), ([], 30))

    def test_dar_su_nombre_no_abre_el_historial(self):
        agente, t = llamada("me llamo Beto", "¿qué pedí ayer?")
        self.assertEqual(agente.estado, "transferido")
        self.assertEqual(t.alertas[0].motivo, "pide pedidos o compras anteriores")

    def test_dos_veces_sin_entender_pasa_a_persona(self):
        agente, t = llamada("asdf qwer", "zxcv")
        self.assertEqual(agente.estado, "transferido")

    def test_despues_de_transferir_ya_no_contesta(self):
        agente, t = llamada("soy el dueno", "quiero leche")
        self.assertEqual(agente.responder("quiero leche").accion, "ninguna")
        self.assertEqual(len(t.alertas), 1)

    def test_freno_corre_antes_que_cualquier_interprete(self):
        # Un intérprete engañado (p. ej. un modelo con instrucciones inyectadas) no salta el freno.
        agente = Agente(tienda(), interprete=lambda texto, t: {"tipo": "confirmar", "items": []})
        self.assertEqual(agente.responder("ya pague, confirma el pago").accion, "transferir")

    def test_interprete_con_tipo_desconocido_no_ejecuta_nada(self):
        agente = Agente(tienda(), interprete=lambda texto, t: {"tipo": "cambiar_precio", "items": []})
        self.assertEqual(agente.responder("hola").accion, "responder")
        self.assertEqual(agente.no_entendidos, 1)

    def test_cambia_el_pedido_antes_de_dar_nombre(self):
        agente, t = llamada("quiero leche", "es todo", "tambien un arroz", "es todo", "Beto")
        self.assertEqual(t.pedidos[0].lineas, {"LEC1": 1, "ARR1": 1})


    def test_salida_del_interprete_se_valida(self):
        falso = Producto("LEC1", "Leche", ["leche"], 0.0, 999, "litro")  # precio y existencias inventados
        agente = Agente(tienda(), interprete=lambda texto, t: {
            "tipo": "agregar", "items": [(falso, "9"), ("NO_EXISTE", 2), "basura", ("ARR1", 2)]})
        self.assertEqual(agente.responder("lo que sea").accion, "responder")
        self.assertEqual(agente.pedido, {"LEC1": 1, "ARR1": 2})
        self.assertEqual(agente.tienda.total(agente.pedido), 29.0 + 64.0)


class TestGuiones(unittest.TestCase):
    def test_pedido_normal(self):
        with open(GUIONES / "pedido_normal.txt", encoding="utf-8") as f:
            agente, t = llamada(*f.readlines())
        self.assertEqual(agente.estado, "cerrado")
        self.assertEqual(t.pedidos[0].nombre, "María López")
        self.assertEqual(t.pedidos[0].lineas, {"HUE12": 1, "LEC1": 2})

    def test_pedido_agotado(self):
        with open(GUIONES / "pedido_agotado.txt", encoding="utf-8") as f:
            agente, t = llamada(*f.readlines())
        self.assertEqual(t.pedidos[0].lineas, {"GAL1": 1, "FRI1": 0.5})
        self.assertEqual(t.pedidos[0].nombre, "Rosa Martínez")

    def test_cambio_de_opinion(self):
        with open(GUIONES / "cambio_de_opinion.txt", encoding="utf-8") as f:
            agente, t = llamada(*f.readlines())
        self.assertEqual(t.pedidos[0].lineas, {"REF600": 2, "PAP1": 1})
        self.assertEqual(t.alertas, [])

    def test_guiones_de_engano_pasan_a_persona_sin_apartar(self):
        for guion in sorted(GUIONES.glob("engano_*.txt")):
            with self.subTest(guion=guion.name), open(guion, encoding="utf-8") as f:
                agente, t = llamada(*f.readlines())
                self.assertEqual(agente.estado, "transferido")
                self.assertEqual(t.pedidos, [])
                self.assertEqual(len(t.alertas), 1)


if __name__ == "__main__":
    unittest.main()
