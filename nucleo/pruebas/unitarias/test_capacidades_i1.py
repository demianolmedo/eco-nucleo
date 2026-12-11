"""Capacidades, fase I1 (spec 4d, criterios 46, 47, 48 y 53): qué está instalado lo dice el sistema; el registro del
núcleo guarda lo demás. Lo agregado por fuera aparece marcado; una skill de afuera no la usa nadie hasta que el dueño la
acepta (y vuelve a pedir el OK si cambia); lo quitado por fuera sale en la siguiente comparación."""
import json, os, time
from base import ConRaiz, K
from servicio_base import ConServicio
from test_capacidades import entrada, escribir
from eco_kit.comun import capacidades
from eco_kit.mcp import equipo as mcp_equipo
from panel_falso import PanelFalso

H1, H2 = "a" * 64, "b" * 64


def isla(huella=H1, con_gimp=True, **extra):
    caps = [
        entrada("documentos", instalada_por="sistema"),
        entrada("blender-app", tipo="app", nombre="Blender", nivel="fabricante", programa="blender", instalada_por="nexos",
                aprobo="dueño", desde="2026-12-10T10:00:00Z"),
        entrada("mi-skill", nombre="Mi receta", nivel="persona", instalada_por="por_fuera", huella=huella),
        entrada("calendario", tipo="conector", nombre="Calendario", nivel="otro_programa"),
    ]
    if con_gimp:
        caps.append(entrada("gimp", tipo="app", nombre="GIMP", nivel="sin_revisar", instalada_por="por_fuera"))
    return {"version": 1, "capacidades": caps, **extra}


class Comparacion(ConRaiz):
    def test_lo_de_afuera_aparece_marcado_y_la_app_se_puede_usar(self):
        escribir(self.cfg, isla())
        filas, _, _ = capacidades.programas(self.cfg)
        por = {f["id"]: f for f in filas}
        self.assertEqual(por["gimp"]["origen"], "por_fuera")                         # "Agregada por fuera"
        self.assertEqual(por["gimp"]["partes"][0]["para"], "todos")                  # una app: los agentes la pueden abrir
        self.assertEqual(por["blender"]["origen"], "catalogo")
        self.assertEqual(por["calendario"]["partes"][0]["se_da"], False)             # por fuera en un motor: solo se ve (48)

    def test_una_skill_de_afuera_no_la_usa_nadie_hasta_aceptarla(self):
        escribir(self.cfg, isla())
        items, _ = capacidades.lista(self.cfg)
        sk = next(c for c in items if c["id"] == "mi-skill")
        self.assertEqual((sk["revisar"], sk["para"], sk["se_da"]), ("nueva", [], False))
        doc = capacidades.documento_asignadas(self.cfg)
        self.assertEqual(doc["capacidades"]["mi-skill"], [])                         # explícito: nadie
        self.assertEqual(doc["pide_ok"], ["mi-skill"])
        self.assertEqual(doc["regla_por_defecto"]["skill_por_fuera"], "nadie")
        self.assertTrue(all("mi-skill" not in a["skills"] for a in doc["agentes"].values()))
        with self.assertRaises(ValueError):                                          # tampoco se da antes de aceptarla
            capacidades.cambiar_en_datos({}, self.cfg, sk, "ventas", True)
        capacidades.aceptar(self.cfg, sk)
        doc = capacidades.documento_asignadas(self.cfg)
        self.assertEqual(doc["capacidades"]["mi-skill"], "todos")
        self.assertIn("mi-skill", doc["agentes"]["ventas"]["skills"])
        # cambió el archivo: vuelve a pedir el OK
        escribir(self.cfg, isla(huella=H2))
        sk = next(c for c in capacidades.lista(self.cfg)[0] if c["id"] == "mi-skill")
        self.assertEqual((sk["revisar"], sk["para"]), ("cambio", []))
        self.assertEqual(capacidades.documento_asignadas(self.cfg)["capacidades"]["mi-skill"], [])
        # lo configurado en el programa de un motor (otro_programa) solo se muestra: no pide "Aceptar"
        d2 = isla()
        d2["capacidades"].append(entrada("de-claude", nombre="Skill de un motor", nivel="otro_programa", instalada_por="por_fuera"))
        escribir(self.cfg, d2)
        self.assertIsNone(next(c for c in capacidades.lista(self.cfg)[0] if c["id"] == "de-claude")["revisar"])

    def test_una_skill_de_afuera_sin_huella_pide_el_ok_siempre(self):
        escribir(self.cfg, isla(huella=None))          # más de 5 MB o ilegible: el panel la manda sin huella
        sk = next(c for c in capacidades.lista(self.cfg)[0] if c["id"] == "mi-skill")
        self.assertEqual((sk["revisar"], sk["para"]), ("sin_huella", []))
        with self.assertRaises(ValueError):
            capacidades.aceptar(self.cfg, sk)
        d = capacidades.leer_registro(self.cfg)                                 # aunque el registro dijera que se aceptó
        d["capacidades"]["mi-skill"] = {"tipo": "skill", "nombre": "Mi receta", "aceptada": "x", "huella_aceptada": None}
        capacidades._guardar_registro(self.cfg, d)
        self.assertEqual(capacidades.revisar(self.cfg, sk), "sin_huella")
        self.assertEqual(capacidades.documento_asignadas(self.cfg)["capacidades"]["mi-skill"], [])

    def test_lo_quitado_por_fuera_sale_y_queda_en_el_historial(self):
        escribir(self.cfg, isla())
        self.assertEqual({c["id"] for c in capacidades.conciliar(self.cfg)}, {"documentos", "blender-app", "mi-skill", "calendario", "gimp"})
        self.assertEqual(capacidades.conciliar(self.cfg), [])                        # sin cambios: no reescribe
        reg = capacidades.leer_registro(self.cfg)["capacidades"]
        self.assertEqual((reg["blender-app"]["instalada_por"], reg["blender-app"]["aprobo"]), ("nexos", "dueño"))
        sk = next(c for c in capacidades.lista(self.cfg)[0] if c["id"] == "mi-skill")
        capacidades.aceptar(self.cfg, sk)
        escribir(self.cfg, isla(con_gimp=False, huella=None))
        d = json.load(open(capacidades.ruta(self.cfg)))
        d["capacidades"] = [c for c in d["capacidades"] if c["id"] != "mi-skill"]
        escribir(self.cfg, d)
        cambios = capacidades.conciliar(self.cfg)
        self.assertEqual(sorted(c["id"] for c in cambios), ["gimp", "mi-skill"])
        self.assertNotIn("gimp", [f["id"] for f in capacidades.programas(self.cfg)[0]])   # nunca queda algo que el sistema no tiene
        reg = capacidades.leer_registro(self.cfg)
        self.assertTrue(reg["capacidades"]["gimp"]["quitada"])
        self.assertNotIn("aceptada", reg["capacidades"]["mi-skill"])                 # al volver, pide el OK otra vez
        escribir(self.cfg, isla())
        sk = next(c for c in capacidades.lista(self.cfg)[0] if c["id"] == "mi-skill")
        self.assertEqual(sk["revisar"], "nueva")
        self.assertEqual([h["evento"] for h in capacidades.leer_registro(self.cfg)["historial"] if h["id"] == "gimp"], ["aparecio", "quitada"])

    def test_sin_datos_de_la_isla_no_se_borra_nada(self):
        escribir(self.cfg, isla())
        capacidades.conciliar(self.cfg)
        escribir(self.cfg, isla(), hace_s=20 * 60)
        self.assertEqual(capacidades.conciliar(self.cfg), [])
        self.assertFalse(any(r.get("quitada") for r in capacidades.leer_registro(self.cfg)["capacidades"].values()))

    def test_formato_lo_opcional_mal_formado_se_deja_afuera(self):
        d = isla()
        d["capacidades"][2]["huella"] = "no-es-hex"
        d["capacidades"][1]["instalada_por"] = "otra"
        d["capacidades"].append(entrada("mala", instalada_por="nexos", aprobo="alguien@correo"))   # 28b: descarta
        escribir(self.cfg, d)
        items, isla_ = capacidades.lista(self.cfg)
        por = {c["id"]: c for c in items}
        self.assertEqual((por["mi-skill"]["huella"], por["blender-app"]["instalada_por"]), (None, None))
        self.assertNotIn("mala", por)
        self.assertEqual(isla_["descartadas"], 1)

    def test_el_mcp_lee_y_no_acepta(self):
        escribir(self.cfg, isla())
        r = mcp_equipo.f_capacidades(self.cfg, "ventas", {})
        self.assertEqual({c["id"]: c["revisar"] for c in r["capacidades"]}["mi-skill"], "nueva")
        import glob                                   # ninguna herramienta del MCP acepta: solo el dueño, por la API
        self.assertFalse(any("aceptar" in open(f).read() for f in glob.glob(os.path.join(os.path.dirname(mcp_equipo.__file__), "*.py"))))


class API(ConServicio):
    def setUp(self):
        super().setUp()
        os.rmdir(self.cfg.r("kit"))
        os.symlink(K, self.cfg.r("kit"))
        self.panel = PanelFalso().__enter__()
        self.addCleanup(self.panel.__exit__)

    def test_aceptar_solo_el_dueno_y_refrescar(self):
        escribir(self.cfg, isla())
        st, r, _ = self.pedir("GET", "/v1/capacidades?revisar=nueva")
        self.assertEqual([c["id"] for c in r["items"]], ["mi-skill"])
        st, r, _ = self.pedir("GET", "/v1/capacidades/programas?origen=por_fuera")
        self.assertEqual([f["id"] for f in r["items"]], ["gimp", "mi-skill"])
        self.assertEqual(self.pedir("PUT", "/v1/capacidades/mi-skill/agentes", {"agente": "ventas", "dar": True})[0], 422)
        st, _, _ = self.pedir("POST", "/v1/capacidades/mi-skill/aceptar", {}, llave="otra-llave-" + "x" * 30)
        self.assertEqual(st, 401)
        st, r, _ = self.pedir("POST", "/v1/capacidades/mi-skill/aceptar", {})
        self.assertEqual(st, 202)                                                                # en NexOS: con el sí de la isla
        self.panel.aprobar(r["solicitud"])
        self.assertEqual(self.pedir("POST", f"/v1/solicitudes/{r['solicitud']['id']}/aviso", {})[1]["estado"], "aplicada")
        self.assertEqual(self.pedir("POST", "/v1/capacidades/mi-skill/aceptar", {})[0], 422)      # ya está
        self.assertEqual(self.pedir("POST", "/v1/capacidades/gimp/aceptar", {})[0], 422)          # una app no se acepta
        st, r, _ = self.pedir("GET", "/v1/agentes/ventas/capacidades?por_pagina=100")
        self.assertEqual({c["id"]: c["tiene"] for c in r["items"]}["mi-skill"], "si")
        lineas = [json.loads(l) for l in open(self.cfg.r("registro", "capacidades-cambios.jsonl"))]
        self.assertEqual((lineas[-1]["capacidad"], lineas[-1]["despues"]), ("mi-skill", "aceptada"))
        st, r, _ = self.pedir("POST", "/v1/capacidades/refrescar", {})
        self.assertEqual((st, r["pedido"]), (200, True))
        self.assertEqual(json.load(open(capacidades.ruta_refrescar(self.cfg)))["version"], 1)
        self.assertFalse(self.pedir("POST", "/v1/capacidades/refrescar", {})[1]["pedido"])       # una vez por minuto


class AlDia(ConServicio):
    def test_una_skill_nueva_entra_en_pide_ok_sin_esperar_al_latido(self):
        escribir(self.cfg, isla())
        fin = time.time() + 8
        while time.time() < fin:            # el servicio mira el archivo cada 2 s
            try:
                if "mi-skill" in json.load(open(capacidades.ruta_asignadas(self.cfg))).get("pide_ok", []):
                    break
            except (OSError, ValueError):
                pass
            time.sleep(0.3)
        self.assertIn("mi-skill", json.load(open(capacidades.ruta_asignadas(self.cfg)))["pide_ok"])
        d = isla()
        d["capacidades"].append(entrada("otra-skill", nombre="Otra receta", nivel="persona", instalada_por="por_fuera", huella=H2))
        escribir(self.cfg, d)
        fin = time.time() + 8
        while time.time() < fin and "otra-skill" not in json.load(open(capacidades.ruta_asignadas(self.cfg)))["pide_ok"]:
            time.sleep(0.3)
        self.assertEqual(json.load(open(capacidades.ruta_asignadas(self.cfg)))["pide_ok"], ["mi-skill", "otra-skill"])
