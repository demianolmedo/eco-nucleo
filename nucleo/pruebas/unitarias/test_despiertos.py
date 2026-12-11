"""Fase 3 (PLAN 2.6): agentes sin tope creados, pocos despiertos. Con claude-falso y un servidor de sesiones propio.

Con 6 agentes y despiertos_max 2: nunca hay más de 2 sesiones abiertas; un mensaje a un dormido lo despierta, el
hook de arranque le devuelve su handoff y recién entonces le llega el mensaje; el que se duerme deja su handoff verificado.
"""
import json, os, threading, time, unittest
from test_sesiones import ConSesiones
from base import K
from eco_kit.comun import config, sesiones, handoff
from eco_kit.mac import decir, despiertos, sesion, vigias

AGENTES = [{"nombre": "coordinador", "rol": "coordinador", "funcion": "Coordina", "canal": "ninguno"}] + \
          [{"nombre": f"area{i}", "rol": "area", "funcion": f"Área {i}", "canal": "ninguno"} for i in range(1, 6)]


class SeisAgentesDosLugares(ConSesiones):
    extra = {**ConSesiones.extra, "esquema": 2, "agentes": AGENTES, "personas": [], "coordinador": "coordinador",
             "dueno": {"nombre": "Ana Pérez", "telegram_id": 0}, "avisos": {"canal": "ninguno"}, "despiertos_max": 2,
             "credenciales_en": "archivo"}

    def setUp(self):
        super().setUp()
        self.maximo = 0
        self.parar = threading.Event()

        def contar():
            while not self.parar.is_set():
                self.maximo = max(self.maximo, len([s for s in sesiones.lista(self.cfg) if s.startswith("eco-")]))
                time.sleep(0.1)
        self.mirador = threading.Thread(target=contar, daemon=True)
        self.mirador.start()

    def tearDown(self):
        self.parar.set()
        self.mirador.join()
        super().tearDown()

    def test_nunca_mas_de_dos_y_el_dormido_despierta_con_su_handoff(self):
        self.assertEqual(config.validar(self.cfg.d), [])
        self.assertEqual(self.cfg.despiertos_max, 2)
        self.abrir("coordinador")
        ok, det = despiertos.despertar(self.cfg, "area1")
        self.assertTrue(ok, det)
        self.esperar(lambda: sesion.estado(self.cfg, "area1") == "libre", "area1 libre")
        # area3 está dormido: el mensaje lo despierta. No hay lugar: se duerme a area1 (el más quieto que no es fijo)
        estado, ident = decir.decir(self.cfg, "area3", "Hola area3, ¿me confirmas el informe?", "coordinador", espera_s=40)
        self.assertEqual(estado, "entregado")
        self.esperar(lambda: "¿me confirmas el informe?" in self.transcripcion("area3"), "el mensaje le llegó a area3")
        abiertas = sorted(s for s in sesiones.lista(self.cfg) if s.startswith("eco-"))
        trans = self.transcripcion("area3")
        i_hand, i_msg = trans.find("Te despertaron"), trans.find("¿me confirmas el informe?")
        print(f"\n  despiertos: max={self.cfg.despiertos_max}; sesiones abiertas ahora={abiertas}; máximo visto={self.maximo}")
        print(f"  area1: {despiertos.estado_de(self.cfg, 'area1')}, handoff verificado: {not handoff.revisar_uno(self.cfg, 'area1')}")
        print(f"  area3: {despiertos.estado_de(self.cfg, 'area3')}; recibió primero su handoff (pos {i_hand}) y después el mensaje (pos {i_msg})")
        self.assertLessEqual(self.maximo, 2)
        self.assertEqual(abiertas, ["eco-area3", "eco-coordinador"])
        self.assertEqual(despiertos.estado_de(self.cfg, "area1"), "dormido")
        self.assertEqual(handoff.revisar_uno(self.cfg, "area1"), [])
        self.assertTrue(0 <= i_hand < i_msg, (i_hand, i_msg))

    def test_sin_lugar_el_mensaje_espera_en_la_cola(self):
        self.abrir("coordinador")
        ok, _ = despiertos.despertar(self.cfg, "area1")
        self.assertTrue(ok)
        self.esperar(lambda: sesion.estado(self.cfg, "area1") == "libre", "area1 libre")
        decir.decir(self.cfg, "area1", "CUELGATE", "coordinador", espera_s=10)   # area1 queda trabajando: no se puede dormir
        self.esperar(lambda: sesion.estado(self.cfg, "area1") == "ocupado", "area1 ocupado")
        estado, _ = decir.decir(self.cfg, "area2", "Hola area2", "coordinador", espera_s=5)
        self.assertEqual(estado, "en cola")
        self.assertTrue(os.listdir(self.cfg.r("registro", "cola", "area2")))
        self.assertLessEqual(self.maximo, 2)
        self.assertEqual(despiertos.estado_de(self.cfg, "area1"), "despierto")  # nunca a mitad de un turno

    def test_el_latido_solo_reabre_a_los_que_deben_estar_despiertos(self):
        st = {}
        problemas, _ = vigias.sesiones(self.cfg, st)
        self.esperar(lambda: sesiones.existe(self.cfg, "eco-coordinador"), "coordinador abierto")
        time.sleep(1)
        self.assertEqual(sorted(s for s in sesiones.lista(self.cfg) if s.startswith("eco-")), ["eco-coordinador"])


class VeinteAgentes(ConSesiones):
    extra = {**ConSesiones.extra, "esquema": 2, "personas": [], "coordinador": "coordinador", "dueno": {"nombre": "Ana", "telegram_id": 0},
             "avisos": {"canal": "ninguno"}, "credenciales_en": "archivo",
             "agentes": [{"nombre": "coordinador", "rol": "coordinador", "funcion": "Coordina", "canal": "ninguno"}] +
                        [{"nombre": f"area{i}", "rol": "area", "funcion": "x", "canal": "ninguno"} for i in range(1, 20)]}

    def test_valida_y_arranca(self):
        self.assertEqual(config.validar(self.cfg.d), [])
        problemas, _ = vigias.sesiones(self.cfg, {})
        self.esperar(lambda: sesiones.existe(self.cfg, "eco-coordinador"), "coordinador abierto")
        print(f"\n  20 agentes: valida; despiertos {len(despiertos.abiertos(self.cfg))} de {self.cfg.despiertos_max} al arrancar")
        self.assertEqual(len(self.cfg.agentes), 20)
        self.assertLessEqual(len(despiertos.abiertos(self.cfg)), self.cfg.despiertos_max)


if __name__ == "__main__":
    unittest.main()
