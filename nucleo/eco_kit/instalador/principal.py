"""eco instalar: medir, validar, iniciar, plan, aprobar, aplicar, deshacer, estado, entregar, sesion.

Reglas que este código hace cumplir:
- nada se aplica sin autorización escrita y sin un plan aprobado cuya huella coincida con el plan vigente;
- aprobar exige una terminal interactiva (un agente no tiene una) o, desde la fase 3, la llave del dueño presentada a la
  API local (servicio/llave_dueno.py): un agente no tiene ni una ni la otra;
- solo se escribe dentro de la raíz y en el archivo de la tarea de arranque;
- cada acción queda en el manifiesto y en VOLVER-ATRAS.md.
"""
import json, os, platform, re, shutil, subprocess, sys, time
from ..comun import config, memoria, buscador, sesiones
from ..motores import base as motores
from ..comun.salida import ErrorUso, Negado, quiere_json, tabla
from . import plan as planes


def _opcion(argv, nombre, defecto=None):
    if nombre in argv:
        i = argv.index(nombre)
        v = argv[i + 1]
        del argv[i:i + 2]
        return v
    return defecto


def _cfg(argv):
    raiz = _opcion(argv, "--raiz") or os.environ.get("ECO_RAIZ")
    if not raiz:
        raise ErrorUso("falta --raiz <carpeta raíz> (la muestra `eco instalar iniciar`)")
    return config.cargar(os.path.abspath(os.path.expanduser(raiz)))


def _version(orden):
    try:
        r = subprocess.run(orden, capture_output=True, text=True, timeout=15)
        return (r.stdout or r.stderr).strip().splitlines()[0] if r.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired, IndexError):
        return None


# ---------- medir ----------
def medir():
    import sqlite3
    import pwd
    casa = pwd.getpwuid(os.getuid()).pw_dir

    def donde(nombre, *otros):
        return shutil.which(nombre) or next((p for p in otros if os.path.exists(p)), nombre)
    d = {"macos": platform.mac_ver()[0], "python": platform.python_version()}
    for m in motores.todos():  # fase 3: cada motor dice si está y qué versión
        d[f"motor_{m.NOMBRE}"] = m.detectar().get("version")  # sin cfg: con una carpeta de configuración temporal y vacía
    d.update({"sesiones": sesiones.version(), "git": _version(["git", "--version"]),
         "bun": _version([donde("bun", os.path.join(casa, ".bun/bin/bun"), "/opt/homebrew/bin/bun"), "--version"]),
         "ssh_keygen": shutil.which("ssh-keygen") is not None})
    try:
        sqlite3.connect(":memory:").execute("CREATE VIRTUAL TABLE t USING fts5(x)")
        d["fts5"] = True
    except sqlite3.Error:
        d["fts5"] = False
    pm = subprocess.run(["pmset", "-g"], capture_output=True, text=True).stdout
    duerme = next((l.split()[1] for l in pm.splitlines() if l.strip().startswith("sleep ")), "?")
    d["duerme_min"] = duerme
    d["inicio_automatico"] = subprocess.run(["defaults", "read", "/Library/Preferences/com.apple.loginwindow", "autoLoginUser"], capture_output=True).returncode == 0
    try:
        d["memoria_gb"] = round(int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True).stdout) / 1024 ** 3)
    except ValueError:
        d["memoria_gb"] = None
    d["disco_libre_gb"] = round(shutil.disk_usage(os.path.expanduser("~")).free / 1024 ** 3)
    for m in motores.modulos():
        d[f"procesos_{m.NOMBRE}_abiertos"] = m.procesos_abiertos()
    faltan = [k for k in ["sesiones", "git"] if not d[k]]
    if not any(d.get(f"motor_{m.NOMBRE}") for m in motores.todos()):
        faltan.append("un motor instalado (" + ", ".join(motores.nombres()) + ")")
    if sys.version_info < (3, 9):
        faltan.append("Python 3.9 o superior")
    if not d["fts5"]:
        faltan.append("SQLite con FTS5")
    avisos = []
    if not d["bun"]:
        avisos.append("falta bun: hace falta para los bots de Telegram (https://bun.sh)")
    if d["duerme_min"] not in ("0", "?"):
        avisos.append(f"la Mac duerme a los {d['duerme_min']} minutos: mientras duerme, los agentes se detienen")
    if not d["inicio_automatico"]:
        avisos.append("no hay inicio de sesión automático: después de un reinicio, los agentes no vuelven hasta que alguien inicie sesión")
    if d["memoria_gb"] and d["memoria_gb"] < 8:
        avisos.append("menos de 8 GB de memoria: recomendado para hasta 3 agentes")
    d["faltan"], d["avisos"] = faltan, avisos
    return d


# ---------- iniciar ----------
def iniciar(ruta_config, autorizacion):
    d = config.leer_archivo(ruta_config)
    errores = config.validar(d)
    if errores:
        raise ErrorUso("configuración inválida: " + "; ".join(errores))
    if len(autorizacion.strip()) < 40:
        raise ErrorUso("la autorización tiene que decir quién autoriza, la fecha y el alcance (ver docs/AUTORIZACION.plantilla.md)")
    cfg = config.Cfg(d)
    if os.path.exists(cfg.raiz) and os.listdir(cfg.raiz) and not os.path.exists(cfg.r("AUTORIZACION.md")):
        raise Negado(f"{cfg.raiz} ya existe y no es de este kit: no la toco")
    os.makedirs(cfg.raiz, exist_ok=True)
    fd = os.open(cfg.r("config.json"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(d, f, indent=1, ensure_ascii=False)
    with open(cfg.r("AUTORIZACION.md"), "w") as f:
        f.write(f"# Autorización de instalación\n\nRegistrada el {time.strftime('%Y-%m-%d %H:%M')}.\n\n{autorizacion.strip()}\n")
    return cfg


def iniciar_desde_app(cfg, huella_plan):
    """Fase 9: el equivalente de `iniciar` para el primer plan del asistente. El dueño aprobó ese plan en la app con su
    llave (ya validada por aprobar_con_llave), y la app escribe AUTORIZACION.md por él. Si ya existe, no se toca.
    Devuelve True si la escribió."""
    if not re.fullmatch(r"[0-9a-f]{16,64}", str(huella_plan or "")):
        raise ErrorUso("huella de plan inválida")
    try:
        fd = os.open(cfg.r("AUTORIZACION.md"), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return False
    with os.fdopen(fd, "w") as f:
        f.write(f"# Autorización de instalación\n\nRegistrada el {time.strftime('%Y-%m-%d %H:%M')}.\n\n"
                f"La escribe la app AgentesNexo por el dueño: el dueño aprobó en la app, con su llave del llavero, el primer "
                f"plan del asistente (huella {huella_plan}). Alcance: el equipo de ese plan, en esta carpeta ({cfg.raiz}).\n")
    return True


# ---------- aprobar ----------
def aprobar_con_llave(cfg, llave, huella_plan=None):
    """Segundo camino (fase 3, PLAN 2.1 principio 3): la llave del dueño presentada a la API local. El servicio ya la
    comprobó; aquí se vuelve a comprobar (defensa en profundidad) y se exige que el plan sea el que el dueño vio."""
    from ..servicio import llave_dueno, web
    if not (llave_dueno.es_del_dueno(cfg, llave) or web.es_sesion(llave)):   # pedido 5: o la sesión web del dueño, ya verificada
        raise Negado("el plan lo aprueba el dueño: falta su llave o no es la suya")
    p = _plan_vigente(cfg)
    if huella_plan is not None and huella_plan != planes.huella(p):
        raise Negado("el plan cambió desde que lo viste: vuelve a mirarlo antes de aprobar")
    with open(cfg.r("plan.aprobado"), "w") as f:
        json.dump({"huella": planes.huella(p), "fecha": time.strftime("%Y-%m-%d %H:%M"), "via": "sesión web del dueño (app)" if web.es_sesion(llave) else "llave del dueño (app)"}, f, indent=1)
    return planes.huella(p)


def aprobar_interno(cfg, huella_plan, via):
    """NexOS, pedido 7: aprobación sin la llave, SOLO desde mcp/equipo.py y en dos casos decididos con el dueño (9-dic-2026):
    el turno es un pedido del dueño (comun/origen.py, marcado por el código que lanza el turno) o el coordinador pausa o
    reanuda (reversible). Exige que el plan vigente sea el que se armó en esa misma llamada. `via` queda en plan.aprobado."""
    p = _plan_vigente(cfg)
    if huella_plan != planes.huella(p):
        raise Negado("el plan cambió mientras se armaba: no se aprueba")
    with open(cfg.r("plan.aprobado"), "w") as f:
        json.dump({"huella": planes.huella(p), "fecha": time.strftime("%Y-%m-%d %H:%M"), "via": via[:200]}, f, indent=1, ensure_ascii=False)
    return planes.huella(p)


def aprobar(cfg):
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise Negado("el plan lo aprueba el dueño en su propia terminal; un agente no puede")
    p = _plan_vigente(cfg)
    ac = p["acciones"]
    print(f"\nPlan de {cfg.nombre} (kit {p['kit_version']}), {len(ac)} acciones. Huella {planes.huella(p)[:16]}.")
    print(f"Detalle completo: {cfg.r('PLAN.md')}\n")
    por_tipo = {}
    for a in ac:
        por_tipo[a["tipo"]] = por_tipo.get(a["tipo"], 0) + 1
    for t, n in sorted(por_tipo.items()):
        print(f"  {n:3d}  {t}")
    if cfg.otros_escriben():
        print("\nAviso informativo: otras personas además del dueño les van a escribir a agentes con llave de suscripción (ver PLAN.md).")
    escrito = input(f"\nPara aprobar, escribe el nombre de la empresa tal cual ({cfg.nombre}): ").strip()
    if escrito != cfg.nombre:
        print("No coincide. No se aprobó nada.")
        return 1
    with open(cfg.r("plan.aprobado"), "w") as f:
        json.dump({"huella": planes.huella(p), "fecha": time.strftime("%Y-%m-%d %H:%M"), "nombre_tecleado": escrito, "via": "terminal del dueño"}, f, indent=1)
    print("Plan aprobado. Ya se puede aplicar: eco instalar aplicar")
    return 0


def _plan_vigente(cfg):
    try:
        with open(cfg.r("plan.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        raise ErrorUso("no hay un plan: corre primero `eco instalar plan`")


# ---------- aplicar ----------
class Aplicador:
    def __init__(self, cfg, plan, via="terminal del dueño"):
        self.cfg, self.plan = cfg, plan
        self.kit = plan["kit_origen"]
        self.m = planes._leer_manifiesto(cfg)
        self.m.setdefault("creados", {})
        self.m.setdefault("historial", [])
        self.corrida = time.strftime("%Y%m%d-%H%M%S")
        self.contenidos = None

    def _guardar(self):
        with open(self.cfg.r("instalado.json") + ".tmp", "w") as f:
            json.dump(self.m, f, indent=1, ensure_ascii=False)
        os.replace(self.cfg.r("instalado.json") + ".tmp", self.cfg.r("instalado.json"))

    def _anotar(self, a, que, deshacer, **hist):
        with open(self.cfg.r("VOLVER-ATRAS.md"), "a") as f:
            f.write(f"- {time.strftime('%Y-%m-%d %H:%M')} · paso {a['paso']} · {que} · se deshace: {deshacer}\n")
        self.m["historial"].append({"corrida": self.corrida, "paso": a["paso"], "tipo": a["tipo"], **hist})

    def _respaldar(self, ruta_abs, rel):
        dest = self.cfg.r(".respaldo-pasos", self.corrida, rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.copy2(ruta_abs, dest)
        return dest

    def uno(self, a):
        cfg, t = self.cfg, a["tipo"]
        if t == "carpeta":
            ruta = cfg.r(a["ruta"]) if a["ruta"] != "." else cfg.raiz
            os.makedirs(ruta, exist_ok=True)
            os.chmod(ruta, a["modo"])
            self.m["creados"][a["ruta"]] = {"tipo": "carpeta", "paso": 1, "capa": "datos"}
            self._anotar(a, f"carpeta {a['ruta']}", "se retira con la raíz (eco desinstalar)", ruta=a["ruta"], previo=None)
        elif t == "copiar-kit":
            if planes.sha_kit(self.kit) != a["sha256"]:
                raise Negado("el paquete cambió después de calcular el plan: vuelve a correr `eco instalar plan`")
            dest, previo = cfg.r("kit"), None
            if os.path.isdir(dest) and not os.path.islink(dest):
                previo = cfg.r(f"kit.anterior-{self.m.get('version') or 'previa'}")
                if os.path.exists(previo):
                    shutil.rmtree(previo)
                os.rename(dest, previo)
            elif os.path.islink(dest):
                os.remove(dest)
            for rel in planes.archivos_kit(self.kit):
                os.makedirs(os.path.dirname(os.path.join(dest, rel)), exist_ok=True)
                shutil.copy2(os.path.join(self.kit, rel), os.path.join(dest, rel))
            self.m.update(version=a["version"], kit_sha=a["sha256"])
            self.m["creados"]["kit"] = {"tipo": "kit", "paso": 2, "capa": "kit", "sha256": a["sha256"], "version": a["version"]}
            self._anotar(a, f"kit {a['version']} en kit/", f"se repone {os.path.basename(previo)}" if previo else "se retira con la raíz", ruta="kit", previo=previo)
        elif t == "archivo":
            if self.contenidos is None:
                self.contenidos = {r: (modo, txt) for _, r, _, _, modo, txt in planes.contenidos(cfg, cfg.r("kit") if os.path.isdir(cfg.r("kit")) else self.kit)}
            modo, txt = self.contenidos[a["ruta"]]
            if planes.sha(txt) != a["sha256"]:
                raise Negado(f"el contenido de {a['ruta']} ya no es el del plan aprobado: vuelve a correr `eco instalar plan`")
            dest = cfg.r(a["ruta"])
            if os.path.exists(dest) and a["si_existe"] == "conservar":
                return
            previo = self._respaldar(dest, a["ruta"]) if os.path.exists(dest) else None
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            fd = os.open(dest + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, modo)
            with os.fdopen(fd, "w") as f:
                f.write(txt)
            os.chmod(dest + ".tmp", modo)
            os.replace(dest + ".tmp", dest)
            self.m["creados"][a["ruta"]] = {"tipo": "archivo", "paso": a["paso"], "capa": a["capa"], "sha256": a["sha256"]}
            self._anotar(a, f"archivo {a['ruta']}", "se repone la versión anterior" if previo else "se borra el archivo", ruta=a["ruta"], previo=previo)
        elif t == "registrar":  # 1.2.2: no escribe el archivo; solo corrige el sha del manifiesto
            if planes.sha_archivo(cfg.r(a["ruta"])) != a["sha256"]:
                raise Negado(f"{a['ruta']} cambió después de calcular el plan: vuelve a correr `eco instalar plan`")
            self.m["creados"][a["ruta"]] = {"tipo": "archivo", "paso": a["paso"], "capa": a["capa"], "sha256": a["sha256"]}
            self._anotar(a, f"registrado {a['ruta']} (sin tocar el archivo)", "no hace falta: el archivo no cambió", ruta=a["ruta"], previo=None, registrado=True, sha256_previo=a.get("sha256_previo"))
        elif t == "retirar-archivo":
            dest = cfg.r(".retirados", self.corrida, a["ruta"])
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            os.rename(cfg.r(a["ruta"]), dest)
            self.m["creados"].pop(a["ruta"], None)
            self._anotar(a, f"retirado {a['ruta']}", f"está en .retirados/{self.corrida}/", ruta=a["ruta"], previo=dest, retirado=True)
        elif t == "retirar-agente":
            n = a["agente"]
            sesiones.matar(cfg, cfg.sesion(n))
            dest = cfg.r("agentes", ".retirados", f"{n}-{self.corrida}")
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            os.rename(cfg.r("agentes", n), dest)
            self._anotar(a, f"agente {n} dado de baja", f"su carpeta está en agentes/.retirados/; su memoria no se tocó", ruta=f"agentes/{n}", previo=dest, retirado=True)
        elif t == "git-iniciar":
            memoria.iniciar(cfg)
            self._anotar(a, "respaldo git iniciado", "se retira con la raíz")
        elif t == "indice-busqueda":
            buscador.indexar(cfg)
            self._anotar(a, "índice de búsqueda creado", "se borra registro/busqueda.sqlite")
        elif t == "instalar-plugin-telegram":
            ok, det = motores.modulo(a.get("motor") or motores.por_defecto()).instalar_plugin(cfg)
            if not ok:
                raise ErrorUso("no se pudo instalar el plugin de Telegram: " + det)
            # pendiente 1.2.x (fase 3): el plugin queda en el manifiesto, así `estado` y `deshacer` lo ven
            self.m["creados"]["@plugin-telegram"] = {"tipo": "plugin", "paso": 8, "capa": "kit", "motor": a.get("motor") or motores.por_defecto()}
            self._anotar(a, f"plugin de Telegram instalado ({det})", "se retira con la raíz", ruta="@plugin-telegram", previo=None)
        elif t == "latido":
            from .. import plataforma
            launchd = plataforma.arranque()  # fase 4: LaunchAgent en Mac, tarea programada en Windows
            txt = launchd.contenido(cfg)
            if planes.sha(txt) != a["sha256"]:
                raise Negado("la tarea de arranque ya no es la del plan aprobado")
            launchd.descargar(cfg)
            os.makedirs(os.path.dirname(a["ruta"]), exist_ok=True)
            with open(a["ruta"], "w") as f:
                f.write(txt)  # en modo sistema es solo la referencia; el plist de verdad lo instaló root
            ok, det = launchd.cargar(cfg)
            if not ok:
                raise ErrorUso(f"no se pudo cargar la tarea de arranque: {det}")
            self.m["creados"]["@latido"] = {"tipo": "latido", "paso": 9, "capa": "kit", "ruta_absoluta": a["ruta"], "etiqueta": a["etiqueta"], "sha256": a["sha256"]}
            self._anotar(a, f"tarea de arranque {a['etiqueta']}", "launchctl bootout y se borra el plist (lo hace eco desinstalar)", ruta="@latido", previo=None)
        elif t == "sesion":
            from ..mac import sesion
            ok, det = sesion.abrir(cfg, a["agente"])
            if not ok:
                raise ErrorUso(f"no abrió la sesión de {a['agente']}: {det}")
            self._anotar(a, f"sesión {cfg.sesion(a['agente'])} abierta", f"eco sesion cerrar {a['agente']}")
        else:
            raise ErrorUso(f"acción desconocida en el plan: {t}")

    def correr(self, hasta_paso=10, eco=print):
        hechas = 0
        for a in self.plan["acciones"]:
            if a["paso"] > hasta_paso:
                continue
            if a["id"] in self.m.get("hechas_del_plan", {}).get(planes.huella(self.plan), []):
                continue
            self.uno(a)
            self.m.setdefault("hechas_del_plan", {}).setdefault(planes.huella(self.plan), []).append(a["id"])
            self.m["hechas_del_plan"] = {planes.huella(self.plan): self.m["hechas_del_plan"][planes.huella(self.plan)]}
            self._guardar()
            hechas += 1
            eco(f"  paso {a['paso']} ({planes.NOMBRES_PASO[a['paso']]}): {a['tipo']} {a.get('ruta') or a.get('agente') or a.get('version') or ''}")
        with open(self.cfg.r("config.json"), "rb") as f:
            self.m["config_sha256"] = planes.sha(f.read())
        self._guardar()
        return hechas


def comprobar_aprobacion(cfg, plan):
    if not os.path.exists(cfg.r("AUTORIZACION.md")):
        raise Negado("falta AUTORIZACION.md: sin la autorización escrita del dueño no se instala")
    try:
        with open(cfg.r("plan.aprobado")) as f:
            ap = json.load(f)
    except (OSError, ValueError):
        raise Negado("el plan no está aprobado: lo aprueba el dueño en su terminal con `eco instalar aprobar`")
    if ap.get("huella") != planes.huella(plan):
        raise Negado("el plan cambió después de aprobado: hay que volver a aprobarlo")
    with open(cfg.r("config.json"), "rb") as f:
        if planes.sha(f.read()) != plan["config_sha256"]:
            raise Negado("la configuración cambió después de calcular el plan: vuelve a correr `eco instalar plan`")


def aplicar(cfg, eco=print):
    from ..mac import credenciales
    plan = _plan_vigente(cfg)
    comprobar_aprobacion(cfg, plan)
    ap = Aplicador(cfg, plan)
    n = ap.correr(hasta_paso=8, eco=eco)
    if n:
        eco(f"Base aplicada ({n} acciones).")
    pendientes = [a for a in plan["acciones"] if a["paso"] > 8]
    if not pendientes:
        return 0
    _, problemas = credenciales.revisar(cfg)
    if problemas:
        eco("\nSIGUE EL DUEÑO: faltan credenciales para arrancar. Las carga él en su terminal, una por una:")
        for a in cfg.agentes:
            eco(f"  {cfg.r('kit', 'eco')} credencial poner {a['nombre']} modelo" + (f"\n  {cfg.r('kit', 'eco')} credencial poner {a['nombre']} bot" if a["canal"] == "telegram" else ""))
        if ((cfg.d.get("avisos") or {}).get("canal", "telegram")) != "ninguno":
            eco(f"  {cfg.r('kit', 'eco')} credencial poner avisos   (el token de un bot de Telegram más, solo para avisos del sistema)")
        eco("Antes de cada orden hay que poner ECO_RAIZ: por ejemplo  ECO_RAIZ=" + cfg.raiz + " " + cfg.r('kit', 'eco') + f" credencial poner {cfg.agentes[0]['nombre']} modelo")
        eco("Para cargarla desde un archivo sin que pase por la pantalla: agregar --stdin y pasarla por una tubería.")
        eco("Después, vuelve a correr: eco instalar aplicar")
        for p in problemas:
            eco("  - " + p)
        return 0
    from .. import plataforma
    launchd = plataforma.arranque()  # fase 4: LaunchAgent en Mac, tarea programada en Windows
    if launchd.sistema(cfg) and not launchd.cargado(cfg):
        os.makedirs(os.path.dirname(launchd.ruta_plist(cfg)), exist_ok=True)
        with open(launchd.ruta_plist(cfg), "w") as f:
            f.write(launchd.contenido(cfg))
        eco("\nSIGUE ROOT (arranque en modo sistema): " + launchd.instrucciones_root(cfg))
        eco("Después, vuelve a correr: eco instalar aplicar")
        return 0
    n = ap.correr(hasta_paso=10, eco=eco)
    limite = time.time() + 120
    while time.time() < limite and not os.path.exists(cfg.r("registro", "latido.json")):
        time.sleep(2)
    if not os.path.exists(cfg.r("registro", "latido.json")):
        eco("AVISO: la tarea de arranque está cargada pero todavía no corrió su primer latido. Espera un minuto antes de las pruebas.")
    eco(f"Arranque aplicado ({n} acciones).")
    return 0


# ---------- deshacer ----------
def deshacer(cfg, eco=print):
    m = planes._leer_manifiesto(cfg)
    hist = m.get("historial") or []
    if not hist:
        eco("no hay nada que deshacer")
        return 0
    corrida, paso = hist[-1]["corrida"], hist[-1]["paso"]
    grupo = [h for h in hist if h["corrida"] == corrida and h["paso"] == paso]
    from .. import plataforma
    launchd = plataforma.arranque()  # fase 4: LaunchAgent en Mac, tarea programada en Windows
    avisos = []
    for h in reversed(grupo):
        ruta = h.get("ruta")
        if h["tipo"] == "sesion":
            pass
        elif ruta == "@latido":
            launchd.descargar(cfg)
            try:
                os.remove(launchd.ruta_plist(cfg))
            except OSError:
                pass
            m["creados"].pop("@latido", None)
        elif ruta == "kit":
            shutil.rmtree(cfg.r("kit"), ignore_errors=True)
            if h.get("previo") and os.path.isdir(h["previo"]):
                os.rename(h["previo"], cfg.r("kit"))
                m["version"] = os.path.basename(h["previo"]).replace("kit.anterior-", "")
                m["kit_sha"] = planes.sha_kit(cfg.r("kit"))
            else:
                m["version"] = None
                m["creados"].pop("kit", None)
        elif h["tipo"] == "registrar":  # 1.2.2: vuelve al sha que tenía el manifiesto; el archivo no se tocó
            if h.get("sha256_previo") and ruta in m["creados"]:
                m["creados"][ruta]["sha256"] = h["sha256_previo"]
        elif ruta == "@plugin-telegram":
            m["creados"].pop("@plugin-telegram", None)  # el plugin queda en la carpeta del motor; se retira con la raíz
        elif h.get("retirado"):
            # pendiente 1.2.x (fase 3): si lo retirado ya no está (se borró a mano), no se rompe el deshacer: se avisa
            if not h.get("previo") or not os.path.exists(h["previo"]):
                avisos.append(f"no pude reponer {ruta}: su copia retirada ya no está")
                continue
            os.makedirs(os.path.dirname(cfg.r(ruta)), exist_ok=True)
            os.rename(h["previo"], cfg.r(ruta))
        elif h["tipo"] == "archivo":
            if h.get("previo") and not os.path.exists(h["previo"]):
                avisos.append(f"no pude reponer la versión anterior de {ruta}: su respaldo ya no está; queda la actual")
            elif h.get("previo"):
                shutil.copy2(h["previo"], cfg.r(ruta))
            else:
                try:
                    os.remove(cfg.r(ruta))
                except OSError:
                    pass
                m["creados"].pop(ruta, None)
        elif h["tipo"] == "carpeta" and ruta not in (".", None):
            try:
                os.rmdir(cfg.r(ruta))
                m["creados"].pop(ruta, None)
            except OSError:
                pass
        elif h["tipo"] == "indice-busqueda":
            for suf in ("", "-wal", "-shm", ".candado"):
                try:
                    os.remove(cfg.r("registro", "busqueda.sqlite") + suf)
                except OSError:
                    pass
    if paso == 10:
        for n in cfg.nombres():
            sesiones.matar(cfg, cfg.sesion(n))
    m["historial"] = [h for h in hist if not (h["corrida"] == corrida and h["paso"] == paso)]
    m["hechas_del_plan"] = {}
    with open(cfg.r("instalado.json"), "w") as f:
        json.dump(m, f, indent=1, ensure_ascii=False)
    with open(cfg.r("VOLVER-ATRAS.md"), "a") as f:
        f.write(f"- {time.strftime('%Y-%m-%d %H:%M')} · DESHECHO el paso {paso} ({planes.NOMBRES_PASO[paso]}) de la corrida {corrida}\n")
    for x in avisos:
        eco("AVISO: " + x)
    eco(f"deshecho el paso {paso} ({planes.NOMBRES_PASO[paso]}): {len(grupo)} acciones. Para rehacerlo: eco instalar plan, aprobar y aplicar.")
    return 0


# ---------- estado y entrega ----------
def estado(cfg):
    m = planes._leer_manifiesto(cfg)
    pendiente = planes.calcular(cfg, cfg.r("kit") if os.path.isdir(cfg.r("kit")) else None)["acciones"]
    lin = [f"Raíz: {cfg.raiz}", f"Kit instalado: {m.get('version') or 'ninguno'}", f"Elementos en el manifiesto: {len(m.get('creados', {}))}",
           f"Pasos con acciones aplicadas: {sorted({h['paso'] for h in m.get('historial', [])})}",
           f"Acciones pendientes según la configuración actual: {len(pendiente)}"]
    for a in pendiente[:15]:
        lin.append(f"  - paso {a['paso']}: {a['tipo']} {a.get('ruta') or a.get('agente') or ''}")
    return "\n".join(lin), len(pendiente)


def entregar(cfg):
    from ..mac import probar
    de_instalacion = None
    try:
        with open(cfg.r("registro", "probar-instalacion.json")) as f:
            de_instalacion = json.load(f)
    except (OSError, ValueError):
        pass
    if de_instalacion and time.time() - de_instalacion["cuando"] < 6 * 3600:
        filas = [tuple(x) for x in de_instalacion["filas"]]
        fallas = [x for x in filas if x[2] == probar.FALLA]
        origen = f"prueba de instalación completa del {de_instalacion['fecha']}"
    else:
        filas, fallas = probar.correr(cfg, instalacion=False)
        origen = "comprobaciones diarias (no se encontró una prueba de instalación completa reciente: corre `eco probar --instalacion`)"
    m = planes._leer_manifiesto(cfg)
    txt = [f"# Entrega: ecosistema de {cfg.nombre}", "", f"Fecha: {time.strftime('%Y-%m-%d %H:%M')}. Kit {m.get('version')}. Raíz: `{cfg.raiz}`.", "",
           "## Qué quedó", ""] + [f"- Agente `{a['nombre']}` ({a['rol']}, canal {a['canal']}): {a['funcion']}" for a in cfg.agentes] + \
          ["", f"- Una tarea de arranque: `{cfg.etiqueta_latido}`.", f"- Sesiones: {sesiones.como_ver(cfg)}.",
           "", "## Comprobaciones", "", f"Origen: {origen}.", "", "```", probar.tabla_resultados(filas), "```", "",
           f"Resultado: {len(filas) - len(fallas)} sin fallas, {len(fallas)} fallas." + ("" if not fallas else " **No se entrega con fallas.**"),
           "", "## Cómo se opera", f"Guía de una página: `{cfg.r('kit', 'docs', 'OPERAR.md')}`.",
           "", "## Cómo se deshace", f"`{cfg.r('kit', 'eco')} desinstalar` en la terminal del dueño. Historial de cambios: `{cfg.r('VOLVER-ATRAS.md')}`.",
           "", "## Puntos abiertos"] + ([f"- {f[1]}: {f[3]}" for f in filas if f[2] == "SIN COMPROBAR"] or ["- Ninguno."])
    with open(cfg.r("ENTREGA.md"), "w") as f:
        f.write("\n".join(txt) + "\n")
    return cfg.r("ENTREGA.md"), fallas


def main(argv):
    como_json = quiere_json(argv)
    sub = argv[0] if argv else ""
    argv = argv[1:]
    if sub == "medir":
        d = medir()
        if como_json:
            print(json.dumps(d, indent=1, ensure_ascii=False))
        else:
            print(tabla([(k, v) for k, v in d.items() if k not in ("faltan", "avisos")], ("dato", "valor")))
            for f in d["faltan"]:
                print("FALTA:", f)
            for a in d["avisos"]:
                print("AVISO:", a)
        return 1 if d["faltan"] else 0
    if sub == "validar":
        ruta = _opcion(argv, "--config")
        d = config.leer_archivo(ruta or os.path.join(os.environ.get("ECO_RAIZ", "."), "config.json"))
        errores = config.validar(d)
        for e in errores:
            print("ERROR:", e)
        print(f"validación: {len(errores)} errores")
        return 1 if errores else 0
    if sub == "iniciar":
        ruta, aut = _opcion(argv, "--config"), _opcion(argv, "--autorizacion")
        if not ruta or not aut:
            raise ErrorUso('uso: eco instalar iniciar --config <archivo> --autorizacion "texto de la autorización del dueño"')
        cfg = iniciar(ruta, aut)
        print(f"raíz creada: {cfg.raiz}\nsigue: eco instalar plan --raiz {cfg.raiz}")
        return 0
    if sub == "sesion":
        paquete = config.dir_kit()
        txt = open(os.path.join(paquete, "plantillas", "sesion-instaladora.json")).read().replace("<PAQUETE>", paquete)
        destino = _opcion(argv, "--en") or os.path.join(os.path.expanduser("~"), ".eco-sesion-instaladora.json")
        with open(destino, "w") as f:
            f.write(txt)
        orden = motores.modulo(motores.por_defecto()).orden_sesion_instaladora(destino)
        print(f"Para abrir la sesión que instala:\n  {orden}\ny dile: Lee {os.path.join(paquete, 'INSTALAR.md')} e instala el kit.")
        return 0
    cfg = _cfg(argv)
    if sub == "plan":
        paquete = _opcion(argv, "--paquete")
        p = planes.calcular(cfg, paquete)
        planes.guardar(cfg, p)
        print(f"plan escrito: {cfg.r('PLAN.md')} ({len(p['acciones'])} acciones, huella {planes.huella(p)[:16]})")
        print(f"Lo aprueba el dueño en su terminal: {os.path.join(p['kit_origen'], 'eco')} instalar aprobar --raiz {cfg.raiz}")
        return 0
    if sub == "aprobar":
        return aprobar(cfg)
    if sub == "aplicar":
        return aplicar(cfg)
    if sub == "deshacer":
        return deshacer(cfg)
    if sub == "estado":
        txt, n = estado(cfg)
        print(txt)
        return 0
    if sub == "entregar":
        ruta, fallas = entregar(cfg)
        print(f"informe de entrega: {ruta}" + (f"\nHAY {len(fallas)} FALLAS: no se entrega." if fallas else "\n0 fallas."))
        return 1 if fallas else 0
    raise ErrorUso("subcomandos: medir, validar, iniciar, sesion, plan, aprobar, aplicar, deshacer, estado, entregar")
