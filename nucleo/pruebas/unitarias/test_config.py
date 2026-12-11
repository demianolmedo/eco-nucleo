import copy, json, os, sys, unittest
K = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, K)
from eco_kit.comun import config

EJ = json.load(open(os.path.join(K, "config.ejemplo.json")))


def con(f):
    d = copy.deepcopy(EJ)
    f(d)
    return config.validar(d)


class Config(unittest.TestCase):
    def test_ejemplo_valido(self):
        self.assertEqual(config.validar(EJ), [])

    def test_1_agente_repetido(self):
        self.assertIn("agente repetido: ventas", con(lambda d: d["agentes"].append(dict(d["agentes"][1]))))

    def test_2_sin_coordinador(self):
        self.assertIn("falta el coordinador", con(lambda d: d.update(coordinador="nadie")))
        self.assertIn("falta el coordinador", con(lambda d: d["agentes"][0].update(rol="area")))

    def test_3_persona_sin_agente(self):
        self.assertIn("persona luis: el agente compras no existe", con(lambda d: d["personas"][1].update(agente="compras")))

    def test_4_credencial_en_un_campo(self):
        falsa = "sk-" "ant-" + "a" * 30
        errores = con(lambda d: d["agentes"][1].update(funcion="usa " + falsa))
        self.assertTrue(any("forma de credencial en agentes[1].funcion" in x for x in errores))
        self.assertFalse(any(falsa in x for x in errores))

    def test_5_zona(self):
        self.assertIn("zona horaria no válida", con(lambda d: d["empresa"].update(zona_horaria="Marte/Olimpo")))

    def test_6_bot_sin_personas(self):
        self.assertIn("el agente ventas tiene bot pero nadie puede escribirle", con(lambda d: d["personas"].pop()))

    def test_8_slug(self):
        self.assertIn("slug no válido", con(lambda d: d["empresa"].update(slug="Mi Empresa")))

    def test_minimo_un_agente(self):
        d = copy.deepcopy(EJ)
        d["agentes"] = d["agentes"][:1]
        d["personas"] = d["personas"][:1]
        self.assertEqual(config.validar(d), [])

    def test_otros_escriben(self):
        self.assertTrue(config.Cfg(EJ, "/tmp/x").otros_escriben())
        d = copy.deepcopy(EJ)
        d["personas"] = d["personas"][:1]
        d["agentes"][1]["canal"] = "ninguno"
        self.assertFalse(config.Cfg(d, "/tmp/x").otros_escriben())


if __name__ == "__main__":
    unittest.main()
