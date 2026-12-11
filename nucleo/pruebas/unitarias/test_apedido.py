"""NexOS, pedido 6: sesiones "a pedido" (ECO_SESIONES=apedido). Sin proceso vivo por agente: trabajando = turno en curso
(lo marca el lanzador con `eco turno`), esperando = algo en la cola, listo = nada (antes "dormido"). Pausar y Reanudar sobre la cola."""
import json, os, subprocess, sys, time
from unittest import mock
from base import ConRaiz, K
from eco_kit.comun import apedido, sesiones, config
from eco_kit.comun.salida import Negado
from eco_kit.mac import decir, sesion, despiertos
from eco_kit.servicio import datos


def prohibido(*a, **k):
    raise AssertionError("a pedido no se toca ninguna sesión")


class APedido(ConRaiz):
    def setUp(self):
        super().setUp()
        self._env = mock.patch.dict(os.environ, {"ECO_SESIONES": "apedido"})
        self._env.start()
        sesiones._impl = None
        self.addCleanup(self._limpiar)

    def _limpiar(self):
        self._env.stop()
        sesiones._impl = None

    def estados(self):
        return {a["nombre"]: a["estado"] for a in self._agentes()}

    def test_dormido_esperando_trabajando_y_vuelta(self):
        self.assertTrue(apedido.activo())
        self.assertEqual(sesiones.nombre(), "apedido")
        self.assertEqual(self.estados()["ventas"], "listo")      # ecosistema isla y app, fase 1: sin turno es "listo"
        with mock.patch.object(sesion, "teclear", prohibido), mock.patch.object(despiertos, "despertar", prohibido):
            estado, ident = decir.decir(self.cfg, "ventas", "preparame el reporte", "coordinador")
        self.assertEqual(estado, "en cola")                      # a pedido siempre va a la cola, aunque "entrega" no lo diga
        self.assertEqual(self.estados()["ventas"], "esperando")
        apedido.empezar(self.cfg, "ventas", pid=os.getpid())
        self.assertEqual(self.estados()["ventas"], "trabajando")
        self.assertTrue(sesiones.existe(self.cfg, self.cfg.sesion("ventas")))
        decir.marcar_entregado(self.cfg, "ventas", ident)
        apedido.terminar(self.cfg, "ventas")
        e = {a["nombre"]: a for a in self._agentes()}
        self.assertEqual(e["ventas"]["estado"], "listo")
        self.assertIn("ultima_vez", e["ventas"])                 # el fin del turno cuenta como última actividad
        self.assertEqual(datos.estado(self.cfg, "x")["salud"] in ("ok", "sin-motor"), True)   # nada "detenido": no hay sesiones que abrir
        print("\n  estados ->", self.estados(), "| registro:", open(self.cfg.r("registro", "apedido.log")).read().strip().splitlines()[-2:])

    def _agentes(self):
        r = datos.equipo(self.cfg)
        return r["agentes"] if isinstance(r, dict) else r

    def test_pausar_y_reanudar_sobre_la_cola(self):
        ids = [decir.decir(self.cfg, "ventas", f"pedido {i}", "coordinador")[1] for i in range(3)]
        self.cfg.agente("ventas")["pausado"] = True
        self.assertEqual(self.estados()["ventas"], "pausa")
        self.assertEqual(decir.cola(self.cfg, "ventas"), [])     # el lanzador no ve nada mientras está en pausa
        with self.assertRaises(Negado):
            apedido.empezar(self.cfg, "ventas")
        decir.decir(self.cfg, "ventas", "llega en pausa", "coordinador")   # lo que llega se guarda
        self.assertEqual(apedido.pendientes(self.cfg, "ventas"), 4)
        self.cfg.agente("ventas")["pausado"] = False
        self.assertEqual([m["id"] for m in decir.cola(self.cfg, "ventas")], ids + [ids[-1] + 1])   # vuelve, en orden
        self.assertEqual(self.estados()["ventas"], "esperando")

    def test_un_turno_colgado_no_queda_trabajando(self):
        p = subprocess.Popen([sys.executable, "-c", "pass"])
        p.wait()
        apedido.empezar(self.cfg, "ventas", pid=p.pid)          # el lanzador murió sin terminar el turno
        self.assertFalse(apedido.en_turno(self.cfg, "ventas"))
        apedido.empezar(self.cfg, "auditor")                     # sin pid: vale el tope
        self.assertTrue(apedido.en_turno(self.cfg, "auditor"))
        self.assertFalse(apedido.en_turno(self.cfg, "auditor", ahora=time.time() + apedido.tope_s(self.cfg) + 1))

    def test_no_se_abre_ni_se_teclea_nada(self):
        ok, det = sesiones.nueva(self.cfg, self.cfg.sesion("ventas"), ["true"])
        self.assertFalse(ok)
        self.assertIn("lanzador", det)
        self.assertFalse(sesiones.pegar(self.cfg, self.cfg.sesion("ventas"), "hola"))
        self.assertEqual(sesiones.lista(self.cfg), [])

    def test_el_latido_no_abre_ni_vigila_sesiones(self):
        from eco_kit.mac import latido, vigias
        with mock.patch.object(vigias, "sesiones", prohibido), mock.patch.object(vigias, "colgado", prohibido):
            corrieron = latido.latir(self.cfg)
        self.assertNotIn("sesiones", corrieron)
        self.assertNotIn("colgado", corrieron)

    def test_eco_turno_solo_el_lanzador(self):
        env = {**os.environ, "ECO_RAIZ": self.cfg.raiz, "ECO_SIN_NOTIFICACIONES": "1", "ECO_SESIONES": "apedido"}
        eco = os.path.join(K, "eco")
        r = subprocess.run([eco, "turno", "empezar", "ventas"], env={**env, "ECO_AGENTE": "ventas"}, capture_output=True, text=True)
        self.assertEqual(r.returncode, 3)                         # un agente no se marca turnos
        r = subprocess.run([eco, "turno", "empezar", "ventas", "--pid", str(os.getpid())], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = subprocess.run([eco, "turno", "estado", "--json"], env=env, capture_output=True, text=True)
        est = json.loads(r.stdout)
        print("\n  eco turno estado ->", est)
        self.assertEqual(est["ventas"]["estado"], "trabajando")
        self.assertEqual(est["auditor"]["estado"], "listo")
        r = subprocess.run([eco, "turno", "terminar", "ventas"], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


    def test_turno_del_dueno_marca_el_origen_y_con_pausa_no_queda_nada(self):
        """Pedido 7: `eco turno empezar --dueno` marca el origen después de empezar; `terminar` lo borra; con el agente en
        pausa no queda ni turno ni origen (condición de app-pruebas)."""
        from eco_kit.comun import origen
        env = {**os.environ, "ECO_RAIZ": self.cfg.raiz, "ECO_SIN_NOTIFICACIONES": "1", "ECO_SESIONES": "apedido"}
        eco = os.path.join(K, "eco")
        r = subprocess.run([eco, "turno", "empezar", "ventas", "--dueno", "isla", "--id", "t-9", "--pedido", "creá un agente de precios"],
                           env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        d = origen.del_dueno(self.cfg, "ventas")
        print("\n  eco turno empezar --dueno ->", r.stdout.strip(), "|", d)
        self.assertEqual((d["canal"], d["id"], d["pedido"]), ("isla", "t-9", "creá un agente de precios"))
        self.assertEqual(subprocess.run([eco, "turno", "terminar", "ventas"], env=env, capture_output=True, text=True).returncode, 0)
        self.assertIsNone(origen.del_dueno(self.cfg, "ventas"))
        d = json.load(open(self.cfg.r("config.json")))
        next(a for a in d["agentes"] if a["nombre"] == "ventas")["pausado"] = True
        json.dump(d, open(self.cfg.r("config.json"), "w"))
        r = subprocess.run([eco, "turno", "empezar", "ventas", "--dueno", "isla", "--pedido", "x"], env=env, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIsNone(origen.del_dueno(self.cfg, "ventas"))
        self.assertFalse(os.path.exists(self.cfg.r("registro", "turno", "ventas.json")))
        r = subprocess.run([eco, "turno", "empezar", "ventas", "--dueno", "isla"], env={**env, "ECO_AGENTE": "ventas"}, capture_output=True, text=True)
        self.assertEqual(r.returncode, 3)                         # solo el lanzador
        r = subprocess.run([eco, "turno", "empezar", "auditor", "--pedido", "sin canal"], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)                         # --pedido sin --dueno no vale


class SinPedirlo(ConRaiz):
    def test_nunca_se_elige_sola_y_nada_cambia(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("ECO_SESIONES", None)
            from eco_kit.comun import sesiones_apedido
            self.assertFalse(sesiones_apedido.disponible())
            sesiones._impl = None
            try:
                self.assertNotEqual(sesiones.nombre(), "apedido")
                self.assertIsNone(apedido.estado(self.cfg, "ventas"))
                self.assertFalse(decir.modo_cola(self.cfg))
            finally:
                sesiones._impl = None
