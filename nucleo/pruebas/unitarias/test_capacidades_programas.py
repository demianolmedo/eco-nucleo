"""Capacidades por programa ("todo es un ecosistema junto").

Un renglón por programa con lo que tiene (la app, su skill y su conector instalados) y lo que puede tener (del catálogo,
disponible, con "Instalar", que solo deja el pedido para la tarjeta de la isla); "Nada conocido" si no hay skill ni
conector; las generales aparte y "Para instalar" aparte. Las apps del sistema (nivel "sistema") son apps como las demás."""
import json, os
from base import ConRaiz
from servicio_base import ConServicio
from test_capacidades import entrada, escribir
from base import K
from eco_kit.comun import capacidades, config
from eco_kit.mcp import equipo as mcp_equipo
from panel_falso import PanelFalso


def isla():
    return {"version": 1, "capacidades": [
        entrada("blender-app", tipo="app", nombre="Blender", nivel="fabricante", programa="blender", control_pantalla="comprobado"),
        entrada("blender", tipo="skill", nombre="Blender (skill)", programa="blender"),
        entrada("blender-conector", tipo="conector", nombre="Blender (conector)", nivel="fabricante", programa="blender", estado="apagada"),
        entrada("firefox", tipo="app", nombre="Firefox", nivel="sistema"),                          # del sistema, nada conocido
        entrada("libreoffice", tipo="app", nombre="LibreOffice", nivel="sistema", control_pantalla="no_anda"),
        entrada("libreoffice-conector", tipo="conector", nombre="Conector de LibreOffice", nivel="revisado",
                estado="disponible"),                                                                # sin "programa": por nombre
        entrada("gimp", tipo="app", nombre="GIMP", nivel="revisado", estado="disponible"),            # para instalar
        entrada("documentos", nombre="Documentos y planillas"),                                     # skill general
        entrada("control", tipo="conector", nombre="Control de apps", rol="control_apps", fija=True),
        {**entrada("nuevo", tipo="app", nombre="Programa nuevo", nivel="sistema"), "campo_futuro": {"x": 1}, "version": 3},
    ]}


class Agrupado(ConRaiz):
    def setUp(self):
        super().setUp()
        escribir(self.cfg, isla())
        filas, self.isla, self.ctrl = capacidades.programas(self.cfg)
        self.por = {f["id"]: f for f in filas}

    def test_blender_con_sus_tres_partes_en_un_renglon(self):
        b = self.por["blender"]
        self.assertEqual((b["nombre"], b["grupo"]), ("Blender", "programa"))
        self.assertEqual([c["id"] for c in b["partes"]], ["blender-app", "blender", "blender-conector"])
        self.assertEqual(b["tipos"], ["app", "skill", "conector"])
        self.assertEqual(b["extra"], "si")
        self.assertEqual(b["formas"][0], {"via": "pantalla", "estado": "comprobado", "control": "prendido"})
        self.assertIn({"via": "conector", "estado": "apagada"}, b["formas"])
        self.assertNotIn("blender-app", self.por)
        self.assertEqual(self.ctrl["id"], "control")
        print("\n  Blender ->", capacidades.texto_formas(b["formas"]))

    def test_app_del_sistema_sin_skill_ni_conector(self):
        f = self.por["firefox"]
        self.assertEqual((f["grupo"], f["origen"], f["extra"], f["puede_sumar"]), ("programa", "sistema", "no", "no"))
        self.assertEqual(f["formas"], [{"via": "pantalla", "estado": "sin_probar", "control": "prendido"}, {"via": "extra", "estado": "nada_conocido"}])
        self.assertEqual(f["partes"][0]["para"], "todos")                     # una app del sistema es una app: para todos
        self.assertTrue(f["partes"][0]["se_da"])
        self.assertIn("sin probar", " ".join(capacidades.texto_formas(f["formas"])))
        self.assertNotIn("comprobado", " ".join(capacidades.texto_formas(f["formas"])))

    def test_tiene_y_puede_tener_por_nombre(self):
        lo = self.por["libreoffice"]
        self.assertEqual((lo["tiene"], lo["puede_tener"], lo["puede_sumar"]), (["libreoffice"], ["libreoffice-conector"], "si"))
        self.assertEqual(lo["formas"][0]["estado"], "no_anda")
        self.assertNotIn({"via": "extra", "estado": "nada_conocido"}, lo["formas"])   # hay un conector conocido (para instalar)

    def test_generales_y_para_instalar(self):
        self.assertEqual(self.por["documentos"]["grupo"], "general")
        self.assertTrue(all(f["grupo"] == "general" for k, f in self.por.items() if k.startswith("fabrica.")))
        self.assertEqual(self.por["gimp"]["grupo"], "para_instalar")
        self.assertEqual(self.por["control"]["grupo"], "general")

    def test_campo_desconocido_se_omite_sin_descartar(self):
        n = self.por["nuevo"]["partes"][0]
        self.assertEqual((n["nivel"], n["version"]), ("sistema", "3"))
        self.assertNotIn("campo_futuro", n)
        self.assertEqual(self.isla["descartadas"], 0)

    def test_regla_por_nombre(self):
        self.assertEqual(capacidades.clave_nombre("Blender (conector)"), "blender")
        self.assertEqual(capacidades.clave_nombre("Conector de LibreOffice"), "libreoffice")
        self.assertEqual(capacidades.clave_nombre("Imágenes"), "imagenes")

    def test_el_mcp_da_los_programas(self):
        r = mcp_equipo.f_capacidades(self.cfg, "ventas", {})
        p = {x["id"]: x for x in r["programas"]}
        self.assertEqual(p["blender"]["tiene"], ["blender-app", "blender", "blender-conector"])
        self.assertIn("no hay skill ni conector conocidos para este programa", p["firefox"]["que_pueden_hacer"])

    def test_documento_para_el_panel_incluye_las_del_sistema(self):
        doc = capacidades.documento_asignadas(self.cfg)
        self.assertIn("firefox", doc["agentes"]["ventas"]["apps"])
        self.assertNotIn("gimp", doc["agentes"]["ventas"]["apps"])


class FabricaLimpia(ConRaiz):
    def test_nucleo_nuevo_sin_archivos_del_panel(self):
        self.assertEqual(capacidades.elegidas(self.cfg), {})
        filas, isla, ctrl = capacidades.programas(self.cfg)
        self.assertEqual((isla["estado"], ctrl), ("sin_datos", None))
        self.assertTrue(filas and all(f["grupo"] == "general" and f["origen"] == "nucleo" for f in filas))
        self.assertFalse(os.path.exists(capacidades.ruta_pedidos(self.cfg)))


class API(ConServicio):
    def setUp(self):
        super().setUp()
        os.rmdir(self.cfg.r("kit"))          # el plan necesita el kit (como en test_capacidades_asignar)
        os.symlink(K, self.cfg.r("kit"))
        self.panel = PanelFalso().__enter__()
        self.addCleanup(self.panel.__exit__)

    def dar(self, cap, agente, dar):
        st, r, _ = self.pedir("PUT", f"/v1/capacidades/{cap}/agentes", {"agente": agente, "dar": dar})
        if st == 202:
            self.panel.aprobar(r["solicitud"])
            self.assertEqual(self.pedir("POST", f"/v1/solicitudes/{r['solicitud']['id']}/aviso", {})[1]["estado"], "aplicada")
        return st, r

    def tiene(self, cap, agente):
        st, r, _ = self.pedir("GET", f"/v1/agentes/{agente}/capacidades?por_pagina=100")
        return {c["id"]: c["tiene"] for c in r["items"]}.get(cap)

    def test_programas_paginado_con_filtros(self):
        escribir(self.cfg, isla())
        st, r, _ = self.pedir("GET", "/v1/capacidades/programas?grupo=programa")
        self.assertEqual(st, 200)
        self.assertEqual([x["id"] for x in r["items"]], ["blender", "firefox", "libreoffice", "nuevo"])
        self.assertEqual(r["conteos"]["grupo"]["para_instalar"], 1)
        self.assertEqual(r["control_apps"]["id"], "control")
        st, r, _ = self.pedir("GET", "/v1/capacidades/programas?grupo=programa&tipos=conector")
        self.assertEqual([x["id"] for x in r["items"]], ["blender", "libreoffice"])
        self.assertEqual(r["conteos"]["tipos"]["app"], 4)
        st, r, _ = self.pedir("GET", "/v1/capacidades/programas?puede_sumar=si")
        self.assertEqual([x["id"] for x in r["items"]], ["libreoffice"])
        st, r, _ = self.pedir("GET", "/v1/capacidades/programas?extra=no&origen=sistema")
        self.assertEqual([x["id"] for x in r["items"]], ["firefox", "libreoffice", "nuevo"])   # "tiene": solo lo instalado
        st, r, _ = self.pedir("GET", "/v1/capacidades/programas?buscar=conector%20libre")
        self.assertEqual([x["id"] for x in r["items"]], ["libreoffice"])
        st, r, _ = self.pedir("GET", "/v1/capacidades?grupo=general&tipo=skill")
        self.assertEqual([x["id"] for x in r["items"]], ["documentos"])
        print("\n  programas ->", r["total"])

    def test_dar_y_quitar_una_app_del_sistema(self):
        escribir(self.cfg, isla())
        st, r = self.dar("firefox", "ventas", False)
        self.assertEqual(st, 202)
        self.assertEqual(self.tiene("firefox", "ventas"), "no")
        doc = json.load(open(capacidades.ruta_asignadas(config.cargar(self.cfg.raiz))))
        self.assertNotIn("firefox", doc["agentes"]["ventas"]["apps"])

    def test_instalar_va_por_la_solicitud_y_no_instala_nada(self):
        """Fase C3: una sola puerta. "Instalar" deja una solicitud (la tarjeta en la isla); sin el sí, nada."""
        escribir(self.cfg, isla())
        st, r, _ = self.pedir("POST", "/v1/capacidades/libreoffice-conector/instalar", {})
        self.assertEqual((st, r["estado"]), (202, "en_la_isla"))
        self.assertEqual(r["solicitud"]["tipo"], "instalar")
        self.assertFalse(os.path.exists(capacidades.ruta_pedidos(self.cfg)))                     # el archivo viejo ya no se usa
        self.assertEqual(json.load(open(capacidades.ruta(self.cfg)))["capacidades"][5]["estado"], "disponible")  # no instaló nada
        self.assertEqual(self.pedir("POST", "/v1/capacidades/firefox/instalar", {})[0], 422)       # ya está
        self.assertEqual(self.pedir("POST", "/v1/capacidades/no-existe/instalar", {})[0], 404)
        st, _, _ = self.pedir("POST", "/v1/capacidades/gimp/instalar", {}, llave="otra-llave-" + "x" * 30)
        self.assertEqual(st, 401)

