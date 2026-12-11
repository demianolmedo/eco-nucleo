"""Fase 3: la ficha del agente (PLAN 2.5) en los archivos que genera el plan, y las cinco fuentes de memoria."""
import copy, os, time, unittest
from base import ConRaiz, EJ, K
from eco_kit.comun import config, buscador
from eco_kit.instalador import plan
from eco_kit.servicio import datos


def v2():
    d = copy.deepcopy(EJ)
    d["esquema"] = 2
    d["credenciales_en"] = "archivo"
    d["agentes"][1].update(identidad={"nombre_visible": "Ventas Norte", "tono": "Formal", "presentacion": "Soy el agente de ventas."},
                           reglas=["Nunca prometas plazos", "Responde en menos de un día"], nivel="lee", herramientas=["internet"])
    return d


class Archivos(unittest.TestCase):
    def test_identidad_y_reglas_generadas_e_importadas(self):
        cfg = config.Cfg(v2(), "/tmp/eco-fichas")
        cont = {r: t for _, r, _, _, _, t in plan.contenidos(cfg, K)}
        ide, reg = cont["agentes/ventas/identidad.md"], cont["agentes/ventas/reglas.md"]
        self.assertIn("**Nombre:** Ventas Norte", ide)
        self.assertIn("**Tono:** Formal", ide)
        self.assertIn("Solo lees", ide)
        self.assertIn("- Nunca prometas plazos", reg)
        instr = next(t for r, t in cont.items() if r.startswith("agentes/ventas/") and r.endswith(".md") and "Tu función" in t)
        self.assertIn(cfg.r("agentes", "ventas", "identidad.md"), instr)
        self.assertIn(cfg.r("agentes", "ventas", "reglas.md"), instr)

    def test_v1_no_genera_archivos_nuevos(self):
        cfg = config.Cfg(copy.deepcopy(EJ), "/tmp/eco-fichas")
        self.assertFalse(any(r.endswith("identidad.md") for _, r, _, _, _, _ in plan.contenidos(cfg, K)))

    def test_el_coordinador_conoce_al_dueno(self):
        """Pendiente 1.2.x: las instrucciones del coordinador nombran al dueño aunque no esté en personas[]."""
        d = copy.deepcopy(EJ)
        d["personas"] = [p for p in d["personas"] if p["agente"] != "coordinador"]
        cfg = config.Cfg(d, "/tmp/eco-fichas")
        txt = plan.instrucciones_cuerpo(cfg, cfg.agente("coordinador"))
        self.assertIn("- Ana Pérez, dueño de la empresa", txt)


class Fuentes(ConRaiz):
    def test_cinco_fuentes(self):
        open(os.path.join(self.cfg.memoria("ventas"), "cliente_acme.md"), "w").write("---\nname: cliente_acme\n---\n# Acme\n")
        buscador.registrar_pista(self.cfg, "ventas", "¿qué precio tiene Acme?", ["cerebro/estado_vigente.md"])
        f = datos.fuentes_memoria(self.cfg, "ventas")
        self.assertEqual(list(f), ["indice", "memorias", "cerebro", "handoff", "consulto"])
        self.assertEqual(f["memorias"]["notas"], 1)
        self.assertEqual(f["consulto"]["hoy"], 1)
        self.assertEqual(f["consulto"]["ultimos"][0]["punteros"], ["cerebro/estado_vigente.md"])
        self.assertTrue(f["handoff"]["existe"])
        self.assertEqual(f["indice"]["tope"], 200)

    def test_ficha_con_la_forma_de_la_ventana(self):
        fi = datos.ficha(self.cfg, "auditor")
        self.assertEqual(set(fi), {"nombre", "identidad", "rol", "herramientas", "escritura", "nivel", "permisos_extra", "canal", "memoria"})
        self.assertEqual((fi["rol"]["tipo"], fi["nivel"], fi["canal"]["tipo"]), ("revisor", "libre-carpeta", "ninguno"))


if __name__ == "__main__":
    unittest.main()
