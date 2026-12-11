"""Credenciales en Windows: los mismos archivos que en Mac (credenciales/ y credenciales/canales/<agente>/.env), con permisos solo del
usuario puestos con icacls. `credencial revisar` comprueba esos permisos (en Mac, el 600)."""
import subprocess
from . import rutas


def proteger(ruta):
    r = subprocess.run(["icacls", ruta, "/inheritance:r", "/grant:r", f"{rutas.dominio_usuario()}:F"], capture_output=True, text=True)
    return r.returncode == 0


def solo_del_usuario(ruta):
    r = subprocess.run(["icacls", ruta], capture_output=True, text=True)
    return r.returncode == 0 and rutas.solo_del_usuario(r.stdout)
