"""Motor local (un modelo que corre en la máquina, por ejemplo con Ollama). Pedido 2 de NexOS: no hay CLI que lea archivos de
configuración, así que `generar` produce lo que quien lo lance (el panel de NexOS) le pasa al modelo:
- local/<n>/sistema.md: una instrucción de sistema CORTA (tope de unos 1.500 tokens, `local.tope_tokens` en la configuración):
  quién es, su función, sus reglas propias y las reglas comunes del equipo en forma compacta (la primera oración de cada
  punto). Las reglas salen de la misma fuente que las de los otros motores (plantillas/reglas): cambiar una y regenerar la
  cambia aquí también.
- local/<n>/skills.md: el índice de skills, una línea cada una (nombre: descripción); el cuerpo de una skill se lee cuando hace falta.
- local/<n>/herramientas.json: las herramientas del MCP "eco" en el modo corto (`buscar` y `ejecutar`), para modelos chicos.
- local/<n>/mcp.json: el servidor MCP "eco" del agente, por si el lanzador habla MCP.
GENERADOR, no MOTOR: la app no lo ofrece todavía como motor de un agente (base.CUENTAS_SIN_ADAPTADOR: "local", fase 11)."""
import copy, json, os, re
from .base import Motor
from .. import plataforma

NOMBRE = "local"
BINARIOS = ()
TOPE_TOKENS = 1500
CARACTERES_POR_TOKEN = 3.0   # estimación conservadora para español (un tokenizador real suele dar 3,5 a 4): mejor quedar corto


def tope(cfg):
    return int(((cfg.d.get("local") or {}).get("tope_tokens")) or TOPE_TOKENS)


def tokens(texto):
    return int(len(texto) / CARACTERES_POR_TOKEN) + 1


def _limpio(s):
    s = re.sub(r"\*\*|__|`", "", s).strip()
    return re.sub(r"\s+", " ", s)


def _primera_oracion(s, maximo):
    s = _limpio(s)
    m = re.match(r"(.+?[.!?])(\s|$)", s)   # hasta el punto: un "Credenciales:" solo no dice nada
    s = m.group(1) if m else s
    return s if len(s) <= maximo else s[: maximo - 1].rstrip() + "…"


def regla_compacta(texto, maximo=160):
    """Una regla en pocas líneas: su título y la primera oración de cada punto (lista con -, * o 1.)."""
    titulo, puntos = "", []
    for l in texto.splitlines():
        l = l.strip()
        if l.startswith("#") and not titulo:
            titulo = _limpio(l.lstrip("#"))
        elif re.match(r"^([-*]|\d+[.)])\s+", l):
            puntos.append("- " + _primera_oracion(re.sub(r"^([-*]|\d+[.)])\s+", "", l), maximo))
    return "\n".join([f"## {titulo}"] + puntos) if titulo else "\n".join(puntos)


def sistema(cfg, n, kit):
    from . import base
    a = cfg.agente(n)
    i = a.get("identidad") or {}
    nivel = {"lee": "Solo lees: no cambias nada sin aprobación del dueño.", "pide": "Lees y pides permiso para cambiar.",
             "libre": "Trabajas libre dentro de tu carpeta; fuera de ella, pides permiso."}[a.get("nivel", "pide")]
    cabeza = [f"Eres `{n}`" + (f" ({i['nombre_visible']})" if i.get("nombre_visible") else "") + f", agente de {cfg.nombre}.",
              f"Función: {_limpio(a['funcion'])}", f"Coordinador: `{cfg.coordinador}`. Dueño: {cfg.dueno['nombre']}.", f"Permisos: {nivel}"]
    if i.get("tono"):
        cabeza.append(f"Tono: {_limpio(i['tono'])}")
    propias = ["## Tus reglas"] + [f"- {_limpio(r)}" for r in a.get("reglas") or []] if a.get("reglas") else []
    cola = ["## Herramientas", "Para buscar en el cerebro, anotar, hablar con otros agentes o pedir permiso usa las herramientas "
            "`buscar` y `ejecutar` (MCP \"eco\"). Las skills están en el índice: pide el cuerpo de una cuando la necesites."]
    reglas = base.comun(kit)["reglas"]
    for maximo in (160, 90, 50):  # si no entra en el tope, cada punto se acorta más; ninguna regla se deja afuera
        txt = "\n".join(cabeza + [""] + propias + ([""] if propias else []) + ["# Reglas del equipo"] +
                        [regla_compacta(t, maximo) for _, t in reglas] + [""] + cola) + "\n"
        if tokens(txt) <= tope(cfg):
            return txt
    raise ValueError(f"la instrucción de sistema del modelo local no entra en {tope(cfg)} tokens ({tokens(txt)}): acorta las reglas")


def indice_skills(kit):
    from . import base
    lin = []
    for nombre, txt in base.comun(kit)["skills"]:
        fm = base.frontmatter(txt)
        lin.append(f"- {fm.get('name') or nombre}: {_primera_oracion(fm.get('description', ''), 200)}")
    return "\n".join(lin) + "\n"


def herramientas_cortas(cfg, n):
    from ..mcp import herramientas
    corto = copy.copy(cfg)
    corto.d = {**cfg.d, "mcp_modo": "plan"}
    return herramientas.lista(corto, n)


def archivos(cfg, n, kit):
    from . import base
    return [(f"local/{n}/sistema.md", sistema(cfg, n, kit)),
            (f"local/{n}/skills.md", indice_skills(kit)),
            (f"local/{n}/herramientas.json", json.dumps(herramientas_cortas(cfg, n), indent=1, ensure_ascii=False) + "\n"),
            (f"local/{n}/mcp.json", json.dumps({"mcpServers": {"eco": base.mcp_eco(cfg, n)}}, indent=1, ensure_ascii=False) + "\n")]


class Local(Motor):
    NOMBRE = NOMBRE

    def detectar(self, cfg=None):
        """No hay binario propio: el modelo lo sirve otro programa (Ollama u otro). Se informa como instalado: el lanzador decide."""
        return {"instalado": True, "version": None, "ruta": None, "firma_ok": None}

    def disponible(self, cfg=None):
        """Hay con qué servir el modelo en esta máquina: Ollama instalado (en NexOS es el motor que se usa). La salud del
        equipo (servicio/datos.estado) lo cuenta como motor, aunque no haya Claude ni Codex con sesión."""
        return bool(plataforma.buscar("ollama"))

    def sesion_estado(self, cfg, cuenta=None):
        return "clave"  # no hay cuenta: corre en la máquina (PLAN 2.8, tipo de cuenta "local")

    def generar(self, cfg, agente):
        from . import base
        return {"rutas": base.generar_todos(cfg, agente, motores=[NOMBRE])[NOMBRE], "sistema": cfg.r("local", agente, "sistema.md")}

    def capacidades(self):
        return {"canal_oficial": False, "hooks": False, "mcp": True, "sesion_viva": False}


GENERADOR = Local()
