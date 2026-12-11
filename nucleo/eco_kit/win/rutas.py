"""Raíz en Windows (PLAN 2.2): C:\\AgentesNexo\\<usuario>\\<slug>\\, con la ACL solo para ese usuario (icacls).

Si C:\\AgentesNexo no deja que un segundo usuario cree su carpeta (por ejemplo, porque la creó otro sin herencia), se usa
C:\\AgentesNexo-<usuario>\\<slug>\\, igual que en Mac (/Users/Shared/AgentesNexo-<usuario>/). Lo decide la tanda de Windows
con `probar_raiz()` y queda anotado en el informe y en PLAN 2.2.
"""
import ntpath, os, subprocess

BASE = "C:\\AgentesNexo"


def usuario():
    return os.environ.get("USERNAME") or "usuario"


def dominio_usuario():
    d = os.environ.get("USERDOMAIN")
    return f"{d}\\{usuario()}" if d else usuario()


def carpeta_usuario(u=None, separada=False):
    u = u or usuario()
    return f"{BASE}-{u}" if separada else ntpath.join(BASE, u)


def raiz_por_defecto(slug, u=None, separada=False):
    return ntpath.join(carpeta_usuario(u, separada), slug)


def orden_acl(carpeta, quien=None):
    """icacls que deja la carpeta solo para el usuario: sin herencia, control total al usuario y a nadie más.
    (Lista de argumentos: nunca texto de shell, E13.)"""
    return ["icacls", carpeta, "/inheritance:r", "/grant:r", f"{quien or dominio_usuario()}:(OI)(CI)F"]


def solo_del_usuario(salida_icacls, quien=None):
    """True si la salida de `icacls <carpeta>` solo da acceso al usuario (SYSTEM no cuenta: es el sistema)."""
    quien = (quien or dominio_usuario()).lower()
    entradas = []
    for linea in salida_icacls.splitlines():
        if ":(" in linea:
            entradas.append(linea.split(":(")[0].strip().lower())  # la primera trae la ruta delante: se compara por el final
    otros = [e for e in entradas if not (e.endswith(quien) or e.endswith("nt authority\\system"))]
    return bool(entradas) and not otros


def crear_carpeta_usuario(separada=False):
    c = carpeta_usuario(separada=separada)
    os.makedirs(c, exist_ok=True)
    r = subprocess.run(orden_acl(c), capture_output=True, text=True)
    if r.returncode != 0:
        raise PermissionError(f"icacls no pudo dejar {c} solo para el usuario: {(r.stderr or r.stdout).strip()[:200]}")
    return c


def probar_raiz():
    """Para la tanda de Windows: intenta C:\\AgentesNexo\\<usuario> y, si falla, C:\\AgentesNexo-<usuario>. Devuelve (carpeta, icacls)."""
    for separada in (False, True):
        try:
            c = crear_carpeta_usuario(separada)
            return c, subprocess.run(["icacls", c], capture_output=True, text=True).stdout
        except OSError:
            continue
    raise PermissionError("no se pudo crear la carpeta del usuario en C:\\")
