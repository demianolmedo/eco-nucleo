"""Catálogo cerrado de operaciones del servidor MCP "eco" (fase 8, sección Code Mode). Sirve a los dos modos: `directo`
(una herramienta por operación) y `plan` (`buscar` y `ejecutar`).

Cada operación: nombre (`grupo.verbo`), nombre de herramienta en modo directo, descripción corta, esquema de argumentos
(servicio/validar.py), si escribe, si pide aprobación (E15), cómo entra a la política (herramienta y entrada con las que se
evalúa en `Politica.evaluar`, igual que si se hubiera pedido suelta) y la función del núcleo que la cumple, siempre como el
agente que llama.
Lo reservado al dueño (aprobar planes, decidir aprobaciones, credenciales, cuentas, motores, fichas, papelera) NO está aquí
y no se puede nombrar. `buscar` y `ejecutar` tampoco son operaciones (sin recursión).
"""
import os, re, time
from ..servicio import validar as v, rutas as _rutas
from ..comun.salida import ErrorUso, Negado

NOMBRE_AGENTE = v.texto(25, 1, v.NOMBRE)


class Op:
    def __init__(self, nombre, herramienta, descripcion, esquema, obligatorios, politica, funcion, escribe=False, pide_aprobacion=False, grupo=None):
        self.nombre, self.herramienta, self.descripcion = nombre, herramienta, descripcion
        self.esquema, self.obligatorios = esquema, tuple(obligatorios)
        self.politica, self.funcion = politica, funcion
        self.escribe, self.pide_aprobacion = escribe, pide_aprobacion
        self.grupo = grupo or nombre.split(".")[0]

    def validar(self, args):
        return v.validar(self.esquema, args or {}, self.obligatorios, donde=self.nombre)


def _slug(t):
    t = re.sub(r"[^a-z0-9]+", "-", v.normalizar(t)).strip("-")
    return (t or "nota")[:60]


# ---------------- funciones (corren como el agente; la política ya se evaluó) ----------------
def f_buscar(cfg, yo, a):
    from ..comun import buscador
    res = buscador.buscar(cfg, a["consulta"], buscador.fuentes_de(cfg, yo), n=a.get("n", 5), actualizar=False, timeout_sem=2)
    out = []
    for ruta, fuente, titulo, pedazo, sup in res:
        rel = os.path.relpath(ruta, cfg.raiz) if ruta.startswith(cfg.raiz + os.sep) else ruta
        out.append({"ruta": rel, "fuente": fuente, "titulo": titulo, "pedazo": pedazo[:400], "superada": bool(sup)})
    buscador.registrar_pista(cfg, yo, a["consulta"], [x["ruta"] for x in out])
    return {"items": out, "total": len(out)}


def ruta_anotar(cfg, yo, a):
    if a.get("donde", "memoria") == "cerebro":
        from ..comun import cerebro
        base = cerebro.carpeta_area(cfg, yo) if cfg.agente(yo)["rol"] == "area" else cfg.r("cerebro", "0-entrada")
    else:
        base = cfg.memoria(yo)
    return os.path.join(base, _slug(a["titulo"]) + ".md")


def f_anotar(cfg, yo, a):
    from ..comun.credenciales_escaneo import clase_de
    if clase_de(a["texto"]) or clase_de(a["titulo"]):
        raise Negado("la nota tiene algo con forma de credencial: no la guardo")
    ruta = ruta_anotar(cfg, yo, a)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    nueva = not os.path.exists(ruta)
    with open(ruta + ".tmp", "w") as f:
        f.write(f"---\nname: {_slug(a['titulo'])}\ndescription: \"{a['titulo'][:150]}\"\nagent: {yo}\n---\n\n# {a['titulo']}\n\n{a['texto']}\n")
    os.replace(ruta + ".tmp", ruta)
    from ..comun import identidad
    if identidad.por_agente(cfg) and a.get("donde", "memoria") != "cerebro":
        os.chmod(ruta, 0o664)  # pedido 10: la memoria de un agente la leen los demás (el núcleo escribe con umask 027)
    return {"ruta": os.path.relpath(ruta, cfg.raiz), "nueva": nueva}


def _le_escribio(cfg, de, para, ident):
    """True si el mensaje `ident` existe y fue de `de` para `para` (según a2a.log, que escribe el código, no el modelo)."""
    try:
        with open(cfg.r("registro", "a2a.log"), errors="ignore") as f:
            return any(f" ACEPTADO de={de} para={para} id={ident} " in l or l.rstrip().endswith(f" ACEPTADO de={de} para={para} id={ident}")
                       for l in f)
    except OSError:
        return False


def f_decir(cfg, yo, a):
    """NexOS, pedido 9: con respuesta_a contesta al agente que escribió. Solo se puede contestar un mensaje que ese agente
    le mandó a quien contesta (la identidad la pone el lanzamiento, ECO_AGENTE; el texto no puede cambiarla)."""
    from ..mac import decir
    ra = a.get("respuesta_a")
    if ra and not _le_escribio(cfg, a["agente"], yo, ra):
        raise ErrorUso(f"el mensaje {ra} no es uno que {a['agente']} te haya mandado")
    estado, ident = decir.decir(cfg, a["agente"], a["mensaje"], yo, respuesta_a=ra, espera_s=5)
    return {"estado": estado, "id": ident}


def f_delegar(cfg, yo, a):
    from ..mac import tareas
    if yo != cfg.coordinador and a["agente"] != yo:
        raise Negado(f"solo puedes crear tareas para ti ({yo}); para otro agente, pídeselo al coordinador")
    try:
        tid = tareas.crear(cfg, a["agente"], a["cron"], a["texto"], a.get("hasta"))
    except ValueError as ex:
        raise ErrorUso(str(ex)[:200])
    return {"tarea": tid}


def f_mis_tareas(cfg, yo, a):
    from ..mac import tareas
    return {"items": [{"id": k, "cron": t["cron"], "texto": t["texto"][:300], "hasta": t.get("hasta")}
                      for k, t in tareas.leer(cfg).items() if t.get("agente") == yo][:50]}


def f_pedir(cfg, yo, a):
    from ..mac import permisos
    dec, motivo = permisos.evaluar(cfg, yo, "Bash", {"command": a["accion"], "description": a["motivo"]})
    return {"decision": "permitido" if dec == "allow" else "pedido o negado", "detalle": motivo}


def f_proponer_agente(cfg, yo, a):
    from ..mac import propuestas
    return {"propuesta": propuestas.proponer_agente(cfg, yo, a["ficha"])}


def f_proponer_habilidad(cfg, yo, a):
    from ..mac import propuestas
    return {"propuesta": propuestas.proponer_skill(cfg, yo, a["nombre"], a["texto"], a.get("para"))}


def f_responder(cfg, yo, a):
    from ..puente import telegram
    return telegram.responder(cfg, yo, a["texto"], a.get("a"))


def f_estado(cfg, yo, a):
    from ..comun import estado
    return {"asuntos": [{"nivel": n, "texto": t} for n, t in estado.leer(cfg)][:200], "fuente": "cerebro/estado_vigente.md"}


def f_estado_reemplazar(cfg, yo, a):
    from ..comun import estado
    from ..comun.credenciales_escaneo import clase_de
    if clase_de(a["texto"]) or clase_de(a["asunto"]):
        raise Negado("el texto tiene algo con forma de credencial: no lo guardo")
    try:
        que, linea = estado.reemplazar(cfg, a["asunto"], a["nivel"], a["texto"])
    except ValueError as ex:
        raise ErrorUso(str(ex)[:200])
    return {"linea": linea, "accion": que}


def _de_quien(cfg, yo, a):
    otro = a.get("agente") or yo
    if otro != yo and yo != cfg.coordinador:
        raise Negado(f"solo puedes leer tu handoff ({yo}); el de otro agente lo lee el coordinador")
    cfg.agente(otro)
    return otro


def f_handoff(cfg, yo, a):
    from ..comun import handoff
    quien = _de_quien(cfg, yo, a)
    try:
        txt = open(handoff.ruta(cfg, quien), errors="ignore").read()
    except OSError:
        return {"agente": quien, "existe": False, "texto": ""}
    h = handoff.antiguedad_h(cfg, quien)
    return {"agente": quien, "existe": True, "horas": round(h, 1) if h is not None else None,
            "texto": txt[: handoff.MAX_KB * 1024], "problemas": handoff.revisar_texto(txt)}


def f_handoff_guardar(cfg, yo, a):
    """Reescribe el handoff entero (nunca acumula). Solo si pasa el mismo control que `eco handoff revisar`."""
    from ..comun import handoff
    problemas = handoff.revisar_texto(a["texto"])
    if problemas:
        raise ErrorUso("no lo guardo: " + "; ".join(problemas))
    ruta = handoff.ruta(cfg, yo)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta + ".tmp", "w") as f:
        f.write(a["texto"] if a["texto"].endswith("\n") else a["texto"] + "\n")
    os.replace(ruta + ".tmp", ruta)
    return {"ruta": os.path.relpath(ruta, cfg.raiz), "kb": round(len(a["texto"].encode()) / 1024, 1)}


CATALOGO = [
    Op("cerebro.buscar", "buscar_en_el_cerebro", "Busca en tu memoria, en el cerebro de la empresa y en la biblioteca",
       {"consulta": v.texto(300, 1), "n": v.opcional(v.entero(1, 8))}, ("consulta",),
       lambda cfg, yo, a: ("Bash", {"command": "eco buscar consulta"}), f_buscar),
    Op("cerebro.anotar", "anotar", "Anota algo en tu memoria (o en tu área del cerebro con donde=cerebro)",
       {"titulo": v.texto(150, 1), "texto": v.texto(20000, 1), "donde": v.opcional(v.uno_de("memoria", "cerebro"))}, ("titulo", "texto"),
       lambda cfg, yo, a: ("Write", {"file_path": ruta_anotar(cfg, yo, a)}), f_anotar, escribe=True),
    Op("equipo.decir", "decirle_a", "Le manda un mensaje a otro agente del equipo (o al dueño con agente=dueno). Para contestar un "
       "mensaje de otro agente: agente=<quien te escribió> y respuesta_a=<id de su mensaje>",
       {"agente": v.texto(25, 1, r"dueno|" + v.NOMBRE), "mensaje": v.texto(4000, 1), "respuesta_a": v.opcional(v.texto(12, 1, r"[0-9]{1,12}"))},
       ("agente", "mensaje"),
       lambda cfg, yo, a: ("Bash", {"command": f"eco decir {a['agente']} mensaje"}), f_decir, escribe=True),
    Op("tareas.delegar", "delegar_tarea", "Crea una tarea con horario (cron) para ti, o para otro agente si eres el coordinador",
       {"agente": NOMBRE_AGENTE, "cron": v.texto(60, 9, r"[0-9*/,\- ]+"), "texto": v.texto(600, 1), "hasta": v.opcional(v.texto(10, 10, r"\d{4}-\d\d-\d\d"))},
       ("agente", "cron", "texto"), lambda cfg, yo, a: ("Bash", {"command": f"eco tarea crear {a['agente']} cron texto"}), f_delegar, escribe=True),
    Op("tareas.mias", "mis_tareas", "Lista tus tareas con horario", {}, (),
       lambda cfg, yo, a: ("Bash", {"command": "eco tarea listar"}), f_mis_tareas),
    Op("permiso.pedir", "pedir_permiso", "Pide permiso para una orden que tu perfil no permite: queda en Aprobaciones",
       {"accion": v.texto(600, 1), "motivo": v.texto(300, 1)}, ("accion", "motivo"),
       lambda cfg, yo, a: ("Bash", {"command": "eco permiso pedir accion"}), f_pedir, pide_aprobacion=True),
    Op("agente.proponer", "proponer_agente", "Propone un agente nuevo (borrador que aprueba el dueño; solo el coordinador)",
       {"ficha": v.objeto(_rutas.CREAR, ("nombre", "rol"))}, ("ficha",),
       lambda cfg, yo, a: ("Bash", {"command": "eco agente proponer ficha"}), f_proponer_agente, escribe=True, pide_aprobacion=True),
    Op("habilidad.proponer", "proponer_habilidad", "Propone una habilidad (skill) nueva; la aprueba el dueño viendo su texto",
       {"nombre": v.texto(40, 1, r"[a-z0-9][a-z0-9-]{0,39}"), "texto": v.texto(20000, 1), "para": v.opcional(NOMBRE_AGENTE)}, ("nombre", "texto"),
       lambda cfg, yo, a: ("Bash", {"command": "eco skill proponer nombre"}), f_proponer_habilidad, escribe=True, pide_aprobacion=True),
    Op("canal.responder", "responder", "Contesta por tu canal (Telegram) a quien te escribió",
       {"texto": v.texto(4000, 1), "a": v.opcional(v.entero(1, 10 ** 15))}, ("texto",),
       lambda cfg, yo, a: ("mcp__plugin_telegram_telegram__reply", {"text": "texto"}), f_responder, escribe=True),
    # NexOS (pedido 4): el estado vigente y el handoff, que antes eran solo órdenes de `eco`
    Op("estado.leer", "estado", "Lee el estado vigente: los asuntos en verde, amarillo y rojo", {}, (),
       lambda cfg, yo, a: ("Read", {"file_path": cfg.r("cerebro", "estado_vigente.md")}), f_estado),
    Op("estado.reemplazar", "estado_reemplazar", "Reemplaza la línea de un asunto del estado vigente (o la agrega) y la publica",
       {"asunto": v.texto(120, 3), "nivel": v.uno_de("verde", "amarillo", "rojo"), "texto": v.texto(400, 3)}, ("asunto", "nivel", "texto"),
       lambda cfg, yo, a: ("Write", {"file_path": cfg.r("cerebro", "estado_vigente.md")}), f_estado_reemplazar, escribe=True),
    Op("handoff.leer", "handoff", "Lee tu handoff (el coordinador puede leer el de otro agente con agente=)",
       {"agente": v.opcional(NOMBRE_AGENTE)}, (),
       lambda cfg, yo, a: ("Read", {"file_path": os.path.join(cfg.memoria(a.get("agente") or yo), "handoff_latest.md")}), f_handoff),
    Op("handoff.guardar", "handoff_guardar", "Reescribe tu handoff entero (Hecho, Pendiente, Falla, Decisiones, Conversación en curso, Archivos; máx 10 KB)",
       {"texto": v.texto(10240, 50)}, ("texto",),
       lambda cfg, yo, a: ("Write", {"file_path": os.path.join(cfg.memoria(yo), "handoff_latest.md")}), f_handoff_guardar, escribe=True),
]
# NexOS, pedido 7: el equipo por el MCP (mcp/equipo.py)
from . import equipo as _equipo  # noqa: E402  (usa la clase Op de arriba)
CATALOGO += _equipo.operaciones(Op, v, NOMBRE_AGENTE)
POR_NOMBRE = {o.nombre: o for o in CATALOGO}
POR_HERRAMIENTA = {o.herramienta: o for o in CATALOGO}


def decidir(cfg, yo, op, args):
    """La decisión de la política para una operación con sus argumentos: (permitir|prohibir|pedir, clase, motivo).
    Es la MISMA evaluación para una llamada suelta y para un paso de un plan (regla 1 de Code Mode)."""
    from ..comun.politica import Politica
    tool, entrada = op.politica(cfg, yo, args)
    return Politica(cfg, yo).evaluar(tool, entrada)


def permitidas(cfg, yo):
    """Las operaciones que el agente puede usar ahora (las que la política no le prohíbe ni le hace pedir con argumentos neutros)."""
    from ..comun.politica import PERMITIR
    solo_lee = cfg.agente(yo).get("nivel") == "lee"  # criterio 15: quien solo lee no recibe operaciones de escritura
    res = []
    neutros = {"consulta": "x", "titulo": "nota", "texto": "x", "agente": yo, "mensaje": "x", "cron": "0 9 * * *", "accion": "ls",
               "motivo": "x", "ficha": {"nombre": "x", "rol": {"tipo": "area", "funcion": "x", "reglas": [], "respaldo": []}}, "nombre": "x"}
    for o in CATALOGO:
        if solo_lee and o.escribe:
            continue
        args = {k: neutros[k] for k in o.obligatorios if k in neutros}
        try:
            d = decidir(cfg, yo, o, args)[0]
        except Exception:
            continue
        if d == PERMITIR or o.pide_aprobacion:
            res.append(o)
    return res
