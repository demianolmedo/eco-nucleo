"""Lo que cambia entre Mac y Windows, en un solo lugar (fase 4).

- `bloquear` / `soltar`: el candado de archivos que el kit hacía con fcntl.flock. En Windows, msvcrt.locking sobre el
  primer byte (fcntl no existe ahí: 9 módulos del kit 1.2.1 no cargaban, S8 de la fase 1).
- `nombre()` y `modulo(<parte>)`: eligen eco_kit.mac, eco_kit.win o eco_kit.linux.
- Linux (pedido 1 de NexOS): eco_kit.linux trae solo lo que cambia (arranque con systemd, rutas XDG, notify-send, Secret
  Service); para lo demás, que es POSIX, `modulo()` cae en eco_kit.mac. En Mac y Windows nada cambia.
"""
import importlib, os, sys

ES_WINDOWS = sys.platform == "win32"
ES_LINUX = sys.platform.startswith("linux")


def nombre():
    return "win" if ES_WINDOWS else "linux" if ES_LINUX else "mac"


def modulo(parte):
    """eco_kit.<mac|win|linux>.<parte>. En Linux, si la parte no tiene versión propia, la de Mac (es POSIX)."""
    if nombre() == "linux":
        try:
            return importlib.import_module(f"eco_kit.linux.{parte}")
        except ModuleNotFoundError as e:
            if e.name != f"eco_kit.linux.{parte}":
                raise
            return importlib.import_module(f"eco_kit.mac.{parte}")
    return importlib.import_module(f"eco_kit.{nombre()}.{parte}")


def path_programas(base=None):
    """El PATH para buscar o correr un programa del sistema. En Linux suma las carpetas de linux/rutas.bin_sistema(): un
    servicio de systemd (por ejemplo, el del núcleo en NexOS) arranca con un PATH que no trae /run/current-system/sw/bin, y
    ahí viven los motores. En Mac y Windows es el PATH de siempre."""
    partes = [p for p in (base if base is not None else os.environ.get("PATH", "/usr/bin:/bin")).split(os.pathsep) if p]
    if ES_LINUX:
        from .linux import rutas
        partes += [p for p in rutas.bin_sistema() if p not in partes]
    return os.pathsep.join(partes)


def buscar(programa):
    """shutil.which con path_programas(): en Linux también encuentra lo que está en las carpetas del sistema."""
    import shutil
    return shutil.which(programa) or (shutil.which(programa, path=path_programas()) if ES_LINUX else None)


def arranque():
    """La tarea de arranque del latido: LaunchAgent en Mac (mac/launchd.py), tarea programada en Windows (win/arranque.py),
    servicio y temporizador de systemd de usuario en Linux (linux/systemd.py)."""
    if ES_WINDOWS:
        return modulo("arranque")
    return modulo("systemd" if ES_LINUX else "launchd")


if ES_WINDOWS:
    import msvcrt

    def bloquear(f, exclusivo=True, esperar=True):
        """Toma el candado del archivo abierto `f`. Sin esperar, lanza BlockingIOError si está tomado."""
        f.seek(0)
        try:
            msvcrt.locking(f.fileno(), msvcrt.LK_LOCK if esperar else msvcrt.LK_NBLCK, 1)
        except OSError as ex:
            raise BlockingIOError(str(ex)) if not esperar else ex

    def soltar(f):
        try:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
else:
    import fcntl

    def bloquear(f, exclusivo=True, esperar=True):
        """Toma el candado del archivo abierto `f`. Sin esperar, lanza BlockingIOError si está tomado."""
        fcntl.flock(f, (fcntl.LOCK_EX if exclusivo else fcntl.LOCK_SH) | (0 if esperar else fcntl.LOCK_NB))

    def soltar(f):
        fcntl.flock(f, fcntl.LOCK_UN)
