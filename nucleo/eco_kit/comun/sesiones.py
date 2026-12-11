"""Interfaz de sesiones (fase 3, PLAN 2.2 y 2.9): una sesión con nombre por agente, que corre un proceso en una terminal.

Nadie fuera de las implementaciones (`sesiones_<impl>.py`) sabe con qué se hacen las sesiones. Fase 4: `anfitrion` (el
anfitrión propio, en Rust) y la de la fase 3 (pruebas y respaldo). Se elige con `ECO_SESIONES=<impl>`; si no, la de mayor PRIORIDAD
que esté disponible.

Operaciones: nueva, existe, matar, capturar, pegar, teclas, lista; además pid, mirando, apagar y como_ver.
Teclas con nombre neutro: enter, esc, ctrl-c, ctrl-d, arriba, abajo, tab.
"""
import importlib, os, pkgutil

_impl = None


def implementaciones():
    aqui = os.path.dirname(os.path.abspath(__file__))
    return sorted(m.name[len("sesiones_"):] for m in pkgutil.iter_modules([aqui]) if m.name.startswith("sesiones_"))


def impl():
    global _impl
    if _impl is None:
        pedida = os.environ.get("ECO_SESIONES")
        nombres = implementaciones()
        if pedida and pedida not in nombres:
            raise RuntimeError(f"ECO_SESIONES={pedida}: no existe esa implementación de sesiones")
        mods = [importlib.import_module(f"{__package__}.sesiones_{n}") for n in ([pedida] if pedida else nombres)]
        if pedida:
            _impl = mods[0]
        else:
            mods.sort(key=lambda m: -getattr(m, "PRIORIDAD", 0))
            _impl = next((m for m in mods if m.disponible()), mods[0])
    return _impl


def binarios():
    """Los binarios de TODAS las implementaciones (la política los prohíbe a los agentes, se use la que se use)."""
    res = []
    for n in implementaciones():
        res += list(getattr(importlib.import_module(f"{__package__}.sesiones_{n}"), "BINARIOS", ()))
    return tuple(dict.fromkeys(res))


def nombre():
    """La implementación en uso: el motor se la pasa a cada sesión (ECO_SESIONES) para que adentro se use la misma."""
    return impl().NOMBRE


def disponible():
    return impl().disponible()


def version():
    return impl().version()


def nueva(cfg, sesion, orden, ancho=200, alto=50):
    """Abre la sesión corriendo `orden` (lista de argumentos, nunca texto de shell). Devuelve (ok, detalle)."""
    if not isinstance(orden, (list, tuple)) or not all(isinstance(a, str) for a in orden):
        raise TypeError("sesiones.nueva: la orden es una lista de argumentos")
    return impl().nueva(cfg, sesion, list(orden), ancho, alto)


def existe(cfg, sesion):
    return impl().existe(cfg, sesion)


def matar(cfg, sesion):
    return impl().matar(cfg, sesion)


def capturar(cfg, sesion, colores=False):
    return impl().capturar(cfg, sesion, colores)


def pegar(cfg, sesion, texto):
    return impl().pegar(cfg, sesion, texto)


def teclas(cfg, sesion, *nombres):
    return impl().teclas(cfg, sesion, *nombres)


def lista(cfg):
    return impl().lista(cfg)


def pid(cfg, sesion):
    return impl().pid(cfg, sesion)


def mirando(cfg, sesion):
    """Cuántas personas tienen la sesión abierta en una terminal (si hay alguien, no se tocan teclas)."""
    return impl().mirando(cfg, sesion)


def apagar(cfg):
    return impl().apagar(cfg)


def como_ver(cfg):
    return impl().como_ver(cfg)
