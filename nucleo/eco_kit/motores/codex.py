"""Adaptador de Codex (fase 8, PLAN 2.3). Es el ÚNICO módulo del núcleo que conoce el binario `codex`, sus archivos de
instrucciones (AGENTS.md), su carpeta de configuración (CODEX_HOME) y sus eventos.

Sin sesión viva: cada mensaje es un turno de `codex exec --json` (el primero) o `codex exec resume <id> --json` (los demás).
- Despierto = marcado despierto en registro/codex/<agente>.json; trabajando = hay un turno en curso (su pid vive).
  Dormir y despertar (PLAN 2.6) solo cambian esa marca: no hay proceso que cerrar. Un turno a la vez por agente.
- CODEX_HOME = la carpeta de la cuenta (<raíz>/codex-cuentas/<id>/, 700): ahí guarda Codex su sesión; el núcleo nunca la lee
  ni la copia. La configuración de cada agente es un perfil en esa carpeta (`-p agente-<n>`): el servidor MCP "eco" con su
  identidad y el hook PreToolUse que llama a la política del núcleo (`eco permiso evaluar --motor codex`).
- Permisos: el hook niega ("ask" no está soportado en Codex: pedir es negar y dejar el pedido) y, debajo, el sandbox de Codex
  según el nivel: read-only para "lee"; workspace-write para "pide" y "libre". OpenAI avisa que los hooks no son una frontera
  completa: la política se aplica además dentro del servidor MCP, paso por paso.
- Memoria: la misma carpeta que usa el agente con cualquier motor (base.memoria_comun): cambiar de motor no la toca.
Formatos según la documentación oficial (learn.chatgpt.com/docs/hooks y /non-interactive-mode, leídas el 27-nov) y la ayuda
de codex-cli 0.172.0. Lo que no se pudo ver sin una cuenta queda marcado "sin verificar".
"""
import json, os, re, shutil, signal, subprocess, sys, threading, time
from .base import Motor, A_CONTRATO
from .. import plataforma
from ..comun.salida import anotar

NOMBRE = "codex"
POR_DEFECTO = False
VERSION_MIN = "0.172.0"
BINARIOS = ("codex",)
INSTRUCCIONES = "AGENTS.md"
DIR_CUENTAS = "codex-cuentas"
HEREDADOS = ("AGENTS.md", "AGENTS.override.md", ".codex")   # lo que Codex carga de las carpetas superiores
NO_LEER = (DIR_CUENTAS,)                                     # ahí está la sesión de cada cuenta: ningún agente la lee
NO_ESCRIBIR = (DIR_CUENTAS,)
SOLO_LECTURA = ()
DIR_SKILLS_LISTA = ()
CARPETAS = ((DIR_CUENTAS, 0o700), ("registro/codex", 0o700))
EXCLUIR_GIT = ()
TIPOS_CUENTA = {"chatgpt": NOMBRE, "clave-openai": NOMBRE}   # PLAN 2.8
VAR_CLAVE = "CODEX_API_KEY"
SANDBOX = {"lee": "read-only", "pide": "workspace-write", "libre": "workspace-write"}
CUENTA_POR_DEFECTO = "principal"
SIN_CUPO = re.compile(r"usage limit|rate limit|limit reached|quota|too many requests|429", re.I)


def _pruebas(cfg):
    return (cfg.d.get("pruebas") or {}) if cfg is not None else {}


def binario(cfg=None):
    return _pruebas(cfg).get("codex_bin") or os.environ.get("ECO_CODEX_BIN") or plataforma.buscar("codex") or "codex"


def validar_config(d):
    return []


def memoria(cfg, n):
    from . import base
    return base.memoria_comun(cfg, n)


def instrucciones(cfg, n):
    return os.path.join(cfg.carpeta_agente(n), INSTRUCCIONES)


def dir_propio(cfg, n):
    return os.path.join(cfg.carpeta_agente(n), ".codex")


def temporal_propio():
    return None


def cuenta_de(cfg, n):
    """La cuenta con la que corre el agente: la activa (fase 8b, comun/cuentas.py) si es de este motor; si no, la primera de su
    respaldo que sea de este motor."""
    from ..comun import cuentas
    act, _ = cuentas.activa(cfg, n)
    tipos = {c["id"]: c["tipo"] for c in cfg.cuentas}
    if TIPOS_CUENTA.get(tipos.get(act)) == NOMBRE:
        return act
    for r in cfg.agente(n).get("respaldo") or []:
        if TIPOS_CUENTA.get(tipos.get(r.get("cuenta"))) == NOMBRE:
            return r["cuenta"]
    return CUENTA_POR_DEFECTO


def modelo_de(cfg, n):
    from ..comun import cuentas
    act, mod = cuentas.activa(cfg, n)
    tipos = {c["id"]: c["tipo"] for c in cfg.cuentas}
    if TIPOS_CUENTA.get(tipos.get(act)) == NOMBRE and mod:
        return mod
    for r in cfg.agente(n).get("respaldo") or []:
        if TIPOS_CUENTA.get(tipos.get(r.get("cuenta"))) == NOMBRE and r.get("modelo"):
            return r["modelo"]
    m = cfg.agente(n).get("modelo")
    return m if m and m not in ("opus", "sonnet", "haiku") else None


def dir_cuenta(cfg, cuenta):
    return cfg.r(DIR_CUENTAS, cuenta)


def _estado_ruta(cfg, n):
    return cfg.r("registro", "codex", f"{n}.json")


def _eventos_ruta(cfg, n):
    return cfg.r("registro", "codex", f"{n}.jsonl")


def _leer(cfg, n):
    try:
        with open(_estado_ruta(cfg, n)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _guardar(cfg, n, d):
    os.makedirs(os.path.dirname(_estado_ruta(cfg, n)), mode=0o700, exist_ok=True)
    with open(_estado_ruta(cfg, n) + ".tmp", "w") as f:
        json.dump(d, f)
    os.replace(_estado_ruta(cfg, n) + ".tmp", _estado_ruta(cfg, n))


def _vivo(pid):
    if not pid:
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    st = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(st) and not st.startswith("Z")


def eventos(cfg, n, desde=0):
    """Los eventos JSONL de los turnos del agente (registro/codex/<agente>.jsonl), desde el byte `desde`."""
    res = []
    try:
        with open(_eventos_ruta(cfg, n), errors="ignore") as f:
            f.seek(desde)
            for l in f:
                try:
                    res.append(json.loads(l))
                except ValueError:
                    continue
    except OSError:
        pass
    return res


def _ultimo_turno(cfg, n):
    st = _leer(cfg, n)
    return eventos(cfg, n, st.get("inicio_turno", 0))


def perfil_nombre(n):
    return f"agente-{n}"


def _toml(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, list):
        return "[" + ", ".join(_toml(x) for x in v) + "]"
    return json.dumps(str(v), ensure_ascii=False)  # una cadena JSON es una cadena básica válida de TOML


def perfil(cfg, n):
    """La configuración de Codex del agente: servidor MCP "eco" con su identidad y el hook de permisos. Va como perfil
    (`-p agente-<n>`) en la carpeta de la cuenta, en TOML; `codex-falso` lee la misma configuración en JSON."""
    a = cfg.agente(n)
    eco = cfg.r("kit", "eco")
    return {
        "_eco": {"agente": n, "rol": a["rol"], "generado_por": "eco instalar; no editar a mano"},
        "mcp_servers": {"eco": {"command": eco, "args": ["mcp"], "env": {"ECO_AGENTE": n, "ECO_RAIZ": cfg.raiz}}},
        "hooks": {"PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": f"{eco} permiso evaluar --motor {NOMBRE}",
                                                              "timeout": 20, "statusMessage": "Revisando el permiso"}]}]},
        "sandbox": SANDBOX[a.get("nivel", "pide")],
    }


def perfil_toml(p):
    lin = [f"# {p['_eco']['generado_por']} (agente {p['_eco']['agente']})"]
    for nombre, s in p["mcp_servers"].items():
        lin += [f"[mcp_servers.{nombre}]", f"command = {_toml(s['command'])}", f"args = {_toml(s['args'])}", "",
                f"[mcp_servers.{nombre}.env]"] + [f"{k} = {_toml(v)}" for k, v in s["env"].items()] + [""]
    for grupo in p["hooks"]["PreToolUse"]:
        lin += ["[[hooks.PreToolUse]]", f"matcher = {_toml(grupo['matcher'])}", ""]
        for h in grupo["hooks"]:
            lin += ["[[hooks.PreToolUse.hooks]]"] + [f"{k} = {_toml(v)}" for k, v in h.items()] + [""]
    return "\n".join(lin) + "\n"


def escribir_perfil(cfg, n):
    """Deja el perfil del agente en la carpeta de su cuenta (TOML para Codex y JSON para codex-falso)."""
    d = dir_cuenta(cfg, cuenta_de(cfg, n))
    os.makedirs(d, mode=0o700, exist_ok=True)
    os.chmod(d, 0o700)
    p = perfil(cfg, n)
    for ruta, txt in ((os.path.join(d, perfil_nombre(n) + ".config.toml"), perfil_toml(p)),
                      (os.path.join(d, perfil_nombre(n) + ".eco.json"), json.dumps(p, ensure_ascii=False, indent=1))):
        with open(ruta + ".tmp", "w") as f:
            f.write(txt)
        os.replace(ruta + ".tmp", ruta)
    return p


def negaciones(cfg):
    return []


def lint(p, cfg):
    problemas = []
    if "permiso evaluar" not in json.dumps((p.get("hooks") or {}).get("PreToolUse") or []):
        problemas.append("falta el hook de permisos")
    if p.get("sandbox") not in ("read-only", "workspace-write"):
        problemas.append("sandbox no válido")
    if "danger-full-access" in json.dumps(p) or "bypass-approvals" in json.dumps(p):
        problemas.append("el perfil menciona un modo sin permisos")
    return problemas


def archivos_comunes(cfg, plantilla, carpeta_kit):
    return []


def archivo_instrucciones(cfg, a, cuerpo, importar=(), kit=None):
    """AGENTS.md: Codex no importa archivos, así que va todo en uno (base.instrucciones_un_archivo: rol, ficha, cuerpo,
    reglas comunes y dónde está la memoria)."""
    from . import base
    return (f"agentes/{a['nombre']}/{INSTRUCCIONES}", base.instrucciones_un_archivo(cfg, a, cuerpo, importar, kit or cfg.r("kit")))


def instrucciones_de(cfg, n, kit=None):
    """(ruta relativa, texto) de AGENTS.md del agente, igual que el que escribe el instalador."""
    from . import base
    return archivo_instrucciones(cfg, cfg.agente(n), *base.partes_instrucciones(cfg, cfg.agente(n)), kit=kit)


def archivos(cfg, n, kit):
    """Pedido 2 de NexOS: [(ruta relativa a la raíz, texto)] de la configuración de Codex del agente: AGENTS.md (con las reglas
    comunes), el perfil con el MCP "eco" y el hook de permisos, y las skills comunes en <CODEX_HOME>/skills (la carpeta de
    la cuenta; "Installs into $CODEX_HOME/skills/<skill-name>", texto del binario 0.172.0)."""
    from . import base
    cuenta = os.path.relpath(dir_cuenta(cfg, cuenta_de(cfg, n)), cfg.raiz)
    p = perfil(cfg, n)
    res = [instrucciones_de(cfg, n, kit),
           (f"{cuenta}/{perfil_nombre(n)}.config.toml", perfil_toml(p)),
           (f"{cuenta}/{perfil_nombre(n)}.eco.json", json.dumps(p, ensure_ascii=False, indent=1))]
    res += [(f"{cuenta}/skills/{sk}/SKILL.md", txt) for sk, txt in base.comun(kit)["skills"]]
    return res


# --- inicio de sesión por dispositivo (NexOS 10g) ---
_logins = {}
URL_DISPOSITIVO = re.compile(r"https://auth\.openai\.com/codex/device\S*")
CODIGO_DISPOSITIVO = re.compile(r"^\s*([A-Z0-9]{4}-[A-Z0-9]{4,6})\s*$", re.M)


def orden_login(cfg, cuenta):
    """(orden, entorno) del flujo oficial por dispositivo en la carpeta de la cuenta. No lanza nada."""
    d = dir_cuenta(cfg, cuenta)
    return [binario(cfg), "login", "--device-auth"], {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": os.path.expanduser("~"),
                                                      "CODEX_HOME": d, "TERM": "dumb", "LANG": os.environ.get("LANG", "en_US.UTF-8")}


def iniciar_login(cfg, cuenta, espera_s=20):
    clave = (cfg.raiz, cuenta)
    lg = _logins.get(clave)
    if lg and lg["proc"].poll() is None:
        return estado_login(cfg, cuenta)
    d = dir_cuenta(cfg, cuenta)
    os.makedirs(d, mode=0o700, exist_ok=True)
    os.chmod(d, 0o700)
    orden, env = orden_login(cfg, cuenta)
    proc = subprocess.Popen(orden, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, env=env, cwd=d, start_new_session=True)
    lg = _logins[clave] = {"proc": proc, "texto": "", "url": None, "codigo": None, "listo": threading.Event()}

    def leer():
        for linea in proc.stdout:   # solo se guarda el enlace y el código; el resto de la salida se descarta
            lg["texto"] = (lg["texto"] + linea)[-2000:]
            u, c = URL_DISPOSITIVO.search(lg["texto"]), CODIGO_DISPOSITIVO.search(lg["texto"])
            if u and c and not lg["listo"].is_set():
                lg["url"], lg["codigo"] = u.group(0), c.group(1)
                lg["listo"].set()
        lg["texto"] = ""
        lg["listo"].set()
    threading.Thread(target=leer, daemon=True).start()
    lg["listo"].wait(espera_s)
    return estado_login(cfg, cuenta)


def estado_login(cfg, cuenta):
    """{sesion, esperando, url, codigo, error}: esperando mientras el login sigue abierto; error si terminó sin sesión."""
    lg = _logins.get((cfg.raiz, cuenta))
    ses = MOTOR.sesion_estado(cfg, cuenta)
    if not lg:
        return {"sesion": ses, "esperando": False, "url": None, "codigo": None, "error": False}
    vivo = lg["proc"].poll() is None
    return {"sesion": ses, "esperando": vivo and ses == "sin-sesion", "url": lg["url"] if vivo else None,
            "codigo": lg["codigo"] if vivo else None, "error": (not vivo) and ses == "sin-sesion"}


def cancelar_login(cfg, cuenta):
    lg = _logins.pop((cfg.raiz, cuenta), None)
    if lg and lg["proc"].poll() is None:
        lg["proc"].terminate()


def plugin_instalado(cfg):
    return True


def instalar_plugin(cfg):
    return True, "no hace falta"


def descripcion_plugin():
    return "Codex no tiene canal oficial: sus agentes usan el puente propio de Telegram."


def no_se_toca():
    return "`~/.codex` del usuario"


def procesos_abiertos():
    return len(subprocess.run(["pgrep", "-x", "codex"], capture_output=True, text=True).stdout.split())


def orden_sesion_instaladora(destino):
    return "codex"


def sembrar_confianza(cfg):
    return None


def hay_conversacion(cfg, n):
    return bool(_leer(cfg, n).get("thread_id"))


def cuenta_iniciada(cfg):
    return False  # no hay carpeta común con sesión: cada cuenta tiene la suya (codex-cuentas/<id>/)


def dentro(cfg, n):
    print("Codex no tiene sesión viva: los mensajes van por turnos (codex exec).")
    return 1


def orden_turno(cfg, n, cuenta=None):
    """La orden del turno (lista de argumentos, nunca texto de shell). El mensaje va por la entrada estándar."""
    a = cfg.agente(n)
    st = _leer(cfg, n)
    args = [binario(cfg), "exec", "--json", "--skip-git-repo-check", "-C", cfg.carpeta_agente(n), "-s", SANDBOX[a.get("nivel", "pide")],
            "-p", perfil_nombre(n), "--dangerously-bypass-hook-trust",  # la app escribe y revisa sus propios hooks (S6)
            "--add-dir", memoria(cfg, n)]
    m = modelo_de(cfg, n)
    if m:
        args += ["-m", m]
    if st.get("thread_id"):
        args += ["resume", st["thread_id"], "-"]
    else:
        args += ["-"]
    return args


def entorno_turno(cfg, n):
    from ..mac import credenciales
    cuenta = cuenta_de(cfg, n)
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": _pruebas(cfg).get("home") or os.path.expanduser("~"),
           "LANG": os.environ.get("LANG", "en_US.UTF-8"), "CODEX_HOME": dir_cuenta(cfg, cuenta), "ECO_AGENTE": n, "ECO_RAIZ": cfg.raiz,
           "ECO_MEMORIA": memoria(cfg, n), **_sin_avisos(cfg)}   # 9-dic-2026: los hooks del turno no avisan en la pantalla en pruebas
    tipos = {c["id"]: c["tipo"] for c in cfg.cuentas}
    if tipos.get(cuenta) == "clave-openai":
        clave = credenciales.leer_de_cuenta(cfg, cuenta)
        if clave:
            env[VAR_CLAVE] = clave  # por entorno, solo a este proceso (E3)
    return env


def estado_fino(cfg, n):
    st = _leer(cfg, n)
    if st.get("estado") != "despierto":
        return "caida"
    if _vivo(st.get("pid")):
        return "ocupado"
    ev = _ultimo_turno(cfg, n)
    fallas = [e for e in ev if e.get("type") in ("turn.failed", "error")]
    if fallas and not any(e.get("type") == "turn.completed" for e in ev):
        texto = json.dumps(fallas[-1], ensure_ascii=False)
        return "sin-cupo" if SIN_CUPO.search(texto) else "libre"
    return "libre"


def ultimo_texto(cfg, n):
    for e in reversed(_ultimo_turno(cfg, n)):
        it = e.get("item") or {}
        if e.get("type") == "item.completed" and it.get("type") == "agent_message":
            return it.get("text") or ""
    return ""


class Codex(Motor):
    NOMBRE = NOMBRE

    def detectar(self, cfg=None):
        if cfg is not None and _pruebas(cfg).get("codex_bin", "").endswith("codex-falso"):
            return {"instalado": True, "version": "falso", "ruta": _pruebas(cfg)["codex_bin"], "firma_ok": False}
        b = binario(cfg)
        if not (os.path.isfile(b) or shutil.which(b)):
            return {"instalado": False, "version": None, "ruta": None, "firma_ok": False}
        import tempfile
        tmp = tempfile.mkdtemp(prefix="eco-codex-")
        try:
            r = subprocess.run([b, "--version"], capture_output=True, text=True, timeout=15, env={"PATH": plataforma.path_programas("/usr/bin:/bin"), "CODEX_HOME": tmp})
            v = r.stdout.strip() or None
        except (OSError, subprocess.SubprocessError):
            v = None
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        firma = subprocess.run(["codesign", "--verify", b], capture_output=True).returncode == 0 if sys.platform == "darwin" else None
        return {"instalado": bool(v), "version": v, "ruta": b, "firma_ok": firma}

    def instalar(self, version):
        if not re.fullmatch(r"\d+\.\d+\.\d+", str(version)):
            raise ValueError("versión: X.Y.Z")
        return [{"paso": 1, "que": f"bajar codex de rust-v{version} (releases de openai/codex)", "orden": ["gh", "release", "download", f"rust-v{version}"]},
                {"paso": 2, "que": "comparar el sha256 con el que publica el release", "orden": ["shasum", "-a", "256", "<archivo>"]},
                {"paso": 3, "que": "comprobar la firma", "orden": ["codesign", "--verify", "<ruta>"]}]

    def sesion_estado(self, cfg, cuenta=None):
        cuenta = cuenta or CUENTA_POR_DEFECTO
        tipos = {c["id"]: c["tipo"] for c in cfg.cuentas}
        if tipos.get(cuenta) == "clave-openai":
            from ..mac import credenciales
            return "clave" if credenciales.leer_de_cuenta(cfg, cuenta) else "sin-sesion"
        try:  # codex-falso también contesta `login status` (sesión en <CODEX_HOME>/auth.json)
            r = subprocess.run([binario(cfg), "login", "status"], capture_output=True, text=True, timeout=20,
                               env={"PATH": os.environ.get("PATH", ""), "HOME": os.path.expanduser("~"), "CODEX_HOME": dir_cuenta(cfg, cuenta)})
        except (OSError, subprocess.SubprocessError):
            return "sin-sesion"
        return "suscripcion" if r.returncode == 0 and "logged in" in (r.stdout + r.stderr).lower() else "sin-sesion"

    def iniciar_sesion(self, cfg, cuenta=None):
        """NexOS 10g (criterio 40, sin terminal): lanza el flujo oficial por dispositivo, `codex login --device-auth`, en la
        carpeta de la cuenta (su CODEX_HOME, 700), y devuelve enseguida el enlace y el código de un solo uso que imprime, para
        que la app los muestre y abra el navegador. El token lo guarda Codex en esa carpeta: el núcleo nunca lo lee.
        Un segundo llamado con el login todavía abierto devuelve el mismo enlace y código, sin lanzar otro."""
        return iniciar_login(cfg, cuenta or CUENTA_POR_DEFECTO)

    def estado_inicio(self, cfg, cuenta=None):
        return estado_login(cfg, cuenta or CUENTA_POR_DEFECTO)

    def generar(self, cfg, n):
        return {"perfil": escribir_perfil(cfg, n), "instrucciones": instrucciones(cfg, n)}

    def abierta(self, cfg, n):
        return _leer(cfg, n).get("estado") == "despierto"

    def abrir(self, cfg, n, cuenta=None):
        """Despertar: no hay proceso que abrir. Se marca despierto; el primer mensaje lleva el handoff (como el hook de arranque)."""
        st = _leer(cfg, n)
        escribir_perfil(cfg, n)
        cuenta = cuenta_de(cfg, n)
        if st.get("cuenta", cuenta) != cuenta:
            st.pop("thread_id", None)  # fase 8b: otra cuenta, otro CODEX_HOME: hilo nuevo, que empieza con el handoff
            ruta = _eventos_ruta(cfg, n)  # y el último turno (el del handoff, en la cuenta anterior) ya no cuenta como el de ahora
            st["inicio_turno"] = os.path.getsize(ruta) if os.path.exists(ruta) else 0
        st.update(estado="despierto", despierto_desde=time.time(), devolver_handoff=True, cuenta=cuenta)
        _guardar(cfg, n, st)
        anotar(cfg.r("registro", "sesiones.log"), f"{n} (codex) despierto")
        return True, "despierto (codex: sin proceso hasta el próximo turno)"

    def cerrar(self, cfg, n):
        st = _leer(cfg, n)
        if st.get("estado") != "despierto":
            return False
        if _vivo(st.get("pid")):
            return False  # nunca a mitad de un turno
        st["estado"] = "dormido"
        _guardar(cfg, n, st)
        anotar(cfg.r("registro", "sesiones.log"), f"{n} (codex) dormido")
        return True

    def estado_fino(self, cfg, n):
        return estado_fino(cfg, n)

    def teclear(self, cfg, n, mensaje):
        """Un turno: `codex exec [resume <id>] --json -` con el mensaje por la entrada estándar. Uno a la vez por agente."""
        st = self.actualizar(cfg, n)  # el thread_id del turno anterior, para seguir la misma conversación
        if st.get("estado") != "despierto" or _vivo(st.get("pid")):
            return False
        if st.pop("devolver_handoff", False):
            from ..comun import handoff
            mensaje = handoff.inyectar(cfg, n, "startup") + "\n\n---\n\n" + mensaje
        escribir_perfil(cfg, n)
        os.makedirs(cfg.r("registro", "codex"), mode=0o700, exist_ok=True)
        inicio = os.path.getsize(_eventos_ruta(cfg, n)) if os.path.exists(_eventos_ruta(cfg, n)) else 0
        salida = open(_eventos_ruta(cfg, n), "a")
        p = subprocess.Popen(orden_turno(cfg, n), stdin=subprocess.PIPE, stdout=salida, stderr=subprocess.DEVNULL, cwd=cfg.carpeta_agente(n),
                             env=entorno_turno(cfg, n), start_new_session=True, text=True)
        salida.close()
        try:
            p.stdin.write(mensaje)
            p.stdin.close()
        except OSError:
            pass
        st.update(pid=p.pid, inicio_turno=inicio, turno_desde=time.time())
        _guardar(cfg, n, st)
        anotar(cfg.r("registro", "sesiones.log"), f"{n} (codex) turno pid {p.pid}")
        return True

    def entregar(self, cfg, n, mensaje, de=None):
        return self.teclear(cfg, n, mensaje)

    def esperar_libre(self, cfg, n, segundos, paso=1):
        limite = time.time() + segundos
        while True:
            e = estado_fino(cfg, n)
            if e == "libre" or e in ("caida", "sin-cupo") or time.time() >= limite:
                return e
            time.sleep(paso)

    def proceso(self, cfg, n):
        pid = _leer(cfg, n).get("pid")
        return (pid, None) if _vivo(pid) else (None, None)

    def ultima_actividad(self, cfg, n):
        try:
            return os.path.getmtime(_eventos_ruta(cfg, n))
        except OSError:
            return _leer(cfg, n).get("despierto_desde")

    def puentes(self, cfg, n):
        return []

    def entorno_de(self, pid, variable):
        return None

    def var_llave(self, a):
        return VAR_CLAVE

    def limpiar_contexto(self, cfg, n):
        """Limpieza nocturna: un hilo nuevo; el próximo mensaje lleva el handoff."""
        st = _leer(cfg, n)
        st.pop("thread_id", None)
        st["devolver_handoff"] = True
        _guardar(cfg, n, st)

    def interrumpir(self, cfg, n, aviso):
        pid = _leer(cfg, n).get("pid")
        if _vivo(pid):
            try:
                os.killpg(pid, signal.SIGTERM)
            except OSError:
                pass

    def actualizar(self, cfg, n):
        """Tras un turno: guarda el thread_id y el uso del último turno (lo llama el latido y quien espera)."""
        st = _leer(cfg, n)
        for e in _ultimo_turno(cfg, n):
            if e.get("type") == "thread.started" and e.get("thread_id"):
                st["thread_id"] = e["thread_id"]
            if e.get("type") == "turn.completed":
                st["uso"] = e.get("usage") or {}
        # fase 8b: cada turno terminado suma al gasto estimado de su cuenta (claves) y uno fallido por cupo la marca agotada
        from ..comun import cupo
        hechos = sum(1 for e in eventos(cfg, n) if e.get("type") in ("turn.completed", "turn.failed"))
        if hechos > st.get("contados", 0) and not _vivo(st.get("pid")):
            cuenta = cuenta_de(cfg, n)
            if st.get("uso"):
                u = st["uso"]
                cupo.anotar_uso(cfg, cuenta, u.get("input_tokens", 0) + u.get("output_tokens", 0))
            if estado_fino(cfg, n) == "sin-cupo":
                cupo.marcar_agotada(cfg, cuenta)
            st["contados"] = hechos
        _guardar(cfg, n, st)
        return st

    def uso(self, cfg, n, desde=None):
        tot = {}
        for e in eventos(cfg, n):
            if e.get("type") == "turn.completed":
                for k, v in (e.get("usage") or {}).items():
                    if isinstance(v, (int, float)):
                        tot[k] = tot.get(k, 0) + v
        return tot

    def capacidades(self):
        return {"canal_oficial": False, "hooks": True, "mcp": True, "sesion_viva": False}

    def ultimo_texto(self, cfg, n):
        self.actualizar(cfg, n)
        return ultimo_texto(cfg, n)


MOTOR = Codex()


def _sin_avisos(cfg):
    from ..comun.config import sin_avisos   # import local: config no se importa arriba en este módulo
    return sin_avisos(cfg)
