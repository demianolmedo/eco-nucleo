"""Arranque en Linux: un servicio y un temporizador de systemd de USUARIO que corren `eco latido` cada minuto (el equivalente
al LaunchAgent de Mac y a la tarea programada de Windows). Misma interfaz que mac/launchd.py para el instalador: contenido,
ruta_plist, cargado, cargar, descargar, sistema, instrucciones_root, otras_del_kit, _casa.

- `contenido` y `ruta_plist` son los del servicio (lo que el plan muestra y el instalador escribe). `cargar` escribe además el
  temporizador, recarga systemd y lo habilita; `descargar` lo deshabilita y borra el temporizador.
- Modo "sistema" (un usuario que nunca inicia sesión): igual que en Mac, el kit no corre como root. Con unidades de usuario
  alcanza con `loginctl enable-linger <usuario>`, que lo hace root: instrucciones_root lo explica.
- Las órdenes van siempre como lista de argumentos (E13)."""
import os, subprocess
from . import rutas

_casa = rutas.casa


def sistema(cfg):
    return cfg.arranque.get("modo") == "sistema"


def unidad(cfg):
    return cfg.etiqueta_latido  # com.<slug>.eco.latido: letras, números, puntos y guiones (válido para systemd)


def ruta_plist(cfg):
    return os.path.join(rutas.unidades(), unidad(cfg) + ".service")


def ruta_temporizador(cfg):
    return os.path.join(rutas.unidades(), unidad(cfg) + ".timer")


def _escapar(v):
    """Un valor para Environment= o ExecStart= de systemd: entre comillas dobles, con \\, " y % escapados."""
    return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%") + '"'


def _ruta_cruda(ruta):
    """WorkingDirectory= no acepta comillas (systemd-analyze verify: "path is not absolute"): va la ruta tal cual, que puede
    tener espacios, con % escapado. Un salto de línea partiría la unidad: se rechaza."""
    if any(c in ruta for c in "\n\r\0"):
        raise ValueError("la raíz tiene un salto de línea: no se puede poner en una unidad de systemd")
    return ruta.replace("%", "%%")


def contenido(cfg):
    from ..comun import sesiones
    env = {"ECO_RAIZ": cfg.raiz, "PATH": os.environ.get("ECO_PATH") or os.pathsep.join(rutas.bin_sistema()),
           "ECO_SESIONES": sesiones.nombre(),
           **_sin_avisos(cfg)}
    lineas = ["[Unit]", f"Description=AgentesNexo: latido del equipo {cfg.nombre}".replace("\n", " "), "",
              "[Service]", "Type=oneshot",
              f"ExecStart={_escapar(cfg.r('kit', 'eco'))} latido",
              f"WorkingDirectory={_ruta_cruda(cfg.raiz)}"]
    lineas += [f"Environment={_escapar(f'{k}={v}')}" for k, v in env.items()]
    lineas += ["Nice=10", "TimeoutStartSec=10min", "NoNewPrivileges=yes", ""]
    return "\n".join(lineas)


def contenido_temporizador(cfg):
    return "\n".join(["[Unit]", f"Description=AgentesNexo: latido cada minuto ({cfg.slug})", "",
                      "[Timer]", "OnStartupSec=30s", "OnUnitActiveSec=60s", "AccuracySec=5s",
                      f"Unit={unidad(cfg)}.service", "",
                      "[Install]", "WantedBy=timers.target", ""])


def _ctl(*args):
    return subprocess.run(["systemctl", "--user", *args], capture_output=True, text=True, timeout=30)


def cargado(cfg):
    try:
        return _ctl("is-active", "--quiet", unidad(cfg) + ".timer").returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def instrucciones_root(cfg):
    usuario = cfg.arranque.get("usuario") or "<usuario>"
    return (f"para que el latido corra sin que {usuario} inicie sesión, root corre `loginctl enable-linger {usuario}` "
            f"(en NixOS: users.users.{usuario}.linger = true). Para retirarlo: loginctl disable-linger {usuario}. "
            f"El temporizador es del usuario: {ruta_temporizador(cfg)}.")


def cargar(cfg):
    os.makedirs(rutas.unidades(), exist_ok=True)
    if not os.path.exists(ruta_plist(cfg)):
        with open(ruta_plist(cfg), "w") as f:
            f.write(contenido(cfg))
    with open(ruta_temporizador(cfg), "w") as f:
        f.write(contenido_temporizador(cfg))
    try:
        _ctl("daemon-reload")
        r = _ctl("enable", "--now", unidad(cfg) + ".timer")
    except (OSError, subprocess.SubprocessError) as e:
        return False, f"systemctl --user: {e}"[:200]
    if r.returncode != 0:
        return False, (r.stderr or r.stdout).strip()[:200]
    return True, "temporizador habilitado" + ("" if not sistema(cfg) else "; " + instrucciones_root(cfg))


def descargar(cfg):
    try:
        _ctl("disable", "--now", unidad(cfg) + ".timer")
        _ctl("stop", unidad(cfg) + ".service")
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        os.remove(ruta_temporizador(cfg))
    except OSError:
        pass
    try:
        _ctl("daemon-reload")
    except (OSError, subprocess.SubprocessError):
        pass
    return not cargado(cfg)


def otras_del_kit(cfg):
    """Unidades de usuario con el prefijo del kit que no son el latido (no debería haber ninguna)."""
    prefijo = f"com.{cfg.slug}.eco."
    try:
        r = _ctl("list-unit-files", "--no-legend", "--plain")
    except (OSError, subprocess.SubprocessError):
        return []
    vistas = {l.split()[0].rsplit(".", 1)[0] for l in r.stdout.splitlines() if l.split() and l.split()[0].startswith(prefijo)}
    return sorted(v for v in vistas if v != unidad(cfg))


def _sin_avisos(cfg):
    from ..comun.config import sin_avisos   # import local: config no se importa arriba en este módulo
    return sin_avisos(cfg)
