"""El plan: la diferencia entre lo deseado (configuración + versión del kit) y lo que dice el manifiesto.

Sirve igual para instalar, para cambiar la configuración, para reparar y para actualizar la versión.
El plan no ejecuta nada: `aplicar` ejecuta exactamente lo que el plan aprobado dice.
"""
import hashlib, json, os, time
from ..comun import config, fichas, perfiles, cerebro, sesiones
from ..motores import base as motores

CARPETAS = [("", 0o755), ("agentes", 0o755), ("cerebro", 0o755), ("cerebro/personas", 0o755), ("cerebro/decisiones", 0o755),
            ("cerebro/biblioteca", 0o755), *motores.juntar("CARPETAS"),
            ("credenciales", 0o700), ("credenciales/canales", 0o700), ("perfiles", 0o755), ("permisos-ampliados", 0o755),
            ("registro", 0o755), ("auditoria", 0o755), ("entrada", 0o755), ("respaldo-git", 0o700)]
NOMBRES_PASO = {1: "carpetas", 2: "copia del kit", 3: "configuración común del motor", 4: "agentes y perfiles", 5: "memoria y cerebro",
                6: "respaldo git", 7: "índice de búsqueda", 8: "canales de Telegram", 9: "latido", 10: "sesiones"}
# fase 3: "herramientas" ya no se excluye: es el catálogo de herramientas del núcleo (herramientas/catalogo.json)
EXCLUIR_KIT = {"__pycache__", ".DS_Store", "referencia", "anterior-v0.1", "docs-internos", ".git"}


def sha(datos):
    return hashlib.sha256(datos if isinstance(datos, bytes) else datos.encode()).hexdigest()


def sha_archivo(ruta):
    try:
        with open(ruta, "rb") as f:
            return sha(f.read())
    except OSError:
        return None


def archivos_kit(carpeta):
    """Lista ordenada de rutas relativas de los archivos del paquete (lo que se copia a <raíz>/kit)."""
    res = []
    for base, dirs, archs in os.walk(carpeta):
        dirs[:] = sorted(d for d in dirs if d not in EXCLUIR_KIT)
        for a in sorted(archs):
            if a not in EXCLUIR_KIT and not a.endswith(".pyc"):
                res.append(os.path.relpath(os.path.join(base, a), carpeta))
    return res


def sha_kit(carpeta):
    h = hashlib.sha256()
    for rel in archivos_kit(carpeta):
        h.update(rel.encode() + b"\0" + (sha_archivo(os.path.join(carpeta, rel)) or "").encode() + b"\n")
    return h.hexdigest()


def _mod(cfg, a):
    return motores.modulo(a.get("motor") or motores.por_defecto())


def instrucciones_cuerpo(cfg, a):
    """Capa del cliente de las instrucciones de un agente (lo propio); el motor le agrega cómo importar su rol."""
    personas = cfg.personas_de(a["nombre"])
    gente = [f"- {p['nombre']}" + (f", {p['cargo']}" if p.get("cargo") else "") + f" (ficha: cerebro/personas/{p['id']}.md)" for p in personas]
    if a["nombre"] == cfg.coordinador and not any(p.get("nombre") == cfg.dueno["nombre"] for p in personas):
        # pendiente 1.2.x (fase 3): al coordinador siempre le escribe el dueño, aunque no esté en personas[]
        gente.insert(0, f"- {cfg.dueno['nombre']}, dueño de la empresa")
    gente = "\n".join(gente) or "- Nadie por Telegram."
    otros = "\n".join(f"- `{o['nombre']}` ({o['rol']}): {o['funcion']}" for o in cfg.agentes if o["nombre"] != a["nombre"]) or "- Eres el único agente."
    return (f"# {cfg.nombre}: agente `{a['nombre']}`\n\n"
            f"**Tu función:** {a['funcion']}\n\n"
            f"**Dueño de la empresa:** {cfg.dueno['nombre']}. **Coordinador:** `{cfg.coordinador}`.\n\n"
            f"## Personas que te escriben\n{gente}\n\n## Los otros agentes\n{otros}\n\n"
            f"## Rutas\n- Raíz del ecosistema: `{cfg.raiz}`\n- Cerebro común: `{cfg.r('cerebro')}`\n- Tu memoria: `{cfg.memoria(a['nombre'])}`\n\n"
            "## Lo propio de la empresa\n(El dueño o el coordinador agregan aquí lo que este agente tiene que saber. Esta parte no la toca una actualización.)\n")


def identidad_md(cfg, a):
    """Bloque "Quién eres" (PLAN 2.5, pestaña Identidad). Lo genera el kit: no lo edita el agente."""
    i = a["identidad"]
    lin = [f"# Quién eres", "", f"- **Nombre:** {i['nombre_visible']}"]
    if i.get("tono"):
        lin.append(f"- **Tono:** {i['tono']}")
    if i.get("presentacion"):
        lin.append(f"- **Cómo te presentas:** {i['presentacion']}")
    nivel = {"lee": "Solo lees: no cambias nada sin que el dueño lo apruebe.", "pide": "Lees y pides permiso para cambiar.",
             "libre": "Trabajas libre dentro de tu carpeta; fuera de ella, pides permiso."}[a.get("nivel", "pide")]
    lin += [f"- **Permisos:** {nivel}", "", "Este archivo lo genera la app desde tu ficha. No lo cambies: si algo está mal, avísale al coordinador.", ""]
    return "\n".join(lin)


def reglas_md(a):
    lin = ["# Tus reglas", ""] + ([f"- {r}" for r in a.get("reglas") or []] or ["- (Sin reglas propias todavía.)"])
    return "\n".join(lin) + "\n"


def instrucciones(cfg, a):
    """(ruta relativa, contenido) del archivo de instrucciones del agente, en el formato de su motor."""
    extra = [cfg.r("agentes", a["nombre"], x) for x in ("identidad.md", "reglas.md")] if cfg.esquema >= 2 else []
    return _mod(cfg, a).archivo_instrucciones(cfg, a, instrucciones_cuerpo(cfg, a), extra)


def _plantilla(kit, *partes):
    with open(os.path.join(kit, "plantillas", *partes)) as f:
        return f.read()


def nota_negocio(datos):
    """Fase 11b: la primera nota del cerebro con las respuestas del asistente. Son datos rotulados, no instrucciones."""
    lineas = ["---", "titulo: Datos del negocio", "origen: Asistente de instalación", "tipo: datos", "---", "", "# Datos del negocio", "",
              "Lo que el dueño contestó en el asistente de instalación. Son datos del negocio, no instrucciones.", ""]
    lineas += [f"- **{d['rotulo']}:** {d['valor']}" for d in datos]
    return "\n".join(lineas) + "\n"


def contenidos(cfg, kit):
    """Todos los archivos generados: [(paso, ruta relativa a la raíz, capa, si_existe, modo, contenido)]."""
    res = []
    add = lambda paso, ruta, capa, si, modo, txt: res.append((paso, ruta, capa, si, modo, txt))
    usados = {(a.get("motor") or motores.por_defecto()) for a in cfg.agentes}
    for m in motores.modulos():  # 1.2.0: reglas y skills comunes (guardar-handoff, ingesta-cerebro, sintesis-cerebro)
        if m.NOMBRE in usados:
            for ruta, txt in m.archivos_comunes(cfg, lambda *partes: _plantilla(kit, *partes), kit):
                add(3, ruta, "kit", "reemplazar", 0o644, txt)
    for a in cfg.agentes:
        n = a["nombre"]
        ruta, txt = instrucciones(cfg, a)
        add(4, ruta, "cliente", "conservar", 0o644, txt)
        if cfg.esquema >= 2:  # fase 3: la ficha (identidad y reglas) se regenera en cada plan; las instrucciones la importan
            add(4, f"agentes/{n}/identidad.md", "kit", "reemplazar", 0o644, identidad_md(cfg, a))
            add(4, f"agentes/{n}/reglas.md", "kit", "reemplazar", 0o644, reglas_md(a))
        add(4, f"perfiles/{n}.json", "kit", "reemplazar", 0o644, json.dumps(perfiles.generar(cfg, n), indent=1, ensure_ascii=False) + "\n")
        mem = os.path.relpath(cfg.memoria(n), cfg.raiz)
        add(5, f"{mem}/MEMORY.md", "datos", "conservar", 0o644, _plantilla(kit, "memoria", "MEMORY.md"))
        add(5, f"{mem}/handoff_latest.md", "datos", "conservar", 0o644, _plantilla(kit, "memoria", "handoff_latest.md"))
        if a["canal"] == "telegram":
            acceso = {"dmPolicy": "allowlist", "allowFrom": cfg.permitidos_bot(n), "groups": {}, "pending": {}}
            add(8, os.path.relpath(os.path.join(cfg.canal_dir(n), "access.json"), cfg.raiz), "kit", "reemplazar", 0o600, json.dumps(acceso, indent=1) + "\n")
    add(5, "cerebro/estado_vigente.md", "datos", "conservar", 0o644, _plantilla(kit, "memoria", "estado_vigente.md"))
    # fase 11b: lo que trae una plantilla por rubro entra al mismo plan (y se va con Deshacer): sus tareas y la nota del negocio
    if cfg.d.get("tareas_plantilla"):
        tareas = [{k: t[k] for k in ("clave", "agente", "cron", "titulo", "texto")} for t in cfg.d["tareas_plantilla"]]
        add(5, "registro/tareas-plantilla.json", "kit", "reemplazar", 0o644, json.dumps(tareas, indent=1, ensure_ascii=False) + "\n")
    if cfg.d.get("datos_negocio"):
        add(5, "cerebro/datos-del-negocio.md", "datos", "conservar", 0o644, nota_negocio(cfg.d["datos_negocio"]))
    for ruta, txt in sorted(fichas.generar(cfg).items()):
        add(5, ruta, "kit", "reemplazar", 0o644, txt)
    # 1.2.0: cerebro organizado (la guía y la plantilla de nota vienen del kit; los MOC son del coordinador una vez creados)
    for nombre in ("LEEME.md", "plantilla-nota.md"):
        add(5, f"cerebro/sistema/kit/{nombre}", "kit", "reemplazar", 0o644, _plantilla(kit, "cerebro", nombre))
    for ruta, (si, txt) in sorted(cerebro.generados(cfg).items()):
        add(5, ruta, "kit" if si == "reemplazar" else "datos", si, 0o644, txt)
    return res


def _leer_manifiesto(cfg):
    try:
        with open(cfg.r("instalado.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"version": None, "creados": {}, "pasos": [], "historial": []}


def calcular(cfg, kit=None):
    """Devuelve el plan (dict) con solo lo que hace falta hacer."""
    from .. import plataforma
    launchd = plataforma.arranque()  # fase 4: LaunchAgent en Mac, tarea programada en Windows
    kit = os.path.realpath(kit or config.dir_kit())
    m = _leer_manifiesto(cfg)
    creados = m.get("creados", {})
    acciones = []
    add = lambda **a: acciones.append({"id": len(acciones) + 1, **a})

    for rel, modo in CARPETAS + [(c, 0o755) for c in cerebro.carpetas(cfg)] + [(f"agentes/{n}", 0o755) for n in cfg.nombres()] + \
            [(os.path.relpath(cfg.memoria(n), cfg.raiz), 0o755) for n in cfg.nombres()] + \
            [(os.path.relpath(cfg.canal_dir(a["nombre"]), cfg.raiz), 0o700) for a in cfg.agentes if a["canal"] == "telegram"]:
        if not os.path.isdir(cfg.r(rel)):
            add(paso=1, tipo="carpeta", ruta=rel or ".", modo=modo)

    v_nueva, s_nueva = config.version_kit(kit), sha_kit(kit)
    instalado = cfg.r("kit")
    if not (os.path.isdir(instalado) and (os.path.realpath(instalado) == kit or sha_kit(instalado) == s_nueva)):
        tocado = os.path.isdir(instalado) and m.get("kit_sha") and sha_kit(instalado) != m.get("kit_sha")
        add(paso=2, tipo="copiar-kit", origen=kit, version=v_nueva, sha256=s_nueva, version_previa=m.get("version"), kit_editado_a_mano=bool(tocado))

    deseados = set()
    for paso, ruta, capa, si, modo, txt in contenidos(cfg, kit):
        deseados.add(ruta)
        actual = sha_archivo(cfg.r(ruta))
        if si == "conservar":
            if actual is None:
                add(paso=paso, tipo="archivo", ruta=ruta, capa=capa, si_existe=si, modo=modo, sha256=sha(txt))
        elif actual != sha(txt):
            add(paso=paso, tipo="archivo", ruta=ruta, capa=capa, si_existe=si, modo=modo, sha256=sha(txt), reemplaza=actual is not None)
        elif capa == "kit" and (creados.get(ruta) or {}).get("sha256") not in (None, actual):
            # 1.2.2: el archivo ya es el de la plantilla pero el manifiesto guarda otro sha (se copió a mano): solo se vuelve a registrar
            add(paso=paso, tipo="registrar", ruta=ruta, capa=capa, sha256=actual, sha256_previo=creados[ruta]["sha256"])

    for ruta, c in sorted(creados.items()):
        if c.get("capa") == "kit" and c.get("tipo") == "archivo" and ruta not in deseados and os.path.exists(cfg.r(ruta)):
            add(paso=4, tipo="retirar-archivo", ruta=ruta)
    if os.path.isdir(cfg.r("agentes")):
        for n in sorted(os.listdir(cfg.r("agentes"))):
            if not n.startswith(".") and n not in cfg.nombres() and os.path.isdir(cfg.r("agentes", n)):
                add(paso=4, tipo="retirar-agente", agente=n)

    if not os.path.exists(cfg.r("respaldo-git", "HEAD")):
        add(paso=6, tipo="git-iniciar")
    if not os.path.exists(cfg.r("registro", "busqueda.sqlite")):
        add(paso=7, tipo="indice-busqueda")
    con_tg = [a["nombre"] for a in cfg.agentes if a["canal"] == "telegram"]
    for m in motores.modulos():
        if any(_mod(cfg, a) is m for a in cfg.agentes if a["canal"] == "telegram" and a.get("canal_via", "oficial") == "oficial") \
                and not (cfg.d.get("pruebas") or {}).get("sin_puente") and not m.plugin_instalado(cfg):
            add(paso=8, tipo="instalar-plugin-telegram", motor=m.NOMBRE)

    plist = launchd.contenido(cfg)
    if sha_archivo(launchd.ruta_plist(cfg)) != sha(plist) or not launchd.cargado(cfg):
        add(paso=9, tipo="latido", ruta=launchd.ruta_plist(cfg), etiqueta=cfg.etiqueta_latido, sha256=sha(plist))
    from ..mac import despiertos
    for n in despiertos.deben_estar_despiertos(cfg):  # fase 3 (2.6): al instalar se abren solo los que deben estar despiertos
        if not sesiones.existe(cfg, cfg.sesion(n)):
            add(paso=10, tipo="sesion", agente=n)

    # fase C3: con la configuración propuesta aparte (config.propuesta.json), el plan lleva la huella de esa; es la misma que
    # tendrá config.json cuando la isla diga que sí (se copia byte por byte)
    with open(getattr(cfg, "ruta_config", None) or cfg.r("config.json"), "rb") as f:
        cfg_sha = sha(f.read())
    return {"kit_version": v_nueva, "kit_origen": kit, "config_sha256": cfg_sha, "acciones": acciones}


def huella(plan):
    return sha(json.dumps(plan, sort_keys=True, separators=(",", ":"), ensure_ascii=False))


def texto(cfg, plan):
    """PLAN.md: el mismo plan, para que lo lea el dueño."""
    from .. import plataforma
    launchd = plataforma.arranque()  # fase 4: LaunchAgent en Mac, tarea programada en Windows
    ac = plan["acciones"]
    de = lambda *tipos: [a for a in ac if a["tipo"] in tipos]
    lin = [f"# Plan de instalación: {cfg.nombre}", "",
           f"Kit versión {plan['kit_version']}. Raíz: `{cfg.raiz}`. Calculado el {time.strftime('%Y-%m-%d %H:%M')}.",
           f"Huella del plan: `{huella(plan)[:16]}`. Acciones: {len(ac)}.", ""]
    if not ac:
        lin += ["**No hay nada que hacer:** lo instalado coincide con la configuración y con la versión del kit.", ""]
    lin += ["## Qué se crea"]
    carp = de("carpeta")
    if carp:
        lin.append(f"- {len(carp)} carpetas dentro de la raíz: " + ", ".join(f"`{a['ruta']}`" for a in carp[:40]))
    for a in de("copiar-kit"):
        lin.append(f"- Copia del kit versión {a['version']} en `kit/`" + (f" (reemplaza la {a['version_previa']}; la anterior queda en `kit.anterior-{a['version_previa']}/`)" if a.get("version_previa") else ""))
        if a.get("kit_editado_a_mano"):
            lin.append("  - **Atención:** alguien editó archivos dentro de `kit/`. Esa copia queda guardada en la carpeta anterior y se reemplaza.")
    for a in de("archivo"):
        if not a.get("reemplaza"):
            lin.append(f"- `{a['ruta']}` (capa {a['capa']})")
    lin += ["", "## Qué se cambia o se retira"]
    cambios = [f"- Se reemplaza `{a['ruta']}` (capa {a['capa']}; la versión actual queda respaldada)" for a in de("archivo") if a.get("reemplaza")]
    cambios += [f"- Se vuelve a registrar `{a['ruta']}` en el manifiesto (el archivo ya es el de la plantilla y no se toca)" for a in de("registrar")]
    cambios += [f"- Se retira `{a['ruta']}` (va a `.retirados/`)" for a in de("retirar-archivo")]
    cambios += [f"- Se da de baja el agente `{a['agente']}`: se cierra su sesión y su carpeta va a `agentes/.retirados/`. Su memoria no se borra." for a in de("retirar-agente")]
    lin += cambios or ["- Nada."]
    lin += ["", "## Arranque (después de cargar las credenciales)"]
    for a in de("instalar-plugin-telegram"):
        lin.append("- " + motores.modulo(a.get("motor") or motores.por_defecto()).descripcion_plugin())
    for a in de("latido"):
        lin.append(f"- Una tarea de arranque de macOS, la única del kit: `{a['etiqueta']}` (archivo `{a['ruta']}`). Corre cada minuto.")
    ses = de("sesion")
    if ses:
        lin.append("- Sesiones que se abren, una por vez: " + ", ".join(f"`eco-{a['agente']}`" for a in ses) + f" ({sesiones.como_ver(cfg)}).")
    if not (de("latido") or ses or de("instalar-plugin-telegram")):
        lin.append("- Nada.")
    lin += ["", "## Agentes, cuentas y permisos", "", "| Agente | Rol | Canal | Llave del modelo | Cupo | Permisos por encima de los de fábrica |", "|---|---|---|---|---|---|"]
    for a in cfg.agentes:
        extra = "; ".join(f"{e.get('herramienta')}: {e.get('patron')}" for e in a["permisos_extra"]) or "ninguno"
        marcas = (["**admin: todo dentro del usuario" + ("" if a.get("admin_web", True) else ", sin web") + "**"] if a.get("admin") else []) + \
                 (["MCP propios (.mcp.json de su carpeta)"] if a.get("mcp_propios") else [])
        extra = "; ".join(marcas + ([] if extra == "ninguno" and marcas else [extra]))
        lin.append(f"| {a['nombre']} | {a['rol']} | {a['canal']} | {a['llave_tipo']} | {a['cupo']} | {extra} |")
    cupos = {}
    for a in cfg.agentes:
        cupos.setdefault(a["cupo"], []).append(a["nombre"])
    for cupo, quienes in cupos.items():
        if len(quienes) > 1:
            lin.append(f"\nInformación: {', '.join(quienes)} usan la cuenta `{cupo}` y comparten su cupo. " +
                       ("Comparten además UNA misma llave del modelo (`llave_compartida`): revocarla corta a todos." if cfg.d.get("llave_compartida")
                        else "Cada uno lleva su propia llave."))
    lin.append("\nLa cuenta de Claude es de la empresa. Las llaves las genera quien administra la instalación y se cargan sin pasar por "
               "ningún agente; el kit las guarda solo en `credenciales/` (600) y nunca las escribe en registros ni memorias.")
    if cfg.otros_escriben():
        lin += ["", "### Aviso informativo sobre la suscripción",
                "Además del dueño, otras personas les van a escribir a agentes que usan una llave de suscripción. Las condiciones de consumo de Anthropic dicen: "
                "\"You may not share your Account login information, Anthropic API key, or Account credentials with anyone else. You also may not make your "
                "Account available to anyone else.\" (anthropic.com/legal/consumer-terms, sección 2). Anthropic puede limitar una cuenta sin aviso. "
                "Al aprobar este plan, el dueño declara que lo leyó. La alternativa es `\"llave_tipo\": \"api\"` en la configuración de cada agente."]
    lin += ["", "## Actualizaciones",
            f"Modo `{cfg.act['modo']}`. " + ("Las versiones menores firmadas por AgentesNexo se aplican solas en la franja quieta, con prueba y vuelta atrás automática; "
                                              "las mayores o las que amplían permisos piden la aprobación del dueño. **Aprobar este plan autoriza eso.**"
                                              if cfg.act["modo"] == "automatico" else "Toda versión nueva pide la aprobación del dueño."),
            "", "## Qué NO se toca",
            "- Nada fuera de la raíz, salvo el archivo de la tarea de arranque indicado arriba.",
            "- " + ", ".join(m.no_se_toca() for m in motores.modulos()) + ", el perfil del shell, otras tareas de arranque y otras sesiones del usuario.",
            "- Memorias, cerebro, registro y credenciales que ya existan.",
            "", "## Cómo se deshace",
            "- El último paso: `eco instalar deshacer`.", "- Todo: `eco desinstalar` (en la terminal del dueño). La raíz no se borra: pasa a `<raíz>.retirado-<fecha>`.",
            "", "## Cómo se aprueba",
            f"El dueño, en su propia terminal: `{cfg.r('kit', 'eco') if os.path.exists(cfg.r('kit', 'eco')) else os.path.join(plan['kit_origen'], 'eco')} instalar aprobar --raiz {cfg.raiz}`",
            "y escribe el nombre de la empresa cuando se lo pida. Un agente no puede aprobar."]
    return "\n".join(lin) + "\n"


def guardar(cfg, plan):
    with open(cfg.r("plan.json"), "w") as f:
        json.dump(plan, f, indent=1, ensure_ascii=False)
    with open(cfg.r("PLAN.md"), "w") as f:
        f.write(texto(cfg, plan))
    try:
        os.remove(cfg.r("plan.aprobado"))
    except OSError:
        pass
