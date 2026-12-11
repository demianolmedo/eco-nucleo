"""Implementación de comun/sesiones.py SIN procesos (NexOS, pedido 6): agentes a pedido. Ver comun/apedido.py.

No hay terminal ni proceso por agente: los turnos los corre un lanzador de afuera. Por eso aquí no se abre, no se teclea
ni se captura nada; "la sesión existe" significa "el agente tiene un turno en curso" (lo marca `eco turno empezar`).
Solo se usa si se pide (ECO_SESIONES=apedido): nunca la elige sola en lugar del anfitrión o la otra implementación.
"""
import os

NOMBRE = "apedido"
PRIORIDAD = 0
BINARIOS = ()


def disponible():
    return os.environ.get("ECO_SESIONES") == NOMBRE


def version():
    return "a pedido (sin sesiones vivas)"


def _agente(cfg, sesion):
    for n in cfg.nombres():
        if cfg.sesion(n) == sesion:
            return n
    return None


def nueva(cfg, sesion, orden, ancho=200, alto=50):
    return False, "a pedido: no hay sesiones vivas; los turnos los corre el lanzador (eco turno empezar)"


def existe(cfg, sesion):
    from . import apedido
    n = _agente(cfg, sesion)
    return bool(n) and apedido.en_turno(cfg, n)


def lista(cfg):
    from . import apedido
    return [cfg.sesion(n) for n in apedido.en_turno_todos(cfg)]


def matar(cfg, sesion):
    return False  # el turno lo termina el lanzador


def pid(cfg, sesion):
    return None


def capturar(cfg, sesion, colores=False):
    return ""


def pegar(cfg, sesion, texto):
    return False  # nadie teclea: lo que va a un agente queda en su cola


def teclas(cfg, sesion, *nombres):
    return False


def mirando(cfg, sesion):
    return 0


def apagar(cfg):
    return True


def como_ver(cfg):
    return "Agentes a pedido: no hay sesiones que mirar. Lo que hace cada agente queda en su conversación y en registro/apedido.log."
