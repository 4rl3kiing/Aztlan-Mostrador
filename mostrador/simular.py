"""Llamada simulada en texto, sin teléfono ni servicios de pago.

    python3 -m mostrador.simular guiones/pedido_normal.txt   # guion: una frase del cliente por línea
    python3 -m mostrador.simular                              # escribe tú las frases; Ctrl+D termina
"""
import argparse
import sys
from pathlib import Path

from .agente import Agente
from .tienda import Tienda

CATALOGO = Path(__file__).resolve().parent.parent / "datos" / "catalogo_ejemplo.json"


def simular(frases, tienda, telefono="+520000000000", salida=sys.stdout):
    """Corre una llamada y devuelve el agente al final, para revisar su estado."""
    agente = Agente(tienda, telefono)
    print(f"Mostrador: {agente.saludar().texto}", file=salida)
    for frase in frases:
        frase = frase.strip()
        if not frase or frase.startswith("#"):
            continue
        print(f"Cliente:   {frase}", file=salida)
        respuesta = agente.responder(frase)
        if respuesta.accion == "ninguna":
            break
        print(f"Mostrador: {respuesta.texto}", file=salida)
        if respuesta.accion == "transferir":
            print(f"[pasa la llamada a una persona: {respuesta.motivo}]", file=salida)
            break
        if respuesta.accion in ("apartar", "colgar"):
            break
    return agente


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("guion", nargs="?", help="archivo con una frase del cliente por línea")
    parser.add_argument("--catalogo", default=str(CATALOGO))
    args = parser.parse_args(argv)
    tienda = Tienda.cargar(args.catalogo)
    if args.guion:
        with open(args.guion, encoding="utf-8") as f:
            agente = simular(f.readlines(), tienda)
    else:
        agente = simular(sys.stdin, tienda)
    print(f"\nEstado final: {agente.estado}. Pedidos apartados: {len(tienda.pedidos)}. "
          f"Alertas para el dueño: {len(tienda.alertas)}.")


if __name__ == "__main__":
    main()
