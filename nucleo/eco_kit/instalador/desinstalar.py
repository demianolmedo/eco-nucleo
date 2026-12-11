"""eco desinstalar: retira todo lo instalado. Solo en la terminal del dueño. La raíz no se borra: se mueve."""
import os, shutil, subprocess, sys, time
from ..comun import config
from ..comun.salida import Negado
from .. import plataforma
launchd = plataforma.arranque()  # fase 4: LaunchAgent en Mac, tarea programada en Windows
from ..comun import sesiones


def desinstalar(cfg, borrar_credenciales=True, eco=print):
    """Hace el retiro. Devuelve la ruta de la carpeta retirada."""
    if launchd.sistema(cfg) and launchd.cargado(cfg):
        eco("SIGUE ROOT: la tarea de arranque sigue cargada. " + launchd.instrucciones_root(cfg))
    launchd.descargar(cfg)
    try:
        os.remove(launchd.ruta_plist(cfg))
        eco(f"tarea de arranque {cfg.etiqueta_latido}: descargada y borrada")
    except OSError:
        eco("tarea de arranque: no estaba")
    # 1.1.0: lo que un agente pudo dejar programado fuera del kit (se avisa; no se borra a ciegas).
    r = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    if r.returncode == 0 and r.stdout.strip():
        eco("AVISO: el usuario tiene un crontab (crontab -l). Revísalo y bórralo si era de los agentes.")
    la = os.path.join(launchd._casa(), "Library", "LaunchAgents")
    restos = [x for x in (os.listdir(la) if os.path.isdir(la) else []) if x.endswith(".plist")]
    if restos:
        eco("AVISO: quedan LaunchAgents del usuario: " + ", ".join(sorted(restos)[:10]))
    for s in sesiones.lista(cfg):
        if s.startswith("eco-"):
            sesiones.matar(cfg, s)
    sesiones.apagar(cfg)
    eco("sesiones cerradas")
    if borrar_credenciales:
        shutil.rmtree(cfg.r("credenciales"), ignore_errors=True)
        # fase 5: los tokens de los bots ya viven en credenciales/canales/ y se van con credenciales/. Una raíz vieja puede tener canales/
        if os.path.isdir(cfg.r("canales")):
            for n in os.listdir(cfg.r("canales")):
                try:
                    os.remove(cfg.r("canales", n, ".env"))
                except OSError:
                    pass
        eco("credenciales borradas")
    destino = f"{cfg.raiz}.retirado-{time.strftime('%Y%m%d-%H%M%S')}"
    os.rename(cfg.raiz, destino)
    with open(os.path.join(destino, "VOLVER-ATRAS.md"), "a") as f:
        f.write(f"- {time.strftime('%Y-%m-%d %H:%M')} · DESINSTALADO. Credenciales {'borradas' if borrar_credenciales else 'CONSERVADAS en esta carpeta'}.\n")
    eco(f"la raíz quedó en {destino} (memorias y registro adentro" + ("" if borrar_credenciales else "; CONSERVA credenciales") + ")")
    return destino


def desde_app(cfg, borrar_credenciales=False, eco=print):
    """Fase 9: Ajustes > Desinstalar. Quita el arranque automático, cierra las sesiones y olvida la llave del dueño (su huella;
    la app borra la llave del llavero y se manda a la Papelera). La carpeta del equipo queda donde está, intacta: memorias,
    configuración y registro. Las credenciales de los agentes se borran solo si el dueño lo pide."""
    if launchd.sistema(cfg) and launchd.cargado(cfg):
        eco("SIGUE ROOT: la tarea de arranque sigue cargada. " + launchd.instrucciones_root(cfg))
    launchd.descargar(cfg)
    try:
        os.remove(launchd.ruta_plist(cfg))
        eco(f"arranque automático ({cfg.etiqueta_latido}): quitado")
    except OSError:
        eco("arranque automático: no estaba")
    for s in sesiones.lista(cfg):
        if s.startswith("eco-"):
            sesiones.matar(cfg, s)
    sesiones.apagar(cfg)
    eco("sesiones cerradas")
    if borrar_credenciales:
        shutil.rmtree(cfg.r("credenciales"), ignore_errors=True)
        eco("credenciales de los agentes borradas")
    try:
        os.remove(cfg.r("servicio", "llave.huella"))
    except OSError:
        pass
    with open(cfg.r("VOLVER-ATRAS.md"), "a") as f:
        f.write(f"- {time.strftime('%Y-%m-%d %H:%M')} · App desinstalada. La carpeta del equipo se conserva aquí. Credenciales "
                f"{'borradas' if borrar_credenciales else 'conservadas'}. Para volver: instalar la app y elegir esta carpeta.\n")
    eco(f"la carpeta del equipo quedó en {cfg.raiz}")
    return cfg.raiz


def main(argv):
    if "--desde-app" in argv:
        # la app prueba que es el dueño: su llave por la entrada estándar, comparada con la huella (un agente no la tiene)
        from ..servicio import llave_dueno
        raiz = os.environ.get("ECO_RAIZ")
        sin_equipo = bool(raiz) and not config.hay_equipo(raiz)   # se desinstala antes de terminar el asistente
        cfg = config.Cfg(config.base_asistente(os.path.abspath(raiz)), os.path.abspath(raiz)) if sin_equipo else config.cargar(raiz)
        if os.environ.get("ECO_AGENTE") or not llave_dueno.es_del_dueno(cfg, sys.stdin.read().strip()):
            raise Negado("desinstalar desde la app necesita la llave del dueño")
        if sin_equipo:  # sin equipo no hay arranque automático ni sesiones: solo se olvida la llave
            try:
                os.remove(cfg.r("servicio", "llave.huella"))
            except OSError:
                pass
            with open(cfg.r("VOLVER-ATRAS.md"), "a") as f:
                f.write(f"- {time.strftime('%Y-%m-%d %H:%M')} · App desinstalada antes de crear el equipo. La carpeta se conserva aquí.\n")
            print(f"la carpeta quedó en {cfg.raiz}")
            return 0
        desde_app(cfg, "--borrar-credenciales" in argv)
        return 0
    raiz = None
    if "--raiz" in argv:
        raiz = os.path.abspath(os.path.expanduser(argv[argv.index("--raiz") + 1]))
    cfg = config.cargar(raiz)
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise Negado("desinstalar lo hace el dueño en su propia terminal; un agente no puede")
    if input(f"Vas a retirar el ecosistema de {cfg.nombre}. Escribe el nombre de la empresa para confirmar: ").strip() != cfg.nombre:
        print("No coincide. No se hizo nada.")
        return 1
    borrar = input("¿Borrar las credenciales (llaves y tokens)? [S/n]: ").strip().lower() not in ("n", "no")
    desinstalar(cfg, borrar)
    return 0
