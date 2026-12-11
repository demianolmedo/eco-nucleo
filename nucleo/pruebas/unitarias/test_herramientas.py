"""Fase 3: catálogo de herramientas (DISENO 7.3) y lo que habilita cada una. Una herramienta solo restringe."""
import copy, json, os, unittest
from base import ConRaiz, EJ, K
from eco_kit.comun import config, herramientas
from eco_kit.comun.politica import Politica, PERMITIR, PROHIBIR, PEDIR


class Catalogo(unittest.TestCase):
    def test_las_seis_propias(self):
        cat = [h for h in herramientas.catalogo() if h["grupo"] != "trabajo"]
        self.assertEqual([h["nombre"] for h in cat], ["Su carpeta", "Buscar en internet", "Memoria de la empresa", "Hablar con otros agentes",
                                                      "Tareas programadas", "Base de datos"])
        self.assertTrue(all(set(h) >= {"id", "nombre", "grupo", "que_permite", "habilita"} for h in cat))
        self.assertTrue(next(h for h in cat if h["id"] == "base-datos")["solo_lectura"])

    def test_las_de_trabajo_de_s12(self):
        t = {h["id"]: h for h in herramientas.catalogo() if h["grupo"] == "trabajo"}
        self.assertEqual({k: v["disponible"] for k, v in t.items()}, {"calendario": True, "planillas": True, "correo": False, "outlook": False, "excel": False})
        self.assertEqual(t["correo"]["motivo"], "Google pide una auditoría paga")
        self.assertTrue(all(v["habilita"] == {} for v in t.values()))  # todavía no habilitan nada (MCP de la fase 8)
        d = copy.deepcopy(EJ)
        d["agentes"][1]["herramientas"] = ["correo"]
        self.assertTrue(any("no está disponible todavía" in e for e in config.validar(d)))

    def test_resolver(self):
        self.assertIsNone(herramientas.resolver({"herramientas": []}))  # versión 1: sin restricción (lo del rol)
        r = herramientas.resolver({"herramientas": ["internet"]})
        self.assertEqual(r["herramientas"], {"WebFetch", "WebSearch"})
        self.assertIn("propia", r["archivos"])  # "Su carpeta" es fija


class SoloRestringe(ConRaiz):
    def setUp(self):
        super().setUp()
        from eco_kit.comun import politica
        politica.resolver = lambda host, puerto: ["93.184.216.34"]  # E9: sin DNS real en las pruebas
    def _pol(self, her, nivel="libre"):
        d = copy.deepcopy(EJ)
        d["agentes"][1].update(herramientas=her, nivel=nivel)
        return Politica(config.Cfg(d, self.cfg.raiz), "ventas")

    def test_internet_apagada_pide(self):
        self.assertEqual(self._pol(["a2a"]).evaluar("WebFetch", {"url": "https://example.com"})[0], PEDIR)
        self.assertEqual(self._pol(["internet"]).evaluar("WebFetch", {"url": "https://example.com"})[0], PERMITIR)

    def test_a2a_apagada_pide(self):
        self.assertEqual(self._pol(["internet"]).evaluar("SendMessage", {})[0], PEDIR)
        self.assertEqual(self._pol(["internet"]).evaluar("Bash", {"command": "eco decir coordinador hola"})[0], PEDIR)
        self.assertEqual(self._pol(["a2a"]).evaluar("Bash", {"command": "eco decir coordinador hola"})[0], PERMITIR)

    def test_nunca_amplia(self):
        todas = [h["id"] for h in herramientas.catalogo()]
        p = self._pol(todas)
        self.assertEqual(p.evaluar("Bash", {"command": "tmux ls"})[0], PROHIBIR)
        self.assertEqual(p.evaluar("Read", {"file_path": self.cfg.r("credenciales", "ventas.modelo")})[0], PROHIBIR)

    def test_niveles(self):
        mia = self.cfg.carpeta_agente("ventas")
        w = {"file_path": os.path.join(mia, "informe.md")}
        self.assertEqual(self._pol([], "libre").evaluar("Write", w)[0], PERMITIR)
        self.assertEqual(self._pol([], "pide").evaluar("Write", w)[:2], (PEDIR, "coordinador"))
        self.assertEqual(self._pol([], "lee").evaluar("Write", w)[:2], (PEDIR, "dueno"))
        mem = {"file_path": os.path.join(self.cfg.memoria("ventas"), "nota.md")}
        self.assertEqual(self._pol([], "lee").evaluar("Write", mem)[0], PERMITIR)  # su memoria y su handoff, siempre
        self.assertEqual(self._pol([], "pide").evaluar("Bash", {"command": "ls -la"})[0], PERMITIR)
        self.assertEqual(self._pol([], "pide").evaluar("Bash", {"command": "mkdir nuevo"})[0], PEDIR)
        self.assertEqual(self._pol([], "lee").evaluar("Bash", {"command": "tmux ls"})[0], PROHIBIR)  # lo prohibido sigue prohibido


if __name__ == "__main__":
    unittest.main()
