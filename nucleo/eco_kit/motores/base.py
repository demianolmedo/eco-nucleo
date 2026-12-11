"""Contrato del adaptador de motor (PLAN 2.3; firmas fijadas en la fase 3).

Cada motor es un módulo `motores/<nombre>.py` con `NOMBRE` y una instancia `MOTOR` de una subclase de `Motor`.
Nadie fuera de ese módulo conoce el binario del motor, sus archivos de instrucciones ni su carpeta de configuración:
el resto del núcleo pregunta aquí (`de(cfg, agente)`, `todos()`).

Operaciones del contrato (2.3):
  detectar()                       -> {instalado, version, ruta, firma_ok}
  instalar(version)                -> pasos con avance (instalador oficial)
  sesion_estado(cfg, cuenta)       -> "sin-sesion" | "suscripcion" | "clave"
  iniciar_sesion(cfg, cuenta)      -> abre el flujo oficial; nunca toca el token
  generar(cfg, agente)             -> archivos de instrucciones, permisos, hooks, MCP y skills
  abrir(cfg, agente, cuenta) / cerrar(cfg, agente)
  estado(cfg, agente)              -> "trabajando" | "esperando" | "pide-permiso" | "sin-cupo" | "caido"
  entregar(cfg, agente, mensaje, de) -> pone un mensaje en la conversación del agente
  uso(cfg, agente, desde)          -> lo que el motor informe de consumo
  capacidades()                    -> {canal_oficial, hooks, mcp, sesion_viva}

Además, lo que el kit necesita del motor por dentro (estado fino, rutas de memoria, piezas de la política).
"""
import importlib, os, pkgutil, re

ESTADOS = ("trabajando", "esperando", "pide-permiso", "sin-cupo", "caido")
# Estados finos del kit (los lee el latido): libre, ocupado, pide-permiso, sin-cupo, caida, desconocido.
A_CONTRATO = {"libre": "esperando", "ocupado": "trabajando", "pide-permiso": "pide-permiso", "sin-cupo": "sin-cupo",
              "caida": "caido", "desconocido": "trabajando"}  # desconocido: no se le entrega nada hasta que se lea bien
# Motores que la configuración acepta pero que todavía no tienen adaptador (llegan en otra fase).
SIN_ADAPTADOR = {}
CUENTAS_SIN_ADAPTADOR = {"local": "local"}  # PLAN 2.8 (local: fase 11); las de cada motor las declara su adaptador (TIPOS_CUENTA)


def memoria_comun(cfg, n):
    """La memoria de un agente no depende del motor: vive donde la guarda el motor que la tiene propia (MEMORIA_PROPIA).
    Así, cambiar de motor no la mueve (PLAN 2.5 y fase 8)."""
    for m in modulos():
        if getattr(m, "MEMORIA_PROPIA", False):
            return m.memoria(cfg, n)
    return cfg.r("memoria", n)


def tipos_cuenta():
    res = {}
    for m in modulos():
        res.update(getattr(m, "TIPOS_CUENTA", {}))
    return {**res, **CUENTAS_SIN_ADAPTADOR}


class MotorNoDisponible(Exception):
    pass


class Motor:
    NOMBRE = ""

    # --- contrato 2.3 ---
    def detectar(self, cfg=None):
        raise NotImplementedError

    def instalar(self, version):
        raise NotImplementedError

    def sesion_estado(self, cfg, cuenta=None):
        raise NotImplementedError

    def iniciar_sesion(self, cfg, cuenta=None):
        raise NotImplementedError

    def generar(self, cfg, agente):
        raise NotImplementedError

    def abrir(self, cfg, agente, cuenta=None):
        raise NotImplementedError

    def cerrar(self, cfg, agente):
        raise NotImplementedError

    def estado(self, cfg, agente):
        return A_CONTRATO.get(self.estado_fino(cfg, agente), "trabajando")

    def entregar(self, cfg, agente, mensaje, de=None):
        raise NotImplementedError

    def uso(self, cfg, agente, desde=None):
        return {}

    def capacidades(self):
        return {"canal_oficial": False, "hooks": False, "mcp": False, "sesion_viva": False}

    # --- lo que usa el resto del núcleo ---
    def estado_fino(self, cfg, agente):
        raise NotImplementedError

    def abierta(self, cfg, agente):
        """Si el agente está despierto. Por defecto: si existe su sesión con nombre (comun/sesiones.py)."""
        from ..comun import sesiones
        return sesiones.existe(cfg, cfg.sesion(agente))

    def ultimo_texto(self, cfg, agente):
        """El último texto que escribió el agente (para el supervisor de la fase 7)."""
        return ""


def modulos():
    """Los motores con adaptador: [módulo]. El primero con POR_DEFECTO es el de por defecto."""
    aqui = os.path.dirname(os.path.abspath(__file__))
    res = []
    for m in sorted(pkgutil.iter_modules([aqui]), key=lambda x: x.name):
        if m.name in ("base", "__init__"):
            continue
        mod = importlib.import_module(f"{__package__}.{m.name}")
        if isinstance(getattr(mod, "MOTOR", None), Motor):
            res.append(mod)
    return res


def nombres():
    return [m.NOMBRE for m in modulos()]


def conocidos():
    return tuple(nombres()) + tuple(SIN_ADAPTADOR)


def por_defecto():
    mods = modulos()
    return next((m for m in mods if getattr(m, "POR_DEFECTO", False)), mods[0]).NOMBRE


def modulo(nombre):
    for m in modulos():
        if m.NOMBRE == nombre:
            return m
    if nombre in SIN_ADAPTADOR:
        raise MotorNoDisponible(f"el motor {nombre} se acepta en la configuración pero su adaptador llega en la {SIN_ADAPTADOR[nombre]}")
    raise MotorNoDisponible(f"motor desconocido: {nombre}")


def nombre_de(cfg, agente):
    """El motor con el que corre el agente AHORA. Es el de su configuración, salvo que el cambio de cuenta (fase 8b, PLAN 2.8:
    "plan B, el otro motor") lo haya pasado a una cuenta de otro motor con adaptador: entonces, el de esa cuenta."""
    propio = cfg.agente(agente).get("motor") or por_defecto()
    try:
        from ..comun import cuentas
        if not cuentas.es_principal(cfg, agente):
            otro = cuentas.motor_de_cuenta(cfg, cuentas.activa(cfg, agente)[0])
            if otro and otro != propio and otro in nombres():
                return otro
    except (KeyError, ValueError):
        pass
    return propio


def de(cfg, agente):
    """El adaptador (instancia de Motor) del agente: el de la cuenta con la que corre ahora (ver nombre_de)."""
    return modulo(nombre_de(cfg, agente)).MOTOR


def todos():
    return [m.MOTOR for m in modulos()]


# --- piezas de la política y del instalador que aporta cada motor (se suman las de todos: más estricto) ---
def juntar(atributo):
    res = []
    for m in modulos():
        res += list(getattr(m, atributo, ()))
    return tuple(dict.fromkeys(res))


def validar_config(d):
    errores = []
    for a in d.get("agentes") or []:
        mo = a.get("motor")
        if mo is not None and mo not in conocidos():
            errores.append(f"agente {a.get('nombre')}: motor desconocido {mo!r} (se aceptan: {', '.join(conocidos())})")
    for m in modulos():
        errores += m.validar_config(d)
    return errores


# --- pedido 2 de NexOS: generar para los cuatro motores desde una sola fuente ---
# Los motores con adaptador completo exponen MOTOR (lo usa la app). Los que por ahora solo GENERAN su configuración
# (antigravity, local) exponen GENERADOR: no aparecen en modulos(), así la configuración de la app no los acepta como motor
# de un agente ni la política suma sus piezas. Para la app no cambia nada.
def generadores():
    """Los módulos que saben generar la configuración de su motor: los de modulos() más los que tienen GENERADOR."""
    aqui = os.path.dirname(os.path.abspath(__file__))
    res = []
    for m in sorted(pkgutil.iter_modules([aqui]), key=lambda x: x.name):
        if m.name in ("base", "__init__"):
            continue
        mod = importlib.import_module(f"{__package__}.{m.name}")
        if isinstance(getattr(mod, "MOTOR", None) or getattr(mod, "GENERADOR", None), Motor) and hasattr(mod, "archivos"):
            res.append(mod)
    return res


SOLO_SI_EL_PANEL_LO_TRAE = ("antigravity",)


def ofrecido(cfg, nombre):
    """En NexOS, Antigravity no aparece ni se genera si el panel no trae su conexión (la imagen pública no lo trae:
    decisión del dueño, 10-dic-2026). Fuera de NexOS (sin la isla), todos como siempre."""
    if nombre not in SOLO_SI_EL_PANEL_LO_TRAE:
        return True
    from ..comun import capacidades, conexiones
    return not capacidades.hay_isla(cfg) or conexiones.panel_trae(cfg, nombre)


def generador(nombre):
    for m in generadores():
        if m.NOMBRE == nombre:
            return m
    raise MotorNoDisponible(f"no hay generador para el motor {nombre}")


def kit_de(cfg, kit=None):
    return kit or cfg.r("kit")


MENSAJERIA_ECO = "mensajeria-eco"   # la de todos los motores: la herramienta decirle_a del MCP "eco"
MARCA_SOLO = re.compile(r"\s*<!-- solo: ([a-z-]+) -->\s*$")


def variante(texto, mensajeria=MENSAJERIA_ECO):
    """Una regla para un motor: las líneas que terminan en `<!-- solo: X -->` quedan solo si X es la mensajería del motor
    (sin la marca); las demás líneas, siempre. Un motor con mensajería propia lo declara en su módulo (MENSAJERIA)."""
    out = []
    for l in texto.split("\n"):
        m = MARCA_SOLO.search(l)
        if not m:
            out.append(l)
        elif m.group(1) == mensajeria:
            out.append(l[:m.start()])
    return "\n".join(out)


def variantes_rol(kit, mensajeria=MENSAJERIA_ECO):
    """{archivo de rol: [(línea original, línea nueva o None)]} de plantillas/roles/variantes.json para esa mensajería. Las
    plantillas de rol no llevan marcas: el motor con mensajería propia las importa tal cual en su archivo de instrucciones
    (también en instalaciones ya hechas)."""
    import json
    try:
        with open(os.path.join(kit, "plantillas", "roles", "variantes.json")) as f:
            d = json.load(f).get(mensajeria) or {}
    except (OSError, ValueError):
        return {}
    return {arch: [(x["de"], x.get("a")) for x in cambios] for arch, cambios in d.items()}


def rol_variante(texto, cambios):
    """Aplica [(línea original, línea nueva o None)] a una plantilla de rol, línea por línea (comparación exacta)."""
    reemplazo = dict(cambios)
    return "\n".join(reemplazo[l] if l in reemplazo else l for l in texto.split("\n") if not (l in reemplazo and reemplazo[l] is None))


def mensajeria_de(nombre):
    """La mensajería entre agentes del motor `nombre` (la propia, si su adaptador la declara; si no, la del MCP "eco")."""
    try:
        return getattr(generador(nombre), "MENSAJERIA", MENSAJERIA_ECO)
    except MotorNoDisponible:
        return MENSAJERIA_ECO


def comun(kit, mensajeria=MENSAJERIA_ECO):
    """La única fuente de reglas y skills de todos los motores: plantillas/reglas/*.md y plantillas/skills/<nombre>/SKILL.md
    del kit. {"reglas": [(archivo, texto)], "skills": [(nombre, texto de SKILL.md)]}, en orden alfabético. Las reglas salen
    en la variante de la mensajería pedida (ver variante)."""
    def leer(*p):
        with open(os.path.join(kit, "plantillas", *p)) as f:
            return f.read()
    reglas = [(r, variante(leer("reglas", r), mensajeria)) for r in sorted(os.listdir(os.path.join(kit, "plantillas", "reglas"))) if r.endswith(".md")]
    base_sk = os.path.join(kit, "plantillas", "skills")
    skills = [(s, leer("skills", s, "SKILL.md")) for s in sorted(os.listdir(base_sk)) if os.path.isfile(os.path.join(base_sk, s, "SKILL.md"))]
    return {"reglas": reglas, "skills": skills}


def frontmatter(texto):
    """name y description del frontmatter YAML simple de un SKILL.md (una línea cada uno)."""
    d = {}
    if texto.startswith("---"):
        for l in texto.split("\n---", 1)[0].splitlines()[1:]:
            if ":" in l and not l.startswith(" "):
                k, v = l.split(":", 1)
                d[k.strip()] = v.strip().strip('"').strip("'")
    return d


def mcp_eco(cfg, n):
    """El servidor MCP "eco" del agente: la misma entrada para todos los motores (la identidad va en el entorno)."""
    return {"command": cfg.r("kit", "eco"), "args": ["mcp"], "env": {"ECO_AGENTE": n, "ECO_RAIZ": cfg.raiz}}


def partes_instrucciones(cfg, a):
    """(cuerpo, importar) del archivo de instrucciones, como los arma el instalador (instalador/plan.instrucciones)."""
    from ..instalador import plan
    extra = [cfg.r("agentes", a["nombre"], x) for x in ("identidad.md", "reglas.md")] if cfg.esquema >= 2 else []
    return plan.instrucciones_cuerpo(cfg, a), extra


def instrucciones_un_archivo(cfg, a, cuerpo, importar, kit, mensajeria=MENSAJERIA_ECO):
    """Las instrucciones en un solo archivo, para los motores que no importan archivos: la plantilla del rol (con los
    `@otro.md` que importa copiados adentro, hasta dos niveles), la ficha (identidad y reglas propias), el cuerpo del equipo,
    las reglas comunes (plantillas/reglas, pedido 2 de NexOS: las mismas para todos los motores) y dónde está la memoria."""
    from ..instalador import plan
    roles = os.path.join(kit, "plantillas", "roles")
    cambios = variantes_rol(kit, mensajeria)

    def leer(ruta, profundidad=0):
        try:
            with open(ruta) as f:
                texto = f.read()
        except OSError:
            return ""
        if os.path.dirname(os.path.abspath(ruta)) == os.path.abspath(roles):  # nota 2 de Opus: el rol en la variante del motor
            texto = rol_variante(texto, cambios.get(os.path.basename(ruta), []))
        lineas = texto.strip().splitlines()
        out = []
        for l in lineas:
            if l.startswith("@") and profundidad < 2:
                destino = l[1:].strip()
                out.append(leer(destino if os.path.isabs(destino) else os.path.join(os.path.dirname(ruta), destino), profundidad + 1))
            else:
                out.append(l)
        return "\n".join(out).strip()

    partes = [leer(os.path.join(kit, "plantillas", "roles", a["rol"] + ".md"))]
    for ruta in importar:  # la ficha se genera aquí mismo: no depende de que el plan ya la haya escrito
        if ruta.endswith("identidad.md"):
            partes.append(plan.identidad_md(cfg, a).strip())
        elif ruta.endswith("reglas.md"):
            partes.append(plan.reglas_md(a).strip())
        else:
            partes.append(leer(ruta))
    try:
        reglas = comun(kit, mensajeria)["reglas"]
    except OSError:
        reglas = []
    if reglas:
        partes.append("# Reglas comunes del equipo\n\n" + "\n\n".join(t.strip() for _, t in reglas))
    partes = [x for x in partes if x]
    mem = memoria_comun(cfg, a["nombre"])
    extra = (f"\n\n## Tu memoria con este motor\nTu memoria está en `{mem}`. Guarda ahí tu handoff (`handoff_latest.md`) cuando te lo "
             "pidan. Para buscar en el cerebro, anotar, hablar con otros agentes o pedir permiso usa las herramientas del servidor "
             "MCP \"eco\".\n")
    return "\n\n".join(partes) + "\n\n" + cuerpo + extra


def escribir_archivos(cfg, archivos):
    """Escribe [(ruta relativa a la raíz, contenido)] de forma atómica. Devuelve las rutas absolutas."""
    res = []
    for rel, txt in archivos:
        ruta = cfg.r(*rel.split("/"))
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta + ".tmp", "w") as f:
            f.write(txt)
        os.replace(ruta + ".tmp", ruta)
        res.append(ruta)
    return res


def generar_todos(cfg, agente, kit=None, motores=None):
    """Deja la configuración del agente para cada motor (o solo los `motores` pedidos) con las mismas reglas, las mismas
    skills y el MCP "eco". Cambiar una regla en plantillas/reglas y volver a llamar la cambia en todos.
    Devuelve {motor: [rutas escritas]}."""
    kit = kit_de(cfg, kit)
    res = {}
    for m in generadores():
        if (motores is None or m.NOMBRE in motores) and ofrecido(cfg, m.NOMBRE):
            res[m.NOMBRE] = escribir_archivos(cfg, m.archivos(cfg, agente, kit))
    return res
