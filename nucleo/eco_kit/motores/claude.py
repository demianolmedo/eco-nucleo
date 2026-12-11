"""Adaptador de Claude Code (fase 3, PLAN 2.3). Es el ÚNICO módulo del núcleo que conoce el binario `claude`, sus
archivos de instrucciones (CLAUDE.md, .claude/), su carpeta de configuración, el plugin de Telegram y su pantalla.

Junta lo que en el kit 1.2.3b estaba en mac/sesion.py (arranque de la sesión con la llave por entorno),
mac/claude_estado.py (lectura de pantalla y de archivos de estado), mac/decir.py (teclear un mensaje),
comun/perfiles.py (settings.json del agente), instalador/plan.py (CLAUDE.md, reglas y skills comunes),
instalador/principal.py (versión del binario, plugin de Telegram), comun/politica.py (zonas propias del motor),
comun/memoria.py (qué se respalda) y mac/vigias.py (cuenta iniciada en la configuración común).

Contrato medido contra Claude Code 2.1.323 en la etapa 0 del kit (ETAPA-0.md) y visto en la 2.1.329 en la fase 1
(spikes/INFORME.md); `pruebas/claude-falso` imita ese mismo contrato.
"""
import glob, json, os, re, shutil, subprocess, sys, time
from .base import Motor
from . import base
from .. import plataforma
from ..comun import sesiones
from ..comun.salida import anotar

NOMBRE = "claude"
POR_DEFECTO = True
MEMORIA_PROPIA = True  # la memoria de cada agente vive en su carpeta de proyecto, con cualquier motor (base.memoria_comun)

# --- lo que el resto del núcleo necesita saber de este motor (ver motores/base.py: juntar) ---
DIR = "claude"                      # carpeta de configuración común, dentro de la raíz (CLAUDE_CONFIG_DIR)
INSTRUCCIONES = "CLAUDE.md"         # archivo de instrucciones en la carpeta del agente
MENSAJERIA = "mensajeria-propia"     # entre agentes, la del propio motor (ListAgents y SendMessage); plantillas/reglas: <!-- solo: ... -->
DIR_AGENTE = ".claude"              # skills y configuración propias del agente, dentro de su carpeta
BINARIOS = ("claude",)              # órdenes que un agente nunca corre
HEREDADOS = (".claude", "CLAUDE.md", "CLAUDE.local.md")  # lo que el motor carga de las carpetas superiores (fase 1, S1)
NO_ESCRIBIR = (f"{DIR}/settings.json", f"{DIR}/.claude.json", f"{DIR}/rules", f"{DIR}/skills", f"{DIR}/plugins", "claude-cuentas")
NO_LEER = ("claude-cuentas",)        # fase 5: la sesión de cada cuenta (DIR_CUENTAS); politica.py la suma con juntar("NO_LEER") (fase 8)
SOLO_LECTURA = (f"{DIR}/rules", f"{DIR}/skills")   # zonas que cualquier agente lee
DIR_SKILLS = f"{DIR}/skills"
DIR_SKILLS_LISTA = (DIR_SKILLS,)    # skills compartidas por todos los agentes (la política las deja correr)
CARPETAS = ((DIR, 0o700), (f"{DIR}/rules", 0o755), (f"{DIR}/skills", 0o755))
# lo que se respalda en git: solo la memoria de cada agente, nunca la configuración ni las conversaciones
EXCLUIR_GIT = (f"!/{DIR}", f"/{DIR}/*", f"!/{DIR}/projects", f"/{DIR}/projects/*/*", f"!/{DIR}/projects/*/memory")
# variables del entorno que maneja el motor: no se cambian desde la configuración
PROTEGIDAS_ENTORNO = {"HOME", "PATH", "CLAUDE_CONFIG_DIR", "CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_API_KEY", "TELEGRAM_STATE_DIR"}
# pendiente 1.2.x (fase 3): con el canal de Telegram, apagar el tráfico no esencial deja al canal sin funcionar.
# La lista exacta de variables que lo apagan está sin verificar contra la documentación: se rechazan estas dos.
CHOCAN_CON_CANAL = {"DISABLE_TELEMETRY", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"}
CLAVE_ENTORNO = "claude_entorno"    # sección de la configuración con variables extra para el motor
VERSION_MIN = "2.1.323"
# fase 5: el instalador oficial y la carpeta de cuentas (motores/instalar.py los pide al adaptador con base.modulo)
INST_HOST = "downloads.claude.ai"
INST_BASE = f"https://{INST_HOST}/claude-code-releases"
INST_VERSION = "2.1.329"            # fijada por la fase 1 (VERSIONES.md)
INST_BINARIOS = ("claude", "claude.exe")
INST_EQUIPO_MAC = "Q6L2SF6YDW"      # TeamIdentifier de "Developer ID Application: Anthropic PBC" (VERSIONES.md)
INST_FIRMANTE_WIN = "Anthropic, PBC"
DIR_CUENTAS = "claude-cuentas"      # una carpeta de configuración por cuenta (PLAN 2.8)

VAR_LLAVE = {"suscripcion": "CLAUDE_CODE_OAUTH_TOKEN", "api": "ANTHROPIC_API_KEY"}
TIPOS_CUENTA = {"plan-claude": NOMBRE, "clave-anthropic": NOMBRE}   # PLAN 2.8: suscripción de Claude y clave de Anthropic
CANAL_TG = "plugin:telegram@claude-plugins-official"
PLUGIN_TG = "telegram@claude-plugins-official"

# --- pantalla (contrato de la etapa 0) ---
LEYENDA_OCUPADO = "esc to interrupt"
PIDE_PERMISO = re.compile(r"Do you want to proceed\?|❯\s*1\.\s*Yes")
SIN_CUPO = re.compile(r"usage limit|limit reached|out of (extra )?usage|límite de uso", re.I)  # tentativo (etapa 0)
REGLA = "────────"
ANSI = re.compile(r"\x1b\[[0-9;]*m")
TENUE = re.compile(r"\x1b\[2m.*?\x1b\[(?:0|22)m", re.S)


def _pruebas(cfg):
    return cfg.d.get("pruebas") or {}


def dir_config(cfg):
    return cfg.r(DIR)


def slug_proyecto(ruta):
    """Nombre de la carpeta de proyecto que usa el motor para una carpeta de trabajo (medido en la etapa 0)."""
    return re.sub(r"[^A-Za-z0-9]", "-", os.path.realpath(ruta))


def dir_proyecto(cfg, n):
    return cfg.r(DIR, "projects", slug_proyecto(cfg.carpeta_agente(n)))


def memoria(cfg, n):
    return os.path.join(dir_proyecto(cfg, n), "memory")


def instrucciones(cfg, n):
    return os.path.join(cfg.carpeta_agente(n), INSTRUCCIONES)


def dir_propio(cfg, n):
    return os.path.join(cfg.carpeta_agente(n), DIR_AGENTE)


def temporal_propio():
    """Carpeta donde el motor deja las salidas de las tareas en segundo plano del propio agente."""
    return f"/private/tmp/claude-{os.getuid()}"


def binario_de(cfg):
    """El binario que corre el asistente: claude-falso en modo de prueba."""
    return _pruebas(cfg).get("claude_bin") or binario(cfg)


def binario(cfg=None):
    import pwd
    return (_pruebas(cfg).get("claude_bin") if cfg else None) or plataforma.buscar("claude") or \
        os.path.join(pwd.getpwuid(os.getuid()).pw_dir, ".local", "bin", "claude")


def _version(orden):
    try:
        r = subprocess.run(orden, capture_output=True, text=True, timeout=15)
        return (r.stdout or r.stderr).strip().splitlines()[0] if r.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired, IndexError):
        return None


def _version_aislada(cfg, orden):
    """`--version` con un entorno mínimo y la carpeta de configuración del equipo (o una temporal vacía)."""
    import tempfile
    tmp = None
    if cfg is None:
        tmp = tempfile.mkdtemp(prefix="eco-motor-")
    env = {"PATH": plataforma.path_programas(), "HOME": os.path.expanduser("~"), "DISABLE_AUTOUPDATER": "1",
           "CLAUDE_CONFIG_DIR": cfg.r(DIR) if cfg is not None else tmp}
    try:
        r = subprocess.run(orden, capture_output=True, text=True, timeout=15, env=env)
        return (r.stdout or r.stderr).strip().splitlines()[0] if r.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired, IndexError):
        return None
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


def validar_config(d):
    """Errores de la configuración que son de este motor."""
    e = []
    ce = d.get(CLAVE_ENTORNO) or {}
    if not isinstance(ce, dict):
        return [f"{CLAVE_ENTORNO}: un objeto {{VARIABLE: valor}}"]
    con_canal = any((a.get("canal", "ninguno" if a.get("rol") == "auditor" else "telegram")) == "telegram" for a in d.get("agentes") or [])
    for k, v in ce.items():
        if not re.fullmatch(r"[A-Z][A-Z0-9_]{0,63}", str(k)) or not isinstance(v, str):
            e.append(f"{CLAVE_ENTORNO}: {k!r} no válido (nombre en mayúsculas y valor de texto)")
        elif k in PROTEGIDAS_ENTORNO or k.startswith("ECO_"):
            e.append(f"{CLAVE_ENTORNO}: {k} no se puede cambiar")
        elif con_canal and k in CHOCAN_CON_CANAL:
            e.append(f"{CLAVE_ENTORNO}: {k} apaga lo que usa el canal de Telegram; hay agentes con canal telegram")
    return e


def version_min(cfg):
    return (cfg.d.get("requisitos") or {}).get("claude_code_min", VERSION_MIN)


# ---------------- procesos y pantalla ----------------
def descendientes(pid):
    r = subprocess.run(["pgrep", "-P", str(pid)], capture_output=True, text=True)
    hijos = [int(x) for x in r.stdout.split()]
    return hijos + [n for h in hijos for n in descendientes(h)]


def proceso(cfg, agente):
    """(pid, datos del archivo de estado) del proceso del motor en esa sesión; (None, None) si no hay."""
    pp = sesiones.pid(cfg, cfg.sesion(agente))
    if pp is None:
        return None, None
    for pid in [pp] + descendientes(pp):
        try:
            with open(cfg.r(DIR, "sessions", f"{pid}.json")) as f:
                return pid, json.load(f)
        except (OSError, ValueError):
            continue
    return None, None


def cuadro(pantalla_con_colores):
    """Texto escrito en el cuadro de entrada (sin la sugerencia tenue). '' si está vacío; None si no se ve el cuadro."""
    limpio = ANSI.sub("", TENUE.sub("", pantalla_con_colores))
    bloques, actual, n = [], [], 0
    for linea in limpio.splitlines():
        if linea.startswith(REGLA):
            bloques.append(actual)
            actual, n = [], n + 1
        else:
            actual.append(linea)
    if n < 2:
        return None
    dentro_ = "\n".join(bloques[-1])
    return re.sub(r"[❯›>\s ]", "", dentro_, count=0) if dentro_.strip() else ""


def estado_fino(cfg, agente):
    """libre, ocupado, sin-cupo, pide-permiso, caida o desconocido."""
    s = cfg.sesion(agente)
    if not sesiones.existe(cfg, s):
        return "caida"
    pid, datos = proceso(cfg, agente)
    pantalla = sesiones.capturar(cfg, s)
    cola = "\n".join(pantalla.splitlines()[-25:])
    if PIDE_PERMISO.search(cola):
        return "pide-permiso"
    if LEYENDA_OCUPADO in cola:
        return "ocupado"
    if SIN_CUPO.search(cola):
        return "sin-cupo"
    c = cuadro(sesiones.capturar(cfg, s, colores=True))
    if c is None:
        return "desconocido"
    if c:
        return "ocupado"  # hay algo escrito en el cuadro: alguien está tecleando
    if datos is None:
        return "libre" if pid is None and sesiones.pid(cfg, s) else "desconocido"
    st = datos.get("status")
    if st in ("idle", "shell"):
        return "libre"
    if st == "busy":
        return "ocupado"
    return "desconocido"


def ultima_actividad(cfg, agente):
    """Momento del último movimiento de la sesión: transcripción, subagentes o archivo de estado."""
    base = dir_proyecto(cfg, agente)
    marcas = [os.path.getmtime(p) for p in glob.glob(os.path.join(base, "*.jsonl")) + glob.glob(os.path.join(base, "*", "subagents", "*"))]
    pid, _ = proceso(cfg, agente)
    if pid:
        try:
            marcas.append(os.path.getmtime(cfg.r(DIR, "sessions", f"{pid}.json")))
        except OSError:
            pass
    return max(marcas) if marcas else None


def entorno_de(pid, variable):
    """Valor de una variable del entorno de un proceso del mismo usuario (para comparar huellas, nunca para mostrar)."""
    r = subprocess.run(["ps", "eww", "-o", "command=", "-p", str(pid)], capture_output=True, text=True)
    m = re.search(r"(?:^|\s)" + re.escape(variable) + r"=(\S+)", r.stdout)
    return m.group(1) if m else None


def _padre(pid):
    r = subprocess.run(["ps", "-o", "ppid=", "-p", str(pid)], capture_output=True, text=True)
    try:
        return int(r.stdout.strip())
    except ValueError:
        return None


def puentes(cfg, agente):
    """Procesos del puente de Telegram que cuelgan de la sesión: [(pid, carpeta de estado)].

    Pendiente 1.2.x (fase 3): el plugin corre como "bun run" y su hijo "bun server.ts"; cuando los dos coinciden con el
    patrón se contaban dos veces. Ahora un proceso que coincide y cuyo padre también coincide no se cuenta."""
    pp = sesiones.pid(cfg, cfg.sesion(agente))
    coinciden = {}
    for pid in ([pp] + descendientes(pp)) if pp else []:
        orden = subprocess.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True, text=True).stdout
        if re.search(r"bun\S*\s+(\S*/)?server\.ts", orden):
            coinciden[pid] = orden
    return [(pid, entorno_de(pid, "TELEGRAM_STATE_DIR")) for pid in coinciden if _padre(pid) not in coinciden]


def ultimo_texto(cfg, agente):
    """El último texto que escribió el agente en su conversación (para los hechos del supervisor). '' si no hay."""
    base = dir_proyecto(cfg, agente)
    try:
        archs = sorted((os.path.getmtime(os.path.join(base, a)), a) for a in os.listdir(base) if a.endswith(".jsonl"))
    except OSError:
        return ""
    if not archs:
        return ""
    ultimo = ""
    with open(os.path.join(base, archs[-1][1]), errors="ignore") as f:
        for l in f.readlines()[-400:]:
            try:
                d = json.loads(l)
            except ValueError:
                continue
            if d.get("type") != "assistant":
                continue
            m = d.get("message")
            if isinstance(m, dict) and isinstance(m.get("content"), list):
                t = " ".join(x.get("text", "") for x in m["content"] if isinstance(x, dict) and x.get("type") == "text").strip()
            else:
                t = str(d.get("text") or "")
            if t:
                ultimo = t
    return ultimo


def esperar_libre(cfg, agente, segundos, paso=3):
    limite = time.time() + segundos
    while True:
        e = estado_fino(cfg, agente)
        if e == "libre" or e in ("caida", "sin-cupo") or time.time() >= limite:
            return e
        time.sleep(paso)


# ---------------- configuración común ----------------
def sembrar_confianza(cfg):
    """Deja en la carpeta de configuración común lo que evita la pantalla de bienvenida (hallazgo de la etapa 0)."""
    ruta = cfg.r(DIR, ".claude.json")
    try:
        with open(ruta) as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    d.setdefault("hasCompletedOnboarding", True)
    d.setdefault("theme", "dark")
    proyectos = d.setdefault("projects", {})
    for n in cfg.nombres():
        for carpeta in {cfg.carpeta_agente(n), os.path.realpath(cfg.carpeta_agente(n))}:
            p = proyectos.setdefault(carpeta, {})
            p["hasTrustDialogAccepted"] = True
            p.setdefault("hasCompletedProjectOnboarding", True)
            # 1.1.1: el CLAUDE.md del agente importa con @ las plantillas de rol de <raíz>/kit/plantillas.
            p["hasClaudeMdExternalIncludesApproved"] = True
            p["hasClaudeMdExternalIncludesWarningShown"] = True
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta + ".tmp", "w") as f:
        json.dump(d, f, indent=1)
    os.replace(ruta + ".tmp", ruta)


def hay_conversacion(cfg, n):
    try:
        return any(x.endswith(".jsonl") for x in os.listdir(dir_proyecto(cfg, n)))
    except OSError:
        return False


def cuenta_iniciada(cfg):
    """True si la carpeta de configuración común tiene una cuenta con sesión iniciada (no debe)."""
    if os.path.exists(cfg.r(DIR, ".credentials.json")):
        return True
    try:
        with open(cfg.r(DIR, ".claude.json")) as f:
            return bool(json.load(f).get("oauthAccount"))
    except (OSError, ValueError):
        return False


def plugin_instalado(cfg):
    return os.path.isdir(cfg.r(DIR, "plugins", "cache", "claude-plugins-official", "telegram"))


def instalar_plugin(cfg):
    env = {**os.environ, "CLAUDE_CONFIG_DIR": cfg.r(DIR)}
    r = subprocess.run([binario(cfg), "plugin", "install", PLUGIN_TG, "--scope", "user"], capture_output=True, text=True, env=env, timeout=300)
    if r.returncode != 0:
        return False, (r.stderr or r.stdout).strip()[:300]
    return True, f"plugin {PLUGIN_TG} en {DIR}/plugins"


def procesos_abiertos():
    return len(subprocess.run(["pgrep", "-x", "claude"], capture_output=True, text=True).stdout.split())


def orden_sesion_instaladora(destino):
    return f"claude --settings {destino}"


# ---------------- perfil de permisos (settings.json del agente) ----------------
def negaciones(cfg):
    """Las negaciones de fábrica del motor, iguales para todos los roles."""
    from ..comun.politica import BASH_PROHIBIDAS, NO_LEER, NO_ESCRIBIR
    reglas = []
    for z in NO_LEER:
        reglas.append(f"Read(/{cfg.r(z)}/**)")
    for z in NO_ESCRIBIR:
        ruta = cfg.r(*z.split("/"))
        reglas.append(f"Edit(/{ruta})" if "." in z.split("/")[-1] else f"Edit(/{ruta}/**)")
    for orden in sorted(BASH_PROHIBIDAS):
        reglas.append(f"Bash({orden}:*)")
    from .. import plataforma
    if plataforma.ES_WINDOWS:  # fase 4: la herramienta PowerShell (sin Git para Windows). Sintaxis de la regla sin verificar
        from ..comun.politica import PS_PROHIBIDAS
        for orden in sorted(PS_PROHIBIDAS | set(BASH_PROHIBIDAS)):
            reglas.append(f"PowerShell({orden}:*)")
    return reglas


def perfil(cfg, agente):
    """Dos capas: el hook PreToolUse (autoridad: `eco permiso evaluar`) y, debajo, negaciones que valen aunque el hook fallara.
    Modo dontAsk: ninguna sesión queda detenida en un cuadro de permiso."""
    a = cfg.agente(agente)
    eco = cfg.r("kit", "eco")
    p = {
        "_eco": {"agente": agente, "rol": a["rol"], "generado_por": "eco instalar; no editar a mano"},
        "enabledPlugins": {PLUGIN_TG: a["canal"] == "telegram"},
        "cleanupPeriodDays": 30,
        "permissions": {"defaultMode": "dontAsk", "allow": [], "deny": [] if a.get("admin") else negaciones(cfg)},
        "hooks": {
            "PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": f"{eco} permiso evaluar", "timeout": 20}]}],
            "SessionStart": [{"matcher": "clear|compact|startup|resume", "hooks": [{"type": "command", "command": f"{eco} handoff inyectar", "timeout": 20}]}],
        },
    }
    if cfg.cerebro.get("pista_max", 4) > 0:  # 1.2.0: antes de cada mensaje, hasta N punteros del cerebro (nunca bloquea)
        p["hooks"]["UserPromptSubmit"] = [{"hooks": [{"type": "command", "command": f"{eco} buscar --pista", "timeout": 8}]}]
    if a.get("mcp_propios"):
        p["enableAllProjectMcpServers"] = True
    tipos = {c["id"]: c["tipo"] for c in cfg.cuentas}
    if any(tipos.get(r.get("cuenta")) == "plan-claude" for r in a.get("respaldo") or []):
        # fase 8b: Claude Code le pasa rate_limits a la línea de estado; `eco cupo linea` lo deja en registro/cupo/<cuenta>.json
        p["statusLine"] = {"type": "command", "command": f"{eco} cupo linea"}
    return p


def lint(p, cfg):
    from ..comun.politica import BASH_PROHIBIDAS
    problemas = []
    perm = p.get("permissions") or {}
    if perm.get("defaultMode") != "dontAsk":
        problemas.append("el modo no es dontAsk")
    deny = set(perm.get("deny") or [])
    n = (p.get("_eco") or {}).get("agente")
    es_admin = bool(n in cfg.nombres() and cfg.agente(n).get("admin"))
    for regla in ([] if es_admin else negaciones(cfg)):
        if regla not in deny:
            problemas.append(f"falta la negación {regla}")
    for regla in perm.get("allow") or []:
        r = regla.replace(" ", "")
        if r in ("Bash", "Bash(*)", "Bash(:*)", "Bash(**)") or r in ("Read", "Edit", "Write"):
            problemas.append(f"permiso sin patrón: {regla}")
        if r.startswith("Bash(") and r[5:-1].split(":")[0].split(" ")[0] in BASH_PROHIBIDAS:
            problemas.append(f"permite una orden prohibida: {regla}")
    hooks = json.dumps((p.get("hooks") or {}).get("PreToolUse") or [])
    if "permiso evaluar" not in hooks:
        problemas.append("falta el hook de permisos")
    if "bypassPermissions" in json.dumps(p):
        problemas.append("el perfil menciona bypassPermissions")
    return problemas


# ---------------- archivos que genera el instalador ----------------
def archivos_comunes(cfg, plantilla, carpeta_kit):
    """[(ruta relativa, contenido)] de la configuración común del motor: ajustes, reglas y skills compartidas."""
    res = [(f"{DIR}/settings.json", json.dumps({"cleanupPeriodDays": 30, "autoMemoryEnabled": True}, indent=1) + "\n")]
    for regla in sorted(os.listdir(os.path.join(carpeta_kit, "plantillas", "reglas"))):
        res.append((f"{DIR}/rules/{regla}", base.variante(plantilla("reglas", regla), MENSAJERIA)))
    for sk in sorted(os.listdir(os.path.join(carpeta_kit, "plantillas", "skills"))):
        if os.path.isfile(os.path.join(carpeta_kit, "plantillas", "skills", sk, "SKILL.md")):
            res.append((f"{DIR_SKILLS}/{sk}/SKILL.md", plantilla("skills", sk, "SKILL.md")))
    return res


def archivos(cfg, n, kit):
    """Pedido 2 de NexOS: [(ruta relativa a la raíz, texto)] de la configuración de Claude del agente: ajustes, reglas y skills
    comunes (claude/rules, claude/skills), CLAUDE.md con su ficha, el perfil (hook de permisos) y el MCP "eco" en
    perfiles/<n>.mcp.json, para lanzar con --mcp-config. La app sigue lanzando con --strict-mcp-config vacío (usa `eco`
    por la línea de órdenes): ese archivo es para quien lance el motor con el MCP, como NexOS."""
    from . import base
    from ..instalador import plan

    def plantilla(*partes):
        with open(os.path.join(kit, "plantillas", *partes)) as f:
            return f.read()
    a = {**cfg.agente(n), "motor": NOMBRE}
    res = list(archivos_comunes(cfg, plantilla, kit))
    res.append(plan.instrucciones(cfg, a))
    if cfg.esquema >= 2:
        res += [(f"agentes/{n}/identidad.md", plan.identidad_md(cfg, a)), (f"agentes/{n}/reglas.md", plan.reglas_md(a))]
    res.append((f"perfiles/{n}.json", json.dumps(perfil(cfg, n), indent=1, ensure_ascii=False) + "\n"))
    res.append((f"perfiles/{n}.mcp.json", json.dumps({"mcpServers": {"eco": base.mcp_eco(cfg, n)}}, indent=1, ensure_ascii=False) + "\n"))
    return res


def archivo_instrucciones(cfg, a, cuerpo, importar=()):
    """(ruta relativa, contenido) del archivo de instrucciones: importa la plantilla de su rol (y la ficha generada, en la
    versión 2) y sigue con lo propio."""
    imports = [cfg.r("kit", "plantillas", "roles", a["rol"] + ".md")] + list(importar)
    return (f"agentes/{a['nombre']}/{INSTRUCCIONES}", "".join(f"@{x}\n" for x in imports) + "\n" + cuerpo)


def descripcion_plugin():
    return "Se instala el plugin oficial de Telegram del motor en la carpeta de configuración del equipo (baja de internet)."


def no_se_toca():
    return "`~/.claude` del usuario"


# ---------------- sesión ----------------
def dentro(cfg, n):
    """Corre dentro de la sesión: arma el entorno mínimo, lee la llave y se reemplaza por el motor."""
    from ..mac import credenciales
    a = cfg.agente(n)
    llave = credenciales.leer_modelo(cfg, n)
    if not llave:
        print(f"Falta la llave del modelo de {n}. No arranco. La carga el dueño: eco credencial poner {n} modelo")
        time.sleep(20)
        return 1
    exe = binario(cfg)
    env = {
        "HOME": _pruebas(cfg).get("home") or os.path.expanduser("~"),
        "PATH": os.pathsep.join([cfg.r("kit"), os.path.dirname(exe), os.path.expanduser("~/.bun/bin"),
                                 "/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin", "/usr/sbin", "/sbin"]),
        "TERM": os.environ.get("TERM", "xterm-256color"), "LANG": os.environ.get("LANG", "en_US.UTF-8"),
        "CLAUDE_CONFIG_DIR": cfg.r(DIR), "ECO_AGENTE": n, "ECO_RAIZ": cfg.raiz, "DISABLE_AUTOUPDATER": "1",
        "ECO_SESIONES": sesiones.nombre(),  # fase 4: adentro de la sesión se usa la misma implementación de sesiones
        VAR_LLAVE[a["llave_tipo"]]: llave,
        **_sin_avisos(cfg),   # 9-dic-2026: los hooks de la sesión no avisan en la pantalla en pruebas
    }
    from .. import plataforma
    if plataforma.ES_LINUX:  # pedido 1 de NexOS: en NixOS python3 y los demás están en /run/current-system/sw/bin
        env["PATH"] = os.pathsep.join(dict.fromkeys(env["PATH"].split(os.pathsep) + plataforma.modulo("rutas").bin_sistema()))
    for k, v in (cfg.d.get(CLAVE_ENTORNO) or {}).items():
        env.setdefault(k, v)
    # fase 1 (S1): el modo por defecto de la 2.1.329 es auto; se pasa siempre explícito. El nivel lo aplica la política.
    from ..comun import cuentas
    cuenta, modelo = cuentas.activa(cfg, n)   # fase 8b: el modelo de la cuenta con la que corre ahora, si es de este motor
    modelo = modelo if (not cuentas.es_principal(cfg, n) and cuentas.motor_de_cuenta(cfg, cuenta) == NOMBRE and modelo) else a["modelo"]
    args = [exe, "--model", modelo, "--settings", cfg.perfil(n), "--name", n, "--permission-mode", "dontAsk"]
    if a["canal"] == "telegram":
        env["TELEGRAM_STATE_DIR"] = cfg.canal_dir(n)
        args += ["--channels", CANAL_TG]
    elif not a.get("mcp_propios"):
        args += ["--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}']
    if os.path.exists(marca_iniciada(cfg, n)) and hay_conversacion(cfg, n):
        args.append("--continue")
    os.chdir(cfg.carpeta_agente(n))
    os.execve(exe, args, env)


def marca_iniciada(cfg, n):
    return cfg.r("registro", "iniciadas", n)


class Claude(Motor):
    NOMBRE = NOMBRE

    def detectar(self, cfg=None):
        """Nunca corre el binario con la configuración del usuario: siempre con la carpeta del equipo (CLAUDE_CONFIG_DIR) y
        sin actualizador. En modo de prueba (claude-falso) no corre nada."""
        if cfg is not None and _pruebas(cfg).get("claude_bin"):
            return {"instalado": True, "version": "falso", "ruta": _pruebas(cfg)["claude_bin"], "firma_ok": False}
        ruta = binario(cfg)
        v = _version_aislada(cfg, [ruta, "--version"]) if os.path.exists(ruta) or shutil.which(ruta) else None
        firma = None
        if v and sys.platform == "darwin":
            firma = subprocess.run(["codesign", "--verify", ruta], capture_output=True).returncode == 0
        return {"instalado": bool(v), "version": v, "ruta": ruta if v else None, "firma_ok": firma}

    def instalar(self, version):
        """Pasos del instalador oficial (PLAN 1.1). La fase 3 solo los describe; los corre el asistente (fase 5)."""
        if not re.fullmatch(r"\d+\.\d+\.\d+", str(version)):
            raise ValueError("versión: X.Y.Z")
        return [{"paso": 1, "que": "bajar el instalador oficial", "orden": ["curl", "-fsSL", "https://claude.ai/install.sh"]},
                {"paso": 2, "que": f"instalar la versión {version}", "orden": ["bash", "-s", str(version)]},
                {"paso": 3, "que": "comprobar la firma", "orden": ["codesign", "--verify", "--verbose", "<ruta>"]}]

    def sesion_estado(self, cfg, cuenta=None):
        """Con `auth status` en la carpeta de la cuenta (fase 5: motores/instalar.py; en modo de prueba, claude-falso). Nunca lee el token."""
        from . import instalar
        return instalar.sesion_motor(cfg, cuenta or "principal")

    def iniciar_sesion(self, cfg, cuenta=None):
        """Fase 5: abre el flujo oficial en una seudoterminal (motores/instalar.py) y responde enseguida."""
        from . import instalar
        return instalar.iniciar_sesion(cfg, cuenta or "principal")

    def dir_cuenta(self, cfg, cuenta=None):
        """Carpeta de configuración de la cuenta (PLAN 2.8). En la fase 3 hay una sola: la común."""
        return cfg.r(DIR)

    def generar(self, cfg, agente):
        return {"perfil": perfil(cfg, agente), "instrucciones": instrucciones(cfg, agente)}

    def abrir(self, cfg, n, cuenta=None):
        from ..mac import credenciales
        s = cfg.sesion(n)
        if sesiones.existe(cfg, s):
            return True, "ya estaba abierta"
        if not credenciales.leer_modelo(cfg, n):
            return False, "falta la llave del modelo"
        if not os.path.exists(cfg.perfil(n)):
            return False, "falta el perfil de permisos"
        sembrar_confianza(cfg)
        ok, det = sesiones.nueva(cfg, s, [cfg.r("kit", "eco"), "sesion", "dentro", n])
        if not ok and sesiones.existe(cfg, s):
            return True, "ya estaba abierta (la abrió otro proceso a la vez, por ejemplo el latido)"
        if not ok:
            return False, "sesiones: " + det
        for _ in range(30):
            time.sleep(1)
            if not sesiones.existe(cfg, s):
                return False, "la sesión se cerró al arrancar"
            pid, _datos = proceso(cfg, n)
            if pid:
                os.makedirs(os.path.dirname(marca_iniciada(cfg, n)), exist_ok=True)
                open(marca_iniciada(cfg, n), "w").close()
                anotar(cfg.r("registro", "sesiones.log"), f"{s} abierta (pid {pid})")
                return True, f"abierta (pid {pid})"
        return False, "abrió la sesión pero no apareció el proceso del motor en 30 s"

    def cerrar(self, cfg, n):
        s = cfg.sesion(n)
        if sesiones.existe(cfg, s):
            sesiones.matar(cfg, s)
            anotar(cfg.r("registro", "sesiones.log"), f"{s} cerrada")
            return True
        return False

    def estado_fino(self, cfg, agente):
        return estado_fino(cfg, agente)

    def teclear(self, cfg, para, mensaje):
        """Escribe en la sesión del destinatario (con su candado tomado). True si el cuadro quedó vacío."""
        s = cfg.sesion(para)
        if not sesiones.pegar(cfg, s, mensaje):
            return False
        time.sleep(1)
        for _ in range(3):
            sesiones.teclas(cfg, s, "enter")
            time.sleep(1.5)
            c = cuadro(sesiones.capturar(cfg, s, colores=True))
            if c == "" or LEYENDA_OCUPADO in sesiones.capturar(cfg, s):
                return True
        return False

    def entregar(self, cfg, agente, mensaje, de=None):
        return self.teclear(cfg, agente, mensaje)

    def limpiar_contexto(self, cfg, n):
        s = cfg.sesion(n)
        sesiones.pegar(cfg, s, "/clear")
        time.sleep(1)
        sesiones.teclas(cfg, s, "enter")

    def interrumpir(self, cfg, n, aviso):
        s = cfg.sesion(n)
        sesiones.teclas(cfg, s, "esc")
        time.sleep(2)
        sesiones.pegar(cfg, s, aviso)
        time.sleep(1)
        sesiones.teclas(cfg, s, "enter")

    def uso(self, cfg, agente, desde=None):
        """Lo que deja el script de la línea de estado (fase 8b). Sin archivo, nada."""
        try:
            with open(cfg.r("registro", "uso", f"{agente}.json")) as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def capacidades(self):
        return {"canal_oficial": True, "hooks": True, "mcp": True, "sesion_viva": True}

    # lo que el kit usa por dentro
    proceso = staticmethod(proceso)
    ultima_actividad = staticmethod(ultima_actividad)
    puentes = staticmethod(puentes)
    entorno_de = staticmethod(entorno_de)
    esperar_libre = staticmethod(esperar_libre)
    var_llave = staticmethod(lambda a: VAR_LLAVE[a["llave_tipo"]])
    ultimo_texto = staticmethod(ultimo_texto)


MOTOR = Claude()


def _sin_avisos(cfg):
    from ..comun.config import sin_avisos   # import local: config no se importa arriba en este módulo
    return sin_avisos(cfg)
