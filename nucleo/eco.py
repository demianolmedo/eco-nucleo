#!/usr/bin/python3
# Lo lanza `eco` (el lanzador de shell de la fase 9), que elige el Python. También se puede correr directo: python3 eco.py ...
"""eco: comando único del Kit Ecosistema de Empresa. Uso: eco <subcomando> [argumentos]. Ver LEEME.md."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from eco_kit.comun import nucleo as _nucleo
_socket = _nucleo.destino(sys.argv[1:])  # pedido 10: en el modo de un usuario por agente, la orden la corre el núcleo
if _socket:
    sys.exit(_nucleo.cliente(_socket, sys.argv[1:]))
from eco_kit import despacho
sys.exit(despacho.main(sys.argv[1:]))
