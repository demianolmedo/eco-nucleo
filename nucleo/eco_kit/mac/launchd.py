"""La única tarea de arranque del kit: com.<empresa>.eco.latido. Nada más del kit toca launchd.

Dos modos (1.1.0, `arranque.modo` en config.json):
- "gui" (por defecto, como en 1.0.0): LaunchAgent en ~/Library/LaunchAgents, dominio gui/<uid>. Pide la sesión gráfica
  del usuario iniciada.
- "sistema": LaunchDaemon de root con UserName=<arranque.usuario>, dominio system. Es para un usuario que nunca inicia
  sesión gráfica. El kit NO instala ni carga ese plist (corre sin root): lo instala root desde su propio repositorio, con
  hash. Si root usara lo que genera este archivo, y alguien le sacara UserName, código del usuario correría como root.
  El kit solo deja una copia de REFERENCIA en <raíz>/arranque/ y comprueba que la tarea esté cargada.
"""
import os, plistlib, pwd, subprocess


def _casa():
    return pwd.getpwuid(os.getuid()).pw_dir  # la carpeta real del usuario, aunque HOME esté cambiado


def sistema(cfg):
    return cfg.arranque.get("modo") == "sistema"


def ruta_plist(cfg):
    if sistema(cfg):
        return cfg.r("arranque", cfg.etiqueta_latido + ".plist")  # referencia; el de verdad lo instala root
    return os.path.join(_casa(), "Library", "LaunchAgents", cfg.etiqueta_latido + ".plist")


def ruta_log(cfg):
    return cfg.arranque.get("log") if sistema(cfg) else cfg.r("registro", "latido.salida")


def contenido(cfg):
    from ..comun import sesiones
    # fase 4: el latido usa la misma implementación de sesiones que se instaló (ECO_SESIONES). ECO_PATH cambia el PATH
    # (las pruebas lo usan para correr sin el binario de la implementación anterior en el PATH).
    env = {"ECO_RAIZ": cfg.raiz, "PATH": os.environ.get("ECO_PATH") or "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
           "ECO_SESIONES": sesiones.nombre(),
           **_sin_avisos(cfg)}
    d = {
        "Label": cfg.etiqueta_latido,
        "ProgramArguments": [cfg.r("kit", "eco"), "latido"],
        "EnvironmentVariables": env,
        "StartInterval": 60, "RunAtLoad": True, "ProcessType": "Background",
        "StandardOutPath": ruta_log(cfg), "StandardErrorPath": ruta_log(cfg),
    }
    if sistema(cfg):
        usuario = cfg.arranque["usuario"]
        d["UserName"] = usuario
        try:
            env["HOME"] = pwd.getpwnam(usuario).pw_dir
        except KeyError:
            pass
    return plistlib.dumps(d).decode()


def _dominio():
    return f"gui/{os.getuid()}"


def _servicio(cfg):
    return f"system/{cfg.etiqueta_latido}" if sistema(cfg) else f"{_dominio()}/{cfg.etiqueta_latido}"


def cargado(cfg):
    return subprocess.run(["launchctl", "print", _servicio(cfg)], capture_output=True).returncode == 0


def instrucciones_root(cfg):
    """Lo que tiene que hacer root en modo sistema (texto para el dueño; el kit no lo corre)."""
    return (f"root instala /Library/LaunchDaemons/{cfg.etiqueta_latido}.plist desde su propio repositorio (con UserName="
            f"{cfg.arranque.get('usuario')} y el log en {cfg.arranque.get('log')}), lo compara con la referencia "
            f"{ruta_plist(cfg)} y lo carga con launchctl bootstrap system. Para retirarlo: launchctl bootout {_servicio(cfg)}.")


def cargar(cfg):
    if cargado(cfg):
        return True, "ya estaba cargado"
    if sistema(cfg):
        return False, "SIGUE ROOT: " + instrucciones_root(cfg)
    r = subprocess.run(["launchctl", "bootstrap", _dominio(), ruta_plist(cfg)], capture_output=True, text=True)
    return r.returncode == 0, (r.stderr or r.stdout).strip()[:200]


def descargar(cfg):
    if not cargado(cfg):
        return True
    if sistema(cfg):
        return False  # lo baja root (instrucciones_root)
    return subprocess.run(["launchctl", "bootout", f"{_dominio()}/{cfg.etiqueta_latido}"], capture_output=True).returncode == 0


def otras_del_kit(cfg):
    """Tareas cargadas con el prefijo del kit que no son el latido (no debería haber ninguna)."""
    prefijo = f"com.{cfg.slug}.eco."
    if sistema(cfg):
        r = subprocess.run(["launchctl", "print", "system"], capture_output=True, text=True)
        vistas = {t.strip().strip('"') for l in r.stdout.splitlines() for t in l.split() if t.strip().strip('"').startswith(prefijo)}
        return sorted(v for v in vistas if v != cfg.etiqueta_latido)
    r = subprocess.run(["launchctl", "list"], capture_output=True, text=True)
    return [l.split()[-1] for l in r.stdout.splitlines() if l.split() and l.split()[-1].startswith(prefijo) and l.split()[-1] != cfg.etiqueta_latido]


def _sin_avisos(cfg):
    from ..comun.config import sin_avisos   # import local: config no se importa arriba en este módulo
    return sin_avisos(cfg)
