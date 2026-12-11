"""Fase 7 (parte del núcleo de sesiones): los hechos que lee el supervisor y la verificación de skills antes de abrir."""
import json, os, time, unittest
from unittest import mock
from test_sesiones import ConSesiones
from eco_kit.comun import avisar, actividad
from eco_kit.mac import hechos, sesion, decir, propuestas
from eco_kit.servicio import datos


class Hechos(ConSesiones):
    def test_hechos_de_un_despierto_y_de_un_dormido(self):
        self.abrir("ventas")
        decir.decir(self.cfg, "ventas", "hola, ¿estás?", "coordinador")
        self.esperar(lambda: "recibido" in self.transcripcion("ventas"), "ventas contestó")
        self.esperar(lambda: sesion.estado(self.cfg, "ventas") == "libre", "ventas libre")
        os.makedirs(self.cfg.r("registro", "cola", "ventas"), exist_ok=True)
        open(self.cfg.r("registro", "cola", "ventas", "00000099.json"), "w").write("{}")
        res = hechos.escribir(self.cfg)
        h = json.load(open(self.cfg.r("registro", "hechos", "ventas.json")))
        self.assertEqual(set(h), {"terminado", "quieto_desde", "pendientes", "ultimo", "t"})
        self.assertTrue(h["terminado"])
        self.assertGreater(h["quieto_desde"], time.time() - 120)
        self.assertEqual(h["pendientes"], 1)
        self.assertEqual(h["ultimo"], "recibido")
        self.assertNotIn("auditor", res)                        # sin sesión: sin hechos (no se supervisa)
        self.assertFalse(os.path.exists(self.cfg.r("registro", "hechos", "auditor.json")))
        from eco_kit.comun import supervisor
        self.assertEqual(supervisor.hechos_por_defecto(self.cfg, "ventas")["pendientes"], 1)  # el formato que lee el supervisor


class VerificarSkills(ConSesiones):
    def test_si_verificar_falla_no_abre_esa_sesion_y_avisa(self):
        avisos = []
        with mock.patch.object(propuestas, "verificar", side_effect=RuntimeError("roto")), \
             mock.patch.object(avisar, "problema", lambda cfg, clave, texto: avisos.append((clave, texto))):
            ok, det = sesion.abrir(self.cfg, "ventas")
        self.assertFalse(ok)
        self.assertIn("verificación de skills falló", det)
        self.assertFalse(sesion.abierta(self.cfg, "ventas"))
        self.assertEqual(avisos[0][0], "skills-ventas")
        self.abrir("coordinador")                                 # las demás sesiones siguen

    def test_cuarentena_no_es_falla_y_queda_en_actividad(self):
        with mock.patch.object(propuestas, "verificar", return_value=["skill-rara"]):
            ok, det = sesion.abrir(self.cfg, "ventas")
        self.assertTrue(ok, det)
        act = [a for a in datos.actividad(self.cfg) if "cuarentena" in a["resumen"]]
        self.assertEqual(len(act), 1)
        self.assertIn("skill-rara", act[0]["resumen"])
        self.assertRegex(act[0]["id"], r"^A-\d{1,7}$")


if __name__ == "__main__":
    unittest.main()
