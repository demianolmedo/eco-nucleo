"""Fase 8b: el cambio de cuenta entre turnos y la vuelta a la principal (comun/cambio_cuenta.py), con reloj y cupo de prueba.

- Con cuentas de Claude: el cupo sale del doble de la línea de estado (test_cupo.linea_estado) y la sesión está simulada.
- Con Codex (codex-falso): turnos de verdad, un turno colgado, el handoff corto, la memoria y el doble de Telegram. Sin tokens.
"""
import copy, json, os, time, unittest
from unittest import mock
from base import ConRaiz, EJ, K
import sys
sys.path.insert(0, os.path.join(K, "pruebas", "dobles"))
from telegram import Doble
from test_cupo import linea_estado, con_cuentas, ConCuentas, AHORA
from test_codex import ConCodex
from eco_kit.comun import cambio_cuenta, cuentas, cupo, config, avisar, perfiles, actividad
from eco_kit.mac import sesion, despiertos, decir, credenciales
from eco_kit.motores import codex


class Reglas(ConCuentas):
    """El agente ventas usa plan-a (principal) y plan-b (respaldo); motor claude, sesión simulada."""

    def setUp(self):
        super().setUp()
        self.avisos, self.estado_sesion, self.dormidos, self.abiertos = [], "libre", [], []
        self.parches = [mock.patch.object(sesion, "abierta", lambda cfg, n: True),
                        mock.patch.object(sesion, "estado", lambda cfg, n: self.estado_sesion),
                        mock.patch.object(despiertos, "dormir", lambda cfg, n, espera_s=None, pedido=None, forzar=False:
                                          (self.dormidos.append((n, pedido)) or (True, "dormido"))),
                        mock.patch.object(despiertos, "despertar", lambda cfg, n, espera_s=None: (self.abiertos.append(
                            (n, credenciales.leer_modelo(cfg, n))) or (True, "abierto")))]
        for p in self.parches:
            p.start()
        credenciales.guardar_de_cuenta(self.cfg, "plan-a", "-".join(("llave", "a", "0" * 20)))
        credenciales.guardar_de_cuenta(self.cfg, "plan-b", "-".join(("llave", "b", "1" * 20)))

    def tearDown(self):
        for p in self.parches:
            p.stop()
        super().tearDown()

    def revisar(self, t=AHORA):
        return cambio_cuenta.revisar(self.cfg, "ventas", t, self.avisos.append)

    def test_no_cambia_a_mitad_de_un_turno_y_cambia_al_terminar(self):
        linea_estado(self.cfg, "plan-a", cinco=91, renueva5=AHORA + 3600)
        self.estado_sesion = "ocupado"
        r1 = self.revisar()
        print(f"\n  91 % con el agente trabajando -> {r1['accion']}: hecho={r1['hecho']} ({r1['detalle']}); activa={cuentas.activa(self.cfg, 'ventas')[0]}")
        self.assertEqual((r1["accion"], r1["hecho"], cuentas.activa(self.cfg, "ventas")[0]), ("cambiar", False, "plan-a"))
        self.assertEqual(self.dormidos, [])
        self.estado_sesion = "libre"
        r2 = self.revisar(AHORA + 30)
        print(f"  terminó el turno -> {r2['accion']}: hecho={r2['hecho']}; activa={cuentas.activa(self.cfg, 'ventas')[0]}")
        print(f"  handoff pedido: {self.dormidos[0][1][:70]}...")
        self.assertEqual((r2["hecho"], cuentas.activa(self.cfg, "ventas")[0]), (True, "plan-b"))
        self.assertEqual(self.dormidos[0][1], cambio_cuenta.PEDIDO_CORTO)      # handoff corto
        self.assertTrue(self.abiertos[0][1].startswith("llave-b"))               # despierta con la llave de la otra cuenta
        self.assertEqual(len(self.avisos), 1)

    def test_umbral_por_defecto_y_ajustable(self):
        linea_estado(self.cfg, "plan-a", cinco=89)
        self.assertEqual(self.revisar()["accion"], "quedarse")
        self.cfg.d["cupo"] = {"umbral": 85}
        self.assertEqual(cupo.umbral(self.cfg), 85)
        self.assertEqual(self.revisar()["accion"], "cambiar")

    def test_cambio_automatico_apagado_no_cambia_y_avisa_una_vez(self):
        self.cfg.d["cupo"] = {"automatico": False}
        linea_estado(self.cfg, "plan-a", cinco=95)
        self.assertEqual(self.revisar()["accion"], "quedarse")              # al 95 % no cambia: está apagado
        linea_estado(self.cfg, "plan-a", cinco=100)
        cupo.marcar_agotada(self.cfg, "plan-a", ahora=AHORA)
        vueltas = [self.revisar(AHORA + i)["detalle"] for i in range(3)]
        print(f"\n  cambio automático apagado y plan-a agotada -> {vueltas}; activa {cuentas.activa(self.cfg, 'ventas')[0]}; avisos {len(self.avisos)}")
        self.assertEqual((vueltas, cuentas.activa(self.cfg, "ventas")[0], len(self.avisos), self.dormidos), (["Sin cupo"] * 3, "plan-a", 1, []))

    def test_vuelve_sola_al_renovarse_la_principal(self):
        linea_estado(self.cfg, "plan-a", cinco=95, renueva5=AHORA + 3600)
        self.revisar()
        self.assertEqual(cuentas.activa(self.cfg, "ventas")[0], "plan-b")
        self.assertEqual(self.revisar(AHORA + 1800)["accion"], "quedarse")      # la principal todavía no se renovó
        r = self.revisar(AHORA + 3601)                                           # pasó su resets_at: se renovó
        print(f"\n  al renovarse plan-a -> {r['accion']}: {r['detalle']}")
        self.assertEqual((r["accion"], cuentas.activa(self.cfg, "ventas")[0]), ("volver", "plan-a"))
        self.assertTrue(cuentas.es_principal(self.cfg, "ventas"))

    def test_sin_cupo_y_un_solo_aviso(self):
        linea_estado(self.cfg, "plan-a", cinco=99, renueva5=AHORA + 3600)
        linea_estado(self.cfg, "plan-b", cinco=96, renueva5=AHORA + 7200)
        vueltas = [self.revisar(AHORA + i * 60)["detalle"] for i in range(4)]
        print(f"\n  4 revisiones sin cupo en ninguna -> {vueltas}; avisos: {self.avisos}")
        self.assertEqual(vueltas, ["Sin cupo"] * 4)
        self.assertEqual(len(self.avisos), 1)
        self.assertIn("Sin cupo", self.avisos[0])
        self.assertEqual(self.dormidos, [])
        r = self.revisar(AHORA + 3601)                                           # se renueva la principal: vuelve a trabajar
        self.assertEqual(r["accion"], "quedarse")
        linea_estado(self.cfg, "plan-a", cinco=99, renueva5=AHORA + 9000)
        self.revisar(AHORA + 3700)
        self.assertEqual(len(self.avisos), 2)                                    # un aviso nuevo por la nueva vez sin cupo

    def test_quitar_una_cuenta_borra_su_entrada_y_la_saca_del_respaldo(self):
        d = copy.deepcopy(self.cfg.d)
        self.assertEqual(cuentas.quitar_de_datos(d, "plan-b"), ["ventas"])
        self.assertEqual([r["cuenta"] for r in d["agentes"][1]["respaldo"]], ["plan-a"])
        self.assertTrue(cuentas.borrar_credencial(self.cfg, "plan-b"))
        self.assertEqual(credenciales.leer_de_cuenta(self.cfg, "plan-b"), "")
        self.assertFalse(cuentas.borrar_credencial(self.cfg, "plan-b"))


def con_dos_chatgpt(d):
    d["cuentas"] = [{"id": "plus-a", "tipo": "chatgpt", "etiqueta": "Plus A"}, {"id": "plus-b", "tipo": "chatgpt", "etiqueta": "Plus B"}]
    d["agentes"][1]["respaldo"] = [{"cuenta": "plus-a", "modelo": "gpt-liviano"}, {"cuenta": "plus-b", "modelo": "gpt-liviano"}]


class ConCodexReal(ConCodex):
    """Con codex-falso: el agente ventas en Codex con dos cuentas de ChatGPT."""
    cambiar = staticmethod(con_dos_chatgpt)

    def setUp(self):
        super().setUp()
        self.doble = Doble()
        self.cfg.d["avisos"] = {"canal": "telegram", "api_base": self.doble.url}
        os.makedirs(self.cfg.r("credenciales"), exist_ok=True)
        credenciales._escribir(self.cfg.token_avisos(), "-".join(("999", "llave", "avisos", "de", "prueba")))
        avisar.enviar = avisar.__dict__.get("_enviar_original", avisar.enviar)

    def tearDown(self):
        self.doble.cerrar()
        super().tearDown()

    def usuarios(self, cuenta):
        d = os.path.join(codex.dir_cuenta(self.cfg, cuenta), "sessions")
        return [x["texto"] for a in sorted(os.listdir(d)) for l in open(os.path.join(d, a)) for x in [json.loads(l)] if x["rol"] == "user"] \
            if os.path.isdir(d) else []


class ConCodexTurnos(ConCodexReal):
    def test_cambio_con_codex_entre_turnos_memoria_y_aviso(self):
        import importlib
        importlib.reload(avisar)                      # el avisar de verdad, contra el doble de Telegram
        sesion.abrir(self.cfg, "ventas")
        nota = os.path.join(self.cfg.memoria("ventas"), "cliente-acme.md")
        open(nota, "w").write("Acme paga a 30 días\n")
        decir.decir(self.cfg, "ventas", "SINCUPO", "coordinador")                       # plus-a se queda sin cupo
        self.assertTrue(self.esperar(lambda: sesion.estado(self.cfg, "ventas") == "sin-cupo"))
        codex.MOTOR.actualizar(self.cfg, "ventas")
        self.assertTrue(cupo.agotada(self.cfg, "plus-a"))
        r = cambio_cuenta.revisar(self.cfg, "ventas", espera_s=20)
        print(f"\n  Codex: plus-a sin cupo -> {r['accion']}: hecho={r['hecho']}; activa={cuentas.activa(self.cfg, 'ventas')[0]}")
        self.assertEqual((r["hecho"], cuentas.activa(self.cfg, "ventas")[0]), (True, "plus-b"))
        self.assertTrue(sesion.abierta(self.cfg, "ventas"))
        self.assertEqual(codex.entorno_turno(self.cfg, "ventas")["CODEX_HOME"], codex.dir_cuenta(self.cfg, "plus-b"))
        self.assertEqual(codex.MOTOR.memoria(self.cfg, "ventas") if hasattr(codex.MOTOR, "memoria") else self.cfg.memoria("ventas"),
                         self.cfg.memoria("ventas"))
        self.assertEqual(open(nota).read(), "Acme paga a 30 días\n")                     # la misma memoria
        decir.decir(self.cfg, "ventas", "seguimos con Acme", "coordinador")
        self.assertTrue(self.esperar(lambda: sesion.estado(self.cfg, "ventas") == "libre"))
        primeros = self.usuarios("plus-b")
        print(f"  primer mensaje en plus-b: {primeros[0][:90]!r}")
        self.assertIn("Te despertaron", primeros[0])                                       # recibe su handoff como primer mensaje
        self.assertIn("Handoff de prueba", primeros[0])
        # Actividad y Telegram
        act = [a for a in actividad.leer(self.cfg) if a["tipo"] == "cambio-cuenta"]
        print(f"  Actividad: {json.dumps(act[-1], ensure_ascii=False)}")
        print(f"  doble de Telegram: {self.doble.enviados[-1]!r}")
        self.assertIn("pasó de la cuenta plus-a a plus-b", act[-1]["resumen"])
        self.assertIn("pasó de la cuenta plus-a a plus-b", self.doble.enviados[-1])
        self.assertIn("Vuelve a plus-a cuando se renueve", self.doble.enviados[-1])
        # la vuelta: pasó la hora de reintento de plus-a
        r = cambio_cuenta.revisar(self.cfg, "ventas", time.time() + cupo.REINTENTO_S + 5, espera_s=20)
        act = [a for a in actividad.leer(self.cfg) if a["tipo"] == "cambio-cuenta"]
        print(f"  vuelta -> {r['accion']}: Actividad: {json.dumps(act[-1], ensure_ascii=False)}")
        print(f"  doble de Telegram: {self.doble.enviados[-1]!r}")
        self.assertEqual((r["accion"], r["hecho"], cuentas.activa(self.cfg, "ventas")[0]), ("volver", True, "plus-a"))
        self.assertIn("volvió a su cuenta principal plus-a", self.doble.enviados[-1])

    def test_turno_colgado_no_se_corta(self):
        sesion.abrir(self.cfg, "ventas")
        decir.decir(self.cfg, "ventas", "CUELGATE", "coordinador")
        self.assertTrue(self.esperar(lambda: sesion.estado(self.cfg, "ventas") == "ocupado", 5))
        cupo.marcar_agotada(self.cfg, "plus-a")
        r = cambio_cuenta.revisar(self.cfg, "ventas", enviar=lambda t: None)
        print(f"\n  Codex con un turno en curso -> {r['accion']}: hecho={r['hecho']} ({r['detalle']})")
        self.assertEqual((r["hecho"], cuentas.activa(self.cfg, "ventas")[0]), (False, "plus-a"))
        self.assertEqual(sesion.estado(self.cfg, "ventas"), "ocupado")                      # el turno sigue vivo
        codex.MOTOR.interrumpir(self.cfg, "ventas", "")


from test_sesiones import ConSesiones
from eco_kit.motores import base as motores_base


class OtroMotor(ConSesiones):
    """Plan B, el otro motor (PLAN 2.8): ventas corre en Claude (claude-falso) con plan-a y su respaldo es chatgpt-a en Codex
    (codex-falso). Se acaba plan-a: pasa a Codex con su handoff y la misma memoria; al renovarse, vuelve a Claude."""
    extra = {**ConSesiones.extra, "esquema": 2, "credenciales_en": "archivo", "avisos": {"canal": "ninguno"}, "despiertos_max": 3}

    def setUp(self):
        super().setUp()
        d = copy.deepcopy(self.cfg.d)
        d["pruebas"]["codex_bin"] = os.path.join(K, "pruebas", "codex-falso")
        d["cuentas"] = [{"id": "plan-a", "tipo": "plan-claude", "etiqueta": "Max"}, {"id": "chatgpt-a", "tipo": "chatgpt", "etiqueta": "Plus"}]
        v = next(a for a in d["agentes"] if a["nombre"] == "ventas")
        v.update(canal="ninguno", nivel="libre", respaldo=[{"cuenta": "plan-a", "modelo": "sonnet"}, {"cuenta": "chatgpt-a", "modelo": "gpt-liviano"}])
        d["personas"] = [p for p in d.get("personas") or [] if p.get("agente") != "ventas"]
        self.assertEqual(config.validar(d), [])
        json.dump(d, open(self.cfg.r("config.json"), "w"))
        self.cfg = config.Cfg(d, self.cfg.raiz)
        self.escribir(self.cfg.perfil("ventas"), json.dumps(perfiles.generar(self.cfg, "ventas")))
        os.environ["ECO_SIN_NOTIFICACIONES"] = "1"

    def memoria(self):
        mem = self.cfg.memoria("ventas")
        return {f: open(os.path.join(mem, f)).read() for f in sorted(os.listdir(mem)) if f != "handoff_latest.md"}

    def test_claude_a_codex_por_cupo_y_vuelta_con_la_memoria_identica(self):
        avisos = []
        self.abrir("ventas")
        open(os.path.join(self.cfg.memoria("ventas"), "cliente_acme.md"), "w").write("---\nname: cliente_acme\n---\nPaga a 30 días.\n")
        antes = self.memoria()
        self.assertEqual(motores_base.nombre_de(self.cfg, "ventas"), "claude")
        ahora = time.time()
        linea_estado(self.cfg, "plan-a", cinco=95, renueva5=int(ahora) + 3600)
        r = cambio_cuenta.revisar(self.cfg, "ventas", ahora, avisos.append, espera_s=30)
        print(f"\n  plan-a al 95 % -> {r['accion']}: hecho={r['hecho']}; motor ahora: {motores_base.nombre_de(self.cfg, 'ventas')}")
        print(f"  aviso: {avisos[-1]}")
        self.assertTrue(r["hecho"], r)
        self.assertEqual((cuentas.activa(self.cfg, "ventas")[0], motores_base.nombre_de(self.cfg, "ventas")), ("chatgpt-a", "codex"))
        self.assertTrue(os.path.exists(os.path.join(self.cfg.carpeta_agente("ventas"), "AGENTS.md")))
        self.assertTrue(sesion.abierta(self.cfg, "ventas"))
        self.assertFalse(sesiones_claude_vivas(self.cfg))
        handoff_txt = open(os.path.join(self.cfg.memoria("ventas"), "handoff_latest.md")).read()
        decir.decir(self.cfg, "ventas", "seguimos con Acme", "coordinador")
        self.esperar(lambda: sesion.estado(self.cfg, "ventas") == "libre", "turno de codex")
        d = os.path.join(codex.dir_cuenta(self.cfg, "chatgpt-a"), "sessions")
        primero = [json.loads(l) for a in sorted(os.listdir(d)) for l in open(os.path.join(d, a))][0]["texto"]
        print(f"  primer mensaje en Codex: {primero[:80]!r}")
        self.assertIn("Te despertaron", primero)
        self.assertIn(handoff_txt.strip().splitlines()[-1], primero)
        self.assertIn("Sigue en codex", avisos[-1])
        en_codex = self.memoria()
        r = cambio_cuenta.revisar(self.cfg, "ventas", ahora + 3601, avisos.append, espera_s=30)   # se renovó plan-a
        print(f"  plan-a renovada -> {r['accion']}: hecho={r['hecho']}; motor ahora: {motores_base.nombre_de(self.cfg, 'ventas')}")
        print(f"  aviso: {avisos[-1]}")
        self.assertTrue(r["hecho"], r)
        self.assertEqual((cuentas.activa(self.cfg, "ventas")[0], motores_base.nombre_de(self.cfg, "ventas")), ("plan-a", "claude"))
        self.esperar(lambda: sesion.abierta(self.cfg, "ventas") and sesion.estado(self.cfg, "ventas") == "libre", "claude de vuelta", 40)
        despues = self.memoria()
        print(f"  memoria (sin el handoff): antes {sorted(antes)} | en Codex igual: {en_codex == antes} | de vuelta igual: {despues == antes}")
        self.assertEqual(antes, en_codex)
        self.assertEqual(antes, despues)
        self.assertIn("volvió a su cuenta principal plan-a", avisos[-1])


def sesiones_claude_vivas(cfg):
    from eco_kit.comun import sesiones as ses
    return ses.existe(cfg, cfg.sesion("ventas"))


if __name__ == "__main__":
    unittest.main()
