"""Lo que el servidor MCP "eco" anuncia en tools/list, según `mcp_modo` del equipo (fase 8, Code Mode):
- `directo` (por defecto): una herramienta por operación del catálogo (9).
- `plan`: dos herramientas, `buscar` (operaciones que el agente tiene permitidas) y `ejecutar` (un plan declarativo).
Las dos caras usan el mismo catálogo y las mismas funciones (operaciones.py, plan.py)."""
import json
from . import operaciones as ops, plan
from ..servicio import validar as v

MODOS = ("directo", "plan")


def esquema_json(regla):
    tipo, o = regla
    if tipo == "opcional":
        return esquema_json(o["regla"])
    if tipo == "texto":
        d = {"type": "string", "maxLength": o["max"]}
        if o["min"]:
            d["minLength"] = o["min"]
        if o["patron"]:
            d["pattern"] = "^(" + o["patron"] + ")$"
        return d
    if tipo == "entero":
        d = {"type": "integer"}
        if o["min"] is not None:
            d["minimum"] = o["min"]
        if o["max"] is not None:
            d["maximum"] = o["max"]
        return d
    if tipo == "bool":
        return {"type": "boolean"}
    if tipo == "uno_de":
        return {"enum": list(o["valores"])}
    if tipo == "lista":
        return {"type": "array", "maxItems": o["max"], "items": esquema_json(o["regla"])}
    if tipo == "objeto":
        return objeto_json(o["esquema"], o["obligatorios"])
    return {}


def objeto_json(esquema, obligatorios=()):
    d = {"type": "object", "properties": {k: esquema_json(r) for k, r in esquema.items()}, "additionalProperties": False}
    if obligatorios:
        d["required"] = list(obligatorios)
    return d


def modo(cfg):
    m = cfg.d.get("mcp_modo", "directo")
    return m if m in MODOS else "directo"


def indice_corto():
    return "; ".join(f"{o.nombre} ({o.descripcion.split(':')[0].split(' (')[0][:50].lower()})" for o in ops.CATALOGO)


def lista(cfg, yo):
    if modo(cfg) == "directo":
        return [{"name": o.herramienta, "description": o.descripcion, "inputSchema": objeto_json(o.esquema, o.obligatorios)}
                for o in ops.CATALOGO]
    return [
        {"name": "buscar", "description": "Busca operaciones que puedes usar (hasta 5): nombre, para qué sirve y sus argumentos.",
         "inputSchema": objeto_json({"consulta": v.texto(200, 1), "grupo": v.opcional(v.texto(20))}, ("consulta",))},
        {"name": "ejecutar", "description": ("Hace de 1 a 8 operaciones en una llamada. Cada paso: {\"id\": \"p1\", \"op\": \"<operación>\", "
                                             "\"args\": {...}}; un argumento puede ser {\"de\": \"p1\", \"campo\": \"items.0.ruta\"} (dato de un paso "
                                             "anterior). Sin código, bucles ni condiciones. Operaciones: " + indice_corto()),
         "inputSchema": {"type": "object", "properties": {
             "pasos": {"type": "array", "minItems": 1, "maxItems": plan.PASOS_MAX, "items": {"type": "object", "properties": {
                 "id": {"type": "string", "pattern": "^p[0-9]{1,2}$"}, "op": {"enum": [o.nombre for o in ops.CATALOGO]},
                 "args": {"type": "object"}}, "required": ["id", "op"], "additionalProperties": False}},
             "devolver": {"type": "array", "items": {"type": "string"}, "maxItems": plan.PASOS_MAX}},
             "required": ["pasos"], "additionalProperties": False}},
    ]


def buscar(cfg, yo, consulta, grupo=None):
    """Criterio 15: solo lo que el agente tiene permitido; sin distinguir tildes ni mayúsculas."""
    palabras = v.normalizar(consulta).split()
    res = []
    for o in ops.permitidas(cfg, yo):
        if grupo and o.grupo != grupo:
            continue
        texto = v.normalizar(f"{o.nombre} {o.herramienta} {o.descripcion}")
        if all(p in texto for p in palabras):
            res.append({"op": o.nombre, "para": o.descripcion, "args": objeto_json(o.esquema, o.obligatorios),
                        "escribe": o.escribe, "pide_aprobacion": o.pide_aprobacion})
    return res[:5]


def llamar(cfg, yo, nombre, argumentos):
    """tools/call. Devuelve (es_error, resultado)."""
    if modo(cfg) == "plan":
        if nombre == "buscar":
            try:
                a = v.validar({"consulta": v.texto(200, 1), "grupo": v.opcional(v.texto(20))}, argumentos, ("consulta",))
            except v.Invalido as ex:
                return True, {"error": str(ex)}
            return False, {"operaciones": buscar(cfg, yo, a["consulta"], a.get("grupo"))}
        if nombre == "ejecutar":
            if not isinstance(argumentos, dict) or set(argumentos) - {"pasos", "devolver"}:
                return True, {"error": "ejecutar recibe {pasos, devolver}"}
            r = plan.ejecutar(cfg, yo, argumentos.get("pasos"), argumentos.get("devolver"))
            return bool(r.get("detenido")), r
        return True, {"error": "herramienta desconocida en modo plan"}
    o = ops.POR_HERRAMIENTA.get(nombre)
    if not o:
        return True, {"error": "herramienta desconocida"}
    ok, r = plan.llamar(cfg, yo, o.nombre, argumentos)
    return (not ok), (r if ok else {"error": r})
