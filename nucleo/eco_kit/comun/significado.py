"""Búsqueda por significado (fase 7; supuesto S11 de la fase 1: Ollama con `embeddinggemma`, 621 MB, todo local).

Apagada por defecto. `estado()` dice si está configurada, si Ollama está instalado y si responde. Encenderla es un cambio
de la configuración (`cerebro.semantico`), que pasa por un plan del kit como todo cambio; instalar Ollama y el modelo con
sus instaladores oficiales es un paso de ese plan (fase 5 o 9: acá solo se detecta). Si Ollama no responde, el buscador
sigue por palabras y lo dice (`buscador.buscar_con_modo`)."""
import json, shutil, urllib.request
from .. import plataforma

MODELO = "embeddinggemma"
TAMANO_MB = 621
URL = "http://127.0.0.1:11434"


def configurado(cfg):
    s = cfg.cerebro.get("semantico") or {}
    return s if s.get("url") and s.get("modelo") else None


def responde(url, timeout=2):
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/api/version", timeout=timeout) as r:
            return bool(json.load(r).get("version"))
    except (OSError, ValueError):
        return False


def estado(cfg):
    s = configurado(cfg)
    return {"activo": bool(s), "instalado": bool(plataforma.buscar("ollama")), "disponible": responde(s["url"]) if s else False,
            "tamano_mb": TAMANO_MB, "modelo": (s or {}).get("modelo", MODELO)}


def cambios_para(activar):
    """Lo que la propuesta cambia en la configuración."""
    return {"semantico": {"url": URL, "modelo": MODELO} if activar else None}
