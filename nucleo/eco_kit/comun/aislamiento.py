"""Aislamiento y permisos de la raíz (fase 3, PLAN 2.2; hallazgo de S1 en la fase 1).

El motor lee archivos de instrucciones de TODAS las carpetas superiores a la de trabajo, aunque su carpeta de
configuración sea propia. Por eso, al instalar y en cada arranque, el núcleo revisa las carpetas superiores a la raíz:
si alguna tiene lo que el motor heredaría (motores/<m>.py: HEREDADOS), no abre agentes y nombra la carpeta.

Raíz por usuario (decisión del 26-nov): /Users/Shared/AgentesNexo-<usuario>/<slug>/, con la carpeta del usuario en 700
y él como dueño. /Users/Shared trae el sticky bit: nadie más la borra ni la renombra.
"""
import os, stat
try:
    import pwd
except ImportError:  # Windows
    pwd = None

BASE_MAC = "/Users/Shared"


def heredados():
    from ..motores import base as motores
    return motores.juntar("HEREDADOS")


def carpeta_usuario(usuario=None):
    from .. import plataforma
    if plataforma.ES_WINDOWS:  # fase 4: C:\AgentesNexo\<usuario> (o C:\AgentesNexo-<usuario>, lo decide la tanda de Windows)
        return plataforma.modulo("rutas").carpeta_usuario(usuario)
    if plataforma.ES_LINUX:  # pedido 1 de NexOS: $XDG_DATA_HOME/AgentesNexo (linux/rutas.py)
        return plataforma.modulo("rutas").carpeta_usuario(usuario)
    usuario = usuario or pwd.getpwuid(os.getuid()).pw_name
    return os.path.join(BASE_MAC, f"AgentesNexo-{usuario}")


def raiz_por_defecto(slug, usuario=None):
    return os.path.join(carpeta_usuario(usuario), slug)


def superiores(raiz):
    """Las carpetas superiores a la raíz, de la más cercana a /. Se usa la ruta real (sin enlaces)."""
    r = os.path.realpath(raiz)
    res = []
    while True:
        padre = os.path.dirname(r)
        if padre == r:
            return res
        res.append(padre)
        r = padre


def encontrar(raiz):
    """[(carpeta superior, nombre heredado)] que el motor cargaría por encima de la raíz."""
    hall = []
    for c in superiores(raiz):
        for h in heredados():
            if os.path.lexists(os.path.join(c, h)):
                hall.append((c, h))
    return hall


def revisar(cfg):
    """None si la raíz está aislada; si no, el texto que se le muestra al dueño (nombra la carpeta)."""
    if (cfg.d.get("pruebas") or {}).get("sin_aislamiento"):
        return None
    hall = encontrar(cfg.raiz)
    if not hall:
        return None
    c, h = hall[0]
    return (f"no abro agentes: la carpeta {c} tiene {h}, y el motor lo leería en todos los agentes. "
            f"Mueve la raíz fuera de esa carpeta (por ejemplo a {carpeta_usuario()}) o quita {h} de ahí")


def crear_carpeta_usuario(usuario=None):
    """Crea /Users/Shared/AgentesNexo-<usuario>/ en 700, del usuario. Si ya existe, la deja en 700 si es suya.
    En Windows, la carpeta del usuario con la ACL solo para él (win/rutas.py)."""
    from .. import plataforma
    if plataforma.ES_WINDOWS or plataforma.ES_LINUX:
        return plataforma.modulo("rutas").crear_carpeta_usuario()
    c = carpeta_usuario(usuario)
    os.makedirs(c, mode=0o700, exist_ok=True)
    st = os.stat(c)
    if st.st_uid != os.getuid():
        raise PermissionError(f"{c} existe y no es de este usuario: no la uso")
    os.chmod(c, 0o700)
    return c


def permisos(ruta):
    """(modo como texto 'drwx------', dueño) de una ruta."""
    st = os.stat(ruta)
    return stat.filemode(st.st_mode), pwd.getpwuid(st.st_uid).pw_name
