"""NexOS, pedido 7 (criterio 39): todo lo de la app con el equipo, también por el MCP "eco".
- El coordinador crea, edita, pausa y quita a otro agente solo con llamadas al MCP; el resultado es igual al de la API.
- El origen lo marca el código (registro/turno/<agente>.json): con un pedido del dueño se aplica directo; sin él, borrador.
- Un agente que intenta subirse a "libre" queda en borrador; el mismo pedido en un turno del dueño se aplica, con el aviso
  que dice qué pedido estaba atendiendo.
- Quitar siempre es borrador. Aprobar un plan o un permiso no existe en el MCP."""
import json, os, subprocess
from servicio_base import ConServicio
from base import K
from eco_kit.comun import origen
from eco_kit.mcp import operaciones as ops

ROL = {"tipo": "area", "funcion": "Revisa los precios de los proveedores", "reglas": [], "respaldo": []}


class EquipoPorMcp(ConServicio):
    def setUp(self):
        super().setUp()
        os.rmdir(self.cfg.r("kit"))
        os.symlink(K, self.cfg.r("kit"))
        open(self.cfg.r("AUTORIZACION.md"), "w").write("Autorización de prueba del dueño, con fecha y alcance de la prueba unitaria.\n")
        d = json.load(open(self.cfg.r("config.json")))
        d["agentes"][0]["nivel"] = "libre"           # el coordinador de la prueba trabaja sin pedir permiso
        json.dump(d, open(self.cfg.r("config.json"), "w"), indent=1)
        self.por_api("PUT", "/v1/agentes/ventas/ficha", {"identidad": {"nombre_visible": "Ventas", "tono": "cercano"}})   # el equipo instalado

    def mcp(self, herramienta, args, agente="coordinador"):
        env = {**os.environ, "ECO_AGENTE": agente, "ECO_RAIZ": self.cfg.raiz, "ECO_SIN_NOTIFICACIONES": "1"}
        msgs = [{"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": herramienta, "arguments": args}}]
        r = subprocess.run([os.path.join(K, "eco"), "mcp"], input=json.dumps(msgs[0]) + "\n", capture_output=True, text=True, env=env, timeout=180)
        res = json.loads(r.stdout.splitlines()[-1])["result"]
        return res["isError"], json.loads(res["content"][0]["text"])

    def agente(self, n):
        return next((a for a in json.load(open(self.cfg.r("config.json")))["agentes"] if a["nombre"] == n), None)

    def por_api(self, metodo, ruta, cuerpo):
        st, c, _ = self.pedir(metodo, ruta, cuerpo)
        self.assertEqual(st, 202, c)
        self.assertEqual(self.pedir("POST", "/v1/plan/aprobar", {"huella": c["plan"]["huella"]})[0], 200)
        st, c, _ = self.pedir("POST", "/v1/plan/aplicar", {})
        self.assertEqual(st, 200, c)

    def test_crear_editar_pausar_y_quitar_solo_por_mcp_igual_que_por_la_api(self):
        origen.marcar(self.cfg, "coordinador", "isla", "t-1", "creá un agente de precios y pausalo")
        err, r = self.mcp("crear_agente", {"ficha": {"nombre": "precios", "rol": ROL, "identidad": {"nombre_visible": "Precios", "tono": "cercano", "presentacion": "Reviso precios."}}})
        print("\n  crear_agente (turno del dueño) ->", r)
        self.assertFalse(err, r)
        self.assertEqual(r["estado"], "aplicado")
        self.por_api("POST", "/v1/agentes", {"nombre": "precios2", "rol": ROL, "identidad": {"nombre_visible": "Precios", "tono": "cercano", "presentacion": "Reviso precios."}})
        a, b = self.agente("precios"), self.agente("precios2")
        self.assertEqual({k: x for k, x in a.items() if k != "nombre"}, {k: x for k, x in b.items() if k != "nombre"})   # igual que la API
        self.assertTrue(os.path.isdir(self.cfg.carpeta_agente("precios")))       # el plan se aplicó: existe su carpeta

        err, r = self.mcp("editar_agente", {"agente": "precios", "cambios": {"rol": {**ROL, "funcion": "Precios los lunes y jueves"}}})
        self.assertFalse(err, r)
        self.assertEqual(self.agente("precios")["funcion"], "Precios los lunes y jueves")
        self.assertNotIn("aviso_al_dueno", r)                                    # no amplía nada: sin aviso

        origen.limpiar(self.cfg, "coordinador")                                   # ya no hay pedido del dueño
        err, r = self.mcp("pausar_agente", {"agente": "precios"})
        self.assertFalse(err, r)
        self.assertEqual((r["estado"], self.agente("precios").get("pausado")), ("aplicado", True))   # pausar: directo para el coordinador
        err, r = self.mcp("reanudar_agente", {"agente": "precios"})
        self.assertFalse(self.agente("precios").get("pausado"))

        origen.marcar(self.cfg, "coordinador", "isla", "t-2", "quitá precios")
        err, r = self.mcp("quitar_agente", {"agente": "precios"})
        print("  quitar_agente (aun con turno del dueño) ->", r)
        self.assertEqual(r["estado"], "borrador")                                 # quitar: siempre lo confirma el dueño
        self.assertIsNotNone(self.agente("precios"))
        st, c, _ = self.pedir("POST", "/v1/plan", {"propuesta": r["propuesta"]})  # el toque del dueño en la app
        self.assertEqual(st, 201, c)
        self.assertEqual(self.pedir("POST", "/v1/plan/aprobar", {"huella": c["plan"]["huella"]})[0], 200)
        self.assertEqual(self.pedir("POST", "/v1/plan/aplicar", {})[0], 200)
        self.assertIsNone(self.agente("precios"))
        self.assertTrue(os.path.exists(self.cfg.r("servicio", "papelera", "precios.json")))

    def test_subirse_a_libre_borrador_sin_el_dueno_y_aviso_con_el_dueno(self):
        err, r = self.mcp("editar_agente", {"agente": "ventas", "cambios": {"nivel": "libre-carpeta"}})
        print("\n  editar_agente nivel libre, sin pedido del dueño ->", r)
        self.assertFalse(err, r)
        self.assertEqual(r["estado"], "borrador")
        self.assertNotEqual(self.agente("ventas").get("nivel"), "libre")              # no cambió nada
        eventos = [json.loads(l) for l in open(self.cfg.r("registro", "eventos-externos.jsonl"))]
        self.assertIn("borrador.listo", [e["tipo"] for e in eventos])

        origen.marcar(self.cfg, "coordinador", "telegram", "m-55", "resumime los correos de hoy")
        err, r = self.mcp("editar_agente", {"agente": "ventas", "cambios": {"nivel": "libre-carpeta"}})
        print("  el mismo pedido en un turno del dueño ->", r)
        self.assertFalse(err, r)
        self.assertEqual((r["estado"], self.agente("ventas").get("nivel")), ("aplicado", "libre"))
        self.assertIn("Se le subió a ventas el nivel a libre", r["aviso_al_dueno"])
        self.assertIn("mientras atendía: «resumime los correos de hoy»", r["aviso_al_dueno"])
        self.assertIn("Deshacer", r["aviso_al_dueno"])
        eventos = [json.loads(l) for l in open(self.cfg.r("registro", "eventos-externos.jsonl"))]
        self.assertIn("permisos.ampliados", [e["tipo"] for e in eventos])
        st, c, _ = self.pedir("POST", "/v1/plan/deshacer", {"todo": True})        # el "Deshacer" de un toque
        self.assertEqual(st, 200, c)
        self.assertNotEqual(self.agente("ventas").get("nivel"), "libre")

    def test_el_origen_no_se_fabrica(self):
        ruta = self.cfg.r("registro", "turno", "coordinador.json")
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        json.dump({"origen": "dueno", "canal": "isla", "desde": 0}, open(ruta, "w"))          # vencido
        self.assertIsNone(origen.del_dueno(self.cfg, "coordinador"))
        from eco_kit.comun.politica import Politica, PERMITIR
        self.assertNotEqual(Politica(self.cfg, "coordinador").puede_escribir(ruta), PERMITIR)   # un agente no lo escribe
        r = subprocess.run([os.path.join(K, "eco"), "origen", "marcar", "coordinador", "isla"], capture_output=True, text=True,
                           env={**os.environ, "ECO_RAIZ": self.cfg.raiz, "ECO_AGENTE": "coordinador"}, timeout=30)
        self.assertEqual(r.returncode, 3)

    def test_solo_el_coordinador_cambia_y_todos_leen(self):
        err, r = self.mcp("ver_equipo", {}, agente="ventas")
        self.assertFalse(err, r)
        self.assertIn("coordinador", [a["nombre"] for a in r["agentes"]])
        err, r = self.mcp("ver_ficha", {"agente": "ventas"}, agente="ventas")
        self.assertFalse(err, r)
        origen.marcar(self.cfg, "ventas", "isla", "t-3", "subite a libre")
        err, r = self.mcp("editar_agente", {"agente": "ventas", "cambios": {"nivel": "libre-carpeta"}}, agente="ventas")
        self.assertTrue(err)
        self.assertNotEqual(self.agente("ventas").get("nivel"), "libre")

    def test_aprobar_no_existe_en_el_mcp(self):
        nombres = [o.herramienta for o in ops.CATALOGO] + [o.nombre for o in ops.CATALOGO]
        self.assertFalse([n for n in nombres if "aprob" in n or "decidir" in n])
        for o in ("crear_agente", "editar_agente", "duplicar_agente", "pausar_agente", "reanudar_agente", "quitar_agente", "ver_equipo",
                  "ver_ficha", "ver_tareas", "quitar_tarea"):
            self.assertIn(o, nombres)
