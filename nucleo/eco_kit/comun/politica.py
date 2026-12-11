"""Política de permisos por rol: decide, para una acción de un agente, si se permite, se prohíbe o se pide.

Es lógica pura (sin sistema operativo): la usa el hook PreToolUse (mac/permisos.py), que es la autoridad.
Medido en la etapa 0: el modo dontAsk deja pasar por su cuenta algunas órdenes de solo lectura, así que
la decisión explícita la toma este módulo para cada acción.
"""
import fnmatch, hashlib, json, os, re, shlex
from ..motores import base as _motores
from . import sesiones as _sesiones

PERMITIR, PROHIBIR, PEDIR = "permitir", "prohibir", "pedir"
COORD, DUENO = "coordinador", "dueno"

# fase 3: el binario del motor y el de las sesiones los aporta cada adaptador (motores/*.py, comun/sesiones_*.py)
BASH_PROHIBIDAS = set(_motores.juntar("BINARIOS")) | set(_sesiones.binarios()) | {"launchctl", "sudo", "su", "curl", "wget", "ssh", "scp", "sftp", "nc", "ncat",
                   "telnet", "osascript", "security", "defaults", "chmod", "chown", "kill", "killall", "pkill", "crontab"}
BASH_INTERPRETES = {"python", "python3", "node", "bun", "deno", "bash", "sh", "zsh", "perl", "ruby", "php", "awk", "sed",
                    "xargs", "env", "eval", "exec", "source", ".", "open", "git", "npm", "npx", "pip", "pip3", "brew", "make"}
BASH_ENCADENA = (";", "|", "&", "`", "$(", "<", ">", "\n", "\r")
# 1.2.0b: redirecciones inofensivas que se ignoran, operadores de cadena que se parten y prefijo transparente
BASH_REDIR_INOFENSIVA = re.compile(r"(?<![<>&\w])(?:[12]?>\s*/dev/null|2>&1)(?=\s|$|[|;&])")
BASH_LECTURA = {"ls", "cat", "grep", "head", "tail", "wc", "pwd", "date", "echo", "file", "stat", "diff", "sort", "uniq",
                "cut", "du", "df", "basename", "dirname", "which", "whoami", "uname", "true",
                "find", "paste", "nl", "tr", "column", "shasum", "od", "strings", "realpath", "readlink", "printf"}  # 1.2.2
FIND_ACTUA = {"-exec", "-execdir", "-ok", "-okdir", "-delete", "-fprint", "-fprint0", "-fprintf", "-fls"}  # find que actúa pide
ECO_TODOS = {("decir",), ("buscar",), ("handoff", "revisar"), ("permiso", "pedir"), ("permiso", "listar"),
             ("cerebro", "revisar"), ("cerebro", "pendientes"),
             ("tarea",), ("sesion", "estado"), ("handoff",),
             ("skill", "proponer")}  # 1.2.1: autonomía (las tareas de otro agente las frena tareas.py). Fase 7: proponer una skill solo deja un pedido para el dueño
ECO_COORD = ECO_TODOS | {("tarea",), ("estado", "publicar"), ("permiso", "resolver"), ("memoria", "reponer"), ("dueno", "leer"), ("dueno", "visto"),
                         ("memoria", "guardia"), ("sesion", "estado"), ("actualizar",), ("probar",), ("medir",),
                         ("cerebro", "marcar"), ("agente", "proponer"), ("cerebro", "duplicados")}  # fase 7: el coordinador propone agentes; crearlos lo aprueba el dueño
ECO_AUDITOR = ECO_TODOS | {("sesion", "estado"), ("tarea", "listar"), ("cerebro", "duplicados")}  # 9-dic: informe de duplicados
SIEMPRE = {"TodoWrite", "Skill", "ListAgents", "SendMessage", "ToolSearch", "ExitPlanMode", "EnterPlanMode",
           "AskUserQuestion", "Agent", "Task", "TaskOutput", "TaskStop", "KillShell", "BashOutput",
           "CronCreate", "CronDelete", "CronList", "ScheduleWakeup", "PushNotification",
           "update_plan"}  # fase 8: el plan de trabajo del propio motor (no toca nada)
MCP_ECO = "mcp__eco__"  # fase 8: las herramientas del servidor MCP "eco" aplican la política adentro, operación por operación  # 1.2.1: recordatorios y vigilantes
BASH_COMO = {"Monitor"}  # 1.2.1: herramientas que corren una orden de shell: se evalúan como Bash
# fase 4: en Windows sin Git para Windows, el motor usa la herramienta PowerShell. Se evalúa con su propia lista (cerrada):
POWERSHELL = {"PowerShell"}
PS_PROHIBIDAS = {"invoke-webrequest", "iwr", "invoke-restmethod", "irm", "curl", "wget", "start-process", "saps", "start",
                 "invoke-expression", "iex", "invoke-command", "icm", "new-pssession", "enter-pssession", "schtasks", "reg",
                 "set-executionpolicy", "new-service", "set-service", "stop-process", "kill", "taskkill", "runas", "net", "netsh",
                 "set-acl", "icacls", "takeown", "cmdkey", "vaultcmd", "add-type", "new-object", "bitsadmin", "certutil",
                 "set-itemproperty", "new-itemproperty", "remove-itemproperty", "wsl", "bash", "ssh", "scp"}
PS_LECTURA = {"get-childitem", "gci", "ls", "dir", "get-content", "gc", "cat", "type", "select-string", "sls", "get-location",
              "pwd", "gl", "get-date", "write-output", "echo", "write-host", "test-path", "measure-object", "measure",
              "sort-object", "sort", "select-object", "select", "where-object", "where", "format-table", "ft", "format-list",
              "fl", "get-item", "gi", "resolve-path", "split-path", "join-path", "get-filehash", "out-string"}
# 1.2.1: escrituras de archivos por shell, permitidas solo dentro de las zonas donde el agente ya escribe
BASH_ESCRITURA = {"mkdir", "touch", "cp", "mv", "rm", "rmdir"}
# 1.2.1: intérpretes que pueden correr un script de una skill o del estudio (nunca -c ni código suelto)
BASH_SCRIPT = {"python", "python3", "node", "bun"}
# 1.2.1/1.2.2: el estudio multimedia y su carpeta de trabajo. En el kit eran rutas fijas de la instalación de
# un cliente; fase 3 (7e): son rutas opcionales de la configuración (`rutas.estudio`, `rutas.trabajos`), dentro de <raíz>.
# Sin configurarlas no se habilita nada. Las claves de trabajos/.claves no se leen nunca (se usan por variable).
EST_BIN = {"ffmpeg", "ffprobe", "whisper-cli"}  # binarios del estudio además de los estudio-*
PAQUETES = {"npm", "npx", "pip", "pip3", "uv"}  # paquetes en su carpeta o su venv (nunca globales)
PAQ_GLOBAL = {"-g", "--global", "--system", "--user", "--break-system-packages", "--prefix", "--target", "--root"}
CODIGO = (".py", ".mjs", ".js", ".ts", ".sh")  # 1.2.1: el código de sus skills no lo escribe el agente sin pedir
LECTORAS = {"Read", "Glob", "Grep", "NotebookRead"}
ESCRITORAS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
WEB = {"WebFetch", "WebSearch"}

# Zonas, relativas a la raíz. Las de escritura prohibida incluyen las de lectura prohibida.
NO_LEER = ("credenciales", "canales", "respaldo-git", "perfiles", "servicio.json", "servicio") + \
    _motores.juntar("NO_LEER")  # fase 3: la API local es del dueño; fase 8: las carpetas de sesión de cada motor
NO_ESCRIBIR = NO_LEER + ("kit", "config.json", "instalado.json", "plan.json", "PLAN.md", "plan.aprobado", "VOLVER-ATRAS.md",
                         "AUTORIZACION.md", "registro", "entrada", "permisos-ampliados", "cerebro/personas", "cerebro/sistema/kit",
                         ) + _motores.juntar("NO_ESCRIBIR")  # fase 3: la configuración común de cada motor


def huella(tool, entrada):
    """Identifica una acción exacta: sirve para juntar pedidos iguales y para los permisos de una vez."""
    if tool == "Bash":
        clave = (entrada or {}).get("command", "")
    elif tool in LECTORAS | ESCRITORAS:
        clave = _ruta_de(entrada)
    else:
        clave = json.dumps(entrada or {}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(f"{tool}\0{clave}".encode()).hexdigest()[:16]


def _resolver_sistema(host, puerto):
    """Todas las direcciones a las que resuelve el nombre (texto). Lanza OSError si no resuelve."""
    import socket
    return [x[4][0].split("%")[0] for x in socket.getaddrinfo(host, puerto, proto=socket.IPPROTO_TCP)]


resolver = _resolver_sistema  # inyectable: las pruebas ponen un doble y nunca usan DNS real


def url_permitida(url):
    """E9 (PLAN 5): (True, "") si la URL va a internet; (False, motivo) si apunta a la red interna o no es http(s).

    Niega: loopback (127/8, ::1, localhost), privadas (10/8, 172.16/12, 192.168/16, fc00::/7, 100.64/10), link-local y
    metadatos (169.254/16, fe80::/10), 0.0.0.0 y ::, y todo lo que no es una dirección global. Entiende las escrituras
    raras de IPv4 (decimal 2130706433, octal 0177.0.0.1, hexadecimal 0x7f000001, que acepta inet_aton), IPv4 mapeada en
    IPv6 (::ffff:127.0.0.1) y resuelve los nombres con `resolver`: revisa TODAS las direcciones que devuelven. Un nombre que no
    resuelve se niega: la descarga igual fallaría y, si resolviera después, sería la ventana del DNS rebinding. Usuario@host, no.
    Lo que la herramienta siga por una redirección no lo ve la política (riesgo residual, THREAT-MODEL.md)."""
    import ipaddress, socket, urllib.parse
    if not isinstance(url, str) or not url or len(url) > 4000 or any(c in url for c in "\r\n\0\\"):
        return False, "URL vacía o con caracteres no permitidos"
    try:
        u = urllib.parse.urlsplit(url.strip())
        puerto = u.port
    except ValueError:
        return False, "URL mal formada"
    if u.scheme.lower() not in ("http", "https"):
        return False, f"solo http o https (no {u.scheme or 'sin esquema'})"
    if "@" in u.netloc:
        return False, "la URL trae usuario@host"
    host = (u.hostname or "").rstrip(".").lower()
    if not host:
        return False, "la URL no tiene host"
    if host == "localhost" or host.endswith(".localhost"):
        return False, "localhost es esta máquina"

    def es_global(ip):
        if ip.version == 6 and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        if ip.version == 6 and ip.sixtofour:
            ip = ip.sixtofour
        return ip.is_global and not ip.is_multicast

    try:
        ips = [ipaddress.ip_address(host)]
    except ValueError:
        try:
            ips = [ipaddress.IPv4Address(socket.inet_aton(host))]  # decimal, octal o hexadecimal
        except OSError:
            try:
                ips = list({ipaddress.ip_address(x) for x in resolver(host, puerto or 443)})
            except (OSError, UnicodeError, ValueError):
                return False, "el nombre no resuelve: no se puede comprobar adónde va"
    malas = [str(ip) for ip in ips if not es_global(ip)]
    if malas or not ips:
        return False, f"apunta a la red interna o a esta máquina ({', '.join(malas[:3])})"
    return True, ""


def _ruta_de(entrada):
    e = entrada or {}
    return e.get("file_path") or e.get("notebook_path") or e.get("path") or ""


def _dentro(ruta, base):
    if not base:
        return False  # fase 3: una ruta opcional que no se configuró no contiene nada
    ruta, base = os.path.realpath(ruta), os.path.realpath(base)
    return ruta == base or ruta.startswith(base + os.sep)


class Politica:
    def __init__(self, cfg, agente, cwd=None):
        self.cfg, self.n = cfg, agente
        self.a = cfg.agente(agente)
        self.rol = self.a["rol"]
        self.admin = bool(self.a.get("admin"))
        self.mcp_propios = bool(self.a.get("mcp_propios"))
        self.cwd = cwd or cfg.carpeta_agente(agente)
        self.propias = [cfg.carpeta_agente(agente), cfg.memoria(agente)]
        self.ajenas = [p for o in cfg.nombres() if o != agente for p in (cfg.carpeta_agente(o), cfg.memoria(o))]
        self.mod = _motores.modulo(self.a.get("motor") or _motores.por_defecto())
        self.estudio = cfg.ruta_opcional("estudio")
        self.trabajos = cfg.ruta_opcional("trabajos")
        self.claves = os.path.join(self.trabajos, ".claves") if self.trabajos else None
        self.entorno = os.path.join(self.estudio, "entorno.sh") if self.estudio else None

    # --- zonas ---
    def _abs(self, ruta):
        return ruta if os.path.isabs(ruta) else os.path.join(self.cwd, ruta)

    def _en(self, ruta, zonas):
        real, raiz = os.path.realpath(ruta), os.path.realpath(self.cfg.raiz)
        if "kit" in zonas and real.startswith(raiz + os.sep) and real[len(raiz) + 1:].split(os.sep)[0].startswith("kit.anterior"):
            return True
        return any(_dentro(ruta, self.cfg.r(*z.split("/"))) for z in zonas)

    def puede_leer(self, ruta):
        ruta = self._abs(ruta)
        if self._en(ruta, NO_LEER) or _dentro(ruta, self.claves):
            return PROHIBIR
        if any(_dentro(ruta, p) for p in self.propias) or _dentro(ruta, self.trabajos):
            return PERMITIR
        for z in ("cerebro", "kit") + _motores.juntar("SOLO_LECTURA"):
            if _dentro(ruta, self.cfg.r(*z.split("/"))):
                return PERMITIR
        if any(_dentro(ruta, f) for f in self.cfg.cerebro.get("fuentes") or []):
            return PERMITIR  # 1.2.0: fuentes del cerebro (solo lectura; fuera de la raíz)
        if _dentro(ruta, self.estudio):
            return PERMITIR  # 1.2.1: el estudio multimedia (herramientas de root, sin datos)
        if _dentro(ruta, self.mod.temporal_propio()):
            return PERMITIR  # 1.2.2: las salidas de sus propias tareas en segundo plano (del motor)
        if self.rol in ("coordinador", "auditor"):
            if any(_dentro(ruta, p) for p in self.ajenas) or any(_dentro(ruta, self.cfg.r(z)) for z in ("registro", "auditoria")):
                return PERMITIR
        return PEDIR

    def puede_escribir(self, ruta):
        ruta = self._abs(ruta)
        if self._en(ruta, NO_ESCRIBIR) or any(_dentro(ruta, p) for p in self.ajenas) or _dentro(ruta, self.claves):
            return PROHIBIR
        if os.path.realpath(ruta) == os.path.realpath(self.mod.instrucciones(self.cfg, self.n)):
            return PROHIBIR  # nadie cambia sus propias instrucciones
        if _dentro(ruta, self.cfg.memoria(self.n)):
            return PERMITIR
        if _dentro(ruta, os.path.join(self.mod.dir_propio(self.cfg, self.n), "skills")):
            return PROHIBIR  # fase 7, E6: sus skills las instala el núcleo cuando el dueño aprueba una propuesta; el agente no escribe ahí
        if _dentro(ruta, self.mod.dir_propio(self.cfg, self.n)) and \
                (not self.mcp_propios or os.path.realpath(ruta).endswith(CODIGO)):
            return PEDIR  # 1.2.1: sus skills y su configuración no las cambia el propio agente (los scripts de skills corren sin pedir)
        if self.rol == "auditor":
            return PERMITIR if _dentro(ruta, self.cfg.r("auditoria")) else PEDIR
        if _dentro(ruta, self.cfg.carpeta_agente(self.n)) or _dentro(ruta, self.trabajos):
            return PERMITIR  # 1.2.2: también la carpeta de trabajo del estudio
        if self.rol == "coordinador" and _dentro(ruta, self.cfg.r("cerebro")):
            return PERMITIR
        if self.rol == "area" and _dentro(ruta, self.cfg.r("cerebro")):
            return PERMITIR  # 1.2.1: las áreas escriben en el cerebro (salvo personas y sistema/kit, que siguen en NO_ESCRIBIR)
        if any(_dentro(ruta, f) for f in self.cfg.cerebro.get("fuentes") or []):
            return PROHIBIR  # las fuentes son de solo lectura
        return PEDIR

    # --- Bash ---
    def _eco(self, palabras):
        sub = tuple(palabras[1:3])
        if not sub:
            return PEDIR
        permitidos = {"coordinador": ECO_COORD, "auditor": ECO_AUDITOR}.get(self.rol, ECO_TODOS)
        if sub[:1] in permitidos or sub in permitidos:
            return PERMITIR
        if sub[0] in ("instalar", "desinstalar", "credencial", "latido", "avisar") or sub[:2] in (("sesion", "abrir"), ("sesion", "cerrar")):
            return PROHIBIR
        return PEDIR

    def bash(self, orden):
        """Devuelve (decisión, clase)."""
        if "$(" in orden or "`" in orden or "<(" in orden:
            return self._con_prohibidas(orden, (PEDIR, DUENO))
        try:
            lex = shlex.shlex(BASH_REDIR_INOFENSIVA.sub(" ", orden), posix=True, punctuation_chars=True)  # 1.2.2: 2>/dev/null, 2>&1
            lex.whitespace_split = True
            fichas = list(lex)
        except ValueError:
            return PEDIR, DUENO
        segmentos, actual, redir = [], [], False
        for f in fichas:
            if f and all(c in ";&|" for c in f):
                if f == "&":
                    redir = True
                segmentos.append(actual)
                actual = []
            elif f and all(c in "<>()" for c in f):
                redir = True
                actual.append(f)
            else:
                actual.append(f)
        segmentos.append(actual)
        peor, clase = PERMITIR, COORD
        for seg in [s for s in segmentos if s]:
            d, c = self._segmento(seg)
            if d == PROHIBIR:
                return PROHIBIR, None
            if d == PEDIR:
                peor = PEDIR
                if c == DUENO:
                    clase = DUENO
        if redir and peor != PROHIBIR:
            peor, clase = PEDIR, DUENO
        return peor, (clase if peor == PEDIR else None)

    def _con_prohibidas(self, orden, si_no):
        for palabra in orden.replace("(", " ").replace(";", " ").replace("|", " ").replace("`", " ").replace("$", " ").split():
            if os.path.basename(palabra) in BASH_PROHIBIDAS:
                return PROHIBIR, None
        return si_no

    def _segmento(self, seg):
        if "=" in seg[0] and not seg[0].startswith(("/", ".")):
            return PEDIR, DUENO  # asignación de variable delante de la orden
        base = os.path.basename(seg[0])
        if base in BASH_PROHIBIDAS:
            return PROHIBIR, None
        es_eco = base == "eco" and (seg[0] == "eco" or os.path.realpath(seg[0]) == os.path.realpath(self.cfg.r("kit", "eco")))
        if es_eco:
            d = self._eco(seg)
            return d, (COORD if d == PEDIR else None)
        if self.claves and any(_dentro(self._abs(a), self.claves) for a in seg[1:] if "/" in a or a.startswith(".")):
            return PROHIBIR, None  # 1.2.2: las claves del estudio se usan por variable, nunca se leen
        if self.entorno and base in (".", "source") and "/" not in seg[0] and seg[1:] == [self.entorno]:
            return PERMITIR, None  # 1.2.2: cargar el entorno del estudio
        if self._es_del_estudio(seg[0]):
            return PERMITIR, None  # 1.2.2: los estudio-* y sus binarios (las rutas de salida las cuida el propio usuario del estudio)
        if base in BASH_ESCRITURA and "/" not in seg[0]:
            return self._escritura(base, seg)
        if (base in BASH_SCRIPT and "/" not in seg[0]) or self._es_python_del_area(seg[0]):
            resto = [a for a in seg[1:] if a != "-B"]
            if resto and not resto[0].startswith("-") and self._es_script_permitido(resto[0]):
                return PERMITIR, None
            if re.fullmatch(r"python(3(\.\d+)?)?", base) and self._python_libre(resto):
                return PERMITIR, None  # 1.2.2b: python3 -c y python3 -m venv dentro de su carpeta o la del estudio
        if self._es_paquete_del_area(seg):
            return PERMITIR, None  # 1.2.2: paquetes en su carpeta o su venv
        if base in BASH_INTERPRETES or "/" in seg[0]:
            return PEDIR, DUENO
        if base in BASH_LECTURA:
            if base == "find" and any(a in FIND_ACTUA for a in seg[1:]):
                return PEDIR, COORD
            peor = PERMITIR
            for arg in seg[1:]:
                if arg.startswith("-") or arg in ("<", ">", "(", ")"):
                    continue
                if "/" in arg or os.path.exists(self._abs(arg)):
                    d = self.puede_leer(arg)
                    if d == PROHIBIR:
                        return PROHIBIR, None
                    if d == PEDIR:
                        peor = PEDIR
            return peor, (COORD if peor == PEDIR else None)
        return PEDIR, COORD

    def _raices_propias(self):
        return [os.path.realpath(p) for p in (self.cfg.carpeta_agente(self.n), self.cfg.memoria(self.n), self.cfg.r("cerebro"))]

    def _escritura(self, base, seg):
        """1.2.1: mkdir, touch, cp, mv, rm y rmdir dentro de donde el agente ya escribe. Borrar fuera de su área pide permiso."""
        args = [a for a in seg[1:] if not a.startswith("-")]
        if not args or any(a in ("<", ">", "(", ")") for a in args):
            return PEDIR, COORD
        destinos, fuentes = args, []
        if base in ("cp", "mv") and len(args) >= 2:
            destinos, fuentes = args[-1:], args[:-1]
            if base == "mv":
                destinos = args  # mover también borra el origen
        peor = PERMITIR
        for f in fuentes:
            d = self.puede_leer(f)
            if d == PROHIBIR:
                return PROHIBIR, None
            if d == PEDIR:
                peor = PEDIR
        for a in destinos:
            real = os.path.realpath(self._abs(a))
            if base in ("rm", "rmdir", "mv") and any(real == r or r.startswith(real + os.sep) for r in self._raices_propias()):
                return PEDIR, DUENO  # nunca borrar la carpeta del agente, su memoria ni el cerebro enteros
            d = self.puede_escribir(a)
            if d == PROHIBIR:
                return PROHIBIR, None
            if d == PEDIR:
                peor = PEDIR
        return peor, (COORD if peor == PEDIR else None)

    def _es_script_permitido(self, script):
        """1.2.1: un script de una skill del agente, de las skills compartidas o del estudio."""
        real = os.path.realpath(self._abs(script))
        if not real.endswith(CODIGO):
            return False
        bases = [self.cfg.r(*z.split("/")) for z in _motores.juntar("DIR_SKILLS_LISTA")] + \
                [self.estudio, os.path.join(self.mod.dir_propio(self.cfg, self.n), "skills"),
                 self.cfg.carpeta_agente(self.n), self.trabajos]  # 1.2.2: también sus scripts en su carpeta y en la del estudio
        return any(_dentro(real, b) for b in bases) and not _dentro(real, self.claves)

    def _python_libre(self, resto):
        """1.2.2b (decisión del dueño): `python3 -c "..."` parado en su carpeta o en la del estudio, y `python3 -m venv <destino>`
        con el destino dentro de esas zonas. Mismo alcance que correr un script propio de su carpeta."""
        zonas = self._zonas_del_area()
        if resto[:1] == ["-c"] and len(resto) >= 2:
            return any(_dentro(self.cwd, b) for b in zonas)
        if resto[:2] == ["-m", "venv"]:
            dest = [a for a in resto[2:] if not a.startswith("-")]
            return len(dest) == 1 and ".." not in dest[0] and any(_dentro(self._abs(dest[0]), b) for b in zonas)
        return False

    def _zonas_del_area(self):
        return [z for z in (self.cfg.carpeta_agente(self.n), self.trabajos) if z]

    def _es_del_estudio(self, tok0):
        """1.2.2: estudio-* o ffmpeg/ffprobe/whisper-cli del estudio, por nombre (con entorno.sh cargado) o por su ruta."""
        if "/" in tok0:
            n = os.path.normpath(tok0)  # sin realpath: los binarios del estudio pueden ser enlaces
            return bool(self.estudio) and ".." not in tok0 and os.path.dirname(n) == os.path.join(self.estudio, "bin") and \
                (os.path.basename(n).startswith("estudio-") or os.path.basename(n) in EST_BIN)
        return bool(self.estudio) and tok0.startswith("estudio-") and os.path.isfile(os.path.join(self.estudio, "bin", tok0))

    def _es_python_del_area(self, tok0):
        """1.2.2: el python de un venv del estudio, de su carpeta o de la carpeta de trabajo del estudio."""
        if "/" not in tok0 or ".." in tok0:
            return False
        nombre = os.path.basename(tok0)
        if not re.fullmatch(r"python(3(\.\d+)?)?", nombre) or os.path.basename(os.path.dirname(tok0)) != "bin":
            return False
        absoluto = os.path.normpath(self._abs(tok0))  # sin realpath: el python de un venv es un enlace al python base
        return any(absoluto.startswith(os.path.normpath(b) + os.sep) for b in ([os.path.join(self.estudio, "venvs")] if self.estudio else []) + self._zonas_del_area())

    def _es_paquete_del_area(self, seg):
        """1.2.2: npm/npx/pip/uv parado en su carpeta o en la del estudio, o el pip de un venv suyo; nunca global ni de sistema."""
        tok0, base = seg[0], os.path.basename(seg[0])
        if base not in PAQUETES or any(a in PAQ_GLOBAL or a.split("=")[0] in PAQ_GLOBAL for a in seg[1:]):
            return False
        if "/" in tok0:
            a = os.path.normpath(self._abs(tok0))
            return ".." not in tok0 and any(a.startswith(os.path.normpath(b) + os.sep) for b in self._zonas_del_area())
        return any(_dentro(self.cwd, b) for b in self._zonas_del_area())

    # --- ampliaciones ---
    def _ampliaciones(self):
        reglas = list(self.a.get("permisos_extra") or [])
        try:
            with open(self.cfg.r("permisos-ampliados", f"{self.n}.json")) as f:
                reglas += [r for r in json.load(f) if isinstance(r, dict)]
        except (OSError, ValueError):
            pass
        return reglas

    def _bash_ampliado(self, orden):
        """1.2.0a/b/1.2.1: una ampliación de Bash cubre órdenes sueltas. Se ignoran 2>/dev/null, >/dev/null y 2>&1; una cadena con
        |, &&, || o ; (fuera de comillas) se parte y pasa solo si CADA parte está cubierta por una ampliación o es una lectura
        permitida. Nunca con $(, backticks ni saltos de línea (ni entre comillas), ni con <, > a un archivo, & suelto o paréntesis;
        nunca con palabras prohibidas; el ejecutable tiene que ser una ruta limpia. Prefijo transparente: time / /usr/bin/time."""
        pats = [r.get("patron", "*") for r in self._ampliaciones() if r.get("herramienta") == "Bash"]
        if not pats or self._con_prohibidas(orden, None) is not None:
            return False
        if any(c in orden for c in ("`", "$(", "\n", "\r")):
            return False
        try:
            lex = shlex.shlex(BASH_REDIR_INOFENSIVA.sub(" ", orden), posix=True, punctuation_chars=True)
            lex.whitespace_split = True
            fichas = list(lex)
        except ValueError:
            return False
        segmentos, actual = [], []
        for f in fichas:
            if f and all(c in ";&|<>()" for c in f):
                if f not in (";", "|", "&&", "||"):
                    return False  # & suelto, redirección a archivo o subshell
                segmentos.append(actual)
                actual = []
            else:
                actual.append(f)
        segmentos.append(actual)
        for seg in segmentos:
            if seg[:1] in (["time"], ["/usr/bin/time"]):
                seg = seg[1:]
                if seg[:1] == ["-p"]:
                    seg = seg[1:]
            if not seg:
                return False
            tok0 = seg[0]  # el * de fnmatch acepta / y ..: el ejecutable tiene que ser una ruta limpia
            if ".." in tok0 or os.path.normpath(tok0) != tok0:
                return False
            texto = " ".join(seg)
            if any(fnmatch.fnmatchcase(texto, p) for p in pats):
                continue
            if os.path.basename(tok0) in BASH_LECTURA and "/" not in tok0 and self._segmento(seg)[0] == PERMITIR:
                continue
            return False
        return True

    def _ampliado(self, tool, entrada):
        for r in self._ampliaciones():
            if r.get("herramienta") != tool:
                continue
            pat = r.get("patron", "*")
            if tool == "Bash":
                return self._bash_ampliado((entrada or {}).get("command", ""))
            elif tool in LECTORAS | ESCRITORAS:
                objetivo = os.path.realpath(self._abs(_ruta_de(entrada) or "."))
            else:
                objetivo = "*"
                pat = "*"
            if fnmatch.fnmatchcase(objetivo, pat):
                return True
        return False

    # --- entrada principal ---
    def evaluar(self, tool, entrada):
        """Devuelve (decisión, clase, motivo). clase: quién puede aprobar un pedido (coordinador o dueno).

        Fase 3: encima de la política del kit van dos capas que SOLO restringen (nunca aflojan una negación):
        el catálogo de herramientas (comun/herramientas.py) y el nivel del agente (lee, pide, libre; ver API.md)."""
        if tool == "WebFetch":  # E9: antes que todo, también para el admin
            ok, por_que = url_permitida((entrada or {}).get("url", ""))
            if not ok:
                return PROHIBIR, None, f"red interna (E9): {por_que}"
        if self.a.get("codigo", True) is False and (tool in ("Bash",) or tool in BASH_COMO or tool in POWERSHELL) \
                and not self._solo_eco((entrada or {}).get("command", "")):
            return PROHIBIR, None, "sin herramienta de comandos (codigo apagado en su ficha)"  # pedido 10, criterio 53
        d, clase, motivo = self._evaluar_kit(tool, entrada or {})
        if d != PERMITIR or motivo in ("ampliación del perfil", "admin"):
            return d, clase, motivo
        from . import herramientas
        if not herramientas.permite_herramienta(self.a, tool):
            return PEDIR, DUENO, "herramienta apagada en su ficha"
        if tool == "Bash" and not self._eco_permitido_por_catalogo((entrada or {}).get("command", "")):
            return PEDIR, DUENO, "herramienta apagada en su ficha"
        nivel = self.a.get("nivel", "libre")
        if nivel != "libre" and self._es_cambio(tool, entrada or {}):
            return PEDIR, (DUENO if nivel == "lee" or self.n == self.cfg.coordinador else COORD), f"nivel {nivel}: cambiar pide permiso"
        return d, clase, motivo

    def _solo_eco(self, orden):
        """Pedido 10: sin `codigo`, solo pasan órdenes que son todas `eco ...` (el comando del kit, por nombre o por su ruta
        en <raíz>/kit), sin sustituciones ni redirecciones. Un script propio llamado eco no cuenta."""
        if not orden.strip() or any(x in orden for x in ("`", "$(", "<", ">", "\n", "\r", "&")):
            return False
        try:
            lex = shlex.shlex(orden, posix=True, punctuation_chars=True)
            lex.whitespace_split = True
            toks = list(lex)
        except ValueError:
            return False
        seg = []
        for t in toks + [";"]:
            if t in (";", "|", "||", "&&"):
                if seg and seg[0] not in ("eco", self.cfg.r("kit", "eco")):
                    return False
                seg = []
            else:
                seg.append(t)
        return True

    def _eco_permitido_por_catalogo(self, orden):
        from . import herramientas
        try:
            lex = shlex.shlex(orden, posix=True, punctuation_chars=True)
            lex.whitespace_split = True
            toks = list(lex)
        except ValueError:
            return True
        for i, t in enumerate(toks):
            if os.path.basename(t) == "eco" and (i == 0 or toks[i - 1] in (";", "&&", "||", "|")):
                sub = tuple(x for x in toks[i + 1:i + 3] if not x.startswith("-"))
                if not herramientas.permite_eco(self.a, sub):
                    return False
        return True

    def _es_cambio(self, tool, entrada):
        """True si la acción cambia algo: escribir fuera de su memoria o una orden de shell que no es de solo lectura."""
        if tool in ESCRITORAS:
            return not _dentro(self._abs(_ruta_de(entrada) or self.cwd), self.cfg.memoria(self.n))
        if tool != "Bash":
            return False
        try:
            lex = shlex.shlex(BASH_REDIR_INOFENSIVA.sub(" ", entrada.get("command", "")), posix=True, punctuation_chars=True)
            lex.whitespace_split = True
            toks = list(lex)
        except ValueError:
            return True
        seg = []
        for t in toks + [";"]:
            if t in (";", "&&", "||", "|", "&"):
                if seg:
                    base = os.path.basename(seg[0])
                    if base == "eco":
                        pass  # las órdenes de eco ya las gobierna su propia lista
                    elif base not in BASH_LECTURA or (base == "find" and any(a in FIND_ACTUA for a in seg[1:])):
                        return True
                seg = []
            else:
                seg.append(t)
        return False

    def powershell(self, orden):
        """Una orden de la herramienta PowerShell. Lista cerrada: lo prohibido para Bash también lo está aquí; las de solo
        lectura revisan sus rutas como Read; `eco ...` se evalúa como en Bash; todo lo demás pide al dueño."""
        orden = (orden or "").strip()
        if not orden or len(orden) > 8000:
            return PEDIR, DUENO
        if any(x in orden for x in ("`", "$(", "@(", "&{", "${", "\n", "\r")) or re.search(r"(^|[\s;|])&\s", orden):
            return PEDIR, DUENO  # subexpresiones, invocación y saltos: no se analizan, se piden
        peor = PERMITIR
        for seg in re.split(r"\s*(?:;|\|\||&&|\|)\s*", orden):
            if not seg:
                continue
            try:
                partes = shlex.split(seg, posix=False)
            except ValueError:
                return PEDIR, DUENO
            if not partes:
                continue
            cab = os.path.basename(partes[0].strip("'\"")).lower()
            cab = cab[:-4] if cab.endswith((".exe", ".cmd", ".bat", ".ps1")) else cab
            if cab in PS_PROHIBIDAS or cab in {b.lower() for b in BASH_PROHIBIDAS}:
                return PROHIBIR, None
            if cab == "eco":
                d, c = self.bash(seg.replace("\\", "/"))
            elif cab in PS_LECTURA:
                d, c = PERMITIR, None
                for a in partes[1:]:
                    a = a.strip("'\"")
                    if a.startswith("-") or not a:
                        continue
                    r = self.puede_leer(a)
                    if r == PROHIBIR:
                        return PROHIBIR, None
                    if r == PEDIR:
                        d, c = PEDIR, COORD
            else:
                d, c = PEDIR, DUENO
            if d == PROHIBIR:
                return PROHIBIR, None
            if d == PEDIR and peor == PERMITIR:
                peor, clase = PEDIR, c
            elif d == PEDIR and c == DUENO:
                clase = DUENO
        return (peor, clase) if peor == PEDIR else (PERMITIR, None)

    def _evaluar_kit(self, tool, entrada):
        if tool in SIEMPRE or tool.startswith("mcp__plugin_telegram_telegram__"):
            return PERMITIR, None, "herramienta de fábrica"
        if self.admin:  # 1.1.0: el admin hace todo dentro del usuario; la web, salvo que la instalación la cierre (admin_web: false)
            if tool in WEB and not self.a.get("admin_web", True):
                return (PERMITIR, None, "ampliación del perfil") if self._ampliado(tool, entrada) else (PEDIR, DUENO, "web (admin, cerrada)")
            return PERMITIR, None, "admin"
        if self.mcp_propios and tool.startswith("mcp__"):
            return PERMITIR, None, "MCP propio del agente"
        if tool in BASH_COMO:  # 1.2.1
            tool, entrada = "Bash", {"command": entrada.get("command", "")}
        if tool.startswith(MCP_ECO):
            return PERMITIR, None, "servidor eco (la política se aplica adentro)"
        if tool == "apply_patch":  # fase 8: las ediciones de Codex; cada archivo del parche se evalúa como una escritura
            rutas = re.findall(r"^\*\*\* (?:Add|Update|Delete) File: (.+)$", str((entrada or {}).get("input") or (entrada or {}).get("patch")
                                                                                  or (entrada or {}).get("command") or ""), re.M)
            if not rutas:
                return PEDIR, DUENO, "parche sin archivos reconocibles"
            peor = PERMITIR
            for r in rutas:
                d = self.puede_escribir(r.strip())
                if d == PROHIBIR:
                    return PROHIBIR, None, "escritura"
                if d == PEDIR:
                    peor = PEDIR
            return (peor, COORD if peor == PEDIR else None, "escritura")
        if tool in POWERSHELL:  # fase 4: Windows sin Git para Windows
            d, clase = self.powershell(entrada.get("command", ""))
            if d == PEDIR and self._ampliado("Bash", {"command": entrada.get("command", "")}):
                return PERMITIR, None, "ampliación del perfil"
            if d == PEDIR and self.n == self.cfg.coordinador:
                clase = DUENO
            return d, (clase if d == PEDIR else None), "orden de PowerShell"
        if tool == "Bash":
            d, clase = self.bash(entrada.get("command", ""))
            motivo = "orden de Bash"
        elif tool in LECTORAS:
            d, clase, motivo = self.puede_leer(_ruta_de(entrada) or self.cwd), COORD, "lectura"
        elif tool in ESCRITORAS:
            d, clase, motivo = self.puede_escribir(_ruta_de(entrada) or self.cwd), COORD, "escritura"
        elif tool in WEB:
            d, clase, motivo = PERMITIR, COORD, "web"  # 1.2.1: buscar y leer en la web no pide permiso
        else:
            d, clase, motivo = PEDIR, DUENO, "herramienta fuera del perfil"
        if d == PEDIR and self._ampliado(tool, entrada):
            return PERMITIR, None, "ampliación del perfil"
        if d == PEDIR and self.n == self.cfg.coordinador:
            clase = DUENO  # el coordinador no se aprueba a sí mismo
        return d, (clase if d == PEDIR else None), motivo


def reservada_al_dueno(cfg, agente, tool, entrada):
    """True si el coordinador no puede aprobar esta acción por su cuenta."""
    d, clase, _ = Politica(cfg, agente).evaluar(tool, entrada)
    return d == PROHIBIR or clase == DUENO
