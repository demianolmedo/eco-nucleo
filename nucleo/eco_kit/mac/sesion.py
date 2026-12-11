"""Sesiones de los agentes: una sesión por agente, con su llave, su perfil y su canal.

Fase 3: este módulo ya no conoce al motor ni a la implementación de sesiones. Pide todo al adaptador del agente
(motores/base.py) y a comun/sesiones.py. La llave se lee dentro de la sesión (`eco sesion dentro <agente>`): no aparece
en la orden de la sesión ni en ningún log. Sin llave, la sesión no arranca.

Despiertos con tope (PLAN 2.6) en comun/despiertos.py: `abrir` respeta `despiertos_max`.
"""
import os, sys
from ..comun import config, sesiones
from ..comun.salida import tabla
from ..motores import base as motores
from . import credenciales


def motor(cfg, n):
    return motores.de(cfg, n)


def dentro(cfg, n):
    return motores.modulo(cfg.agente(n).get("motor") or motores.por_defecto()).dentro(cfg, n)


def abierta(cfg, n):
    """Despierto: con una sesión viva (Claude Code) o marcado despierto aunque no tenga un turno en curso (Codex)."""
    return motor(cfg, n).abierta(cfg, n)


def abrir(cfg, n, cuenta=None, con_lugar=True):
    """Abre la sesión del agente si no está. Con con_lugar, respeta despiertos_max (duerme al más quieto si hace falta).
    Devuelve (ok, detalle)."""
    cfg.agente(n)
    if abierta(cfg, n):
        return True, "ya estaba abierta"
    from ..comun import aislamiento
    problema = aislamiento.revisar(cfg)
    if problema:
        return False, problema
    marca = cfg.arranque.get("marca")
    if marca:  # 1.1.1: ninguna sesión abre sin la marca reciente de root (filtro de red cargado)
        import time
        try:
            vieja = time.time() - os.stat(marca).st_mtime > cfg.arranque["marca_max_min"] * 60
        except OSError:
            vieja = True
        if vieja:
            return False, f"falta la marca de arranque {marca} (o es vieja): el filtro de red no está confirmado"
    ok, det = verificar_skills(cfg, n)
    if not ok:
        return False, det
    if con_lugar:
        from . import despiertos
        ok, det = despiertos.hacer_lugar(cfg, n)
        if not ok:
            return False, det
    return motor(cfg, n).abrir(cfg, n, cuenta)


def verificar_skills(cfg, n):
    """Fase 7 (E5), antes de abrir cada sesión: `eco skill verificar` del agente. Si falla, no se abre ESA sesión, se le avisa
    al dueño y el latido reintenta en el próximo ciclo. Si deja algo en cuarentena no es una falla: se abre y queda en Actividad."""
    from ..comun import avisar, actividad
    try:
        from . import propuestas
        fuera = propuestas.verificar(cfg, n)
    except Exception as ex:
        avisar.problema(cfg, f"skills-{n}", f"No abrí la sesión de {n}: la verificación de sus skills falló ({type(ex).__name__}). Lo reintento en el próximo latido.")
        return False, f"la verificación de skills falló ({type(ex).__name__}): no abro la sesión"
    avisar.bien(cfg, f"skills-{n}")
    if fuera:
        actividad.anotar(cfg, "sistema", f"{n}: skills en cuarentena antes de abrir su sesión: {', '.join(fuera)}")
    return True, ""


def cerrar(cfg, n):
    return motor(cfg, n).cerrar(cfg, n)


def estado(cfg, n):
    """Estado fino del kit: libre, ocupado, pide-permiso, sin-cupo, caida o desconocido."""
    return motor(cfg, n).estado_fino(cfg, n)


def estado_contrato(cfg, n):
    return motor(cfg, n).estado(cfg, n)


def esperar_libre(cfg, n, segundos, paso=3):
    return motor(cfg, n).esperar_libre(cfg, n, segundos, paso)


def proceso(cfg, n):
    return motor(cfg, n).proceso(cfg, n)


def ultima_actividad(cfg, n):
    return motor(cfg, n).ultima_actividad(cfg, n)


def puentes(cfg, n):
    return motor(cfg, n).puentes(cfg, n)


def teclear(cfg, n, mensaje):
    return motor(cfg, n).teclear(cfg, n, mensaje)


def hay_conversacion(cfg, n):
    return motores.modulo(cfg.agente(n).get("motor") or motores.por_defecto()).hay_conversacion(cfg, n)


def sembrar_confianza(cfg):
    for m in motores.modulos():
        m.sembrar_confianza(cfg)


def revisar(cfg):
    """Devuelve (filas, problemas). Fila: (agente, sesión, estado, llave, puente)."""
    filas, problemas = [], []
    for a in cfg.agentes:
        n = a["nombre"]
        if not abierta(cfg, n):
            dormido = a.get("_dormido") or _esta_dormido(cfg, n)
            filas.append((n, "dormido" if dormido else "cerrada", "-", "-", "-"))
            if not dormido:
                problemas.append(f"{n}: sesión cerrada")
            continue
        m = motor(cfg, n)
        pid, _ = m.proceso(cfg, n)
        est = m.estado_fino(cfg, n)
        llave = "-"
        if not m.capacidades().get("sesion_viva", True):  # fase 8: sin sesión viva no hay proceso que revisar entre turnos
            filas.append((n, "despierto", est, "por turno", "puente" if a["canal"] == "telegram" else "ninguno"))
            continue
        if pid:
            en_proceso = m.entorno_de(pid, m.var_llave(a))
            en_archivo = credenciales.leer_modelo(cfg, n)
            if en_proceso and en_archivo and credenciales.huella(en_proceso) == credenciales.huella(en_archivo):
                llave = "la suya"
            else:
                llave = "NO COINCIDE"
                problemas.append(f"{n}: la llave del proceso no es la de su archivo, o no es de la clase {a['llave_tipo']}")
        else:
            problemas.append(f"{n}: sin proceso del motor")
        if est == "desconocido":
            problemas.append(f"{n}: estado desconocido (la lectura de pantalla no reconoce la sesión)")
        ps = m.puentes(cfg, n)
        if a["canal"] == "telegram":
            bien = len(ps) == 1 and os.path.realpath(ps[0][1] or "") == os.path.realpath(cfg.canal_dir(n))
            puente = "propio" if bien else f"MAL ({len(ps)})"
            if not bien and not (cfg.d.get("pruebas") or {}).get("sin_puente"):
                problemas.append(f"{n}: se esperaba un solo puente de Telegram con su carpeta y hay {len(ps)}")
        else:
            puente = "ninguno" if not ps else f"SOBRA ({len(ps)})"
            if ps:
                problemas.append(f"{n}: no tiene canal y hay un puente de Telegram en su sesión")
        filas.append((n, "abierta", est, llave, puente))
    return filas, problemas


def _esta_dormido(cfg, n):
    from . import despiertos
    return despiertos.dormido(cfg, n)


def main(argv):
    cfg = config.cargar()
    if argv[:1] == ["dentro"] and len(argv) == 2:
        return dentro(cfg, argv[1])
    if argv[:1] == ["abrir"]:
        mal = 0
        for n in argv[1:] or cfg.nombres():
            ok, det = abrir(cfg, n)
            print(f"{n}: {det}")
            mal += not ok
        return 1 if mal else 0
    if argv[:1] == ["cerrar"]:
        for n in argv[1:] or cfg.nombres():
            print(f"{n}: {'cerrada' if cerrar(cfg, n) else 'no estaba abierta'}")
        return 0
    if argv[:1] == ["estado"]:
        filas, problemas = revisar(cfg)
        print(tabla(filas, ("agente", "sesión", "estado", "llave", "puente")))
        for p in problemas:
            print("PROBLEMA:", p)
        return 1 if problemas else 0
    print("uso: eco sesion abrir|cerrar|estado [agente...]", file=sys.stderr)
    return 2
