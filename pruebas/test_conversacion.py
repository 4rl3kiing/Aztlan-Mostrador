"""Detalles de la conversación por voz: correcciones, frases para texto a voz y límites de la llamada."""
import io
import unittest

from mostrador import seguridad
from mostrador.agente import Agente, _pesos
from mostrador.simular import CATALOGO, simular
from mostrador.tienda import Tienda


def llamada(*frases):
    t = Tienda.cargar(CATALOGO)
    return simular(frases, t, salida=io.StringIO()), t


class TestCorrecciones(unittest.TestCase):
    def test_cambio_de_opinion_en_la_misma_frase(self):
        agente, _ = llamada("dame tres refrescos, mejor no, solo dos")
        self.assertEqual(agente.pedido, {"REF600": 2})

    def test_mejor_corrige_en_vez_de_sumar(self):
        agente, _ = llamada("quiero tres refrescos", "mejor solo dos refrescos")
        self.assertEqual(agente.pedido, {"REF600": 2})

    def test_cambiar_un_producto_por_otro(self):
        agente, _ = llamada("quiero una leche", "cambiame la leche por dos kilos de arroz")
        self.assertEqual(agente.pedido, {"ARR1": 2})

    def test_si_tardio_no_agrega_lo_consultado(self):
        agente, _ = llamada("tienen aceite?", "que llevo?", "si")
        self.assertEqual(agente.pedido, {})

    def test_mejor_sin_producto_corrige_el_ultimo_a_granel(self):
        agente, _ = llamada("quiero tortillas", "mejor medio kilo")
        self.assertEqual(agente.pedido, {"TOR1": 0.5})

    def test_mejor_fraccion_de_algo_entero_pregunta(self):
        agente, _ = llamada("quiero un pan", "mejor medio")
        self.assertEqual((agente.pedido, agente.sugerido), ({"PAN1": 1}, {"PAN1": 1}))

    def test_otra_mas_suma_al_ultimo(self):
        agente, _ = llamada("dame una leche", "otra más", "y otras dos")
        self.assertEqual(agente.pedido, {"LEC1": 4})

    def test_otra_mas_sin_pedido_no_inventa(self):
        agente, _ = llamada("otra más")
        self.assertEqual(agente.pedido, {})

    def test_interprete_sin_productos_no_truena(self):
        agente = Agente(Tienda.cargar(CATALOGO), interprete=lambda texto, t: {"tipo": "reemplazar", "items": []})
        self.assertEqual(agente.responder("algo").accion, "responder")


class TestVoz(unittest.TestCase):
    def test_frases_con_unidad(self):
        agente = Agente(Tienda.cargar(CATALOGO))
        texto = agente.responder("quiero dos litros de leche y una docena de huevo").texto
        self.assertIn("2 litros de leche entera", texto)
        self.assertIn("1 docena de huevo blanco", texto)

    def test_confirma_con_el_primer_nombre_y_guarda_el_completo(self):
        t, salida = Tienda.cargar(CATALOGO), io.StringIO()
        simular(["quiero una leche", "es todo", "a nombre de María López"], t, salida=salida)
        self.assertIn("Listo, María. Su pedido", salida.getvalue())
        self.assertNotIn("Listo, María López", salida.getvalue())
        self.assertEqual(t.pedidos[0].nombre, "María López")

    def test_pesos_con_centavos(self):
        self.assertEqual(_pesos(35.5), "35 pesos con 50 centavos")
        self.assertEqual(_pesos(1), "1 peso")
        self.assertEqual(_pesos(0.5), "50 centavos")
        self.assertEqual(_pesos(1500), "1,500 pesos")

    def test_nombre_largo_sin_me_llamo(self):
        t, salida = Tienda.cargar(CATALOGO), io.StringIO()
        simular(["quiero una leche", "es todo", "María de los Ángeles López"], t, salida=salida)
        self.assertEqual(t.pedidos[0].nombre, "María De Los Ángeles López")

    def test_folio_corto_y_no_consecutivo(self):
        t = Tienda.cargar(CATALOGO)
        folios = [t.apartar({"JAB1": 1}, "Ana", "").folio for _ in range(10)]
        self.assertEqual(len(set(folios)), 10)
        for folio in folios:
            self.assertRegex(folio, r"^[A-HJ-NP-Z2-9]{4}$")


class TestLimitesDeLlamada(unittest.TestCase):
    def test_demasiados_turnos_pasan_a_persona(self):
        agente, t = llamada(*["hola"] * (seguridad.MAX_TURNOS + 1))
        self.assertEqual(agente.estado, "transferido")
        self.assertEqual(t.alertas[0].motivo, "llamada demasiado larga")


if __name__ == "__main__":
    unittest.main()
