"""Latido: la única tarea de arranque del kit. Corre cada minuto y despacha todo lo periódico con sus cadencias:
vigías, tareas fijas, cola de mensajes, permisos, guardia de memoria, limpieza nocturna, medición, prueba diaria,
escaneo de credenciales y actualización. No llama al modelo: solo entrega mensajes a sesiones vivas."""
import datetime, json, os, sys, time, traceback
from .. import plataforma
from ..comun import config, avisar, memoria, medir, buscador, dueno
from ..comun.salida import anotar
from . import vigias, tareas, decir, permisos, limpieza, credenciales, hechos


def _leer(cfg):
    try:
        with open(cfg.r("registro", "latido.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _guardar(cfg, st):
    with open(cfg.r("registro", "latido.json") + ".tmp", "w") as f:
        json.dump(st, f, indent=1)
    os.replace(cfg.r("registro", "latido.json") + ".tmp", cfg.r("registro", "latido.json"))


def _toca(st, trabajo, cada_s, ahora):
    if ahora - st.setdefault("hechos", {}).get(trabajo, 0) >= cada_s:
        st["hechos"][trabajo] = ahora
        return True
    return False


def _diario(cfg, st, trabajo, hhmm, ahora):
    dt = datetime.datetime.fromtimestamp(ahora, cfg.zoneinfo())
    hoy = dt.strftime("%Y-%m-%d")
    if dt.strftime("%H:%M") >= hhmm and st.setdefault("diarios", {}).get(trabajo) != hoy:
        st["diarios"][trabajo] = hoy
        return True
    return False


def latir(cfg, ahora=None):
    """Un latido. Devuelve la lista de trabajos que corrieron."""
    ahora = ahora or time.time()
    os.makedirs(cfg.r("registro"), exist_ok=True)
    cand = open(cfg.r("registro", "latido.candado"), "w")
    try:
        plataforma.bloquear(cand, esperar=False)
    except OSError:
        return ["(otro latido en curso)"]
    st, corrieron = _leer(cfg), []

    def trabajo(nombre, fn):
        try:
            r = fn()
            corrieron.append(nombre)
            avisar.bien(cfg, f"latido-error-{nombre}")
            return r
        except Exception as ex:
            anotar(cfg.r("registro", "latido.log"), f"ERROR en {nombre}: {type(ex).__name__}: {ex}\n{traceback.format_exc()[-800:]}")
            avisar.problema(cfg, f"latido-error-{nombre}", f"El mantenimiento '{nombre}' falló ({type(ex).__name__}). Detalle en registro/latido.log.")
            return None

    def vigia(nombre, fn):
        r = trabajo(nombre, lambda: fn(cfg, st))
        if r:
            for clave, texto in r[0]:
                avisar.problema(cfg, clave, texto)
            for clave in r[1]:
                avisar.bien(cfg, clave)

    try:
        ultimo = st.get("ultimo")
        if ultimo and ahora - ultimo > 600:
            f = lambda t: datetime.datetime.fromtimestamp(t, cfg.zoneinfo()).strftime("%d-%m %H:%M")
            avisar.enviar(cfg, f"El ecosistema estuvo sin latido de {f(ultimo)} a {f(ahora)} (Mac apagada, dormida o sin sesión iniciada). Ya volvió.")
        st["ultimo"] = ahora
        if "diarios" not in st:  # primer latido de la instalación: los trabajos diarios empiezan mañana
            hoy = datetime.datetime.fromtimestamp(ahora, cfg.zoneinfo()).strftime("%Y-%m-%d")
            st["diarios"] = {t: hoy for t in ("medir", "probar", "nocturnos", "actualizar")}
        _guardar(cfg, st)

        from ..comun import apedido
        a_pedido = apedido.activo()  # NexOS pedido 6: sin sesiones vivas no hay nada que abrir ni que vigilar
        if not a_pedido and _toca(st, "sesiones", 60, ahora):  # fase 4: cada minuto (antes 180 s); si murió el anfitrión, vuelve en menos de 3 min
            vigia("sesiones", vigias.sesiones)
        if not a_pedido and _toca(st, "colgado", 180, ahora):
            vigia("colgado", vigias.colgado)
        if cfg.cuentas:  # fase 8b: cambio de cuenta entre turnos, vuelta a la principal, avisos de cupo y cuentas quitadas
            from ..comun import cambio_cuenta, cuentas
            trabajo("cuentas", lambda: (cambio_cuenta.revisar_todos(cfg, ahora), cuentas.limpiar_quitadas(cfg)))
        trabajo("hechos", lambda: hechos.escribir(cfg))  # fase 7: lo que lee el supervisor
        from ..comun import capacidades as caps
        if caps.hay_isla(cfg):  # Capacidades C4: lo que lee el panel para lanzar a cada agente solo con lo suyo
            trabajo("capacidades", lambda: (caps.seguir_ordenes(cfg), caps.escribir_asignadas(cfg, ahora)))   # C3: también con el servicio apagado
            from ..comun import maquina   # conciencia de la máquina, fase 2: el estado vigente (cada minuto) y el diario (cada día)
            trabajo("maquina-estado", lambda: maquina.sincronizar_estado(cfg, ahora))
            if _diario(cfg, st, "maquina-diario", "00:10", ahora):
                trabajo("maquina-diario", lambda: maquina.escribir_diarios(cfg))
        from ..comun import supervisor
        if _toca(st, "supervisor", 600, ahora):  # cada 10 minutos, como dice comun/supervisor.py
            trabajo("supervisor", lambda: supervisor.revisar(cfg, ahora))
        trabajo("tareas", lambda: tareas.despachar(cfg, st.get("tareas_hasta") or ahora - 60, ahora))
        st["tareas_hasta"] = ahora
        perdidos = trabajo("cola", lambda: decir.entregar_cola(cfg)) or []
        for m in perdidos:
            avisar.enviar(cfg, f"Un mensaje a {m['para']} (de {m['de']}, id {m['id']}) lleva {cfg.mant['plazo_entrega_min']} minutos en cola porque sigue ocupado; se entrega apenas quede libre.",
                          a_agentes=False)  # 1.2.3b: sin a2a, para no sumar a la cola que se está avisando
        n = trabajo("dueno", lambda: dueno.publicar_contador(cfg))
        if n is not None:
            st["pendientes_dueno"] = n
        otras = trabajo("permisos", lambda: permisos.mantenimiento(cfg)) or []
        if otras:
            from ..instalador import actualizar
            trabajo("ordenes-de-version", lambda: actualizar.ordenes_del_dueno(cfg, otras))
        if _toca(st, "canal", 600, ahora):
            vigia("canal", vigias.canal)
        if _toca(st, "credenciales", 1800, ahora):
            vigia("credenciales", vigias.de_credenciales)
        if _toca(st, "disco", 1800, ahora):
            vigia("disco", vigias.disco)
        if _toca(st, "vigia-root", 300, ahora):  # 1.2.3b: archivos de los servicios de root -> avisos
            from . import vigia_root
            trabajo("vigia-root", lambda: vigia_root.revisar(cfg))
        if _toca(st, "guardia", cfg.mant["guardia_min"] * 60, ahora):
            trabajo("guardia", lambda: memoria.guardia(cfg))
        if _toca(st, "indice", 15 * 60, ahora):  # 1.2.0: el hook de punteros busca sin indexar; el índice lo mantiene el latido
            trabajo("indice", lambda: buscador.indexar(cfg))
        r = trabajo("limpieza", lambda: limpieza.paso(cfg))
        for clave, texto in (r[1] if r else []):
            avisar.problema(cfg, clave, texto)
        if (cfg.d.get("avisos") or {}).get("canal") == "coordinador" and _diario(cfg, st, "resumen-avisos", (cfg.d.get("avisos") or {}).get("resumen_hora", "07:00"), ahora):
            trabajo("resumen-avisos", lambda: avisar.resumen_diario(cfg, ahora))  # 1.2.3b
        if _diario(cfg, st, "medir", cfg.mant["medicion"], ahora):
            trabajo("medir", lambda: avisar.enviar(cfg, medir.resumen(cfg, medir.medir(cfg))))
        if _diario(cfg, st, "probar", cfg.mant["prueba"], ahora):
            from . import probar
            trabajo("probar", lambda: probar.diaria(cfg))
        if _diario(cfg, st, "nocturnos", cfg.franja[0], ahora):
            def nocturnos():
                buscador.indexar(cfg)
                h = credenciales.escanear(cfg)
                if h:
                    avisar.problema(cfg, "credenciales-escritas", "Hay textos con forma de credencial donde no deben estar: " +
                                    "; ".join(f"{os.path.relpath(a, cfg.raiz)}:{l} ({c})" for a, l, c in h[:8]))
                else:
                    avisar.bien(cfg, "credenciales-escritas")
            trabajo("nocturnos", nocturnos)
        from ..instalador import actualizar
        if _diario(cfg, st, "actualizar", cfg.act["hora"], ahora):
            trabajo("actualizar", lambda: actualizar.automatica(cfg))
        elif actualizar._leer(cfg).get("fase") not in (None, "espera-aprobacion"):
            trabajo("actualizar", lambda: actualizar.avanzar(cfg))
    finally:
        _guardar(cfg, st)
        plataforma.soltar(cand)
        cand.close()
    return corrieron


def main(argv):
    cfg = config.cargar()
    corrieron = latir(cfg)
    if "--ver" in argv:
        print("latido:", ", ".join(corrieron))
    return 0
