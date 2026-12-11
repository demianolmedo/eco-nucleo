"""Aviso local en Linux con notify-send (libnotify): respaldo cuando un aviso no se pudo entregar por Telegram.
Sin sesión gráfica o sin notify-send no hay aviso local: queda en el registro y devuelve False."""
import shutil, subprocess
from .. import plataforma


def notificar(titulo, texto=""):
    b = plataforma.buscar("notify-send")
    if not b:
        return False
    limpio = lambda s: s.replace("\n", " ")[:200]
    try:
        # lista de argumentos (sin shell) y "--" para que un texto que empiece con "-" no se lea como opción
        r = subprocess.run([b, "--app-name=AgentesNexo", "--", limpio(titulo), limpio(texto)], capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 0
