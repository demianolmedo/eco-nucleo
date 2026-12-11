"""NexOS, pedido 7: todo lo que la app hace con el equipo, también por el MCP "eco" (regla del dueño: toda app la tienen
que poder usar los agentes). Mismas funciones que la API (servicio/rutas.py): mismo plan, mismo resultado.

Quién y cómo (decisión del 9-dic-2026 con el dueño, criterio 39 de la spec de NexOS):
- Leer (el equipo, una ficha, las tareas): directo.
- Crear, editar, duplicar: los cambia solo el coordinador. Si el turno que atiende es un pedido del dueño (comun/origen.py,
  lo marca el código), se aplica directo: el pedido ya es la aprobación. Si no, queda un BORRADOR (una propuesta) que el
  dueño confirma con un toque en la isla o en la app (POST /v1/plan con la propuesta, y aprobar).
- Ampliar permisos (subir de nivel, prender herramientas o carpetas, rol de coordinador o revisor, duplicar un agente
  "libre") dentro de un turno del dueño: se aplica, con un aviso inmediato que dice qué pedido estaba atendiendo y cómo
  deshacerlo. Así se reconoce una instrucción colada en un correo o una página.
- Pausar y reanudar: directo para el coordinador (reversible, no amplía nada).
- Quitar: siempre borrador, con el permiso del dueño.
- Nunca por el MCP: aprobar un plan o un permiso.
"""
import json, os, time
from ..comun import origen
from ..comun.salida import ErrorUso, Negado

NIVELES = {"lee": 0, "pide": 1, "libre": 2}


class _Bus:
    """El servicio no corre en este proceso: los eventos van a registro/eventos-externos.jsonl y el servicio los
    reenvía a /v1/eventos (pedido 8)."""
    def __init__(self, cfg):
        self.cfg = cfg

    def publicar(self, tipo, datos):
        publicar(self.cfg, tipo, datos)


def publicar(cfg, tipo, datos):
    try:
        ruta = cfg.r("registro", "eventos-externos.jsonl")
        fd = os.open(ruta, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        with os.fdopen(fd, "a") as f:
            f.write(json.dumps({"t": time.time(), "tipo": tipo, "datos": datos}, ensure_ascii=False) + "\n")
    except OSError:
        pass


class _Srv:
    def __init__(self, cfg):
        self.raiz, self.cfg, self.bus = cfg.raiz, cfg, _Bus(cfg)


def _solo_coordinador(cfg, yo):
    if yo != cfg.coordinador:
        raise Negado("los cambios del equipo los hace el coordinador; pídeselo a él")


def ampliaciones(cfg, tipo, agente, cambios):
    """Lo que el cambio amplía (lista de frases cortas); vacía si no amplía nada."""
    from ..comun import herramientas as catalogo
    from ..servicio import datos
    res = []
    if tipo == "duplicar":
        a = cfg.agente(agente)
        if a.get("nivel", "libre") == "libre":
            res.append(f"el duplicado de {agente} nace con nivel libre")
        return res
    if tipo != "ficha":
        return res
    a = cfg.agente(agente)
    if "nivel" in cambios:
        nuevo = datos.NIVEL_CFG.get(cambios["nivel"], cambios["nivel"])
        if NIVELES.get(nuevo, 0) > NIVELES.get(a.get("nivel", "libre"), 2):
            res.append(f"se le subió a {agente} el nivel a {nuevo}")
    if "herramientas" in cambios:
        antes = set(catalogo.encendidas(a) or [])
        nuevas = sorted(set(cambios["herramientas"]) - antes)
        if nuevas:
            res.append(f"se le prendió a {agente}: {', '.join(nuevas)}")
    if "escritura" in cambios:
        nuevas = sorted(set(cambios["escritura"]) - set(a.get("escritura") or []))
        if nuevas:
            res.append(f"se le dio a {agente} escritura en: {', '.join(nuevas)}")
    if cambios.get("codigo") is True and a.get("codigo", True) is False:  # pedido 10, criterio 53
        res.append(f"se le prendió a {agente} ejecutar código (comandos y python3 -c)")
    tipo_rol = (cambios.get("rol") or {}).get("tipo")
    if tipo_rol in ("coordinador", "revisor") and tipo_rol != {"auditor": "revisor"}.get(a["rol"], a["rol"]):
        res.append(f"se le cambió a {agente} el rol a {tipo_rol}")
    return res


def _avisar_ampliacion(cfg, yo, turno, cosas, huella):
    from ..comun import avisar
    mientras = f" (mientras atendía: «{turno['pedido']}»)" if turno.get("pedido") else ""
    texto = (f"{'; '.join(cosas)[:300]}, a pedido tuyo por {turno.get('canal', '?')}{mientras}. Lo hizo {yo}. "
             "Si no lo pediste: Deshacer, un toque en la isla o en la app.")
    texto = texto[0].upper() + texto[1:]
    publicar(cfg, "permisos.ampliados", {"texto": texto, "agente": yo, "huella": huella, "turno": turno.get("id")})
    try:
        avisar.enviar(cfg, texto, a_agentes=False)
    except Exception:
        pass
    return texto


def _plan_del_dueno_pendiente(cfg):
    """True si hay un plan del dueño calculado y sin aplicar: el MCP no lo pisa."""
    from ..instalador import plan as planes
    try:
        with open(cfg.r("plan.json")) as f:
            p = json.load(f)
    except (OSError, ValueError):
        return False
    try:
        with open(cfg.r("plan.aprobado")) as f:
            aprobado = json.load(f).get("huella")
    except (OSError, ValueError):
        aprobado = None
    return bool(p.get("acciones")) and aprobado != planes.huella(p)


def cambiar(cfg, yo, tipo, agente, cambios, siempre_borrador=False, directo_coordinador=False):
    """El camino común de todos los cambios del equipo por el MCP. Devuelve el resultado para el agente."""
    from ..servicio import rutas
    from ..instalador import principal
    _solo_coordinador(cfg, yo)
    if agente is not None:
        cfg.agente(agente)
    turno = origen.del_dueno(cfg, yo)
    directo = not siempre_borrador and (turno is not None or directo_coordinador)
    if not directo:
        pid = rutas._nueva_propuesta(cfg, tipo, agente, cambios)
        publicar(cfg, "borrador.listo", {"propuesta": pid, "cambio": tipo, "agente": agente or cambios.get("nombre"), "de": yo})
        return {"estado": "borrador", "propuesta": pid,
                "falta": "lo confirma el dueño con un toque en la isla o en la app" + (" (quitar siempre pide su permiso)" if tipo == "quitar" else "")}
    if _plan_del_dueno_pendiente(cfg):
        raise ErrorUso("el dueño tiene un plan sin aplicar: espera a que lo aplique o lo descarte")
    amplia = ampliaciones(cfg, tipo, agente, cambios) if turno else []
    pid = rutas._nueva_propuesta(cfg, tipo, agente, cambios)
    try:
        plan = rutas._armar_plan(_Srv(cfg), pid)
    except rutas.Respuesta as ex:
        raise ErrorUso(str((ex.cuerpo if hasattr(ex, "cuerpo") else ex.args[-1]) or ex)[:300])
    except (ErrorUso, Negado) as ex:
        raise ErrorUso(str(ex)[:300])
    from ..comun import config
    rutas._promover_propuesta(cfg)  # NexOS (fase C3): el plan quedó propuesto; este camino (pedido del dueño) lo aplica directo
    cfg = config.cargar(cfg.raiz)   # la configuración que dejó el plan: con la de antes, el aplicador calcularía otro contenido
    via = (f"pedido del dueño por {turno['canal']} (turno {turno.get('id') or '-'}), por {yo}" if turno
           else f"{yo}, coordinador ({tipo}: reversible)")
    principal.aprobar_interno(cfg, plan["huella"], via)
    lineas = []
    principal.aplicar(cfg, eco=lineas.append)
    from ..comun.salida import anotar
    anotar(cfg.r("registro", "servicio.log"), f"MCP {tipo} {agente or cambios.get('nombre') or ''}: plan {plan['huella'][:16]} aplicado ({via})")
    nombre = agente if tipo not in ("crear", "duplicar") else cambios.get("nombre")
    publicar(cfg, "agente.creado" if tipo in ("crear", "duplicar") else "agente.cambiado", {"agente": nombre, "cambio": tipo, "de": yo})
    res = {"estado": "aplicado", "huella": plan["huella"], "agente": nombre}
    if amplia:
        res["aviso_al_dueno"] = _avisar_ampliacion(cfg, yo, turno, amplia, plan["huella"])
    return res


# ---------------- operaciones ----------------
def f_equipo(cfg, yo, a):
    from ..servicio import datos
    eq = datos.equipo(cfg)
    filas = [{k: x.get(k) for k in ("nombre", "nombre_visible", "rol", "funcion", "estado", "motor", "nivel") if k in x} for x in eq["agentes"]]
    res = {"agentes": filas[:100], "total": len(filas)}
    if eq.get("modo"):   # ecosistema isla y app, fase 1: a pedido, el resumen por estado (listo, trabajando, esperando el OK...)
        res.update(modo=eq["modo"], resumen=eq["resumen"])
    return res


def f_capacidades(cfg, yo, a):
    """Capacidades: skills, conectores y apps que informa la isla, más las herramientas de fábrica, con `para` (a quién se le
    dio cada una; C2/C4). Solo lectura: no hay herramienta del MCP que las cambie. Sin la isla al día, solo las de fábrica."""
    from ..comun import capacidades
    items, isla = capacidades.lista(cfg)
    campos = ("id", "tipo", "nombre", "nivel", "de", "puede", "estado", "version", "version_nueva", "fija", "para", "usan", "pide_ok", "avisos", "programa_de", "instalada_por", "revisar", "no_ofrecer")
    filas, _, _ = capacidades.programas(cfg)
    progs = [{"id": f["id"], "nombre": f["nombre"], "grupo": f["grupo"], "tiene": f["tiene"], "puede_tener": f["puede_tener"],
              "que_pueden_hacer": capacidades.texto_formas(f["formas"])} for f in filas if f["grupo"] != "general"]
    return {"capacidades": [{k: c[k] for k in campos} for c in items[:150]], "total": len(items), "isla": isla,
            "programas": progs[:100],
            "nota": "Solo lectura: instalar, prender, apagar o dársela a un agente lo decide el dueño (en la isla o en la app). "
                    "`para` dice quién la puede usar: \"todos\" o la lista de agentes. Con `no_ofrecer`, la persona pidió que no se la propongas más."}


def f_conexiones(cfg, yo, a):
    """Ecosistema isla y app, fase 2: con qué piensa cada agente. Las cuentas propias del núcleo y las "de este equipo" que
    informa el panel de la isla. Nunca claves, sesiones, direcciones ni cupo de nadie: solo qué hay, su estado y quién la usa."""
    from ..servicio import datos
    filas = []
    for c in datos.cuentas(cfg):
        filas.append({k: c[k] for k in ("id", "tipo", "etiqueta", "motor", "origen", "estado", "avance", "modelo", "elegida", "agentes") if k in c})
    usa = {}
    for c in filas:
        for n in c.get("agentes") or []:
            usa.setdefault(n, c["id"])
    return {"conexiones": filas[:50], "total": len(filas), "agente_usa": usa,
            "nota": "Solo lectura: agregar, quitar o cambiar una conexión lo decide el dueño, en la isla o en la app."}


def f_ficha(cfg, yo, a):
    from ..servicio import datos
    ag = cfg.agente(a["agente"])
    r = datos.ficha(cfg, a["agente"])
    r["codigo"] = ag.get("codigo", True) is not False   # pedido 10: si ejecuta código (sin el campo, sí)
    if ag.get("usuario"):
        r["usuario"] = ag["usuario"]                    # modo de un usuario por agente
    return r


def f_tareas(cfg, yo, a):
    from ..servicio import datos
    filas = [{k: x for k, x in t.items() if not k.startswith("_")} for t in datos.tareas(cfg)]
    if yo != cfg.coordinador:
        filas = [t for t in filas if t.get("agente") == yo]
    if a.get("agente"):
        filas = [t for t in filas if t.get("agente") == a["agente"]]
    return {"items": filas[:100], "total": len(filas)}


def f_crear(cfg, yo, a):
    return cambiar(cfg, yo, "crear", None, a["ficha"])


def f_editar(cfg, yo, a):
    if not a["cambios"]:
        raise ErrorUso("no hay nada que cambiar")
    return cambiar(cfg, yo, "ficha", a["agente"], a["cambios"])


def f_duplicar(cfg, yo, a):
    return cambiar(cfg, yo, "duplicar", a["agente"], {"nombre": a["nombre"]})


def f_pausar(cfg, yo, a):
    return cambiar(cfg, yo, "pausar", a["agente"], {"nombre": None}, directo_coordinador=True)


def f_reanudar(cfg, yo, a):
    return cambiar(cfg, yo, "reanudar", a["agente"], {"nombre": None}, directo_coordinador=True)


def f_quitar(cfg, yo, a):
    return cambiar(cfg, yo, "quitar", a["agente"], {"nombre": None}, siempre_borrador=True)


def f_tarea_quitar(cfg, yo, a):
    from ..mac import tareas
    from ..servicio import datos
    t = next((x for x in datos.tareas(cfg) if x["id"] == a["tarea"]), None)
    if not t:
        raise ErrorUso("no existe esa tarea")
    if yo != cfg.coordinador and t.get("agente") != yo:
        raise Negado("solo puedes quitar tus tareas; las de otro agente las quita el coordinador")
    d = tareas.leer(cfg)
    del d[t["_clave"]]
    tareas.guardar(cfg, d)
    publicar(cfg, "tarea.cambio", {"id": a["tarea"], "existe": False})
    return {"tarea": a["tarea"], "quitada": True}


def operaciones(Op, v, NOMBRE_AGENTE):
    """Las Op del catálogo (las arma operaciones.py, que pone la clase y los validadores)."""
    from ..servicio import rutas
    leer = lambda cfg, yo, a: ("Bash", {"command": "eco sesion estado"})                 # de solo lectura, para todos
    cambia = lambda cfg, yo, a: ("Bash", {"command": "eco agente proponer equipo"})      # la del coordinador
    return [
        Op("equipo.listar", "ver_equipo", "Lista los agentes del equipo: nombre, rol, función, estado, motor y nivel", {}, (), leer, f_equipo),
        Op("equipo.capacidades", "capacidades", "Las capacidades del equipo (skills, conectores, apps y herramientas de fábrica), su estado y para quién. Solo lectura",
           {}, (), leer, f_capacidades),
        Op("equipo.conexiones", "ver_conexiones", "Las conexiones (motor y modelo) del equipo, su estado y qué agente usa cada una. Solo lectura, sin claves",
           {}, (), leer, f_conexiones),
        Op("equipo.ficha", "ver_ficha", "La ficha completa de un agente (identidad, rol, memoria, herramientas, permisos, canal)",
           {"agente": NOMBRE_AGENTE}, ("agente",), leer, f_ficha),
        Op("equipo.tareas", "ver_tareas", "Las tareas fijas del equipo (el coordinador ve todas; los demás, las suyas)",
           {"agente": v.opcional(NOMBRE_AGENTE)}, (), leer, f_tareas),
        Op("equipo.crear", "crear_agente", "Crea un agente (solo el coordinador). Por pedido del dueño se aplica; si no, queda un borrador que él confirma",
           {"ficha": v.objeto(rutas.CREAR, ("nombre", "rol"))}, ("ficha",), cambia, f_crear, escribe=True),
        Op("equipo.editar", "editar_agente", "Cambia partes de la ficha de un agente (solo el coordinador); mismo criterio que crear",
           {"agente": NOMBRE_AGENTE, "cambios": v.objeto(rutas.FICHA)}, ("agente", "cambios"), cambia, f_editar, escribe=True),
        Op("equipo.duplicar", "duplicar_agente", "Duplica un agente con otro nombre (sin canal ni memoria; solo el coordinador)",
           {"agente": NOMBRE_AGENTE, "nombre": v.texto(25, 1, v.NOMBRE)}, ("agente", "nombre"), cambia, f_duplicar, escribe=True),
        Op("equipo.pausar", "pausar_agente", "Pausa un agente (solo el coordinador; se deshace con reanudar)",
           {"agente": NOMBRE_AGENTE}, ("agente",), cambia, f_pausar, escribe=True),
        Op("equipo.reanudar", "reanudar_agente", "Reanuda un agente pausado (solo el coordinador)",
           {"agente": NOMBRE_AGENTE}, ("agente",), cambia, f_reanudar, escribe=True),
        Op("equipo.quitar", "quitar_agente", "Propone quitar un agente (va a la papelera); siempre lo confirma el dueño",
           {"agente": NOMBRE_AGENTE}, ("agente",), cambia, f_quitar, escribe=True, pide_aprobacion=True),
        Op("tareas.quitar", "quitar_tarea", "Quita una tarea fija (la tuya; el coordinador, cualquiera)",
           {"tarea": v.texto(40, 1, r"[A-Za-z0-9._-]+")}, ("tarea",),
           lambda cfg, yo, a: ("Bash", {"command": "eco tarea borrar tarea"}), f_tarea_quitar, escribe=True),
    ]
