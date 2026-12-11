"""Fase 8: el servidor MCP "eco" por stdio (JSON-RPC 2.0, una línea por mensaje), como lo lanza Codex desde el perfil."""
import copy, json, os, subprocess, unittest
from base import ConRaiz, EJ, K


class ServidorBase(ConRaiz):
    """Ayudantes para hablar con `eco mcp` por stdio (sin pruebas propias: otros archivos los heredan)."""
    def preparar(self, modo="directo", cambiar=None):
        d = copy.deepcopy(EJ)
        d.update(esquema=2, credenciales_en="archivo", mcp_modo=modo, avisos={"canal": "ninguno"})
        d["agentes"][1].update(herramientas=["memoria-empresa", "tareas"], nivel="libre")  # sin "Hablar con otros agentes"
        if cambiar:
            cambiar(d)
        json.dump(d, open(self.cfg.r("config.json"), "w"))
        os.rmdir(self.cfg.r("kit"))
        os.symlink(K, self.cfg.r("kit"))

    def hablar(self, mensajes, agente="ventas"):
        env = {**os.environ, "ECO_AGENTE": agente, "ECO_RAIZ": self.cfg.raiz, "ECO_SIN_NOTIFICACIONES": "1"}
        r = subprocess.run([os.path.join(K, "eco"), "mcp"], input="".join(json.dumps(m) + "\n" for m in mensajes),
                           capture_output=True, text=True, env=env, timeout=60)
        return [json.loads(l) for l in r.stdout.splitlines() if l.strip()]

    def charla(self, *llamadas, agente="ventas"):
        msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                                                                              "clientInfo": {"name": "prueba", "version": "1"}}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"}, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}]
        for i, (nombre, args) in enumerate(llamadas, 3):
            msgs.append({"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": nombre, "arguments": args}})
        return {r["id"]: r for r in self.hablar(msgs, agente)}

class Servidor(ServidorBase):
    def test_initialize_tools_list_y_una_llamada_que_la_politica_niega(self):
        self.preparar()
        r = self.charla(("anotar", {"titulo": "Cliente Acme", "texto": "Paga a 30 días"}),
                        ("decirle_a", {"agente": "coordinador", "mensaje": "hola"}))
        ini = r[1]["result"]
        print("\n  initialize ->", json.dumps({k: ini[k] for k in ("protocolVersion", "serverInfo", "capabilities")}, ensure_ascii=False))
        nombres = [t["name"] for t in r[2]["result"]["tools"]]
        print("  tools/list (directo) ->", nombres)
        self.assertEqual(ini["serverInfo"]["name"], "eco")
        self.assertEqual(len(nombres), 25)
        self.assertEqual(set(nombres), {"buscar_en_el_cerebro", "anotar", "decirle_a", "delegar_tarea", "mis_tareas", "pedir_permiso",
                                        "proponer_agente", "proponer_habilidad", "responder",
                                        "estado", "estado_reemplazar", "handoff", "handoff_guardar",
                                        "ver_equipo", "ver_conexiones", "capacidades", "ver_ficha", "ver_tareas", "crear_agente", "editar_agente", "duplicar_agente",
                                        "pausar_agente", "reanudar_agente", "quitar_agente", "quitar_tarea"})
        self.assertFalse(r[3]["result"]["isError"])
        self.assertTrue(os.path.exists(os.path.join(self.cfg.memoria("ventas"), "cliente-acme.md")))
        negada = r[4]["result"]
        print("  tools/call decirle_a (sin la herramienta a2a) ->", negada["content"][0]["text"][:160], "| isError:", negada["isError"])
        self.assertTrue(negada["isError"])
        self.assertIn("necesita permiso", negada["content"][0]["text"])
        log = open(self.cfg.r("registro", "mcp.log")).read()
        self.assertIn('"op": "equipo.decir", "decision": "pedido"', log)
        self.assertIn('"op": "cerebro.anotar", "decision": "hecho"', log)

    def test_la_identidad_sale_del_lanzamiento(self):
        self.preparar()
        r = self.hablar([{"jsonrpc": "2.0", "id": 1, "method": "tools/list"}], agente="intruso")
        self.assertEqual(r[0]["error"]["code"], -32000)  # no es un agente del equipo: no atiende
        r = self.charla(("anotar", {"titulo": "x", "texto": "y", "agente": "coordinador"}))
        self.assertTrue(r[3]["result"]["isError"])   # no hay argumento para hacerse pasar por otro

    def test_modo_plan_anuncia_dos_herramientas(self):
        self.preparar("plan")
        r = self.charla(("buscar", {"consulta": "anotar"}),
                        ("ejecutar", {"pasos": [{"id": "p1", "op": "cerebro.anotar", "args": {"titulo": "Plan uno", "texto": "z"}},
                                                {"id": "p2", "op": "tareas.mias", "args": {}}]}))
        nombres = [t["name"] for t in r[2]["result"]["tools"]]
        print("\n  tools/list (plan) ->", nombres, "| bytes:", len(json.dumps(r[2]["result"]["tools"])))
        self.assertEqual(nombres, ["buscar", "ejecutar"])
        self.assertIn("cerebro.anotar", r[3]["result"]["content"][0]["text"])
        hecho = json.loads(r[4]["result"]["content"][0]["text"])
        self.assertEqual((hecho["hechos"], hecho["detenido"]), (["p1", "p2"], None))

    def test_errores_de_protocolo(self):
        self.preparar()
        r = self.hablar([{"jsonrpc": "2.0", "id": 7, "method": "no/existe"}, {"jsonrpc": "1.0", "id": 8, "method": "tools/list"}])
        self.assertEqual([x["error"]["code"] for x in r], [-32601, -32600])


if __name__ == "__main__":
    unittest.main()
