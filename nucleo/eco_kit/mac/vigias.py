"""Vigías: comprobaciones sin modelo que despacha el latido. Sesión y Colgado corrigen antes de avisar; el resto solo avisa.
Cada vigía devuelve (problemas, bien): listas de (clave, texto) y de claves que pasaron."""
import os, shutil, time
from ..comun.salida import anotar
from ..comun import sesiones as ses
from . import sesion, candado, credenciales


def sesiones(cfg, st):
    """Abre las sesiones que falten. Avisa si falta la llave o si falla dos veces seguidas."""
    problemas, bien = [], []
    marca = cfg.arranque.get("marca")
    if marca:  # 1.1.0: sin la marca reciente de root (filtro de red cargado) no se abre ninguna sesión
        try:
            edad = time.time() - os.stat(marca).st_mtime
        except OSError:
            edad = None
        if edad is None or edad > cfg.arranque["marca_max_min"] * 60:
            det = "no existe" if edad is None else f"tiene {int(edad // 60)} min"
            return [("marca-arranque", f"No abro sesiones: la marca de arranque {marca} {det}. La deja root cuando el filtro de red está cargado.")], []
        bien.append("marca-arranque")
    fallos = st.setdefault("fallos_sesion", {})
    from . import despiertos
    for n in despiertos.deben_estar_despiertos(cfg):  # fase 3 (2.6): el latido solo reabre a los que deben estar despiertos
        viva = sesion.motor(cfg, n).capacidades().get("sesion_viva", True)
        if sesion.abierta(cfg, n) and (not viva or sesion.proceso(cfg, n)[0]):  # fase 8: Codex no tiene proceso entre turnos
            fallos[n] = 0
            bien += [f"sesion-{n}", f"sin-llave-{n}"]
            continue
        if not credenciales.leer_modelo(cfg, n):
            problemas.append((f"sin-llave-{n}", f"El agente {n} no puede arrancar: falta su llave del modelo. La carga el dueño: eco credencial poner {n} modelo"))
            continue
        if ses.existe(cfg, cfg.sesion(n)):
            ses.matar(cfg, cfg.sesion(n))  # sesión sin proceso del motor: se rehace
        ok, det = sesion.abrir(cfg, n)
        anotar(cfg.r("registro", "vigias.log"), f"sesión de {n}: {'reabierta' if ok else 'no abrió'} ({det})")
        fallos[n] = 0 if ok else fallos.get(n, 0) + 1
        if fallos[n] >= 2:
            problemas.append((f"sesion-{n}", f"La sesión del agente {n} está caída y no se pudo reabrir ({det})."))
    return problemas, bien


def colgado(cfg, st):
    problemas, bien = [], []
    reintentos = st.setdefault("retomas", {})
    limite = cfg.mant["colgado_min"] * 60
    for n in cfg.nombres():
        e = sesion.estado(cfg, n)
        if e == "sin-cupo":
            problemas.append((f"sin-cupo-{n}", f"El agente {n} está sin cupo: no responde hasta que se renueve. Sus tareas quedan sin entregar."))
            continue
        bien.append(f"sin-cupo-{n}")
        ult = sesion.ultima_actividad(cfg, n)
        if e != "ocupado" or ult is None or time.time() - ult < limite:
            bien.append(f"colgado-{n}")
            continue
        if ses.mirando(cfg, cfg.sesion(n)):
            continue  # hay alguien mirando o escribiendo en esa sesión: no se tocan teclas
        previos = [t for t in reintentos.get(n, []) if time.time() - t < 3600]
        if previos:
            problemas.append((f"colgado-{n}", f"El agente {n} lleva más de {cfg.mant['colgado_min']} minutos sin avanzar y ya se intentó destrabarlo en la última hora."))
            continue
        try:
            with candado.de(cfg, n, espera_s=5):
                sesion.motor(cfg, n).interrumpir(cfg, n, "[ECO vigia] Tu turno llevaba mucho tiempo sin avanzar y se interrumpió. Retoma lo que estabas haciendo.")
            reintentos[n] = previos + [time.time()]
            anotar(cfg.r("registro", "vigias.log"), f"{n}: turno colgado, interrumpido y retomado")
        except TimeoutError:
            pass
    return problemas, bien


def canal(cfg, st):
    problemas, bien = [], []
    for a in cfg.agentes:
        n = a["nombre"]
        if not ses.existe(cfg, cfg.sesion(n)):
            continue
        ps = sesion.puentes(cfg, n)
        if a["canal"] == "telegram":
            ok = len(ps) == 1 and os.path.realpath(ps[0][1] or "") == os.path.realpath(cfg.canal_dir(n))
            if (cfg.d.get("pruebas") or {}).get("sin_puente"):
                ok = True
        else:
            ok = not ps
        if ok:
            bien.append(f"canal-{n}")
        else:
            problemas.append((f"canal-{n}", f"El canal de Telegram del agente {n} no está como debe: se esperaba "
                                            f"{'un solo puente con su carpeta' if a['canal'] == 'telegram' else 'ninguno'} y hay {len(ps)}."))
    return problemas, bien


def cuenta_iniciada(cfg):
    """True si la carpeta de configuración común de algún motor tiene una cuenta con sesión iniciada (no debe)."""
    from ..motores import base as motores
    return any(m.cuenta_iniciada(cfg) for m in motores.modulos())


def de_credenciales(cfg, st):
    problemas, bien = [], []
    _, p = credenciales.revisar(cfg)
    _, ps = sesion.revisar(cfg)
    p += [x for x in ps if "llave del proceso" in x]
    if cuenta_iniciada(cfg):
        p.append("la carpeta de configuración común tiene una cuenta con sesión iniciada: un agente sin llave podría usarla")
    if p:
        problemas.append(("credenciales", "Credenciales: " + "; ".join(p)))
    else:
        bien.append("credenciales")
    return problemas, bien


def disco(cfg, st):
    libre = shutil.disk_usage(cfg.raiz).free / 1024 ** 3
    if libre < cfg.mant["disco_min_gb"]:
        return [("disco", f"Quedan {libre:.1f} GB libres en el disco. Con el disco lleno se dañan el respaldo y el buscador.")], []
    return [], ["disco"]
