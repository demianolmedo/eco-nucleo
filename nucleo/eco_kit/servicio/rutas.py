"""Rutas de la API local (PLAN 2.4). Cada una: método, patrón, esquema de entrada y función. Ver API.md.

Todas pasan por la misma comprobación en servidor.py (Host, Origin, llave del dueño, tamaño) antes de llegar aquí (E2).
Los cambios (ficha, crear, duplicar, pausar, reanudar, quitar, recuperar, cuentas) nunca se aplican directo: arman una
PROPUESTA que pasa a config.json y a un plan del kit; después hay que aprobar (con la llave) y aplicar.
"""
import copy, hashlib, json, os, re, shutil, time
from ..comun import config, salida
from ..comun.salida import ErrorUso, Negado, anotar
from ..motores import base as motores
from . import datos, validar as v
from . import datos as datos_mod
from .datos import iso

VERSION = config.version_kit()   # versión del núcleo (archivo VERSION; fase 3: 0.3.0, base kit 1.2.3b)


class Respuesta(Exception):
    def __init__(self, estado, cuerpo):
        self.estado, self.cuerpo = estado, cuerpo


def _cfg(srv):
    if not config.hay_equipo(srv.raiz):  # fase 9, modo asistente: la base mínima (servidor.RUTAS_ASISTENTE)
        return srv.cfg
    return config.cargar(srv.raiz)


# ---------------- esquemas de entrada ----------------
NOMBRE = v.texto(25, 1, v.NOMBRE)
IDENTIDAD = v.objeto({"nombre_visible": v.texto(40), "foto": v.opcional(v.texto(120, 0, r"[A-Za-z0-9._/-]*")),
                      "tono": v.texto(200), "presentacion": v.texto(600)})
RESPALDO = v.lista(v.objeto({"cuenta": v.texto(31, 1, v.ID_LIBRE), "modelo": v.texto(60, 1, r"[A-Za-z0-9][A-Za-z0-9._:-]*")}, ("cuenta", "modelo")), 8)
ROL = v.objeto({"tipo": v.uno_de("coordinador", "area", "revisor"), "funcion": v.texto(200, 1), "reglas": v.lista(v.texto(200, 1), 50),
                "respaldo": RESPALDO})
FICHA = {"identidad": IDENTIDAD, "rol": ROL, "herramientas": v.lista(v.texto(40, 1, v.ID_LIBRE), 50),
         "motor": v.uno_de(*motores.conocidos()),  # fase 8: cambiar de motor es un plan más; la memoria no se mueve
         "escritura": v.lista(v.texto(40, 1, v.ID_LIBRE), 50),
         "nivel": v.uno_de(*datos.NIVEL_CFG), "canal": v.objeto({"via": v.uno_de("oficial", "puente")}),
         "codigo": v.booleano()}  # pedido 10: ejecutar código (python3 -c y demás); prenderlo es una ampliación
CREAR = {"nombre": NOMBRE, **FICHA}
ACCION = {"accion": v.uno_de("duplicar", "pausar", "reanudar", "quitar", "recuperar"), "nombre": v.opcional(NOMBRE)}
SOLICITUD_CAPACIDAD = {"accion": v.uno_de("instalar", "quitar", "prender", "apagar", "actualizar", "permiso"),
                       "herramienta": v.opcional(v.texto(60, 1)), "nivel": v.opcional(v.uno_de("importante", "siempre", "apagada")),
                       "capacidades": v.lista(v.texto(61, 1, r"[a-z0-9][a-z0-9._-]{0,60}"), 30),
                       "programa": v.opcional(v.texto(61, 1, r"[a-z0-9][a-z0-9._-]{0,60}")),
                       "pide": v.opcional(v.texto(25, 1, r"dueño|nexo|[a-z0-9-]{1,25}")),
                       "para": v.opcional(v.alguna(v.uno_de("todos"), v.lista(NOMBRE, 200))),
                       "motivo": v.opcional(v.texto(200))}
CAMBIO_CAPACIDAD = {"capacidad": v.texto(61, 1, r"[a-z0-9][a-z0-9._-]{0,60}"), "agente": v.opcional(NOMBRE), "dar": v.opcional(v.booleano()),
                    "todos": v.opcional(v.booleano())}
DAR_CAPACIDAD = {"agente": v.opcional(NOMBRE), "dar": v.opcional(v.booleano()), "todos": v.opcional(v.booleano())}
PLAN = {"propuesta": v.texto(40, 1, r"pr-[0-9a-f]{12}")}
APROBAR = {"huella": v.texto(64, 64, r"[0-9a-f]{64}")}
DECIDIR = {"decision": v.uno_de("una-vez", "siempre", "no", "aprobar"), "motivo": v.opcional(v.texto(200)),
           "ficha": v.opcional(v.objeto(CREAR, ("nombre",)))}  # fase 7: al aprobar una propuesta de agente, con las correcciones del dueño
TAREA = {"agente": NOMBRE, "cron": v.texto(60, 9, r"[0-9*/,\- ]+"), "texto": v.texto(600, 1), "hasta": v.opcional(v.texto(10, 10, r"\d{4}-\d\d-\d\d"))}
TAREA_ACCION = {"accion": v.uno_de("parar", "reanudar", "reasignar", "borrar"), "agente": v.opcional(NOMBRE)}
CUENTA = {"id": v.texto(31, 1, v.ID_LIBRE), "tipo": v.uno_de(*config.tipos_cuenta()), "etiqueta": v.texto(40)}
CREDENCIAL = {"tipo": v.uno_de("clave-anthropic", "clave-openai", "bot-telegram"), "cuenta": v.texto(40, 1, v.ID_LIBRE),
              "valor": v.texto(300, 8, r"[\x21-\x7e]+")}
NOTA = {"texto": v.texto(200000)}
SIGNIFICADO = {"activar": v.booleano()}
AJUSTES = {"conversaciones_en_buscador": v.opcional(v.booleano())}
CUPO = {"umbral": v.opcional(v.entero(50, 100)), "automatico": v.opcional(v.booleano())}  # fase 8b
EXPORTAR = {"memoria": v.opcional(v.booleano())}  # fase 9
IMPORTAR = {"ruta": v.texto(1024, 1, r"[^\x00-\x1f]+")}
CUENTA_CAMBIO = {"etiqueta": v.opcional(v.texto(40, 1)), "principal": v.opcional(v.booleano())}  # fase 8b: Renombrar, Hacer principal
def _esquema_respuestas():
    """Fase 11b: las claves posibles de las respuestas son las preguntas de las plantillas por rubro (lista fija)."""
    from ..comun import plantillas
    claves = set()
    for pid in plantillas.ORDEN:
        try:
            claves.update(q["clave"] for q in plantillas.cargar(pid)["preguntas"])
        except (OSError, ValueError, LookupError):
            pass
    return {k: v.opcional(v.texto(200)) for k in claves}


# fase 5: asistente de instalación
AGENTE_ASIS = {"nombre": v.texto(25, 1, v.NOMBRE), "nombre_visible": v.texto(40), "que_hace": v.texto(80),
               "clave": v.opcional(v.texto(25, 1, v.NOMBRE))}   # fase 11b: el agente de la plantilla de rubro del que sale
ASISTENTE = {"paso": v.opcional(v.entero(1, 9)), "quien": v.opcional(v.uno_de("yo", "equipo")), "motor": v.opcional(v.uno_de(*motores.conocidos())),
             "plantilla": v.opcional(v.uno_de("uno", "chico", "vacio")), "agentes": v.opcional(v.lista(v.objeto(AGENTE_ASIS, ("nombre",)), 50)),
             "aviso_visto": v.opcional(v.booleano()), "despiertos_max": v.opcional(v.entero(1, 20)),
             # fase 11b: plantilla por rubro y recorrido de prueba (asistente.guardar valida el detalle)
             "rubro": v.opcional(v.texto(30, 0, r"[a-z-]*")), "respuestas": v.opcional(v.objeto(_esquema_respuestas(), ())),
             "tareas": v.opcional(v.lista(v.texto(25, 1, v.NOMBRE), 5)), "momento_6": v.opcional(v.uno_de("elegir", "preguntas", "equipo")),
             "recorrido_visto": v.opcional(v.booleano()), "quien_contestado": v.opcional(v.booleano())}
CODIGO = {"codigo": v.texto(200, 6, r"[A-Za-z0-9#_-]+")}
BOT_LLAVE = {"agente": v.texto(25, 1, v.NOMBRE), "valor": v.texto(100, 30, r"\d{6,12}:[A-Za-z0-9_-]{30,50}")}
BOT_AGENTE = {"agente": v.texto(25, 1, v.NOMBRE)}
BOT_DUENO = {"agente": v.texto(25, 1, v.NOMBRE), "id": v.entero(1, 10 ** 15)}
PRUEBA_DECIR = {"para": NOMBRE, "texto": v.texto(4000, 1), "de": v.opcional(v.texto(25, 1, v.NOMBRE))}


# ---------------- propuestas -> config.json -> plan ----------------
def _dir_prop(cfg):
    return cfg.r("servicio", "propuestas")


def _nueva_propuesta(cfg, tipo, agente, cambios):
    import secrets
    pid = "pr-" + secrets.token_hex(6)
    os.makedirs(_dir_prop(cfg), mode=0o700, exist_ok=True)
    with open(os.path.join(_dir_prop(cfg), pid + ".json"), "w") as f:
        json.dump({"id": pid, "tipo": tipo, "agente": agente, "cambios": cambios, "creada": time.time()}, f, ensure_ascii=False)
    return pid


def _transformar(cfg, d, prop):
    """Config nueva (dict) a partir de la actual y la propuesta. No escribe nada.
    Pedido 10: cada agente que entra al equipo (crear, duplicar, recuperar, importar, asistente) recibe `codigo` y, en el
    modo de un usuario por agente, un usuario libre de la reserva (el que traía no vale: puede ser de otro). Quitar lo libera."""
    from ..comun import identidad
    antes = {a.get("nombre") for a in d.get("agentes") or []}
    nueva = _transformar_base(cfg, d, prop)
    entran = [a for a in nueva.get("agentes") or [] if a.get("nombre") not in antes]
    for a in entran:
        a.pop("usuario", None)
    try:
        for a in entran:
            identidad.asignar(nueva, a)
    except ValueError as ex:
        raise ErrorUso(str(ex))
    return nueva


def _transformar_base(cfg, d, prop):
    d = copy.deepcopy(d)
    d["esquema"] = config.ESQUEMA
    t, n, c = prop["tipo"], prop["agente"], prop["cambios"]
    ags = d["agentes"]
    buscar = lambda nombre: next((a for a in ags if a["nombre"] == nombre), None)
    if t == "asistente":   # fase 5: el equipo entero sale de las respuestas del asistente y su plantilla
        from ..comun import asistente
        try:
            return {**asistente.config_desde(d, c), "esquema": config.ESQUEMA}
        except ValueError as ex:
            raise ErrorUso(str(ex))
    if t == "ficha":
        a = buscar(n)
        if a is None:
            raise ErrorUso(f"no existe el agente {n}")
        _aplicar_ficha(a, c)
    elif t == "crear":
        if buscar(c["nombre"]):
            raise ErrorUso(f"ya existe el agente {c['nombre']}")
        rol = (c.get("rol") or {}).get("tipo", "area")
        a = {"nombre": c["nombre"], "rol": {"revisor": "auditor"}.get(rol, rol), "funcion": (c.get("rol") or {}).get("funcion") or "Sin definir",
             "canal": "ninguno", "nivel": "pide"}  # E4: un agente nuevo nace en "Lee y pide permiso para cambiar"
        _aplicar_ficha(a, {k: x for k, x in c.items() if k not in ("nombre", "codigo")})  # codigo: lo fija identidad.asignar
        a["nivel"] = "pide"  # E4: el nivel pedido al crear se ignora; subirlo es otro plan (PUT de la ficha) que aprueba el dueño
        ags.append(a)
    elif t == "duplicar":
        a = buscar(n)
        if a is None or not c.get("nombre") or buscar(c["nombre"]):
            raise ErrorUso("duplicar: hace falta un agente que exista y un nombre nuevo libre")
        b = {k: copy.deepcopy(x) for k, x in a.items() if k not in ("canal", "canal_via")}  # no copia canal ni memoria
        b.update(nombre=c["nombre"], canal="ninguno", rol="area" if a["rol"] == "coordinador" else a["rol"])
        b.pop("siempre_despierto", None)
        ags.append(b)
    elif t in ("pausar", "reanudar"):
        a = buscar(n)
        if a is None:
            raise ErrorUso(f"no existe el agente {n}")
        if t == "pausar" and n == d.get("coordinador"):
            raise ErrorUso("el coordinador no se pausa")
        a["pausado"] = t == "pausar"
    elif t == "quitar":
        if n == d.get("coordinador"):
            raise ErrorUso("el coordinador no se quita")
        if buscar(n) is None:
            raise ErrorUso(f"no existe el agente {n}")
        d["agentes"] = [a for a in ags if a["nombre"] != n]
        d["personas"] = [p for p in d.get("personas") or [] if p.get("agente") != n]
    elif t == "recuperar":
        ruta = cfg.r("servicio", "papelera", f"{n}.json")
        try:
            with open(ruta) as f:
                a = json.load(f)["agente"]
        except (OSError, ValueError, KeyError):
            raise ErrorUso(f"{n} no está en la papelera")
        if buscar(n):
            raise ErrorUso(f"ya existe el agente {n}")
        ags.append(a)
    elif t == "significado":  # fase 7: encender o apagar la búsqueda por significado (cerebro.semantico)
        cer = d.setdefault("cerebro", {})
        if c.get("semantico"):
            cer["semantico"] = {"url": c["semantico"]["url"], "modelo": c["semantico"]["modelo"]}
        else:
            cer.pop("semantico", None)
    elif t == "cuenta-sumar":
        cu = d.setdefault("cuentas", [])
        if any(x["id"] == c["id"] for x in cu):
            raise ErrorUso("ya hay una cuenta con ese id")
        cu.append({"id": c["id"], "tipo": c["tipo"], "etiqueta": c.get("etiqueta", ""), "motor": config.tipos_cuenta()[c["tipo"]]})
    elif t == "importar":  # fase 9: el equipo de un paquete exportado (paquete_equipo); se vuelve a comprobar aquí
        from ..comun import paquete_equipo
        try:
            p = paquete_equipo.leer(c["ruta"])
            if p["huella"] != c["huella"]:
                raise ErrorUso("el paquete cambió después de proponerlo")
            return {**paquete_equipo.config_para(p, cfg.raiz), "esquema": config.ESQUEMA}
        except paquete_equipo.PaqueteInvalido as ex:
            raise ErrorUso(str(ex))
    elif t == "capacidades-asignar":  # Capacidades C2/C4: dar o quitar una capacidad de la isla (solo el dueño, por la API)
        from ..comun import capacidades
        cap = next((x for x in capacidades.instaladas(cfg) if x["id"] == c["id"]), None)
        if cap is None:
            raise ErrorUso("esa capacidad no está instalada en la isla")
        try:
            capacidades.cambiar_en_datos(d, cfg, cap, c.get("agente"), c.get("dar"), bool(c.get("todos")))
        except ValueError as ex:
            raise ErrorUso(str(ex))
    elif t == "cupo-umbral":  # fase 8b: umbral y "Cambio automático" (automatico: false = nunca cambia sola, solo avisa)
        cp = dict(d.get("cupo") or {})
        cp.update({k: c[k] for k in ("umbral", "automatico") if c.get(k) is not None})
        d["cupo"] = cp
    elif t == "cuenta-cambiar":  # fase 8b: Renombrar y Hacer principal
        from ..comun import cuentas
        cuentas.cambiar_en_datos(d, c["id"], c.get("etiqueta"), bool(c.get("principal")))
    elif t == "cuenta-quitar":  # fase 8b: sus agentes pasan a la siguiente de su orden; su credencial se borra al aplicar
        from ..comun import cuentas
        solos = [a["nombre"] for a in ags if [r.get("cuenta") for r in a.get("respaldo") or []] == [c["id"]]]
        if solos:
            raise ErrorUso(f"es la única cuenta de {', '.join(solos)}: suma otra a su orden antes de quitarla")
        cuentas.quitar_de_datos(d, c["id"])
    else:
        raise ErrorUso("propuesta desconocida")
    return d


def _aplicar_ficha(a, c):
    if "identidad" in c:
        a["identidad"] = {**(a.get("identidad") or {}), **{k: x for k, x in c["identidad"].items() if x is not None}}
    if "rol" in c:
        r = c["rol"]
        if "tipo" in r:
            a["rol"] = {"revisor": "auditor"}.get(r["tipo"], r["tipo"])
        if "funcion" in r:
            a["funcion"] = r["funcion"]
        if "reglas" in r:
            a["reglas"] = r["reglas"]
        if "respaldo" in r:
            a["respaldo"] = r["respaldo"]
    if "herramientas" in c:
        a["herramientas"] = c["herramientas"]
    if "nivel" in c:
        a["nivel"] = datos.NIVEL_CFG[c["nivel"]]
    if "canal" in c:
        a["canal_via"] = c["canal"]["via"]
    if "motor" in c:
        a["motor"] = c["motor"]
    if "escritura" in c:
        a["escritura"] = c["escritura"]
    if "codigo" in c:
        a["codigo"] = bool(c["codigo"])


def _armar_plan(srv, pid):
    """Propuesta -> config.json (con respaldo de la anterior) -> plan del kit. Solo con la llave del dueño (servidor)."""
    from ..instalador import plan as planes
    cfg = _cfg(srv)
    ruta = os.path.join(_dir_prop(cfg), pid + ".json")
    try:
        with open(ruta) as f:
            prop = json.load(f)
    except (OSError, ValueError):
        raise Respuesta(404, {"error": "no existe esa propuesta"})
    if config.hay_equipo(cfg.raiz):
        with open(cfg.r("config.json")) as f:
            actual = json.load(f)
    else:   # fase 9, modo asistente: todavía no hay equipo; el plan del asistente parte de la base mínima
        actual = {k: v for k, v in config.base_asistente(cfg.raiz).items() if k != "raiz"}
    nueva = _transformar(cfg, actual, prop)
    errores = config.validar(nueva)
    if errores:
        raise Respuesta(422, {"error": "la propuesta deja una configuración inválida", "detalle": errores[:10]})
    from ..comun import verificacion
    if verificacion.activa(cfg):    # NexOS (fase C3): proponer no cambia nada; config.json se reemplaza con el sí verificado
        return _armar_plan_propuesto(srv, cfg, pid, prop, ruta, nueva)
    if prop["tipo"] == "quitar":
        a = next(x for x in actual["agentes"] if x["nombre"] == prop["agente"])
        os.makedirs(cfg.r("servicio", "papelera"), mode=0o700, exist_ok=True)
        with open(cfg.r("servicio", "papelera", f"{prop['agente']}.json"), "w") as f:
            json.dump({"agente": a, "quitado": time.time(), "vence": time.time() + 30 * 86400}, f, ensure_ascii=False)
    if prop["tipo"] == "recuperar":
        ret = cfg.r("agentes", ".retirados")
        cand = sorted(x for x in os.listdir(ret) if x.startswith(prop["agente"] + "-")) if os.path.isdir(ret) else []
        if cand and not os.path.exists(cfg.carpeta_agente(prop["agente"])):
            os.rename(os.path.join(ret, cand[-1]), cfg.carpeta_agente(prop["agente"]))
    os.makedirs(cfg.r("registro", "config-anteriores"), exist_ok=True)
    anterior = None
    if config.hay_equipo(cfg.raiz):
        anterior = cfg.r("registro", "config-anteriores", time.strftime("%Y%m%d-%H%M%S-") + pid + ".json")
        shutil.copy2(cfg.r("config.json"), anterior)
    # fase 11b: "Deshacer todo" vuelve a la configuración anterior, solo si la de este plan no cambió después (sha y copia)
    with open(cfg.r("registro", "config-del-plan.json"), "w") as f:
        json.dump({"anterior": os.path.relpath(anterior, cfg.raiz) if anterior else None, "propuesta": pid, "tipo": prop["tipo"], "aplicada": nueva,
                   "agente": prop.get("agente") or (prop.get("cambios") or {}).get("nombre"),   # pedido 8: para el evento al aplicar
                   "sha": hashlib.sha256(json.dumps(nueva, indent=1, ensure_ascii=False).encode()).hexdigest()}, f, ensure_ascii=False)
    fd = os.open(cfg.r("config.json.tmp"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(nueva, f, indent=1, ensure_ascii=False)
    os.replace(cfg.r("config.json.tmp"), cfg.r("config.json"))
    cfg = _cfg(srv)
    p = planes.calcular(cfg, cfg.r("kit") if os.path.isdir(cfg.r("kit")) else None)
    planes.guardar(cfg, p)
    os.remove(ruta)
    anotar(cfg.r("registro", "servicio.log"), f"PROPUESTA {pid} ({prop['tipo']} {prop.get('agente') or ''}) -> plan {planes.huella(p)[:16]}")
    return _plan_publico(cfg, p)


def _efectos_al_aplicar(cfg, prop, actual):
    """Lo que acompaña a quitar y recuperar (la papelera y la carpeta retirada). Sin verificación, al proponer (como
    siempre); con verificación, recién con el sí."""
    if prop["tipo"] == "quitar":
        a = next((x for x in actual["agentes"] if x["nombre"] == prop["agente"]), None)
        if a:
            os.makedirs(cfg.r("servicio", "papelera"), mode=0o700, exist_ok=True)
            with open(cfg.r("servicio", "papelera", f"{prop['agente']}.json"), "w") as f:
                json.dump({"agente": a, "quitado": time.time(), "vence": time.time() + 30 * 86400}, f, ensure_ascii=False)
    if prop["tipo"] == "recuperar":
        ret = cfg.r("agentes", ".retirados")
        cand = sorted(x for x in os.listdir(ret) if x.startswith(prop["agente"] + "-")) if os.path.isdir(ret) else []
        if cand and not os.path.exists(cfg.carpeta_agente(prop["agente"])):
            os.rename(os.path.join(ret, cand[-1]), cfg.carpeta_agente(prop["agente"]))


PROPUESTA = "config.propuesta.json"
DEL_PLAN_PROPUESTO = ("registro", "config-del-plan.propuesta.json")


def _armar_plan_propuesto(srv, cfg, pid, prop, ruta, nueva):
    """Fase C3: la configuración nueva queda en config.propuesta.json (0600) y el plan se calcula con ella. config.json,
    la papelera y lo demás no cambian hasta el sí verificado con la isla (`_promover_propuesta`)."""
    from ..instalador import plan as planes
    texto = json.dumps(nueva, indent=1, ensure_ascii=False)
    sha = hashlib.sha256(texto.encode()).hexdigest()
    os.makedirs(cfg.r("registro"), exist_ok=True)
    actual_txt = None
    if config.hay_equipo(cfg.raiz):
        with open(cfg.r("config.json")) as f:
            actual_txt = f.read()
    with open(cfg.r(*DEL_PLAN_PROPUESTO), "w") as f:
        json.dump({"propuesta": pid, "tipo": prop["tipo"], "aplicada": nueva, "sha": sha, "prop": prop,
                   "agente": prop.get("agente") or (prop.get("cambios") or {}).get("nombre"),
                   "sha_anterior": hashlib.sha256(actual_txt.encode()).hexdigest() if actual_txt is not None else None}, f, ensure_ascii=False)
    fd = os.open(cfg.r(PROPUESTA + ".tmp"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(texto)
    os.replace(cfg.r(PROPUESTA + ".tmp"), cfg.r(PROPUESTA))
    cfgp = config.Cfg(json.loads(texto), cfg.raiz)
    cfgp.ruta_config = cfg.r(PROPUESTA)
    p = planes.calcular(cfgp, cfg.r("kit") if os.path.isdir(cfg.r("kit")) else None)
    planes.guardar(cfgp, p)
    os.remove(ruta)
    anotar(cfg.r("registro", "servicio.log"), f"PROPUESTA {pid} ({prop['tipo']} {prop.get('agente') or ''}) -> plan {planes.huella(p)[:16]} (espera el sí de la isla)")
    return _plan_publico(cfgp, p)


def _sha_propuesta(cfg):
    try:
        with open(cfg.r(PROPUESTA), "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def _promover_propuesta(cfg, sha=None):
    """Con el sí verificado (o en el camino interno del MCP): la configuración propuesta pasa a config.json, exactamente la
    misma (`sha`), con sus efectos y el registro para Deshacer. Devuelve False si no había propuesta."""
    try:
        with open(cfg.r(PROPUESTA), "rb") as f:
            crudo = f.read()
        with open(cfg.r(*DEL_PLAN_PROPUESTO)) as f:
            dp = json.load(f)
    except (OSError, ValueError):
        return False
    if sha is not None and hashlib.sha256(crudo).hexdigest() != sha:
        raise ErrorUso("la configuración propuesta cambió después del sí: no se aplica")
    nueva = json.loads(crudo.decode())
    errores = config.validar(nueva)
    if errores:
        raise ErrorUso("la configuración propuesta no es válida: " + "; ".join(errores[:3]))
    actual = None
    if config.hay_equipo(cfg.raiz):
        with open(cfg.r("config.json"), "rb") as f:
            actual_crudo = f.read()
        if dp.get("sha_anterior") and hashlib.sha256(actual_crudo).hexdigest() != dp["sha_anterior"]:
            raise ErrorUso("config.json cambió desde que se propuso este plan: hay que proponerlo de nuevo")
        actual = json.loads(actual_crudo.decode())
    _efectos_al_aplicar(cfg, dp.get("prop") or {}, actual or {"agentes": []})
    anterior = None
    if actual is not None:
        os.makedirs(cfg.r("registro", "config-anteriores"), exist_ok=True)
        anterior = cfg.r("registro", "config-anteriores", time.strftime("%Y%m%d-%H%M%S-") + dp["propuesta"] + ".json")
        shutil.copy2(cfg.r("config.json"), anterior)
    with open(cfg.r("registro", "config-del-plan.json"), "w") as f:
        json.dump({"anterior": os.path.relpath(anterior, cfg.raiz) if anterior else None, "propuesta": dp["propuesta"], "tipo": dp["tipo"],
                   "aplicada": nueva, "agente": dp.get("agente"), "sha": dp["sha"]}, f, ensure_ascii=False)
    fd = os.open(cfg.r("config.json.tmp"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(crudo)
    os.replace(cfg.r("config.json.tmp"), cfg.r("config.json"))
    for r in (cfg.r(PROPUESTA), cfg.r(*DEL_PLAN_PROPUESTO)):
        try:
            os.remove(r)
        except OSError:
            pass
    return True


def _descartar_propuesta(cfg, sha=None):
    """Descartar: se borra la configuración propuesta y su plan; config.json queda como estaba."""
    if sha is not None and _sha_propuesta(cfg) not in (None, sha):
        return
    for r in (cfg.r(PROPUESTA), cfg.r(*DEL_PLAN_PROPUESTO), cfg.r("plan.json"), cfg.r("PLAN.md"), cfg.r("plan.aprobado")):
        try:
            os.remove(r)
        except OSError:
            pass


def _plan_publico(cfg, p):
    from ..instalador import plan as planes
    aprobado = None
    try:
        with open(cfg.r("plan.aprobado")) as f:
            aprobado = json.load(f).get("huella") == planes.huella(p)
    except (OSError, ValueError):
        aprobado = False
    return {"huella": planes.huella(p), "aprobado": aprobado, "acciones": [{"id": a["id"], "paso": a["paso"], "tipo": a["tipo"],
            "que": a.get("ruta") or a.get("agente") or a.get("version") or ""} for a in p["acciones"]][:200],
            "texto": planes.texto(cfg, p)[:20000]}


def _propuesta_y_plan(srv, tipo, agente, cambios):
    cfg = _cfg(srv)
    pid = _nueva_propuesta(cfg, tipo, agente, cambios)
    plan = _armar_plan(srv, pid)
    srv.bus.publicar("plan.avance", {"fase": "propuesto", "huella": plan["huella"], "tipo": tipo, "agente": agente})
    raise Respuesta(202, {"propuesta": pid, "plan": plan})


# ---------------- manejadores ----------------
def r_estado(srv, p, q, b):
    return datos.estado(_cfg(srv), VERSION)


def r_motores(srv, p, q, b):
    """Sin parámetros, los motores con adaptador completo (los que la ventana de hoy conoce). Con ?todos=1 (NexOS 10g), también
    los que por ahora solo generan su configuración, con "alcance": "app" o "generar"."""
    if set(q or {}) - {"todos"} or (q or {}).get("todos", "1") != "1":
        raise Respuesta(422, {"error": "el único parámetro es todos=1"})
    return datos.lista_motores(_cfg(srv), todos=bool(q))


def _con_instalador(m):
    _motor(m)
    if not getattr(motores.modulo(m), "INST_BASE", None):
        raise Respuesta(501, {"error": "el instalador de este motor llega con su adaptador"})


def _motor_isla(cfg, m):
    """En NexOS, la capacidad "motor" que informa el panel para ese motor (o None fuera de NexOS)."""
    from ..comun import capacidades, verificacion
    if not verificacion.activa(cfg):
        return None
    mot = capacidades.motores_isla(cfg).get(m)
    if mot is None:
        raise Respuesta(409, {"error": "el panel todavía no ofrece ese motor"})
    return mot


def _instalacion_isla(cfg, mot):
    """El avance de la instalación del motor por la puerta, con la forma de GET /v1/motores/{m}/instalar (el asistente)."""
    from ..comun import verificacion
    if mot["estado"] != "disponible":
        return {"etapa": "listo", "error": None, "version": mot.get("version")}
    sols = [s for s in verificacion.listar(cfg) if s["tipo"] == "instalar"]
    sol = next((s for s in sols if (verificacion.obtener(cfg, s["id"]) or {}).get("datos", {}).get("capacidades") == [mot["id"]]), None)
    if not sol:
        return {"etapa": "quieto", "error": None, "version": None}
    ej = sol.get("ejecucion") or {}
    if sol["estado"] in ("esperando", "aplicando"):
        return {"etapa": "quieto", "error": None, "version": None, "en_la_isla": sol["id"]}
    if sol["estado"] == "en_curso":
        etapa = "descargando" if ej.get("estado") == "en_cola" or ej.get("etapa") in (None, "bajando") else "instalando"
        return {"etapa": etapa, "error": None, "version": None}
    if sol["estado"] == "aplicada":
        return {"etapa": "listo", "error": None, "version": mot.get("version")}
    return {"etapa": "error", "error": "instalacion", "version": None}


def r_motor_instalar(srv, p, q, b):
    """Fase 5: instala de verdad (motores/instalar.py) en un hilo; la ventana sigue el avance con GET.
    En NexOS (motores a pedido) no baja nada: arma la solicitud de la capacidad "motor" y la instala el sistema, por la puerta."""
    from ..motores import instalar
    cfg = _cfg(srv)
    mot = _motor_isla(cfg, p["m"])
    if mot is not None:
        if mot["estado"] != "disponible":
            raise Respuesta(202, _instalacion_isla(cfg, mot))
        return r_capacidades_solicitud(srv, p, q, {"accion": "instalar", "capacidades": [mot["id"]], "pide": "dueño"})
    _con_instalador(p["m"])
    simulado = (cfg.d.get("pruebas") or {}).get("instalar_motor")   # modo de prueba: "ok", "sin-internet" o "firma"
    if simulado:
        raise Respuesta(202, instalar.simular(cfg, simulado))
    raise Respuesta(202, instalar.instalar_en_fondo(cfg, version=(b or {}).get("version") or instalar.VERSION,
                                                    avisar=lambda e: srv.bus.publicar("motor.instalar", {"etapa": e})))


def r_motor_instalacion(srv, p, q, b):
    from ..motores import instalar
    cfg = _cfg(srv)
    mot = _motor_isla(cfg, p["m"])
    if mot is not None:
        return _instalacion_isla(cfg, mot)
    _con_instalador(p["m"])
    return instalar.estado(cfg)


def _inicio_propio(m):
    """El adaptador que maneja su propio inicio de sesión (NexOS 10g; por ejemplo, por código de dispositivo), o None."""
    mo = _motor(m)
    return mo if hasattr(mo, "estado_inicio") else None


# ---------------- login sin terminal en NexOS: el panel corre el login de su conexión (comun/sesion_panel.py) ----------------
def _conexion_panel(cfg, cid=None, motor=None):
    """La conexión del panel (por id, o la primera de ese motor). 404 si no está."""
    from ..comun import conexiones
    p = conexiones.leer(cfg) or {"conexiones": []}
    # la app ve el id como "<origen>-<id>" (GET /v1/conexiones); el panel, el suyo: se aceptan los dos
    c = next((x for x in p["conexiones"] if (cid and cid in (x["id"], conexiones.id_publico(x))) or (not cid and x.get("motor") == motor)), None)
    if not c:
        raise Respuesta(404 if cid else 409, {"error": "no existe esa conexión" if cid else "el panel todavía no tiene una cuenta de ese motor"})
    return c


def _solicitar_sesion(cfg, c):
    from ..comun import sesion_panel, verificacion
    nombre = sesion_panel.NOMBRE_MOTOR.get(c.get("motor"), c.get("motor"))
    sol = verificacion.crear(cfg, "sesion", {"conexion": c["id"], "motor": c.get("motor")}, f"Iniciar sesión en {nombre}: {c.get('etiqueta') or c['id']}"[:120],
                             [f"Los agentes que usan esta cuenta van a pensar con la cuenta que elijas", "Se abre el inicio de sesión oficial; la clave no pasa por la app"])
    raise Respuesta(202, {"solicitud": sol, "estado": "en_la_isla"})


def _ejecutar_sesion(cfg, datos, srv):
    from ..comun import sesion_panel, verificacion
    return sesion_panel.iniciar(cfg, datos["conexion"], datos.get("motor"), verificacion.ACTUAL.id)


def _como_sesion_motor(res, c):
    """La forma de GET /v1/motores/{m}/sesion (el asistente) a partir del estado que da el panel."""
    lista = res["estado"] == "lista" or (res["estado"] == "cancelada" and c.get("estado") == "lista")
    return {"sesion": "suscripcion" if lista else "sin-sesion", "esperando": res["estado"] in ("esperando_navegador", "esperando_codigo"),
            "error": res["estado"] == "fallo", "url": res.get("enlace"), "codigo": res.get("codigo_usuario")}


def r_conexion_sesion(srv, p, q, b):
    from ..comun import verificacion
    cfg = _cfg(srv)
    if not verificacion.activa(cfg):
        raise Respuesta(409, {"error": "solo en NexOS: en la app de escritorio se inicia sesión desde la cuenta"})
    _solicitar_sesion(cfg, _conexion_panel(cfg, p["id"]))


def r_conexion_sesion_estado(srv, p, q, b):
    from ..comun import sesion_panel
    cfg = _cfg(srv)
    return sesion_panel.estado(cfg, _conexion_panel(cfg, p["id"])["id"])


def r_conexion_sesion_codigo(srv, p, q, b):
    from ..comun import sesion_panel
    cfg = _cfg(srv)
    return sesion_panel.codigo(cfg, _conexion_panel(cfg, p["id"])["id"], b["codigo"])


def r_conexion_sesion_cancelar(srv, p, q, b):
    from ..comun import sesion_panel
    cfg = _cfg(srv)
    return sesion_panel.cancelar(cfg, _conexion_panel(cfg, p["id"])["id"])


def r_motor_sesion(srv, p, q, b):
    """Fase 5: abre `auth login` en la carpeta de la cuenta y responde enseguida. La app nunca ve el token.
    NexOS 10g: si el adaptador maneja su propio inicio (enlace y código de un solo uso), lo lanza en la cuenta pedida.
    NexOS (login sin terminal): la cuenta es del panel; con el sí de la isla, el panel corre el login de esa conexión."""
    from ..motores import instalar
    if _motor_isla(_cfg(srv), p["m"]) is not None:
        _solicitar_sesion(_cfg(srv), _conexion_panel(_cfg(srv), motor=p["m"]))
    mo = _inicio_propio(p["m"])
    if mo:
        raise Respuesta(202, mo.iniciar_sesion(_cfg(srv), (b or {}).get("cuenta")))
    _con_instalador(p["m"])
    raise Respuesta(202, instalar.iniciar_sesion(_cfg(srv)))


def r_motor_sesion_estado(srv, p, q, b):
    from ..motores import instalar
    from ..comun import sesion_panel
    if _motor_isla(_cfg(srv), p["m"]) is not None:
        c = _conexion_panel(_cfg(srv), motor=p["m"])
        return _como_sesion_motor(sesion_panel.estado(_cfg(srv), c["id"]), c)
    mo = _inicio_propio(p["m"])
    if mo:
        c = (q or {}).get("cuenta")
        if set(q or {}) - {"cuenta"} or (c is not None and not re.fullmatch(v.ID_LIBRE, c)):
            raise Respuesta(422, {"error": "cuenta inválida"})
        return mo.estado_inicio(_cfg(srv), c)
    if q:
        raise Respuesta(422, {"error": "esta ruta no lleva parámetros"})
    _con_instalador(p["m"])
    return instalar.estado_sesion(_cfg(srv))


def r_motor_codigo(srv, p, q, b):
    from ..motores import instalar
    from ..comun import sesion_panel
    if _motor_isla(_cfg(srv), p["m"]) is not None:
        c = _conexion_panel(_cfg(srv), motor=p["m"])
        return _como_sesion_motor(sesion_panel.codigo(_cfg(srv), c["id"], b["codigo"]), c)
    _con_instalador(p["m"])
    try:
        e = instalar.pegar_codigo(_cfg(srv), b["codigo"])
    except ValueError:
        raise Respuesta(422, {"error": "código con formato inválido"})
    except LookupError:
        raise Respuesta(409, {"error": "no hay un inicio de sesión abierto"})
    if e.get("error"):
        raise Respuesta(422, {"error": "no se completó el inicio de sesión", **e})
    return e


# ---------------- fase 5: asistente ----------------
_detectados = {}   # (raíz, agente) -> {id, nombre, update_id}: lo último que vio detectar, para confirmar


def r_asistente(srv, p, q, b):
    from ..comun import asistente
    cfg = _cfg(srv)
    e = asistente.leer(cfg)
    gb = asistente.memoria_gb()
    return {**e, "memoria_gb": gb, "recomendado": asistente.recomendar(gb)}


def r_asistente_put(srv, p, q, b):
    from ..comun import asistente
    cfg = _cfg(srv)
    try:
        asistente.guardar(cfg, b)
    except ValueError as ex:
        raise Respuesta(422, {"error": str(ex)})
    return r_asistente(srv, p, q, b)


def r_asistente_equipo(srv, p, q, b):
    from ..comun import asistente
    cfg = _cfg(srv)
    e = asistente.leer(cfg)
    if not e["agentes"]:
        raise Respuesta(422, {"error": "hace falta al menos un agente"})
    cambios = {k: e[k] for k in ("plantilla", "agentes", "bots", "despiertos_max", "clave", "rubro", "respuestas", "tareas") if k in e}
    _propuesta_y_plan(srv, "asistente", None, cambios)


def r_asistente_probar(srv, p, q, b):
    """Corre la prueba de instalación del núcleo. Con fallas, las devuelve en palabras simples y no marca el asistente."""
    from ..comun import asistente
    from ..mac import probar
    cfg = _cfg(srv)
    filas, fallas = probar.correr(cfg, instalacion=True)
    e = asistente.leer(cfg)
    if not fallas and sorted(a["nombre"] for a in e["agentes"]) == sorted(cfg.nombres()):
        asistente.marcar_hecho(cfg)
    return {"ok": not fallas, "fallas": [f"{nom}: {det}"[:300] for _, nom, _, det in fallas][:50]}


def r_plantillas(srv, p, q, b):
    """Fase 11b: las plantillas por rubro (lista fija de 7, en el orden de DISENO 4.1: no pagina)."""
    from ..comun import plantillas
    return plantillas.listar()


def r_plantilla(srv, p, q, b):
    from ..comun import plantillas
    try:
        return plantillas.cargar(p["id"])
    except LookupError:
        raise Respuesta(404, {"error": "no existe esa plantilla"})
    except ValueError as ex:
        raise Respuesta(500, {"error": f"plantilla inválida: {ex}"[:200]})


def r_telegram_validar(srv, p, q, b):
    from ..comun import asistente, telegram_alta
    cfg = _cfg(srv)
    if b["agente"] not in {a["nombre"] for a in asistente.leer(cfg)["agentes"]} | set(cfg.nombres()):
        raise Respuesta(404, {"error": "no existe ese agente"})
    try:
        r = telegram_alta.validar(cfg, b["agente"], b["valor"])
    except telegram_alta.LlaveInvalida:
        raise Respuesta(422, {"error": "la llave del bot no es válida"})
    except telegram_alta.SinRed:
        raise Respuesta(503, {"error": "sin conexión con Telegram"})
    asistente.poner_bot(cfg, b["agente"], r["usuario"], r["huella"])
    return r


def r_telegram(srv, p, q, b):
    from ..comun import telegram_alta
    cfg = _cfg(srv)
    try:
        r = telegram_alta.detectar(cfg, b["agente"])
    except telegram_alta.LectorOcupado as ex:
        raise Respuesta(409, {"error": str(ex)})
    except LookupError as ex:
        raise Respuesta(404, {"error": str(ex)})
    except telegram_alta.LlaveInvalida:
        raise Respuesta(422, {"error": "la llave del bot no es válida"})
    except telegram_alta.SinRed:
        raise Respuesta(503, {"error": "sin conexión con Telegram"})
    if r:
        _detectados[(cfg.raiz, b["agente"])] = r
    return {"encontrado": {"id": r["id"], "nombre": r["nombre"]} if r else None}


def r_telegram_confirmar(srv, p, q, b):
    from ..comun import asistente, telegram_alta
    cfg = _cfg(srv)
    visto = _detectados.get((cfg.raiz, b["agente"]))
    if not visto or visto["id"] != b["id"]:
        raise Respuesta(409, {"error": "ese identificador no es el que le escribió al bot"})
    telegram_alta.confirmar(cfg, b["agente"], b["id"], visto.get("update_id"))
    try:
        asistente.poner_dueno(cfg, b["agente"], b["id"], visto["nombre"])
    except LookupError as ex:
        raise Respuesta(404, {"error": str(ex)})
    return {"ok": True}


def _motor(nombre):
    if nombre not in motores.conocidos():
        raise Respuesta(404, {"error": "motor desconocido"})
    try:
        return motores.modulo(nombre).MOTOR
    except motores.MotorNoDisponible as ex:
        raise Respuesta(501, {"error": str(ex)})


def r_equipo(srv, p, q, b):
    return datos.equipo(_cfg(srv))


def r_ficha(srv, p, q, b):
    cfg = _cfg(srv)
    _agente(cfg, p["n"])
    return datos.ficha(cfg, p["n"])


def r_ficha_put(srv, p, q, b):
    cfg = _cfg(srv)
    _agente(cfg, p["n"])
    _propuesta_y_plan(srv, "ficha", p["n"], b)


def r_crear(srv, p, q, b):
    _propuesta_y_plan(srv, "crear", None, b)


def r_accion(srv, p, q, b):
    cfg = _cfg(srv)
    if b["accion"] != "recuperar":
        _agente(cfg, p["n"])
    _propuesta_y_plan(srv, b["accion"], p["n"], {"nombre": b.get("nombre")})


def _agente(cfg, n):
    if n not in cfg.nombres():
        raise Respuesta(404, {"error": "no existe ese agente"})


def r_plan(srv, p, q, b):
    cfg = _cfg(srv)
    try:
        with open(cfg.r("plan.json")) as f:
            pl = json.load(f)
    except (OSError, ValueError):
        raise Respuesta(404, {"error": "no hay un plan"})
    return _plan_publico(cfg, pl)


def r_plan_post(srv, p, q, b):
    plan = _armar_plan(srv, b["propuesta"])
    raise Respuesta(201, {"propuesta": b["propuesta"], "plan": plan})


TITULO_PLAN = {"crear": "Crear el agente {a}", "editar": "Cambiar la ficha de {a}", "ficha": "Cambiar la ficha de {a}", "quitar": "Quitar a {a}", "duplicar": "Duplicar a {a}",
               "pausar": "Pausar a {a}", "reanudar": "Reanudar a {a}", "recuperar": "Recuperar a {a}", "asistente": "Armar el equipo",
               "capacidades-asignar": "Cambiar quién usa una capacidad"}


def _titulo_plan(cfg):
    try:
        with open(cfg.r(*DEL_PLAN_PROPUESTO)) as f:
            dp = json.load(f)
    except (OSError, ValueError):
        return "Aplicar un cambio de configuración"
    return TITULO_PLAN.get(dp.get("tipo"), "Aplicar un cambio de configuración ({t})").format(a=dp.get("agente") or "", t=dp.get("tipo") or "")[:120]


def _detalle_plan(cfg):
    """Qué cambia, en renglones simples, para la tarjeta de la isla (lo mismo que muestra Deshacer)."""
    try:
        with open(cfg.r(*DEL_PLAN_PROPUESTO)) as f:
            nueva = json.load(f)["aplicada"]
    except (OSError, ValueError, KeyError):
        return []
    try:
        with open(cfg.r("config.json")) as f:
            actual = json.load(f)
    except (OSError, ValueError):
        actual = {}
    return _cambios_config(actual, nueva)[:12]


def r_aprobar(srv, p, q, b, llave=None):
    from ..instalador import principal
    from ..comun import verificacion
    cfg = _cfg(srv)
    if verificacion.activa(cfg):
        # Fase C3: la llave sola no aprueba. Queda una solicitud; se aplica con el sí de la isla, verificado por el socket.
        from ..instalador import plan as planes
        try:
            vig = principal._plan_vigente(cfg)
        except ErrorUso as ex:
            raise Respuesta(409, {"error": str(ex)})
        h = planes.huella(vig)
        if b["huella"] != h:
            raise Respuesta(409, {"error": "el plan cambió desde que lo viste: vuelve a mirarlo antes de aprobar"})
        # A1: el texto del cambio va en los datos (la huella lo cubre): el panel lo muestra desde ahí, no desde el título
        detalle = _detalle_plan(cfg)
        sol = verificacion.crear(cfg, "plan", {"plan": h, "propuesta_sha": _sha_propuesta(cfg), "texto": [str(x)[:200] for x in detalle][:20]},
                                 _titulo_plan(cfg), detalle)
        anotar(cfg.r("registro", "servicio.log"), f"PLAN {h[:16]}: espera el sí de la isla (solicitud {sol['id']}); la llave sola no aprueba")
        raise Respuesta(202, {"solicitud": sol, "estado": "en_la_isla"})
    try:
        h = principal.aprobar_con_llave(cfg, llave, b["huella"])
    except ErrorUso as ex:
        raise Respuesta(409, {"error": str(ex)})
    except Negado as ex:
        raise Respuesta(409, {"error": str(ex)})
    anotar(cfg.r("registro", "servicio.log"), f"APROBADO plan {h[:16]} con la llave del dueño")
    _despues_de_aprobar(srv, cfg, h)
    return {"aprobado": True, "huella": h}


def _despues_de_aprobar(srv, cfg, h):
    """Lo que sigue a una aprobación del dueño (por la app o por la isla verificada)."""
    from ..instalador import principal
    try:
        with open(cfg.r("registro", "config-del-plan.json")) as f:
            dp = json.load(f)
    except (OSError, ValueError):
        dp = {}
    if dp.get("tipo") == "asistente" and dp.get("anterior") is None and principal.iniciar_desde_app(cfg, h):
        anotar(cfg.r("registro", "servicio.log"), f"AUTORIZADO desde la app (plan {h[:16]})")
    if srv is not None:
        srv.bus.publicar("plan.avance", {"fase": "aprobado", "huella": h})


def _ejecutar_plan(cfg, datos, srv):
    """Solicitud "plan" con el sí verificado: el mismo plan (huella), la misma configuración propuesta (sha); se aprueba y
    se aplica."""
    from ..instalador import principal, plan as planes
    if planes.huella(principal._plan_vigente(cfg)) != datos["plan"]:
        raise ErrorUso("el plan cambió después del sí: no se aplica")
    if datos.get("propuesta_sha"):
        _promover_propuesta(cfg, datos["propuesta_sha"])
    cfg = config.cargar(cfg.raiz)
    h = principal.aprobar_interno(cfg, datos["plan"], "la isla (sí verificado por el socket del panel)")
    _despues_de_aprobar(srv, cfg, h)
    lineas = []
    principal.aplicar(cfg, eco=lineas.append)
    if srv is not None:
        srv.bus.publicar("plan.avance", {"fase": "aplicado"})
        _evento_del_plan(srv, cfg)
    return {"aplicado": True, "huella": h, "salida": lineas[-50:]}


def r_aplicar(srv, p, q, b):
    from ..instalador import principal
    cfg = _cfg(srv)
    lineas = []

    def eco(t):
        lineas.append(t)
        srv.bus.publicar("plan.avance", {"fase": "aplicando", "linea": t[:200]})
    try:
        principal.aplicar(cfg, eco=eco)
    except (ErrorUso, Negado) as ex:
        raise Respuesta(409, {"error": str(ex), "salida": lineas[-50:]})
    srv.bus.publicar("plan.avance", {"fase": "aplicado"})
    _evento_del_plan(srv, cfg)
    return {"aplicado": True, "salida": lineas[-200:]}


def _evento_del_plan(srv, cfg):
    """Pedido 8: "agente creado" o "agente cambiado" cuando se aplica un plan del equipo (la isla y la app se enteran)."""
    try:
        with open(cfg.r("registro", "config-del-plan.json")) as f:
            d = json.load(f)
    except (OSError, ValueError):
        return
    tipo, agente = d.get("tipo"), d.get("agente")
    if tipo in ("crear", "duplicar", "recuperar") and agente:
        srv.bus.publicar("agente.creado", {"agente": agente, "cambio": tipo})
    elif tipo in ("ficha", "pausar", "reanudar", "quitar") and agente:
        srv.bus.publicar("agente.cambiado", {"agente": agente, "cambio": tipo})


def r_borrador(srv, p, q, b):
    """Pedido 8: el borrador más nuevo que dejó un agente para ese nombre (una propuesta sin plan): para "Ajustar" en la app.
    Devuelve {propuesta, tipo, agente, cambios, creada}; 404 si no hay."""
    cfg = _cfg(srv)
    d = _dir_prop(cfg)
    mejor = None
    for arch in os.listdir(d) if os.path.isdir(d) else []:
        if not re.fullmatch(r"pr-[0-9a-f]{12}\.json", arch):
            continue
        try:
            with open(os.path.join(d, arch)) as f:
                x = json.load(f)
        except (OSError, ValueError):
            continue
        nombre = x.get("agente") or (x.get("cambios") or {}).get("nombre")
        if nombre == p["n"] and x.get("tipo") in ("crear", "ficha", "duplicar") and (mejor is None or x.get("creada", 0) > mejor.get("creada", 0)):
            mejor = x
    if not mejor:
        raise Respuesta(404, {"error": "no hay un borrador para ese agente"})
    return {"propuesta": mejor["id"], "tipo": mejor["tipo"], "agente": p["n"], "cambios": mejor.get("cambios") or {}, "creada": mejor.get("creada")}


def _cambios_config(antes, ahora):
    """Lo que cambió en config.json desde que se aplicó el plan, en renglones simples para la ventana."""
    res = []
    na = {a.get("nombre"): a for a in antes.get("agentes") or []}
    nb = {a.get("nombre"): a for a in ahora.get("agentes") or []}
    res += [f"agente nuevo: {n}" for n in sorted(set(nb) - set(na))]
    res += [f"agente quitado: {n}" for n in sorted(set(na) - set(nb))]
    for n in sorted(set(na) & set(nb)):
        campos = sorted(k for k in set(na[n]) | set(nb[n]) if na[n].get(k) != nb[n].get(k))
        if campos:
            res.append(f"agente {n}: cambió {', '.join(campos)}")
    otras = sorted(k for k in (set(antes) | set(ahora)) - {"agentes"} if antes.get(k) != ahora.get(k))
    if otras:
        res.append(f"configuración: cambió {', '.join(otras)}")
    return res[:20] or ["la configuración cambió"]


def r_deshacer(srv, p, q, b, llave=None):
    """Sin cuerpo: deshace el último paso aplicado (como el kit). Con {"todo": true} (fase 11b): deshace todos los pasos de la
    última corrida y vuelve a la configuración de antes de ese plan, así se van juntos los agentes, las tareas y la nota que
    trajo una plantilla."""
    from ..instalador import principal, plan as planes
    from ..comun import verificacion
    cfg = _cfg(srv)
    if verificacion.activa(cfg):
        # Fase C3: Deshacer devuelve una configuración anterior (puede devolver un permiso): también con el sí de la isla
        if (b or {}).get("todo") and not (llave_es_del_dueno(cfg, llave)):
            raise Respuesta(403, {"error": "deshacer todo lo hace el dueño: falta su llave o no es la suya"})
        if (b or {}).get("todo") and not (b or {}).get("forzar"):
            _conflicto_deshacer(cfg)          # el mismo aviso de antes ("la configuración cambió"), antes de pedir el sí
        sol = verificacion.crear(cfg, "deshacer", {"todo": bool((b or {}).get("todo")), "forzar": bool((b or {}).get("forzar")),
                                                   "historial": len(planes._leer_manifiesto(cfg).get("historial") or [])},
                                 "Deshacer todo el último cambio" if (b or {}).get("todo") else "Deshacer el último paso", [])
        raise Respuesta(202, {"solicitud": sol, "estado": "en_la_isla"})
    return _hacer_deshacer(srv, cfg, b, llave)


def _conflicto_deshacer(cfg):
    try:
        with open(cfg.r("registro", "config-del-plan.json")) as f:
            del_plan = json.load(f)
        with open(cfg.r("config.json"), "rb") as f:
            sha_ahora = hashlib.sha256(f.read()).hexdigest()
    except (OSError, ValueError):
        return
    if del_plan.get("sha") and sha_ahora != del_plan["sha"]:
        with open(cfg.r("config.json")) as f:
            ahora = json.load(f)
        raise Respuesta(409, {"error": "la configuración cambió después de aplicar este plan", "cambios": _cambios_config(del_plan.get("aplicada") or {}, ahora)})


def llave_es_del_dueno(cfg, llave):
    from . import llave_dueno, web
    return bool(llave) and (llave_dueno.es_del_dueno(cfg, llave) or web.es_sesion(llave))


def _ejecutar_deshacer(cfg, datos, srv):
    from ..instalador import plan as planes
    if len(planes._leer_manifiesto(cfg).get("historial") or []) != datos["historial"]:
        raise ErrorUso("lo que había para deshacer cambió después del sí: no se deshace")
    return _hacer_deshacer(srv, cfg, {"todo": datos["todo"], "forzar": datos["forzar"]}, None, verificado=True)


def _hacer_deshacer(srv, cfg, b, llave, verificado=False):
    from ..instalador import principal, plan as planes
    lineas = []
    if not (b or {}).get("todo"):
        principal.deshacer(cfg, eco=lineas.append)
        srv.bus.publicar("plan.avance", {"fase": "deshecho"})
        return {"deshecho": True, "salida": lineas}
    from . import llave_dueno
    from ..comun import actividad
    from . import web
    if not verificado and not (llave_dueno.es_del_dueno(cfg, llave) or web.es_sesion(llave)):   # defensa en profundidad, como aprobar
        raise Respuesta(403, {"error": "deshacer todo lo hace el dueño: falta su llave o no es la suya"})
    hist = (planes._leer_manifiesto(cfg).get("historial") or [])
    if not hist:
        return {"deshecho": False, "salida": ["no hay nada que deshacer"]}
    try:
        with open(cfg.r("registro", "config-del-plan.json")) as f:
            del_plan = json.load(f)
        with open(cfg.r("config.json"), "rb") as f:
            sha_ahora = hashlib.sha256(f.read()).hexdigest()
    except (OSError, ValueError):
        del_plan, sha_ahora = {}, ""
    if del_plan.get("sha") and sha_ahora != del_plan["sha"] and not (b or {}).get("forzar"):
        with open(cfg.r("config.json")) as f:
            ahora = json.load(f)
        raise Respuesta(409, {"error": "la configuración cambió después de aplicar este plan", "cambios": _cambios_config(del_plan.get("aplicada") or {}, ahora)})
    corrida = hist[-1]["corrida"]
    for _ in range(len(planes.NOMBRES_PASO) + 1):
        h = planes._leer_manifiesto(cfg).get("historial") or []
        if not h or h[-1]["corrida"] != corrida:
            break
        principal.deshacer(cfg, eco=lineas.append)
    try:
        with open(cfg.r("registro", "config-del-plan.json")) as f:
            rel = json.load(f)["anterior"]
        if rel is None:   # el plan era el primero (asistente): deshacerlo vuelve al modo asistente, sin config.json
            os.remove(cfg.r("config.json"))
            os.remove(cfg.r("registro", "config-del-plan.json"))
            lineas.append("sin equipo otra vez: vuelve el asistente")
            from ..comun import asistente as _asis
            _asis.volver(cfg)
            actividad.anotar(cfg, "dueno", f"Deshizo el plan {del_plan.get('propuesta', '')}: volvió al asistente", para="sistema")
            srv.bus.publicar("plan.avance", {"fase": "deshecho"})
            return {"deshecho": True, "salida": lineas}
        ant = cfg.r(rel)
        if os.path.isfile(ant) and os.path.realpath(ant).startswith(os.path.realpath(cfg.r("registro", "config-anteriores")) + os.sep):
            shutil.copy2(ant, cfg.r("config.json.tmp"))
            os.replace(cfg.r("config.json.tmp"), cfg.r("config.json"))
            lineas.append("configuración anterior repuesta")
            os.remove(cfg.r("registro", "config-del-plan.json"))
            actividad.anotar(cfg, "dueno", f"Deshizo el plan {del_plan.get('propuesta', '')}: volvió la configuración de antes", para="sistema")
    except (OSError, ValueError, KeyError):
        lineas.append("AVISO: no encontré la configuración de antes de este plan; quedó la actual")
    srv.bus.publicar("plan.avance", {"fase": "deshecho"})
    return {"deshecho": True, "salida": lineas}


def _por_fecha(filas, q, campo):
    """Fase 7: filtro `fecha` de la ventana (hoy, 7 o 30 días) sobre un campo ISO. Saca `fecha` de la consulta."""
    import datetime
    f = q.pop("fecha", None)
    if not f:
        return filas
    if f not in ("hoy", "7", "30"):
        raise Respuesta(422, {"error": "fecha: hoy, 7 o 30"})
    dias = 1 if f == "hoy" else int(f)
    lim = time.time() - dias * 86400

    def ts(x):
        try:
            return datetime.datetime.fromisoformat(str(x.get(campo, ""))).timestamp()
        except ValueError:
            return 0
    return [x for x in filas if ts(x) >= lim]


def r_aprobaciones(srv, p, q, b):
    cfg = _cfg(srv)
    q = dict(q)
    filas = _por_fecha(datos.aprobaciones(cfg), q, "cuando")
    if q.get("tipo") == "propuesta":  # fase 7: el chip "Propuestas" junta las de agente y las de habilidad
        q.pop("tipo")
        filas = [f for f in filas if f["tipo"] != "permiso"]
    return v.listar(filas, q, ("quiere", "porque", "accion", "agente", "id"), ("estado", "agente", "tipo"),
                    ("n", "cuando", "agente", "estado"), ("n", True), contar=("estado", "agente", "tipo"))


def r_aprobacion(srv, p, q, b):
    """Fase 7: decide un pedido o una propuesta. La misma decisión puede llegar por Telegram y por la app: la segunda no se
    aplica y responde `ya_resuelta`. "siempre" desde la app (dueño con su llave) vale siempre, salvo lo irreversible (E15: 422)."""
    from ..mac import permisos
    from ..comun import irreversibles
    from ..mac import propuestas
    cfg = _cfg(srv)
    pid = p["id"]
    with permisos.Estado(cfg) as e:
        ped = dict(e.d["pedidos"].get(pid) or {})
    if not ped:
        raise Respuesta(404, {"error": "no existe ese pedido"})
    if ped.get("estado") != "abierto":
        estado = "pendiente" if ped.get("estado") == "abierto" else ("rechazada" if ped.get("estado") in ("rechazado", "vencido") else "aprobada")
        return {"id": pid, "estado": estado, "ya_resuelta": True, "por": _por(ped)}
    if ped.get("tipo", "permiso") != "permiso":
        if b["decision"] == "aprobar":
            return propuestas.aprobar(srv, cfg, pid, b.get("ficha"))
        if b["decision"] == "no":
            propuestas.rechazar(cfg, pid, por="app")
            srv.bus.publicar("aprobacion.resuelta", {"id": pid, "estado": "rechazada"})
            return {"id": pid, "estado": "rechazada", "ya_resuelta": False, "por": "app"}
        raise Respuesta(422, {"error": "una propuesta se aprueba o se rechaza"})
    if b["decision"] == "aprobar":
        raise Respuesta(422, {"error": "un pedido de permiso se decide con una-vez, siempre o no"})
    if b["decision"] == "siempre" and irreversibles.clase(ped.get("herramienta", ""), ped.get("entrada") or {}, cfg.carpeta_agente(ped["agente"])):
        raise Respuesta(422, {"error": "lo irreversible no ofrece 'siempre': se aprueba una vez"})
    opcion = {"una-vez": "una-vez", "siempre": "siempre", "no": "rechazar"}[b["decision"]]
    from ..comun import verificacion
    if opcion != "rechazar" and verificacion.activa(cfg):
        # A4: darle un permiso a un agente (una vez o siempre) no vale con la llave sola: el sí viene de la isla
        nombre = cfg.agente(ped["agente"])["identidad"]["nombre_visible"] if ped.get("agente") in cfg.nombres() else ped.get("agente")
        que = " ".join(str(ped.get("quiere") or ped.get("herramienta") or "").split())[:120]
        sol = verificacion.crear(cfg, "aprobacion", {"pedido": pid, "agente": ped.get("agente"), "decision": b["decision"], "quiere": que},
                                 f"{nombre}: {'siempre' if opcion == 'siempre' else 'una vez'}, {que}"[:120],
                                 [f"{nombre} quiere: {que}", "Desde ahora lo puede hacer sin preguntar" if opcion == "siempre" else "Solo esta vez"])
        raise Respuesta(202, {"solicitud": sol, "estado": "en_la_isla"})
    try:
        est = permisos.resolver(cfg, pid, opcion, b.get("motivo") or "decisión del dueño desde la app", quien="dueno_app")
    except ErrorUso as ex:
        if "ya está" in str(ex):  # se resolvió entre la lectura y ahora (por ejemplo, por Telegram)
            with permisos.Estado(cfg) as e:
                ped = dict(e.d["pedidos"].get(pid) or {})
            return {"id": pid, "estado": "rechazada" if ped.get("estado") == "rechazado" else "aprobada", "ya_resuelta": True, "por": _por(ped)}
        raise Respuesta(404 if "no existe" in str(ex) else 409, {"error": str(ex)})
    srv.bus.publicar("aprobacion.resuelta", {"id": pid, "estado": est})
    return {"id": pid, "estado": "rechazada" if est == "rechazado" else "aprobada", "ya_resuelta": False, "por": "app"}


def _ejecutar_aprobacion(cfg, datos, srv):
    """Con el sí verificado: el permiso que pidió el agente (una vez o siempre). Lo irreversible sigue sin "siempre"."""
    from ..mac import permisos
    est = permisos.resolver(cfg, datos["pedido"], {"una-vez": "una-vez", "siempre": "siempre"}[datos["decision"]],
                            "decisión del dueño desde la app (isla, verificado)", quien="dueno_app")
    if srv is not None:
        srv.bus.publicar("aprobacion.resuelta", {"id": datos["pedido"], "estado": est})
    return {"id": datos["pedido"], "estado": est}


def _por(ped):
    """Por dónde llegó la decisión: el bot (Telegram), la app o la terminal."""
    q, m = ped.get("resuelto_por"), (ped.get("motivo") or "")
    if q == "dueno_app" or ped.get("_por") == "app":
        return "app"
    if q == "dueno" and "chat" in m:
        return "telegram"
    return "terminal"


def r_tareas(srv, p, q, b):
    q = dict(q)
    filas = _por_fecha([{k: x for k, x in t.items() if not k.startswith("_")} for t in datos.tareas(_cfg(srv))], q, "desde")
    return v.listar(filas, q, ("titulo", "agente", "id"), ("estado", "agente"), ("n", "desde", "agente", "titulo"), ("n", True), contar=("estado", "agente"))


def r_tarea_crear(srv, p, q, b):
    from ..mac import tareas
    from ..comun import verificacion
    cfg = _cfg(srv)
    _agente(cfg, b["agente"])
    if verificacion.activa(cfg):
        # A4: una tarea programada deja a un agente trabajando solo: con el sí de la isla
        try:
            tareas.parsear(b["cron"])
            if b.get("hasta"):
                import datetime
                datetime.date.fromisoformat(b["hasta"])
        except (ErrorUso, ValueError) as ex:
            raise Respuesta(422, {"error": str(ex)[:200]})
        nombre = cfg.agente(b["agente"])["identidad"]["nombre_visible"]
        sol = verificacion.crear(cfg, "tarea", {"accion": "crear", "agente": b["agente"], "cron": b["cron"], "texto": b["texto"], "hasta": b.get("hasta")},
                                 f"Tarea para {nombre}: {' '.join(b['texto'].split())[:80]}", [f"Cuándo: {b['cron']}", f"Qué: {' '.join(b['texto'].split())[:180]}"])
        raise Respuesta(202, {"solicitud": sol, "estado": "en_la_isla"})
    try:
        tid = tareas.crear(cfg, b["agente"], b["cron"], b["texto"], b.get("hasta"))
    except (ErrorUso, ValueError) as ex:
        raise Respuesta(422, {"error": str(ex)[:200]})
    srv.bus.publicar("tarea.cambio", {"id": tid, "existe": True})
    t = next(x for x in datos.tareas(cfg) if x["_clave"] == tid)
    raise Respuesta(201, {k: x for k, x in t.items() if not k.startswith("_")})


def r_tarea(srv, p, q, b):
    from ..mac import tareas
    cfg = _cfg(srv)
    t = next((x for x in datos.tareas(cfg) if x["id"] == p["id"]), None)
    if not t:
        raise Respuesta(404, {"error": "no existe esa tarea"})
    from ..comun import verificacion
    if b["accion"] in ("reanudar", "reasignar") and verificacion.activa(cfg):
        # A4: volver a dejarla corriendo (o pasársela a otro agente) va con el sí de la isla; parar y borrar, no
        if b["accion"] == "reasignar":
            if not b.get("agente"):
                raise Respuesta(422, {"error": "reasignar necesita agente"})
            _agente(cfg, b["agente"])
        sol = verificacion.crear(cfg, "tarea", {"accion": b["accion"], "tarea": p["id"], "agente": b.get("agente")},
                                 f"{'Reanudar' if b['accion'] == 'reanudar' else 'Reasignar'} la tarea {t.get('titulo', p['id'])}"[:120],
                                 [f"Pasa a {b['agente']}"] if b["accion"] == "reasignar" else ["Vuelve a correr sola"])
        raise Respuesta(202, {"solicitud": sol, "estado": "en_la_isla"})
    d = tareas.leer(cfg)
    k = t["_clave"]
    if b["accion"] == "borrar":
        del d[k]
    elif b["accion"] == "parar":
        d[k]["parada"] = True
    elif b["accion"] == "reanudar":
        d[k].pop("parada", None)
    else:
        if not b.get("agente"):
            raise Respuesta(422, {"error": "reasignar necesita agente"})
        _agente(cfg, b["agente"])
        d[k]["agente"] = b["agente"]
    tareas.guardar(cfg, d)
    srv.bus.publicar("tarea.cambio", {"id": p["id"], "existe": b["accion"] != "borrar"})
    return {"id": p["id"], "accion": b["accion"]}


def r_actividad(srv, p, q, b):
    q = dict(q)
    filas = _por_fecha([{k: x for k, x in a.items() if not k.startswith("_")} for a in datos.actividad(_cfg(srv))], q, "hora")
    return v.listar(filas, q, ("resumen", "de", "para"), ("de", "para", "tipo"), ("hora", "de"), ("hora", True), contar=("tipo",))


def r_notas(srv, p, q, b):
    cfg = _cfg(srv)
    q = dict(q)
    filas = _por_fecha(datos.notas(cfg), q, "fecha")
    if q.get("fuente") == "consulto":  # las notas que el buscador le acercó a ese agente
        ag = q.pop("agente", None)
        q.pop("fuente")
        filas = [f for f in filas if (ag in f["_consultada_por"]) if ag] if ag else [f for f in filas if f["_consultada_por"]]
    if q.get("vista") in ("empresa", "agente"):  # fase 7: pestañas "De la empresa" y "Por agente"
        vista = q.pop("vista")
        filas = [f for f in filas if (f["fuente"] == "cerebro") == (vista == "empresa")]
    q.pop("modo", None)
    res = v.listar(filas, q, ("titulo", "tema", "quien"), ("fuente", "agente", "carpeta", "tema", "origen"), ("fecha", "titulo", "quien"),
                   ("_t", True), contar=("fuente", "carpeta"))
    res["items"] = [datos.publica(x) for x in res["items"]]
    if q.get("buscar"):  # fase 7: con qué buscó; si el buscador por significado no responde, lo dice
        from ..comun import significado
        sem = significado.configurado(cfg)
        res["busqueda"] = {"modo_usado": "palabras"} if not sem else (
            {"modo_usado": "significado"} if significado.responde(sem["url"]) else
            {"modo_usado": "palabras", "motivo": "El buscador por significado no responde: busqué solo por palabras"})
    return res


def r_papelera_notas(srv, p, q, b):
    from ..comun import papelera
    filas = papelera.listar(_cfg(srv))
    res = v.listar(filas, q, ("titulo",), (), ("cuando", "titulo"), ("_t", True))
    res["items"] = [{k: x for k, x in i.items() if not k.startswith("_")} for i in res["items"]]
    return res


def r_papelera_recuperar(srv, p, q, b):
    from ..comun import papelera
    cfg = _cfg(srv)
    try:
        rel = papelera.recuperar(cfg, p["id"])
    except ValueError as ex:
        raise Respuesta(404 if "no está" in str(ex) else 409, {"error": str(ex)})
    anotar(cfg.r("registro", "servicio.log"), f"NOTA recuperada de la papelera por el dueño: {rel}")
    srv.bus.publicar("cerebro.nota", {"ruta": rel})
    return {"id": p["id"], "recuperada": True}


def r_significado(srv, p, q, b):
    from ..comun import significado
    return significado.estado(_cfg(srv))


def r_significado_post(srv, p, q, b):
    """Encender o apagar es un cambio de configuración: propuesta y plan, que aprueba el dueño."""
    from ..comun import significado
    _propuesta_y_plan(srv, "significado", None, significado.cambios_para(b["activar"]))


def r_ajustes(srv, p, q, b):
    from ..comun import conversaciones
    cfg = _cfg(srv)
    return {**conversaciones.ajustes(cfg), "despiertos_max": int(getattr(cfg, "despiertos_max", 4) or 4)}


def r_ajustes_put(srv, p, q, b):
    from ..comun import conversaciones
    cfg = _cfg(srv)
    conversaciones.guardar_ajustes(cfg, {k: x for k, x in b.items() if k == "conversaciones_en_buscador"})
    return r_ajustes(srv, p, q, b)


def _nota(srv, nid):
    cfg = _cfg(srv)
    n = next((x for x in datos.notas(cfg) if x["id"] == nid), None)
    if not n:
        raise Respuesta(404, {"error": "no existe esa nota"})
    return cfg, n


def r_nota(srv, p, q, b):
    cfg, n = _nota(srv, p["id"])
    return {**datos.publica(n), "texto": open(n["_ruta"], errors="ignore").read()[:200000]}


def r_nota_put(srv, p, q, b):
    """Acción del dueño: la única forma (además de los agentes) de escribir en una memoria o en el cerebro."""
    cfg, n = _nota(srv, p["id"])
    from ..comun.credenciales_escaneo import clase_de
    if clase_de(b["texto"]):
        raise Respuesta(422, {"error": "el texto tiene algo con forma de credencial: no lo guardo"})
    with open(n["_ruta"] + ".tmp", "w") as f:
        f.write(b["texto"])
    os.replace(n["_ruta"] + ".tmp", n["_ruta"])
    anotar(cfg.r("registro", "servicio.log"), f"NOTA editada por el dueño: {os.path.relpath(n['_ruta'], cfg.raiz)}")
    srv.bus.publicar("cerebro.nota", {"ruta": os.path.relpath(n["_ruta"], cfg.raiz)})
    return {"id": p["id"], "guardada": True}


def r_nota_borrar(srv, p, q, b):
    cfg, n = _nota(srv, p["id"])
    if n["fuente"] in ("indice", "handoff"):
        raise Respuesta(409, {"error": "el índice y el handoff no se olvidan: se editan"})
    rel = os.path.relpath(n["_ruta"], cfg.raiz)
    dest = cfg.r("papelera", time.strftime("%Y%m%d-%H%M%S"), rel)
    os.makedirs(os.path.dirname(dest), mode=0o700, exist_ok=True)
    os.rename(n["_ruta"], dest)
    anotar(cfg.r("registro", "servicio.log"), f"NOTA olvidada por el dueño (papelera 30 días): {rel}")
    srv.bus.publicar("cerebro.nota", {"ruta": rel, "olvidada": True})
    return {"id": p["id"], "papelera": os.path.relpath(dest, cfg.raiz), "vence_dias": 30}


def r_agentes(srv, p, q, b):
    eq = datos.equipo(_cfg(srv))
    return v.listar(eq["agentes"], q, ("nombre", "nombre_visible", "funcion"), ("estado", "rol"), ("nombre_visible", "estado"),
                    ("nombre_visible", False), contar=("estado", "rol"))


def r_permisos(srv, p, q, b):
    cfg = _cfg(srv)
    _agente(cfg, p["n"])
    return v.listar(datos.permisos_extra(cfg, p["n"]), q, ("permiso", "quien"), ("quien",), ("desde", "permiso"), ("desde", True))


def r_personas(srv, p, q, b):
    cfg = _cfg(srv)
    _agente(cfg, p["n"])
    return v.listar(datos.personas(cfg, p["n"]), q, ("nombre", "id"), (), ("nombre", "id"), ("nombre", False))


def r_papelera(srv, p, q, b):
    return datos.papelera(_cfg(srv))


def r_herramientas(srv, p, q, b):
    return datos.herramientas(_cfg(srv))


def r_cuentas(srv, p, q, b):
    return datos.cuentas(_cfg(srv))


def r_capacidades(srv, p, q, b):
    """Capacidades, fase C1 (solo lectura): las de fábrica más las que informa la isla en panel/capacidades.json."""
    from ..comun import capacidades
    items, isla = capacidades.lista(_cfg(srv))
    res = v.listar(items, q, ("nombre", "de", "puede_texto", "id"), ("tipo", "estado", "nivel", "grupo", "revisar", "instalada_por"), ("nombre", "tipo", "estado", "nivel"),
                   ("nombre", False), contar=("tipo", "estado", "nivel", "grupo", "revisar", "instalada_por"))
    res["items"] = [{k: x for k, x in c.items() if k != "puede_texto"} for c in res["items"]]
    res["isla"] = isla
    return res


def r_capacidad_programas(srv, p, q, b):
    """Capacidades por programa: un renglón por programa con lo que tiene (instalado) y lo que puede tener
    (del catálogo, disponible), las generales y "Para instalar". Solo lectura."""
    from ..comun import capacidades
    capacidades.conciliar(_cfg(srv))
    filas, isla, ctrl = capacidades.programas(_cfg(srv))
    res = v.listar(filas, q, ("buscar_texto",), ("grupo", "estado", "tipos", "extra", "origen", "puede_sumar", "revisar"), ("nombre", "estado"),
                   ("nombre", False), contar=("grupo", "estado", "tipos", "extra", "origen", "puede_sumar", "revisar"))
    res["items"] = [{k: x for k, x in f.items() if k != "buscar_texto"} for f in res["items"]]
    for f in res["items"]:
        f["partes"] = [{k: x for k, x in c.items() if k != "puede_texto"} for c in f["partes"]]
    res["isla"] = isla
    res["control_apps"] = ctrl
    return res


def _solicitar_asignaciones(cfg, cambios):
    """Fase C3: dar, quitar o "para todos", uno o varios juntos, en UNA solicitud (una sola tarjeta en la isla). No cambia
    nada hasta el sí verificado."""
    from ..comun import capacidades, verificacion
    try:
        res, _ = capacidades.calcular_cambios(cfg, cambios)
    except ValueError as ex:
        raise Respuesta(422, {"error": str(ex)})
    nombre = {a["nombre"]: a["identidad"]["nombre_visible"] for a in cfg.agentes}
    lineas = []
    for c, ag, antes, despues in res:
        if ag is None:
            lineas.append(f"{c['nombre']}: para todos")
        else:
            dio = despues == "todos" or ag in despues
            lineas.append(f"{'Dar' if dio else 'Quitar'} {c['nombre']} {'a' if dio else 'a'} {nombre.get(ag, ag)}")
    datos = {"cambios": [{"capacidad": c["id"], "agente": ag, "dar": (despues == "todos" or (ag in despues)) if ag else None,
                          "todos": ag is None} for c, ag, antes, despues in res]}
    titulo = f"Confirmar {len(res)} cambios" if len(res) > 1 else lineas[0]
    sol = verificacion.crear(cfg, "asignar", datos, titulo, lineas)
    raise Respuesta(202, {"solicitud": sol, "estado": "en_la_isla",
                          "cambios": [{"capacidad": c["id"], "agente": ag, "antes": antes, "despues": despues} for c, ag, antes, despues in res]})


def _ejecutar_asignar(cfg, datos, srv):
    """Solicitud "asignar" con el sí verificado: se validan otra vez sobre lo de ahora y se escriben juntos."""
    from ..comun import capacidades
    cfg = _cfg_de(cfg)
    res, final = capacidades.calcular_cambios(cfg, datos["cambios"])
    capacidades.guardar_elegidas(cfg, final)
    for c, ag, antes, despues in res:
        capacidades.auditar(cfg, c, ag, antes, despues, "isla-verificada")
    capacidades.escribir_asignadas(cfg)
    return {"cambios": len(res)}


def _ejecutar_aceptar(cfg, datos, srv):
    """Solicitud "aceptar" con el sí verificado: tiene que ser la misma skill que se vio (misma huella)."""
    from ..comun import capacidades
    cfg = _cfg_de(cfg)
    cap = next((x for x in capacidades.instaladas(cfg) if x["id"] == datos["capacidad"]), None)
    if cap is None:
        raise ErrorUso("esa skill ya no está instalada")
    if (cap.get("huella") or None) != (datos.get("huella_skill") or None):
        raise ErrorUso("la skill cambió después del sí: no se acepta")
    r = capacidades.aceptar(cfg, cap)
    _anotar_aceptada(cfg, cap)
    return r


def _cfg_de(cfg):
    return config.cargar(cfg.raiz)


def _anotar_aceptada(cfg, cap):
    os.makedirs(cfg.r("registro"), exist_ok=True)
    with open(cfg.r("registro", "capacidades-cambios.jsonl"), "a") as f:
        f.write(json.dumps({"t": time.time(), "capacidad": cap["id"], "agente": None, "antes": [], "despues": "aceptada",
                            "por": "dueño", "huella": cap.get("huella")}, ensure_ascii=False) + "\n")


NIVEL_TEXTO = {"nexos": "de NexOS", "fabricante": "del fabricante", "revisado": "revisada por NexOS", "sin_revisar": "sin revisar por NexOS",
               "persona": "tuya", "otro_programa": "de otro programa", "sistema": "viene con el sistema"}
ACCION_TITULO = {"instalar": "Instalar", "quitar": "Quitar", "prender": "Prender", "apagar": "Apagar", "actualizar": "Actualizar", "permiso": "Permiso"}


def r_capacidades_solicitud(srv, p, q, b):
    """Fase C3: instalar, quitar, prender o apagar (desde Agentes o desde la isla, la misma ruta). No cambia nada: queda
    una solicitud con su huella y "datos" (lo que firma); con el sí verificado, el núcleo deja la orden para el panel."""
    from ..comun import capacidades, verificacion
    cfg = _cfg(srv)
    if not verificacion.activa(cfg):
        raise Respuesta(409, {"error": "solo en NexOS: la app de escritorio no instala capacidades"})
    acc, ids, prog, pide = b["accion"], sorted(set(b["capacidades"])), b.get("programa"), b.get("pide") or "dueño"
    pi = capacidades.leer(cfg)
    if pi["estado"] != "ok":
        raise Respuesta(409, {"error": "sin datos de la isla: no se puede pedir nada ahora"})
    por = {c["id"]: c for c in pi["capacidades"] + pi.get("motores", [])}
    faltan = [i for i in ids if i not in por]
    if faltan:
        raise Respuesta(404, {"error": f"no está en lo que informa la isla: {', '.join(faltan)[:120]}"})
    caps = [por[i] for i in ids]
    agente_pide = pide not in ("dueño", "nexo")
    if any(c["tipo"] == "motor" for c in caps):
        # motores a pedido: solo la persona (nunca un agente ni Nexo), solo instalar, quitar o actualizar, y uno por vez
        if pide != "dueño":
            raise Respuesta(422, {"error": "un motor lo instala solo la persona"})
        if acc not in ("instalar", "quitar", "actualizar") or len(caps) != 1:
            raise Respuesta(422, {"error": "un motor se instala, se quita o se actualiza, de a uno"})
        if acc == "quitar":
            # el panel publica una conexión por cada motor instalado: lo que importa es si algún AGENTE piensa con él (su
            # motor o la conexión elegida); si nadie lo usa, se quita y su conexión se va con el motor
            from ..comun import apedido, conexiones
            usan = conexiones.agentes_con_motor(cfg, caps[0]["motor"], apedido.activo())
            if usan:
                nombre = {a["nombre"]: a["identidad"]["nombre_visible"] for a in cfg.agentes}
                raise Respuesta(422, {"error": f"{caps[0]['nombre']}: lo usa{'n' if len(usan) > 1 else ''} {', '.join(nombre.get(n, n) for n in usan)[:120]}"})
        b = {**b, "para": None}
    if acc == "permiso":
        return _solicitar_permiso(cfg, caps, b, pide)
    if agente_pide and pide not in cfg.nombres():
        raise Respuesta(422, {"error": "pide: dueño, nexo o el nombre de un agente"})
    no_of = capacidades.no_ofrecer(cfg)
    try:
        for c in caps:
            if acc == "actualizar":           # la versión nueva que informa la isla; la huella la cubre (en "versiones")
                if c["estado"] == "disponible":
                    raise ValueError(f"{c['nombre']} no está instalada")
                if not c.get("version_nueva"):
                    raise ValueError(f"{c['nombre']} no tiene una versión nueva")
                if agente_pide and c["nivel"] == "sin_revisar":
                    raise ValueError(f"{c['nombre']} no está revisada por NexOS: un agente no la puede pedir")
            elif acc == "instalar":
                if c["estado"] != "disponible":
                    raise ValueError(f"{c['nombre']} ya está instalada")
                if pide != "dueño" and c["id"] in no_of:     # "No ofrecer más": Nexo o un agente no la proponen otra vez
                    raise ValueError(f"{c['nombre']}: la persona pidió que no se la ofrezcan más")
                if agente_pide and c["nivel"] == "sin_revisar":
                    raise ValueError(f"{c['nombre']} no está revisada por NexOS: un agente no la puede pedir")
            else:
                if c["estado"] == "disponible":
                    raise ValueError(f"{c['nombre']} no está instalada")
                if acc in ("quitar", "apagar") and c.get("fija"):
                    raise ValueError(f"{c['nombre']} viene con NexOS: no se {'quita' if acc == 'quitar' else 'apaga'}")
                # se quita lo que instaló NexOS, o una skill propia (puesta a mano o creada por la persona; el panel la marca
                # por_fuera con se_quita). Una app o un conector por_fuera no: se quitan desde donde se instalaron.
                propia = c["tipo"] == "skill" and c.get("instalada_por") == "por_fuera"
                if acc == "quitar" and (c.get("instalada_por") != "nexos" and not propia or c.get("se_quita") is not True
                                        or c["nivel"] in ("sistema", "otro_programa")):
                    raise ValueError(f"{c['nombre']}: se quita desde donde la instalaste")
                if acc == "quitar" and prog and (c.get("programa") or c["id"]) != prog:
                    raise ValueError(f"{c['nombre']} no es parte de ese programa")
                if acc in ("prender", "apagar") and c["estado"] == ("prendida" if acc == "prender" else "apagada"):
                    raise ValueError(f"{c['nombre']} ya está {'prendida' if acc == 'prender' else 'apagada'}")
    except ValueError as ex:
        raise Respuesta(422, {"error": str(ex)})
    para = b.get("para")
    if para is not None and para != "todos":
        if not isinstance(para, list) or any(n not in cfg.nombres() for n in para):
            raise Respuesta(422, {"error": "para: \"todos\" o una lista de agentes"})
        para = sorted(set(para))
    if agente_pide and acc == "instalar" and para is None and any(c["tipo"] == "conector" for c in caps):
        para = sorted({cfg.coordinador, pide})           # I4: el conector nace para Nexo y para quien lo pidió (decisión 16)
    if acc == "actualizar":
        para = None                                        # actualizar no cambia a quién se le da
        datos = {"accion": acc, "capacidades": ids, "programa": prog, "versiones": {c["id"]: c["version_nueva"] for c in caps},
                 "desde": {c["id"]: c.get("version") for c in caps}, "para": None, "pide": pide}
    else:
        datos = {"accion": acc, "capacidades": ids, "programa": prog, "versiones": {c["id"]: c.get("version") for c in caps},
                 "para": para, "pide": pide}
    nombre = {a["nombre"]: a["identidad"]["nombre_visible"] for a in cfg.agentes}
    titulo = f"{ACCION_TITULO[acc]} {prog_nombre(caps, prog)}"
    de_a = lambda c: f"de {c.get('version') or 'la actual'} a {c['version_nueva']}"
    if acc == "actualizar" and len(caps) == 1:
        titulo = f"Actualizar {caps[0]['nombre']}: {de_a(caps[0])}"[:120]
    lineas = []
    for c in caps:
        if acc == "actualizar":
            lineas.append(f"{c['nombre']}: {de_a(c)}")
            continue
        lineas.append(f"{c['nombre']} ({c['tipo']}, {NIVEL_TEXTO.get(c['nivel'], c['nivel'])})" + (f": {c['puede'][0]}" if c.get("puede") else ""))
    if acc == "instalar":
        if all(c.get("descarga_mb") is not None and c.get("disco_mb") is not None for c in caps):
            lineas.append(f"Pesa {round(sum(c['descarga_mb'] for c in caps))} MB para bajar y {round(sum(c['disco_mb'] for c in caps))} MB en el disco")
        if agente_pide:
            lineas.append(f"Lo pide {nombre.get(pide, pide)}" + (f": {b['motivo'][:120]}" if b.get("motivo") else ""))
        usan = "todos los agentes" if para == "todos" else (", ".join(nombre.get(n, n) for n in para) if para else None)
        if any(c["tipo"] == "motor" for c in caps):
            usan = "los agentes que piensan con " + caps[0]["nombre"]
        if usan is None:
            usan = "solo Nexo (los conectores)" if any(c["tipo"] == "conector" for c in caps) else "todos los agentes"
            if any(c["tipo"] == "conector" for c in caps) and any(c["tipo"] != "conector" for c in caps):
                usan = "la app y la skill, todos; el conector, solo Nexo"
        lineas.append(f"Lo van a usar: {usan}")
    elif acc in ("quitar", "apagar"):
        if acc == "quitar" and any(c["tipo"] == "skill" and c.get("instalada_por") == "por_fuera" for c in caps):
            lineas.append("Queda guardada por si la querés de vuelta")
        for c in caps:
            p_ = capacidades.para_de(cfg, c)
            quien = "todos los agentes" if p_ == "todos" else (", ".join(nombre.get(n, n) for n in p_) or "nadie")
            lineas.append(f"{c['nombre']} la usan: {quien}")
    sol = verificacion.crear(cfg, acc, datos, titulo, lineas, pide={"dueño": "dueño (app)", "nexo": "Nexo (isla)"}.get(pide, pide))
    raise Respuesta(202, {"solicitud": sol, "estado": "en_la_isla"})


NIVEL_PERMISO = {"importante": "pregunta lo importante", "siempre": "pregunta siempre", "apagada": "apagada"}


def _solicitar_permiso(cfg, caps, b, pide):
    """El permiso de UNA herramienta de un conector (importante, siempre o apagada). Solo el dueño; con el sí, la orden
    para el panel, que la hace cumplir (con "apagada" no la ofrece a ningún motor y rechaza la llamada)."""
    from ..comun import verificacion
    if pide != "dueño":
        raise Respuesta(422, {"error": "el permiso de una herramienta lo cambia solo el dueño"})
    if len(caps) != 1 or not b.get("herramienta") or not b.get("nivel"):
        raise Respuesta(422, {"error": "permiso: un conector, \"herramienta\" y \"nivel\""})
    c = caps[0]
    if c["tipo"] != "conector" or c["estado"] == "disponible":
        raise Respuesta(422, {"error": f"{c['nombre']}: el permiso por herramienta es de un conector instalado"})
    h = next((x for x in (c.get("herramientas") or []) if x["nombre"] == b["herramienta"]), None)
    if not h:
        raise Respuesta(422, {"error": f"{c['nombre']} no tiene la herramienta {b['herramienta'][:60]}"})
    actual = h.get("nivel") or "importante"
    if actual == b["nivel"]:
        raise Respuesta(422, {"error": f"{h['nombre']} ya está así"})
    datos = {"accion": "permiso", "capacidades": [c["id"]], "herramienta": h["nombre"], "nivel": b["nivel"], "desde": actual, "pide": "dueño"}
    que = (h.get("que") or "").rstrip(".")
    if b["nivel"] == "apagada":
        lineas = [f"Ningún agente va a poder usarla" + (f": {que[0].lower() + que[1:]}" if que else ""), "La podés volver a prender cuando quieras"]
    elif b["nivel"] == "siempre":
        lineas = ["Cada vez que un agente la quiera usar, te pregunta antes"] + ([f"Sirve para: {que}"] if que else [])
    else:
        lineas = ["Pregunta antes solo si es algo importante, como viene de fábrica"] + ([f"Sirve para: {que}"] if que else [])
    sol = verificacion.crear(cfg, "permiso", datos, f"{c['nombre']}: «{h['nombre']}» {NIVEL_PERMISO[b['nivel']]}"[:120], lineas, pide="dueño (app)")
    raise Respuesta(202, {"solicitud": sol, "estado": "en_la_isla"})


def prog_nombre(caps, prog):
    app = next((c for c in caps if c["tipo"] == "app"), None)
    if prog and app:
        return app["nombre"]
    return caps[0]["nombre"] if len(caps) == 1 else f"{caps[0]['nombre']} y {len(caps) - 1} más"


def _orden_para_el_panel(cfg, datos, srv):
    """Con el sí verificado: la orden para el panel. La solicitud sigue "en_curso" hasta que el panel avise que terminó."""
    from ..comun import capacidades, verificacion
    sid, h = verificacion.ACTUAL.id, verificacion.ACTUAL.huella
    capacidades.escribir_orden(cfg, sid, datos, h)
    return {"_estado": "en_curso"}


def r_capacidades_asignaciones(srv, p, q, b):
    """Fase C3: varios cambios de Capacidades juntos ("Aplicar 3 cambios"), en una sola solicitud."""
    from ..comun import verificacion
    cfg = _cfg(srv)
    if not verificacion.activa(cfg):
        raise Respuesta(409, {"error": "solo en NexOS: en la app de escritorio cada cambio va por PUT /v1/capacidades/{id}/agentes"})
    cambios = b.get("cambios") or []
    if not 1 <= len(cambios) <= 50:
        raise Respuesta(422, {"error": "de 1 a 50 cambios"})
    return _solicitar_asignaciones(cfg, cambios)


def r_capacidad_aceptar(srv, p, q, b):
    """Fase I1: el dueño acepta una skill de afuera (o la que cambió). En NexOS, con el sí de la isla verificado; los
    agentes no tienen ninguna vía. Desde ahí la usan según la regla de fábrica."""
    from ..comun import capacidades, verificacion
    cfg = _cfg(srv)
    cap = _cap_instalada(cfg, p["cap"])
    if verificacion.activa(cfg):
        if not capacidades.revisar(cfg, cap):
            raise Respuesta(422, {"error": "no hay nada que aceptar"})
        if capacidades.revisar(cfg, cap) == "sin_huella":
            raise Respuesta(422, {"error": "no tiene huella (pesa más de 5 MB o no se pudo leer): no se puede aceptar para siempre"})
        sol = verificacion.crear(cfg, "aceptar", {"capacidad": cap["id"], "huella_skill": cap.get("huella")},
                                 f"Aceptar la skill {cap['nombre']}", [f"{cap['nombre']}: no vino de NexOS; desde su próximo turno la usan todos"])
        raise Respuesta(202, {"solicitud": sol, "estado": "en_la_isla"})
    try:
        r = capacidades.aceptar(cfg, cap)
    except ValueError as ex:
        raise Respuesta(422, {"error": str(ex)})
    _anotar_aceptada(cfg, cap)
    return r


# ---------------- historial de conversaciones (sección Conversaciones de la app) ----------------
def r_conversaciones(srv, p, q, b):
    """Todo pedido, de todos los agentes y canales, con su estado. Solo lectura. La lista lleva el pedido corto."""
    from ..comun import historial
    q = dict(q)
    filas = _por_fecha(historial.conversaciones(_cfg(srv)), q, "cuando")          # fecha: hoy, 7 o 30 días, como Actividad
    res = v.listar(filas, q, ("pedido", "respuesta", "nombre_visible"), ("agente", "canal", "estado", "dia"), ("cuando", "agente", "estado"),
                   ("cuando", True), contar=("agente", "canal", "estado"))
    res["items"] = [{k: x for k, x in f.items() if k not in ("pedido", "respuesta", "pasos", "historia")} for f in res["items"]]
    return res


def r_conversacion(srv, p, q, b):
    from ..comun import historial
    f = historial.una(_cfg(srv), p["conv"])
    if not f:
        raise Respuesta(404, {"error": "no existe esa conversación"})
    return f


# ---------------- lo que Nexo sabe del equipo (conciencia de la máquina; ficha del coordinador) ----------------
def _iso_t(t):
    import datetime
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).isoformat(timespec="seconds")


def r_maquina(srv, p, q, b):
    """La bitácora del vigía (solo lectura): filtros tema, grav y dia; buscador sobre "que"; la más nueva primero."""
    from ..comun import maquina
    q = dict(q)
    dia = q.get("dia")
    if dia is not None and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", dia):
        raise Respuesta(422, {"error": "dia: AAAA-MM-DD"})
    filas = [{**e, "cuando": _iso_t(e["t"])} for e in maquina.eventos(_cfg(srv), dia)]
    return v.listar(filas, q, ("que",), ("tema", "grav", "dia", "tipo"), ("cuando", "tema", "grav"), ("cuando", True), contar=("tema", "grav"))


def r_maquina_ajustes(srv, p, q, b):
    from ..comun import maquina, verificacion
    cfg = _cfg(srv)
    return {"activo": maquina.activo(cfg), "nombres_archivos": maquina.nombres_archivos(cfg), "al_motor": maquina.al_motor(cfg), "ocupa_mb": round(maquina.ocupa_bytes(cfg) / 1048576, 1), "dias": len({d for d, _ in maquina.dias(cfg)}),
            "pendientes": maquina.pendientes(cfg), "en_nexos": verificacion.activa(cfg)}


def _solo_nexos_maquina(cfg):
    from ..comun import verificacion
    if not verificacion.activa(cfg):
        raise Respuesta(409, {"error": "solo en NexOS: la app de escritorio no mira el equipo"})


def r_maquina_ajustes_put(srv, p, q, b):
    """"Nexo mira el equipo": prenderlo o apagarlo solo con el sí de la isla (un agente con la llave no puede apagarlo)."""
    from ..comun import maquina, verificacion
    cfg = _cfg(srv)
    _solo_nexos_maquina(cfg)
    if ("activo" in b) == ("nombres_archivos" in b):
        raise Respuesta(422, {"error": "un cambio por vez: activo o nombres_archivos"})
    if "nombres_archivos" in b:     # auditoría final, M1: si al motor de la nube le llegan los nombres de los archivos
        if b["nombres_archivos"] == maquina.nombres_archivos(cfg):
            return {"nombres_archivos": b["nombres_archivos"], "sin_cambios": True}
        si = b["nombres_archivos"]
        sol = verificacion.crear(cfg, "vigia", {"nombres_archivos": si},
                                 "Nexo ve los nombres de tus archivos" if si else "Nexo deja de ver los nombres de tus archivos",
                                 ["Al motor de la nube le llegan los nombres de lo que bajas y guardas" if si
                                  else "Al motor le llega solo cuántos archivos llegaron, sin sus nombres"])
        raise Respuesta(202, {"solicitud": sol, "estado": "en_la_isla"})
    if b["activo"] == maquina.activo(cfg):
        return {"activo": b["activo"], "sin_cambios": True}
    titulo = "Nexo mira el equipo" if b["activo"] else "Nexo deja de mirar el equipo"
    detalle = (["Anota qué apps usas, qué se instala, los errores, la red, los USB y las descargas, en este equipo", "No sale del equipo"]
               if b["activo"] else ["Deja de anotar lo que pasa en el equipo", "Lo que ya anotó queda hasta que lo borres"])
    sol = verificacion.crear(cfg, "vigia", {"activo": b["activo"]}, titulo, detalle)
    raise Respuesta(202, {"solicitud": sol, "estado": "en_la_isla"})


def r_maquina_borrar(srv, p, q, b):
    """"Borrar lo anotado" (todo o un día): con el sí de la isla, el núcleo deja el pedido y el vigía borra."""
    from ..comun import maquina, verificacion
    cfg = _cfg(srv)
    _solo_nexos_maquina(cfg)
    que = b["borrar"]
    if que != "todo" and que not in {d for d, _ in maquina.dias(cfg)}:
        raise Respuesta(422, {"error": "no hay nada anotado ese día"})
    sol = verificacion.crear(cfg, "vigia_borrar", {"borrar": que}, "Borrar lo que Nexo anotó del equipo" if que == "todo" else f"Borrar lo anotado el {que}",
                             ["No se puede deshacer", "Nexo deja de recordarlo, también lo que te contestó con eso",
                              "Los diarios del cerebro quedan: se borran aparte",
                              "Lo que ya te contestó un motor de la nube queda en la conversación de ese motor"])
    raise Respuesta(202, {"solicitud": sol, "estado": "en_la_isla"})


def _ejecutar_tarea(cfg, datos, srv):
    """Con el sí verificado: crear, reanudar o reasignar una tarea programada."""
    from ..mac import tareas
    if datos["accion"] == "crear":
        tid = tareas.crear(cfg, datos["agente"], datos["cron"], datos["texto"], datos.get("hasta"))
    else:
        t = next((x for x in datos_mod.tareas(cfg) if x["id"] == datos["tarea"]), None)
        if not t:
            raise ErrorUso("esa tarea ya no existe")
        d = tareas.leer(cfg)
        tid = t["_clave"]
        if datos["accion"] == "reanudar":
            d[tid].pop("parada", None)
        else:
            d[tid]["agente"] = datos["agente"]
        tareas.guardar(cfg, d)
    if srv is not None:
        srv.bus.publicar("tarea.cambio", {"id": datos.get("tarea") or tid, "existe": True})
    return {"tarea": datos.get("tarea") or tid, "accion": datos["accion"]}


def _no_ofrecer_mas(cfg, datos, sid):
    """"No ofrecer más" en la tarjeta de una propuesta de instalar (de Nexo o de un agente, antes de un pedido)."""
    from ..comun import capacidades
    if datos.get("pide") != "dueño":
        capacidades.no_ofrecer_mas(cfg, datos["capacidades"], sid)


def r_capacidad_ofrecer(srv, p, q, b):
    """Deshace "No ofrecer más": Nexo la puede volver a proponer (igual pide el sí de la isla para instalar)."""
    from ..comun import capacidades
    if not capacidades.volver_a_ofrecer(_cfg(srv), p["cap"]):
        raise Respuesta(404, {"error": "esa capacidad no estaba en \"No ofrecer más\""})
    return {"id": p["cap"], "no_ofrecer": False}


def _ejecutar_vigia(cfg, datos, ctx):
    from ..comun import maquina
    if "nombres_archivos" in datos:
        maquina.poner_nombres_archivos(cfg, datos["nombres_archivos"])
        return {"nombres_archivos": bool(datos["nombres_archivos"])}
    maquina.poner_activo(cfg, datos["activo"])
    return {"activo": bool(datos["activo"])}


def _ejecutar_vigia_borrar(cfg, datos, ctx):
    from ..comun import maquina
    r = maquina.pedir_borrar(cfg, datos["borrar"])
    r["turnos"] = maquina.borrar_contestado(cfg, datos["borrar"])     # A2: también lo que Nexo contestó con eso
    return r


# ---------------- fase C3: las solicitudes (verificación por retorno con la isla) ----------------
def r_solicitudes(srv, p, q, b):
    from ..comun import verificacion
    return v.listar(verificacion.listar(_cfg(srv)), q, ("titulo",), ("estado", "tipo"), ("creada",), ("creada", True), contar=("estado",))


def r_solicitud(srv, p, q, b):
    from ..comun import verificacion
    s = verificacion.obtener(_cfg(srv), p["sol"])
    if not s:
        raise Respuesta(404, {"error": "no existe esa solicitud"})
    return verificacion.publica(s)


def r_solicitud_aviso(srv, p, q, b):
    """El panel avisa "hay respuesta" (con la llave). El aviso NO aprueba: el núcleo pregunta por el socket del panel,
    comprueba quién está del otro lado y solo con el sí ejecuta."""
    from ..comun import verificacion
    try:
        return verificacion.resolver(_cfg(srv), p["sol"], ctx=srv)
    except KeyError:
        raise Respuesta(404, {"error": "no existe esa solicitud"})


def r_solicitud_cancelar_cambio(srv, p, q, b):
    """M4: cancelar un cambio trabado (una orden del panel en cola o en curso). Arma una solicitud "cancelar" con datos
    {"orden": id}; con el sí de la isla, el panel para la unidad él mismo (el núcleo no ejecuta nada)."""
    from ..comun import verificacion
    cfg = _cfg(srv)
    s = verificacion.obtener(cfg, p["sol"])
    if not s:
        raise Respuesta(404, {"error": "no existe esa solicitud"})
    if s["estado"] not in ("en_curso", "aplicando"):
        raise Respuesta(422, {"error": "ese cambio no está en curso"})
    sol = verificacion.crear(cfg, "cancelar", {"orden": s["id"]}, f"Cancelar: {s['titulo']}"[:120], ["Se detiene lo que está haciendo el sistema"])
    raise Respuesta(202, {"solicitud": sol, "estado": "en_la_isla"})


def r_solicitud_descartar(srv, p, q, b):
    from ..comun import verificacion
    try:
        return verificacion.descartar(_cfg(srv), p["sol"])
    except KeyError:
        raise Respuesta(404, {"error": "no existe esa solicitud"})


def _registrar_verificacion():
    from ..comun import verificacion
    verificacion.ejecutor("plan")(_ejecutar_plan)
    verificacion.ejecutor("asignar")(_ejecutar_asignar)
    verificacion.ejecutor("aceptar")(_ejecutar_aceptar)
    verificacion.ejecutor("deshacer")(_ejecutar_deshacer)
    for t in ("instalar", "quitar", "prender", "apagar", "actualizar", "permiso"):
        verificacion.ejecutor(t)(_orden_para_el_panel)
    verificacion.al_no_ofrecer("instalar")(_no_ofrecer_mas)
    verificacion.ejecutor("aprobacion")(_ejecutar_aprobacion)
    verificacion.ejecutor("sesion")(_ejecutar_sesion)
    verificacion.ejecutor("tarea")(_ejecutar_tarea)
    verificacion.ejecutor("vigia")(_ejecutar_vigia)
    verificacion.ejecutor("vigia_borrar")(_ejecutar_vigia_borrar)
    verificacion.descartador("plan")(lambda cfg, datos: _descartar_propuesta(cfg, datos.get("propuesta_sha")))


def r_capacidades_refrescar(srv, p, q, b):
    """Fase I1: al abrir la sección, la app le pide al panel que vuelva a mirar el sistema (a lo sumo una vez por minuto)."""
    from ..comun import capacidades
    return {"pedido": capacidades.pedir_refrescar(_cfg(srv))}


def r_capacidad_instalar(srv, p, q, b):
    """"Instalar" en la app: el núcleo no instala. Deja el pedido para que el panel abra su tarjeta, que sigue pidiendo el
    sí del dueño en la isla. Solo el dueño (esta API pide su llave)."""
    from ..comun import capacidades, verificacion
    cfg = _cfg(srv)
    if verificacion.activa(cfg):       # fase C3: una sola puerta, la solicitud (la misma tarjeta, con el sí verificado)
        return r_capacidades_solicitud(srv, p, q, {"accion": "instalar", "capacidades": [p["cap"]], "pide": "dueño"})
    pi = capacidades.leer(cfg)
    cap = next((x for x in pi["capacidades"] if x["id"] == p["cap"]), None) if pi["estado"] == "ok" else None
    if cap is None:
        raise Respuesta(404, {"error": "esa capacidad no está en el catálogo de la isla (o la isla no está al día)"})
    try:
        r = capacidades.pedir_instalar(cfg, cap)
    except ValueError as ex:
        raise Respuesta(422, {"error": str(ex)})
    raise Respuesta(202, {**r, "estado": "en_la_isla"})


def _cap_instalada(cfg, cid):
    from ..comun import capacidades
    cap = next((x for x in capacidades.instaladas(cfg) if x["id"] == cid), None)
    if cap is None:
        raise Respuesta(404, {"error": "esa capacidad no está instalada en la isla (o la isla no está al día)"})
    return cap


def r_capacidad_agentes(srv, p, q, b):
    """Capacidades C4: los agentes y si cada uno la tiene (para "Dar a..."). Solo lectura."""
    from ..comun import capacidades
    cfg = _cfg(srv)
    cap = _cap_instalada(cfg, p["cap"])
    filas = [{"nombre": a["nombre"], "nombre_visible": a["identidad"]["nombre_visible"][:200], "rol": datos.ROL_APP[a["rol"]],
              "tiene": "si" if capacidades.tiene(cfg, cap, a["nombre"]) else "no"} for a in cfg.agentes]
    res = v.listar(filas, q, ("nombre", "nombre_visible"), ("tiene", "rol"), ("nombre_visible", "tiene"), ("nombre_visible", False),
                   contar=("tiene",))
    res["capacidad"] = {"id": cap["id"], "nombre": cap["nombre"], "tipo": cap["tipo"], "estado": cap["estado"], "fija": cap["fija"],
                        "para": capacidades.para_de(cfg, cap)}
    return res


def r_agente_capacidades(srv, p, q, b):
    """Capacidades C2: las de la isla para la ficha de un agente, con `tiene`. Solo lectura (cambiar va por PUT)."""
    from ..comun import capacidades
    cfg = _cfg(srv)
    cfg.agente(p["n"])
    _, isla = capacidades.lista(cfg)
    filas = []
    for c in capacidades.instaladas(cfg):
        filas.append({"id": c["id"], "tipo": c["tipo"], "nombre": c["nombre"], "nivel": c["nivel"], "de": c["de"], "puede": c["puede"],
                      "estado": c["estado"], "fija": c["fija"], "tiene": "si" if capacidades.tiene(cfg, c, p["n"]) else "no",
                      "puede_texto": ". ".join(c["puede"]), "revisar": capacidades.revisar(cfg, c)})
    res = v.listar(filas, q, ("nombre", "de", "puede_texto", "id"), ("tipo", "tiene", "estado"), ("nombre", "tipo", "tiene"),
                   ("nombre", False), contar=("tipo", "tiene"))
    res["items"] = [{k: x for k, x in c.items() if k != "puede_texto"} for c in res["items"]]
    res["isla"] = isla
    return res


def r_capacidad_dar(srv, p, q, b):
    """Capacidades C2/C4: dar o quitar a un agente, o "para todos". Solo el dueño (esta API pide su llave): arma un plan que
    él aprueba; queda en la auditoría. Los agentes no tienen ninguna vía para esto (el MCP solo lee)."""
    from ..comun import capacidades, verificacion
    cfg = _cfg(srv)
    cap = _cap_instalada(cfg, p["cap"])
    todos = bool(b.get("todos"))
    if not todos and (b.get("agente") is None or b.get("dar") is None):
        raise Respuesta(422, {"error": "falta agente y dar (true o false), o todos: true"})
    if verificacion.activa(cfg):
        return _solicitar_asignaciones(cfg, [{"capacidad": cap["id"], "agente": b.get("agente"), "dar": b.get("dar"), "todos": todos}])
    try:
        antes, despues = capacidades.cambiar_en_datos(copy.deepcopy(cfg.d), cfg, cap, b.get("agente"), b.get("dar"), todos)
    except ValueError as ex:
        raise Respuesta(422, {"error": str(ex)})
    pid = _nueva_propuesta(cfg, "capacidades-asignar", b.get("agente"), {"id": cap["id"], "agente": b.get("agente"), "dar": b.get("dar"), "todos": todos})
    plan = _armar_plan(srv, pid)
    cfg = _cfg(srv)
    capacidades.auditar(cfg, cap, b.get("agente"), antes, despues, plan["huella"])
    capacidades.escribir_asignadas(cfg)
    srv.bus.publicar("plan.avance", {"fase": "propuesto", "huella": plan["huella"], "tipo": "capacidades-asignar", "agente": b.get("agente")})
    raise Respuesta(202, {"propuesta": pid, "plan": plan, "antes": antes, "despues": despues})


def r_conexiones(srv, p, q, b):
    """Ecosistema isla y app, fase 2: las conexiones "de este equipo" que informa el panel de la isla. Solo lectura."""
    return v.listar(datos.conexiones_lista(_cfg(srv)), q, ("etiqueta", "modelo", "motor"), ("origen", "estado", "motor"),
                    ("etiqueta", "estado", "origen"), ("etiqueta", False), contar=("origen", "estado"))


def r_cuenta_sumar(srv, p, q, b):
    _propuesta_y_plan(srv, "cuenta-sumar", None, b)


def r_cuenta_quitar(srv, p, q, b):
    cfg = _cfg(srv)
    if not any(c["id"] == p["id"] for c in cfg.cuentas):
        raise Respuesta(404, {"error": "no existe esa cuenta"})
    from ..comun import cuentas
    cuentas.marcar_para_borrar(cfg, p["id"])  # E19: el latido borra su entrada del llavero cuando el plan quita la cuenta
    _propuesta_y_plan(srv, "cuenta-quitar", None, {"id": p["id"]})


def r_cupo(srv, p, q, b):
    cfg = _cfg(srv)
    if not any(c["id"] == p["id"] for c in cfg.cuentas):
        raise Respuesta(404, {"error": "no existe esa cuenta"})
    from ..comun import cuentas
    c = next(x for x in cuentas.estado(cfg) if x["id"] == p["id"])  # fase 8b: el medidor
    return {"id": c["id"], **datos.cupo_publico(c["cupo"]), "umbral": _umbral(cfg), "automatico": (cfg.d.get("cupo") or {}).get("automatico", True) is not False}


def _umbral(cfg):
    from ..comun import cupo
    return cupo.umbral(cfg)


def r_cupo_umbral(srv, p, q, b):
    """Fase 8b: cambiar el umbral o apagar el cambio automático es un cambio de configuración: propuesta y plan."""
    if b.get("umbral") is None and b.get("automatico") is None:
        raise Respuesta(422, {"error": "lleva umbral, automatico o los dos"})
    _propuesta_y_plan(srv, "cupo-umbral", None, {k: b[k] for k in ("umbral", "automatico") if b.get(k) is not None})


def r_equipo_exportar(srv, p, q, b):
    """Fase 9: el paquete del equipo, sin credenciales (y sin memoria salvo que el dueño la marque). Queda en <raíz>/exportados/."""
    from ..comun import paquete_equipo
    try:
        r = paquete_equipo.exportar(_cfg(srv), _cfg(srv).r("exportados"), memoria=bool(b.get("memoria")))
    except paquete_equipo.PaqueteInvalido as ex:
        raise Respuesta(422, {"error": str(ex)})
    return r


def r_equipo_importar(srv, p, q, b):
    """Fase 9: propone el equipo de un paquete. No cambia nada: arma la propuesta y el plan, y muestra los permisos de cada
    agente para que el dueño los vea antes de aprobar."""
    from ..comun import paquete_equipo
    ruta = b["ruta"]
    if not ruta.endswith(paquete_equipo.EXT) or not os.path.isfile(ruta):
        raise Respuesta(422, {"error": f"elige un archivo {paquete_equipo.EXT}"})
    try:
        paq = paquete_equipo.leer(ruta)
        paquete_equipo.config_para(paq, _cfg(srv).raiz)
    except paquete_equipo.PaqueteInvalido as ex:
        raise Respuesta(422, {"error": str(ex)})
    try:
        _propuesta_y_plan(srv, "importar", None, {"ruta": os.path.abspath(ruta), "huella": paq["huella"]})
    except Respuesta as r:
        r.cuerpo.update(huella=paq["huella"], permisos=paquete_equipo.resumen_permisos(paq["config"]),
                        memoria=len(paq["memoria"]), empresa=paq["manifiesto"].get("empresa"))
        raise


def r_cuenta_cambiar(srv, p, q, b):
    """Fase 8b: Renombrar (etiqueta) y Hacer principal. Propuesta y plan, como el resto de los cambios."""
    cfg = _cfg(srv)
    if not any(c["id"] == p["id"] for c in cfg.cuentas):
        raise Respuesta(404, {"error": "no existe esa cuenta"})
    if b.get("etiqueta") is None and not b.get("principal"):
        raise Respuesta(422, {"error": "lleva etiqueta, principal: true o los dos"})
    _propuesta_y_plan(srv, "cuenta-cambiar", None, {"id": p["id"], **{k: b[k] for k in ("etiqueta", "principal") if b.get(k) is not None}})


def r_agente_cuenta(srv, p, q, b):
    """Fase 8b: con qué cuenta corre el agente ahora, su orden y si quedó Sin cupo."""
    from ..comun import cuentas, cambio_cuenta
    cfg = _cfg(srv)
    if p["n"] not in cfg.nombres():
        raise Respuesta(404, {"error": "no existe ese agente"})
    cuenta, modelo = cuentas.activa(cfg, p["n"])
    act = cuentas.leer_activas(cfg).get(p["n"]) or {}
    sc = cambio_cuenta._leer(cambio_cuenta._sin_cupo_ruta(cfg)).get(p["n"])
    return {"agente": p["n"], "cuenta": cuenta, "modelo": modelo, "motor": motores.nombre_de(cfg, p["n"]),
            "principal": cuentas.es_principal(cfg, p["n"]),
            "orden": [{"cuenta": c, "modelo": m} for c, m in cuentas.orden(cfg, p["n"])],
            "desde": iso(act["desde"]) if act.get("desde") and act.get("cuenta") == cuenta else None,
            "motivo": act.get("motivo") if act.get("cuenta") == cuenta else None,
            "vuelve": iso(act["vuelve"]) if act.get("vuelve") and act.get("cuenta") == cuenta else None,
            "sin_cupo": bool(sc), "sin_cupo_vuelve": iso(sc["vuelve"]) if sc and sc.get("vuelve") else None}


def r_credencial(srv, p, q, b):
    """Guarda una llave o un token. Nunca la devuelve: solo la huella corta. Quién: un agente (su llave del modelo o su bot)
    o una cuenta de cuentas[] (la clave de esa cuenta)."""
    from ..mac import credenciales
    cfg = _cfg(srv)
    clase = "bot" if b["tipo"] == "bot-telegram" else "modelo"
    quien = b["cuenta"]
    if quien == "principal" and b["tipo"] == "clave-anthropic" and not any(c["id"] == quien for c in cfg.cuentas):
        # fase 5: la clave del paso 5 del asistente, antes de que exista la cuenta (el plan del equipo la suma a cuentas[])
        from ..comun import asistente
        if asistente.leer(cfg)["hecho"]:
            raise Respuesta(404, {"error": "no existe esa cuenta"})
        c2 = copy.copy(cfg)
        c2.cuentas = list(cfg.cuentas) + [{"id": "principal", "tipo": "clave-anthropic", "etiqueta": "Clave"}]
        try:
            h = credenciales.guardar_de_cuenta(c2, quien, b["valor"])
        except ErrorUso as ex:
            raise Respuesta(422, {"error": str(ex)})
        asistente.poner_clave(cfg)
        raise Respuesta(201, {"guardada": True, "huella": h})
    if quien not in cfg.nombres() and not any(c["id"] == quien for c in cfg.cuentas) and quien != "avisos":
        raise Respuesta(404, {"error": "no existe ese agente ni esa cuenta"})
    try:
        if quien in cfg.nombres() or quien == "avisos":
            h = credenciales.guardar(cfg, quien, clase, b["valor"])
        else:
            h = credenciales.guardar_de_cuenta(cfg, quien, b["valor"])
    except ErrorUso as ex:
        raise Respuesta(422, {"error": str(ex)})
    raise Respuesta(201, {"guardada": True, "huella": h})


def r_prueba_decir(srv, p, q, b):
    """Solo en modo de prueba (servicio_de_prueba.py): un mensaje a2a desde afuera, por el mismo `decir` del kit."""
    from ..mac import decir
    cfg = _cfg(srv)
    _agente(cfg, b["para"])
    estado, ident = decir.decir(cfg, b["para"], b["texto"], b.get("de") or "dueno", espera_s=30)
    return {"estado": estado, "id": ident}


# (método, patrón, función, esquema del cuerpo, obligatorios). Las rutas con {x} toman [a-zA-Z0-9-]{1,40}.
TABLA = [
    ("GET", "/v1/estado", r_estado, None, ()),
    ("GET", "/v1/motores", r_motores, None, ()),
    ("POST", "/v1/motores/{m}/instalar", r_motor_instalar, {"version": v.texto(20, 5, r"\d+\.\d+\.\d+")}, ()),
    ("GET", "/v1/motores/{m}/instalar", r_motor_instalacion, None, ()),
    ("POST", "/v1/motores/{m}/sesion", r_motor_sesion, {"cuenta": v.opcional(v.texto(31, 1, v.ID_LIBRE))}, ()),
    ("GET", "/v1/motores/{m}/sesion", r_motor_sesion_estado, None, ()),
    ("POST", "/v1/motores/{m}/sesion/codigo", r_motor_codigo, CODIGO, ("codigo",)),
    ("GET", "/v1/asistente", r_asistente, None, ()),
    ("PUT", "/v1/asistente", r_asistente_put, ASISTENTE, ()),
    ("POST", "/v1/asistente/equipo", r_asistente_equipo, {}, ()),
    ("POST", "/v1/asistente/probar", r_asistente_probar, {}, ()),
    ("GET", "/v1/plantillas", r_plantillas, None, ()),
    ("GET", "/v1/plantillas/{id}", r_plantilla, None, ()),
    ("GET", "/v1/equipo", r_equipo, None, ()),
    ("POST", "/v1/equipo/exportar", r_equipo_exportar, EXPORTAR, ()),
    ("POST", "/v1/equipo/importar", r_equipo_importar, IMPORTAR, ("ruta",)),
    ("GET", "/v1/agentes", r_agentes, None, ()),
    ("POST", "/v1/agentes", r_crear, CREAR, ("nombre", "rol")),
    ("GET", "/v1/agentes/{n}/permisos", r_permisos, None, ()),
    ("GET", "/v1/agentes/{n}/personas", r_personas, None, ()),
    ("GET", "/v1/papelera", r_papelera, None, ()),
    ("GET", "/v1/agentes/{n}/ficha", r_ficha, None, ()),
    ("GET", "/v1/agentes/{n}/borrador", r_borrador, None, ()),   # pedido 8: el borrador de un agente (MCP), para "Ajustar"
    ("PUT", "/v1/agentes/{n}/ficha", r_ficha_put, FICHA, ()),
    ("POST", "/v1/agentes/{n}/accion", r_accion, ACCION, ("accion",)),
    ("GET", "/v1/plan", r_plan, None, ()),
    ("POST", "/v1/plan", r_plan_post, PLAN, ("propuesta",)),
    ("POST", "/v1/plan/aprobar", r_aprobar, APROBAR, ("huella",)),
    ("POST", "/v1/plan/aplicar", r_aplicar, {}, ()),
    ("POST", "/v1/plan/deshacer", r_deshacer, {"todo": v.opcional(v.booleano()), "forzar": v.opcional(v.booleano())}, ()),
    ("GET", "/v1/aprobaciones", r_aprobaciones, None, ()),
    ("POST", "/v1/aprobaciones/{id}", r_aprobacion, DECIDIR, ("decision",)),
    ("GET", "/v1/memoria/papelera", r_papelera_notas, None, ()),
    ("POST", "/v1/memoria/papelera/{id}/recuperar", r_papelera_recuperar, {}, ()),
    ("GET", "/v1/memoria/significado", r_significado, None, ()),
    ("POST", "/v1/memoria/significado", r_significado_post, SIGNIFICADO, ("activar",)),
    ("GET", "/v1/ajustes", r_ajustes, None, ()),
    ("PUT", "/v1/ajustes", r_ajustes_put, AJUSTES, ()),
    ("GET", "/v1/tareas", r_tareas, None, ()),
    ("POST", "/v1/tareas", r_tarea_crear, TAREA, ("agente", "cron", "texto")),
    ("POST", "/v1/tareas/{id}", r_tarea, TAREA_ACCION, ("accion",)),
    ("GET", "/v1/actividad", r_actividad, None, ()),
    ("GET", "/v1/memoria/notas", r_notas, None, ()),
    ("GET", "/v1/memoria/notas/{id}", r_nota, None, ()),
    ("PUT", "/v1/memoria/notas/{id}", r_nota_put, NOTA, ("texto",)),
    ("DELETE", "/v1/memoria/notas/{id}", r_nota_borrar, None, ()),
    ("GET", "/v1/herramientas", r_herramientas, None, ()),
    ("GET", "/v1/cuentas", r_cuentas, None, ()),
    ("GET", "/v1/conexiones", r_conexiones, None, ()),
    ("POST", "/v1/conexiones/{id}/sesion", r_conexion_sesion, {}, ()),
    ("GET", "/v1/conexiones/{id}/sesion", r_conexion_sesion_estado, None, ()),
    ("POST", "/v1/conexiones/{id}/sesion/codigo", r_conexion_sesion_codigo, {"codigo": v.texto(512, 1)}, ("codigo",)),
    ("DELETE", "/v1/conexiones/{id}/sesion", r_conexion_sesion_cancelar, None, ()),
    ("GET", "/v1/capacidades", r_capacidades, None, ()),
    ("GET", "/v1/capacidades/programas", r_capacidad_programas, None, ()),
    ("POST", "/v1/capacidades/{cap}/instalar", r_capacidad_instalar, {}, ()),
    ("POST", "/v1/capacidades/{cap}/aceptar", r_capacidad_aceptar, {}, ()),
    ("POST", "/v1/capacidades/refrescar", r_capacidades_refrescar, {}, ()),
    ("POST", "/v1/capacidades/{cap}/ofrecer", r_capacidad_ofrecer, {}, ()),
    ("POST", "/v1/capacidades/solicitudes", r_capacidades_solicitud, SOLICITUD_CAPACIDAD, ("accion", "capacidades")),
    ("PUT", "/v1/capacidades/asignaciones", r_capacidades_asignaciones, {"cambios": v.lista(v.objeto(CAMBIO_CAPACIDAD, ("capacidad",)), 50)}, ("cambios",)),
    ("GET", "/v1/conversaciones", r_conversaciones, None, ()),
    ("GET", "/v1/conversaciones/{conv}", r_conversacion, None, ()),
    ("GET", "/v1/maquina", r_maquina, None, ()),
    ("GET", "/v1/maquina/ajustes", r_maquina_ajustes, None, ()),
    ("PUT", "/v1/maquina/ajustes", r_maquina_ajustes_put, {"activo": v.opcional(v.booleano()), "nombres_archivos": v.opcional(v.booleano())}, ()),
    ("POST", "/v1/maquina/borrar", r_maquina_borrar, {"borrar": v.texto(10, 4, r"todo|\d{4}-\d{2}-\d{2}")}, ("borrar",)),
    ("GET", "/v1/solicitudes", r_solicitudes, None, ()),
    ("GET", "/v1/solicitudes/{sol}", r_solicitud, None, ()),
    ("POST", "/v1/solicitudes/{sol}/aviso", r_solicitud_aviso, {}, ()),
    ("POST", "/v1/solicitudes/{sol}/descartar", r_solicitud_descartar, {}, ()),
    ("POST", "/v1/solicitudes/{sol}/cancelar", r_solicitud_cancelar_cambio, {}, ()),
    ("GET", "/v1/capacidades/{cap}/agentes", r_capacidad_agentes, None, ()),
    ("PUT", "/v1/capacidades/{cap}/agentes", r_capacidad_dar, DAR_CAPACIDAD, ()),
    ("GET", "/v1/agentes/{n}/capacidades", r_agente_capacidades, None, ()),
    ("POST", "/v1/cuentas", r_cuenta_sumar, CUENTA, ("id", "tipo")),
    ("DELETE", "/v1/cuentas/{id}", r_cuenta_quitar, None, ()),
    ("GET", "/v1/cuentas/{id}/cupo", r_cupo, None, ()),
    ("PUT", "/v1/cupo", r_cupo_umbral, CUPO, ()),
    ("PUT", "/v1/cuentas/{id}", r_cuenta_cambiar, CUENTA_CAMBIO, ()),
    ("GET", "/v1/agentes/{n}/cuenta", r_agente_cuenta, None, ()),
    ("POST", "/v1/credenciales", r_credencial, CREDENCIAL, ("tipo", "cuenta", "valor")),
    ("POST", "/v1/telegram/validar", r_telegram_validar, BOT_LLAVE, ("agente", "valor")),
    ("POST", "/v1/telegram/detectar", r_telegram, BOT_AGENTE, ("agente",)),
    ("POST", "/v1/telegram/confirmar", r_telegram_confirmar, BOT_DUENO, ("agente", "id")),
    ("GET", "/v1/eventos", None, None, ()),  # SSE: lo atiende servidor.py
]
SOLO_PRUEBA = [("POST", "/v1/prueba/decir", r_prueba_decir, PRUEBA_DECIR, ("para", "texto"))]
NECESITA_LLAVE = {r_aprobar, r_deshacer}  # reciben la llave para volver a comprobarla (defensa en profundidad)


def compilar(tabla):
    res = []
    for metodo, patron, fn, esq, obl in tabla:
        # {cap}: el id de una capacidad de la isla (^[a-z0-9][a-z0-9._-]{0,60}$, sin barras); los demás, como siempre
        p2 = patron.replace("{cap}", "(?P<cap>[a-z0-9][a-z0-9._-]{0,60})").replace("{sol}", "(?P<sol>s-" + "[0-9a-f]" * 12 + ")").replace("{conv}", "(?P<conv>[a-z0-9][a-z0-9-]{0,50})")
        rx = re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[a-zA-Z0-9-]{1,40})", p2) + "$")
        res.append((metodo, patron, rx, fn, esq, obl))
    return res


def buscar(compiladas, metodo, ruta):
    """(fn, params, esquema, obligatorios, patron) o (None, motivo)."""
    hay_ruta = False
    for m, patron, rx, fn, esq, obl in compiladas:
        mm = rx.match(ruta)
        if mm:
            hay_ruta = True
            if m == metodo:
                return fn or "sse", mm.groupdict(), esq, obl, patron
    return None, 405 if hay_ruta else 404


_registrar_verificacion()
