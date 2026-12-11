"""Un candado por agente: lo toma quien vaya a escribir en el panel de esa sesión (decir, tareas, limpieza, vigía)."""
import contextlib, os, time
from .. import plataforma


@contextlib.contextmanager
def de(cfg, agente, espera_s=30):
    """Toma el candado del agente o lanza TimeoutError."""
    d = cfg.r("registro", "candados")
    os.makedirs(d, exist_ok=True)
    f = open(os.path.join(d, f"{agente}.lock"), "w")
    limite = time.time() + espera_s
    try:
        while True:
            try:
                plataforma.bloquear(f, esperar=False)
                break
            except OSError:
                if time.time() >= limite:
                    raise TimeoutError(f"el panel de {agente} está en uso por otro proceso del kit")
                time.sleep(0.5)
        yield
    finally:
        try:
            plataforma.soltar(f)
        finally:
            f.close()
