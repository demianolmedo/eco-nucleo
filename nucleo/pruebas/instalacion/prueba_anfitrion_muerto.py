#!/usr/bin/python3
"""Fase 4, criterio 5: se mata el proceso del anfitrión; el latido (cada 60 s, como el LaunchAgent) lo levanta y las sesiones
vuelven en menos de 3 minutos. Con claude-falso: no gasta turnos."""
import os, signal, sys, time
sys.argv.append("--falso")
K = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(K, "pruebas", "instalacion"))
import prueba_motor_real as base
from eco_kit.comun import sesiones, sesiones_anfitrion
from eco_kit.mac import despiertos, latido, sesion

cfg, home = base.armar()
try:
    for n in ("coordinador", "area1", "area2"):
        d = cfg.d["agentes"][[a["nombre"] for a in cfg.d["agentes"]].index(n)]
        d["siempre_despierto"] = True
    import json
    json.dump(cfg.d, open(cfg.r("config.json"), "w"))
    from eco_kit.comun import config
    cfg = config.cargar(cfg.raiz)
    latido.latir(cfg)  # primer latido: abre a los que deben estar despiertos
    base.esperar(lambda: all(sesion.abierta(cfg, n) for n in ("coordinador", "area1", "area2")), 60)
    antes = sorted(sesiones.lista(cfg))
    pid = sesiones_anfitrion.salud(cfg).get("pid")
    print("sesiones antes:", antes, "| anfitrión pid", pid)
    os.kill(pid, signal.SIGKILL)
    t_muerte = time.time()
    print("anfitrión matado a las", time.strftime("%H:%M:%S", time.localtime(t_muerte)), "(SIGKILL)")
    time.sleep(1)
    print("sesiones justo después:", sesiones_anfitrion.lista(cfg))
    vuelta = None
    while time.time() - t_muerte < 400:
        time.sleep(60 - (time.time() - t_muerte) % 60)   # un latido por minuto, como StartInterval 60
        latido.latir(cfg)
        if sorted(sesiones.lista(cfg)) == antes and all(sesion.estado(cfg, n) == "libre" for n in ("coordinador", "area1", "area2")):
            vuelta = time.time()
            break
    if vuelta:
        print("sesiones de vuelta a las", time.strftime("%H:%M:%S", time.localtime(vuelta)), "->", sorted(sesiones.lista(cfg)),
              "| anfitrión nuevo pid", sesiones_anfitrion.salud(cfg).get("pid"))
        print(f"diferencia: {vuelta - t_muerte:.0f} s ({'menos' if vuelta - t_muerte < 180 else 'MÁS'} de 3 minutos)")
    else:
        print("FALLA: las sesiones no volvieron en 400 s")
finally:
    for s in sesiones.lista(cfg):
        sesiones.matar(cfg, s)
    sesiones.apagar(cfg)
    import shutil
    shutil.rmtree(cfg.raiz, ignore_errors=True)
    shutil.rmtree(home, ignore_errors=True)
