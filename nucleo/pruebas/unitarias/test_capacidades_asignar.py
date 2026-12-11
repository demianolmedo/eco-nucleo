"""Capacidades, fases C2 y C4: a quién se le da cada capacidad de la isla.

- La regla de fábrica: las skills y las apps, para todos; un conector, solo para el coordinador (Nexo); lo fijo, para todos.
- Dar y quitar los hace solo el dueño, por la API (que pide su llave), con un plan; queda en la auditoría.
- Los agentes solo leen: el MCP no tiene ninguna herramienta que cambie asignaciones, y editar_agente no las acepta.
- El núcleo escribe compartido/capacidades-asignadas.json, que lee el panel para lanzar a cada agente solo con lo suyo."""
import copy, json, os, stat, time
from base import ConRaiz, EJ, K
from servicio_base import ConServicio
from test_mcp import ServidorBase
from test_capacidades import entrada, escribir
from panel_falso import PanelFalso
from eco_kit.comun import capacidades, config


def isla(**extra):
    return {"version": 1, "capacidades": [
        entrada("documentos"),                                                                  # skill
        entrada("blender-conector", tipo="conector", nombre="Blender (conector)", nivel="fabricante"),
        entrada("computadora", tipo="conector", nombre="Esta computadora", fija=True),
        entrada("fotos", tipo="app", nombre="Editor de fotos", nivel="revisado"),
        entrada("apagado", tipo="conector", nombre="Uno apagado", estado="apagada"),
        entrada("blender", tipo="app", nombre="Blender", estado="disponible"),
        entrada("correo-externo", tipo="conector", nombre="Correo", nivel="otro_programa"),
    ], **extra}


class ReglaDeFabrica(ConRaiz):
    def test_skills_y_apps_para_todos_conector_solo_nexo_fijo_para_todos(self):
        escribir(self.cfg, isla())
        por = {c["id"]: c for c in capacidades.instaladas(self.cfg)}
        self.assertNotIn("blender", por)                                         # disponible: todavía no se da a nadie
        self.assertEqual(capacidades.para_de(self.cfg, por["documentos"]), "todos")
        self.assertEqual(capacidades.para_de(self.cfg, por["fotos"]), "todos")
        self.assertEqual(capacidades.para_de(self.cfg, por["blender-conector"]), [self.cfg.coordinador])
        self.assertEqual(capacidades.para_de(self.cfg, por["computadora"]), "todos")
        doc = capacidades.documento_asignadas(self.cfg)
        self.assertEqual(doc["agentes"]["ventas"]["conectores"], ["computadora"])
        self.assertIn("blender-conector", doc["agentes"][self.cfg.coordinador]["conectores"])
        self.assertEqual(doc["regla_por_defecto"]["conector"], "coordinador")
        print("\n  regla de fábrica ->", doc["capacidades"])

    def test_el_archivo_para_el_panel(self):
        escribir(self.cfg, isla())
        self.assertTrue(capacidades.escribir_asignadas(self.cfg))
        r = capacidades.ruta_asignadas(self.cfg)
        self.assertEqual(stat.S_IMODE(os.stat(r).st_mode), 0o640)
        d = json.load(open(r))
        self.assertEqual(d["version"], 1)
        self.assertEqual(set(d["agentes"]), set(self.cfg.nombres()))
        self.assertIn("herramientas", d["agentes"]["ventas"])
        self.assertFalse(capacidades.escribir_asignadas(self.cfg))             # sin cambios, no se reescribe
        txt = open(r).read()
        self.assertNotIn("://", txt)
        self.assertNotIn(self.cfg.raiz, txt)


class Detalles(ConRaiz):
    """Lo que se vio en la laptop con la C1: nombres que eran el id, avisos pegados a la descripción y una apagada que
    decía "La usan: Todos"."""
    def test_nombre_legible_avisos_aparte_y_apagada_sin_nadie(self):
        escribir(self.cfg, {"version": 1, "capacidades": [
            entrada("control-total", nombre="control-total", puede=["maneja la computadora", "usa comandos", "nombra direcciones de internet"]),
            entrada("correo", nombre="correo"),
            entrada("documentos", nombre="Documentos y planillas"),
            entrada("excel", tipo="app", nombre="Excel", estado="apagada"),
        ]})
        items, _ = capacidades.lista(self.cfg)
        por = {c["id"]: c for c in items}
        self.assertEqual(por["control-total"]["nombre"], "Control total")
        self.assertEqual(por["correo"]["nombre"], "Correo")
        self.assertEqual(por["documentos"]["nombre"], "Documentos y planillas")      # el nombre que mandó el panel, tal cual
        self.assertEqual(por["control-total"]["puede"], ["maneja la computadora"])
        self.assertEqual(por["control-total"]["avisos"], ["usa_comandos", "nombra_direcciones"])
        self.assertEqual((por["excel"]["para"], por["excel"]["usan"]), ([], 0))
        doc = capacidades.documento_asignadas(self.cfg)
        self.assertNotIn("excel", doc["agentes"]["ventas"]["apps"])                  # apagada: no se lanza con nadie
        self.assertEqual(doc["capacidades"]["excel"], "todos")                      # la asignación queda para cuando se prenda


class DarYQuitar(ConServicio):
    def setUp(self):
        super().setUp()
        os.rmdir(self.cfg.r("kit"))          # el plan necesita el kit (como en test_servicio y test_cuentas)
        os.symlink(K, self.cfg.r("kit"))
        self.panel = PanelFalso().__enter__()     # NexOS: dar y quitar se confirman en la isla (verificado por el socket)
        self.addCleanup(self.panel.__exit__)

    def dar(self, cap, agente=None, dar=None, todos=None):
        cuerpo = {k: x for k, x in (("agente", agente), ("dar", dar), ("todos", todos)) if x is not None}
        st, r, _ = self.pedir("PUT", f"/v1/capacidades/{cap}/agentes", cuerpo)
        if st == 202:
            self.panel.aprobar(r["solicitud"])
            st2, r2, _ = self.pedir("POST", f"/v1/solicitudes/{r['solicitud']['id']}/aviso", {})
            self.assertEqual((st2, r2["estado"]), (200, "aplicada"))
            r = {**r, "antes": r["cambios"][0]["antes"], "despues": r["cambios"][0]["despues"]}
        return st, r

    def tiene(self, cap, agente):
        st, r, _ = self.pedir("GET", f"/v1/agentes/{agente}/capacidades?por_pagina=100")
        return {c["id"]: c["tiene"] for c in r["items"]}.get(cap)

    def test_dar_un_conector_a_un_agente_y_quitarselo(self):
        escribir(self.cfg, isla())
        self.assertEqual(self.tiene("blender-conector", "ventas"), "no")
        st, r = self.dar("blender-conector", "ventas", True)
        self.assertEqual(st, 202)
        self.assertEqual(r["antes"], [self.cfg.coordinador])
        self.assertEqual(sorted(r["despues"]), sorted([self.cfg.coordinador, "ventas"]))
        self.assertEqual(self.tiene("blender-conector", "ventas"), "si")
        self.assertEqual(self.tiene("blender-conector", "auditor"), "no")
        d = json.load(open(capacidades.ruta_asignadas(config.cargar(self.cfg.raiz))))
        self.assertIn("blender-conector", d["agentes"]["ventas"]["conectores"])
        st, r = self.dar("blender-conector", "ventas", False)                     # quitar: desde su próximo turno
        self.assertEqual(st, 202)
        self.assertEqual(self.tiene("blender-conector", "ventas"), "no")
        d = json.load(open(capacidades.ruta_asignadas(config.cargar(self.cfg.raiz))))
        self.assertNotIn("blender-conector", d["agentes"]["ventas"]["conectores"])
        # quitarle una skill a uno: los demás la siguen teniendo; "para todos" la devuelve a todos
        self.dar("documentos", "auditor", False)
        self.assertEqual((self.tiene("documentos", "auditor"), self.tiene("documentos", "ventas")), ("no", "si"))
        self.dar("documentos", todos=True)
        self.assertEqual(self.tiene("documentos", "auditor"), "si")
        st, r, _ = self.pedir("GET", "/v1/capacidades/blender-conector/agentes?tiene=si")
        self.assertEqual([x["nombre"] for x in r["items"]], [self.cfg.coordinador])
        print("\n  dar y quitar ->", capacidades.elegidas(config.cargar(self.cfg.raiz)))

    def test_lo_que_no_se_puede(self):
        escribir(self.cfg, isla())
        self.assertEqual(self.dar("computadora", "ventas", False)[0], 422)       # fijo: no se cambia
        self.assertEqual(self.dar("apagado", "ventas", True)[0], 422)            # solo se da lo prendido
        self.assertEqual(self.dar("correo-externo", "ventas", True)[0], 422)     # configurado por fuera: no se toca
        self.assertEqual(self.dar("blender", "ventas", True)[0], 404)            # disponible: no está instalada
        self.assertEqual(self.dar("no-existe", "ventas", True)[0], 404)
        self.assertEqual(self.dar("documentos", "nadie", True)[0], 422)
        self.assertEqual(self.dar("documentos")[0], 422)
        st, _, _ = self.pedir("PUT", "/v1/capacidades/documentos/agentes", {"agente": "ventas", "dar": True}, llave="otra-llave-" + "x" * 30)
        self.assertEqual(st, 401)                                                # sin la llave del dueño, nada

    def test_auditoria(self):
        escribir(self.cfg, isla())
        self.dar("blender-conector", "ventas", True)
        self.dar("blender-conector", "ventas", False)
        lineas = [json.loads(l) for l in open(self.cfg.r("registro", "capacidades-cambios.jsonl"))]
        self.assertEqual([(x["capacidad"], x["agente"]) for x in lineas], [("blender-conector", "ventas")] * 2)
        self.assertTrue(all(x["por"].startswith("dueño") and x["plan"] == "isla-verificada" for x in lineas))
        self.assertEqual(sorted(lineas[0]["despues"]), sorted([self.cfg.coordinador, "ventas"]))
        st, r, _ = self.pedir("GET", "/v1/actividad?buscar=Blender")
        self.assertGreaterEqual(r["total"], 2)
        self.assertIn("APLICADA", open(self.cfg.r("registro", "aprobaciones-verificacion.log")).read())


class ElAgenteNoPuedeDarseNada(ServidorBase):
    def test_por_el_mcp_solo_lee(self):
        def con_isla(d):
            d["agentes"][1].update(herramientas=["memoria-empresa", "tareas"], nivel="libre")
        self.preparar(cambiar=con_isla)
        escribir(self.cfg, isla())
        antes = json.load(open(self.cfg.r("config.json")))
        r = self.charla(("capacidades", {}),
                        ("editar_agente", {"agente": "ventas", "cambios": {"capacidades_para": {"blender-conector": "todos"}}}),
                        ("ejecutar", {"plan": [{"id": "p1", "op": "capacidades.dar", "args": {}}]}),
                        agente="coordinador")
        nombres = [t["name"] for t in r[2]["result"]["tools"]]
        self.assertEqual([n for n in nombres if "capacidad" in n or n.startswith(("dar", "asignar"))], ["capacidades"])
        leer = json.loads(r[3]["result"]["content"][0]["text"])
        self.assertEqual({c["id"]: c["para"] for c in leer["capacidades"]}["blender-conector"], [self.cfg.coordinador])
        self.assertTrue(r[4]["result"]["isError"])                               # editar_agente no acepta capacidades_para
        self.assertTrue(r[5].get("error") or r[5]["result"]["isError"])          # no existe ninguna operación que dé
        self.assertEqual(json.load(open(self.cfg.r("config.json"))).get("capacidades_para"), antes.get("capacidades_para"))
        self.assertFalse(os.path.exists(self.cfg.r("registro", "capacidades-cambios.jsonl")))
        print("\n  MCP (coordinador) ->", r[4]["result"]["content"][0]["text"][:160])
