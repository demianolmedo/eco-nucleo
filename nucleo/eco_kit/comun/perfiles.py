"""Perfil de permisos de cada agente: el archivo de ajustes con el que arranca su sesión, y su lint.

Fase 3: el formato del perfil es del motor (motores/<motor>.py: perfil y lint). Este módulo solo elige el adaptador.
Dos capas: el hook de permisos (autoridad: `eco permiso evaluar`) y, debajo, negaciones propias del motor que valen
aunque el hook fallara.
"""
from ..motores import base as motores


def _mod(cfg, agente):
    return motores.modulo(cfg.agente(agente).get("motor") or motores.por_defecto())


def generar(cfg, agente):
    return _mod(cfg, agente).perfil(cfg, agente)


def negaciones(cfg, agente=None):
    return (_mod(cfg, agente) if agente else motores.modulo(motores.por_defecto())).negaciones(cfg)


def lint(perfil, cfg):
    n = (perfil.get("_eco") or {}).get("agente")
    mod = _mod(cfg, n) if n in cfg.nombres() else motores.modulo(motores.por_defecto())
    return mod.lint(perfil, cfg)


def plugin_canal(cfg, agente=None):
    """Clave del plugin del canal en el perfil (para pruebas y para el lint del manifiesto)."""
    return (_mod(cfg, agente) if agente else motores.modulo(motores.por_defecto())).PLUGIN_TG
