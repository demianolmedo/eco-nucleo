"""Arranque en Windows: una tarea programada "AgentesNexo-<slug>" que corre `eco latido` cada minuto desde que el usuario
inicia sesión (el equivalente al LaunchAgent de Mac). Misma interfaz que mac/launchd.py para el instalador:
contenido, ruta_plist, cargado, cargar, descargar, sistema, instrucciones_root. El plan muestra el XML antes de crearla y
`deshacer` la quita."""
import os, subprocess
from xml.sax.saxutils import escape


def nombre(cfg):
    return f"AgentesNexo-{cfg.slug}"


def sistema(cfg):
    return False  # en Windows no hay modo sistema: la tarea es del usuario


def ruta_plist(cfg):
    """El XML de la tarea queda en la raíz (referencia; la tarea de verdad la guarda el Programador de tareas)."""
    return cfg.r("arranque", nombre(cfg) + ".xml")


def contenido(cfg):
    eco = cfg.r("kit", "eco.cmd")
    usuario = os.environ.get("USERDOMAIN", "") + "\\" + os.environ.get("USERNAME", "") if os.environ.get("USERDOMAIN") else os.environ.get("USERNAME", "")
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.4" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>AgentesNexo: latido del equipo {escape(cfg.nombre)}</Description></RegistrationInfo>
  <Triggers>
    <LogonTrigger><Enabled>true</Enabled><UserId>{escape(usuario)}</UserId>
      <Repetition><Interval>PT1M</Interval><StopAtDurationEnd>false</StopAtDurationEnd></Repetition>
    </LogonTrigger>
  </Triggers>
  <Principals><Principal id="Usuario"><UserId>{escape(usuario)}</UserId><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy><DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries><ExecutionTimeLimit>PT10M</ExecutionTimeLimit><Hidden>true</Hidden>
  </Settings>
  <Actions Context="Usuario"><Exec><Command>{escape(eco)}</Command><Arguments>latido</Arguments><WorkingDirectory>{escape(cfg.raiz)}</WorkingDirectory></Exec></Actions>
</Task>
"""


def orden_crear(cfg):
    return ["schtasks", "/Create", "/TN", nombre(cfg), "/XML", ruta_plist(cfg), "/F"]


def orden_quitar(cfg):
    return ["schtasks", "/Delete", "/TN", nombre(cfg), "/F"]


def cargado(cfg):
    return subprocess.run(["schtasks", "/Query", "/TN", nombre(cfg)], capture_output=True).returncode == 0


def cargar(cfg):
    os.makedirs(os.path.dirname(ruta_plist(cfg)), exist_ok=True)
    with open(ruta_plist(cfg), "w", encoding="utf-16") as f:
        f.write(contenido(cfg))
    r = subprocess.run(orden_crear(cfg), capture_output=True, text=True)
    return r.returncode == 0, (r.stderr or r.stdout).strip()[:200]


def descargar(cfg):
    subprocess.run(orden_quitar(cfg), capture_output=True)


def instrucciones_root(cfg):
    return "En Windows la tarea es del usuario: no hace falta un administrador."


def _casa():
    return os.path.expanduser("~")
