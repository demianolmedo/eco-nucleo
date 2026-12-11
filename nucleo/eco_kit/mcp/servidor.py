"""Servidor MCP "eco" por stdio (fase 8): JSON-RPC 2.0, un mensaje JSON por línea (transporte stdio de MCP). Sin dependencias.

- Sabe qué agente lo llama por cómo fue lanzado (ECO_AGENTE en su entorno, lo pone el perfil que escribe el adaptador),
  nunca por lo que diga el modelo. Si no es un agente del equipo, no atiende.
- No tiene la llave del dueño ni habla con la API local por HTTP: llama a funciones del núcleo como ese agente.
- Cada llamada pasa por politica.py (operaciones.decidir) y queda en registro/mcp.log.
"""
import json, os, sys
from . import herramientas
from ..comun import config

PROTOCOLO = "2025-06-18"
LINEA_MAX = 1024 * 1024


def responder(ident, resultado=None, error=None):
    d = {"jsonrpc": "2.0", "id": ident}
    if error:
        d["error"] = error
    else:
        d["result"] = resultado
    return d


def atender(cfg, yo, msg):
    """Un mensaje JSON-RPC. Devuelve la respuesta (dict) o None si era una notificación."""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or not isinstance(msg.get("method"), str):
        return responder(msg.get("id") if isinstance(msg, dict) else None, error={"code": -32600, "message": "pedido inválido"})
    ident, metodo, params = msg.get("id"), msg["method"], msg.get("params") or {}
    if ident is None:
        return None  # notificación (notifications/initialized y otras)
    if metodo == "initialize":
        return responder(ident, {"protocolVersion": params.get("protocolVersion") or PROTOCOLO, "capabilities": {"tools": {"listChanged": False}},
                                 "serverInfo": {"name": "eco", "version": config.version_kit()},
                                 "instructions": f"Herramientas del equipo para el agente {yo}. Cada llamada pasa por su política de permisos."})
    if metodo == "ping":
        return responder(ident, {})
    if metodo == "tools/list":
        return responder(ident, {"tools": herramientas.lista(cfg, yo)})
    if metodo == "tools/call":
        nombre, argumentos = params.get("name"), params.get("arguments") or {}
        if not isinstance(nombre, str) or not isinstance(argumentos, dict):
            return responder(ident, error={"code": -32602, "message": "tools/call lleva name y arguments"})
        try:
            es_error, r = herramientas.llamar(cfg, yo, nombre, argumentos)
        except Exception as ex:  # nunca se cae el servidor ni se devuelve un detalle interno
            from ..mcp import plan
            plan.registrar(cfg, yo, nombre, "error", detalle=type(ex).__name__)
            es_error, r = True, {"error": f"falló la operación ({type(ex).__name__})"}
        return responder(ident, {"content": [{"type": "text", "text": json.dumps(r, ensure_ascii=False)}], "isError": es_error})
    return responder(ident, error={"code": -32601, "message": "método desconocido"})


def _mtime(cfg):
    try:
        return os.stat(cfg.r("config.json")).st_mtime_ns
    except OSError:
        return None


def main(argv):
    yo = os.environ.get("ECO_AGENTE")
    cfg = config.cargar()
    if yo not in cfg.nombres():
        print(json.dumps(responder(None, error={"code": -32000, "message": "el servidor eco se lanza como un agente del equipo"})), flush=True)
        return 3
    visto = _mtime(cfg)
    for linea in sys.stdin:
        if _mtime(cfg) != visto:   # pedido 7: un cambio del equipo (de este agente, de otro o del dueño) se ve en la llamada siguiente
            cfg, visto = config.cargar(cfg.raiz), _mtime(cfg)
            if yo not in cfg.nombres():
                print(json.dumps(responder(None, error={"code": -32000, "message": "este agente ya no está en el equipo"})), flush=True)
                return 3
        if len(linea) > LINEA_MAX:
            print(json.dumps(responder(None, error={"code": -32600, "message": "mensaje demasiado grande"})), flush=True)
            continue
        if not linea.strip():
            continue
        try:
            msg = json.loads(linea)
        except ValueError:
            print(json.dumps(responder(None, error={"code": -32700, "message": "JSON inválido"})), flush=True)
            continue
        r = atender(cfg, yo, msg)
        if r is not None:
            print(json.dumps(r, ensure_ascii=False), flush=True)
    return 0
