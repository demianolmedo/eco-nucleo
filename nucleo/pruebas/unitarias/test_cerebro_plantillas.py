"""Nota de NexOS (9-dic): `eco cerebro revisar` marcaba como errores las plantillas del cerebro (LEEME.md sin frontmatter y
[[enlaces]] de ejemplo) cuando quedaban fuera de sistema/kit/. Ahora se reconocen por su contenido, estén donde estén."""
import os
from base import ConRaiz, K
from eco_kit.comun import cerebro


def plantilla(n):
    with open(os.path.join(K, "plantillas", "cerebro", n)) as f:
        return f.read()


class PlantillasDelCerebro(ConRaiz):
    def test_instalacion_nueva_sale_limpia_con_las_plantillas_en_cualquier_carpeta(self):
        for ruta, (_, txt) in cerebro.generados(self.cfg).items():
            self.escribir(self.cfg.r(*ruta.split("/")), txt)
        for carpeta in (("sistema", "kit"), (), ("3-recursos", "guia")):
            for n in ("LEEME.md", "plantilla-nota.md"):
                self.escribir(self.cfg.r("cerebro", *carpeta, n), plantilla(n))
        errores, avisos = cerebro.revisar(self.cfg)
        print("\n  instalación nueva con las plantillas en 3 carpetas ->", errores, avisos)
        self.assertEqual(errores, [])
        self.assertFalse([a for a in avisos if "LEEME" in a[0] or "plantilla-nota" in a[0]])

    def test_una_plantilla_editada_ya_es_una_nota_y_se_revisa(self):
        self.escribir(self.cfg.r("cerebro", "3-recursos", "mi-nota.md"), plantilla("plantilla-nota.md").replace("Título corto", "Precios 2026"))
        errores, _ = cerebro.revisar(self.cfg)
        self.assertIn(("3-recursos/mi-nota.md", "date no es AAAA-MM-DD"), errores)

    def test_espacios_distintos_siguen_siendo_la_plantilla(self):
        self.assertTrue(cerebro.es_plantilla(plantilla("LEEME.md").replace("\n", "\r\n") + "\n\n"))
        self.assertFalse(cerebro.es_plantilla("# Otra cosa"))
