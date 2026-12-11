"""NexOS, pedido 4: `estado` y `handoff` como herramientas del MCP "eco" (antes solo eran órdenes de `eco`).
Se prueban por stdio, como las lanza el motor, en los dos modos (directo y plan, el corto del modelo local)."""
import json, os, unittest
from test_mcp import ServidorBase as Servidor

HANDOFF_BIEN = """---
name: handoff_latest
description: "Prueba del MCP"
---

## Hecho
- Cotización a Acme enviada.

## Pendiente
- Llamar a Acme el lunes.

## Falla
- Nada.

## Decisiones
- Precio fijo.

## Conversación en curso
- Ninguna.

## Archivos
- Ninguno.
"""


def texto(r):
    return json.loads(r["result"]["content"][0]["text"])


def coord_libre(d):
    d["agentes"][0]["nivel"] = "libre"


class EstadoYHandoff(Servidor):
    def test_aparecen_en_tools_list(self):
        self.preparar()
        nombres = [t["name"] for t in self.charla()[2]["result"]["tools"]]
        print("\n  tools/list (directo) ->", [n for n in nombres if n.startswith(("estado", "handoff"))])
        for n in ("estado", "estado_reemplazar", "handoff", "handoff_guardar"):
            self.assertIn(n, nombres)

    def test_aparecen_en_el_modo_corto(self):
        self.preparar("plan")
        r = self.charla(("buscar", {"consulta": "estado"}), ("buscar", {"consulta": "handoff"}))
        ejecutar = [t for t in r[2]["result"]["tools"] if t["name"] == "ejecutar"][0]
        ops = ejecutar["inputSchema"]["properties"]["pasos"]["items"]["properties"]["op"]["enum"]
        print("  modo corto, ops ->", [o for o in ops if o.startswith(("estado", "handoff"))])
        for o in ("estado.leer", "estado.reemplazar", "handoff.leer", "handoff.guardar"):
            self.assertIn(o, ops)
            self.assertIn(o.split(".")[0], ejecutar["description"])
        self.assertIn("estado.leer", r[3]["result"]["content"][0]["text"])
        self.assertIn("handoff.guardar", r[4]["result"]["content"][0]["text"])

    def test_estado_leer_reemplazar_y_publicar(self):
        self.preparar(cambiar=coord_libre)
        r = self.charla(("estado_reemplazar", {"asunto": "Cobros con tarjeta", "nivel": "rojo", "texto": "Cobros con tarjeta caídos desde las 9"}),
                        ("estado_reemplazar", {"asunto": "cobros con TARJETA", "nivel": "amarillo", "texto": "Cobros con tarjeta lentos"}),
                        ("estado", {}), agente="coordinador")
        self.assertEqual(texto(r[3])["accion"], "agregada")
        self.assertEqual(texto(r[4])["accion"], "reemplazada")     # sin tildes ni mayúsculas: la misma línea
        asuntos = texto(r[5])["asuntos"]
        print("\n  estado ->", asuntos)
        self.assertEqual([a["nivel"] for a in asuntos if "tarjeta" in a["texto"]], ["amarillo"])   # una sola línea, no dos
        indice = open(os.path.join(self.cfg.memoria("ventas"), "MEMORY.md")).read()
        self.assertIn("[amarillo] Cobros con tarjeta lentos", indice)                              # publicado al índice

    def test_estado_ambiguo_y_credencial(self):
        self.preparar(cambiar=coord_libre)
        r = self.charla(("estado_reemplazar", {"asunto": "Servidor A", "nivel": "verde", "texto": "Servidor A bien"}),
                        ("estado_reemplazar", {"asunto": "Servidor AB", "nivel": "verde", "texto": "Servidor AB bien"}),
                        ("estado_reemplazar", {"asunto": "Servidor", "nivel": "rojo", "texto": "Servidor caído"}),
                        ("estado_reemplazar", {"asunto": "Clave", "nivel": "rojo", "texto": "sk-ant-api03-" + "a" * 40}),
                        agente="coordinador")
        self.assertTrue(r[5]["result"]["isError"])
        self.assertIn("coincide con 2", r[5]["result"]["content"][0]["text"])
        self.assertTrue(r[6]["result"]["isError"])
        self.assertNotIn("sk-ant", open(self.cfg.r("cerebro", "estado_vigente.md")).read())

    def test_el_coordinador_con_nivel_pide_tiene_que_pedir(self):
        self.preparar()
        r = self.charla(("estado_reemplazar", {"asunto": "Algo", "nivel": "rojo", "texto": "Algo roto"}), agente="coordinador")
        self.assertTrue(r[3]["result"]["isError"])
        self.assertIn("necesita permiso", r[3]["result"]["content"][0]["text"])

    def test_quien_solo_lee_no_puede_reemplazar(self):
        self.preparar(cambiar=lambda d: d["agentes"][1].update(nivel="lee"))
        nombres = [t["name"] for t in self.charla()[2]["result"]["tools"]]
        self.assertEqual(len(nombres), 25)  # el modo directo anuncia el catálogo entero; la política decide en cada llamada
        r = self.charla(("estado_reemplazar", {"asunto": "Algo", "nivel": "rojo", "texto": "Algo roto"}))
        print("\n  estado_reemplazar con nivel lee ->", r[3]["result"]["content"][0]["text"][:120])
        self.assertTrue(r[3]["result"]["isError"])

    def test_handoff_guardar_y_leer(self):
        self.preparar()
        r = self.charla(("handoff_guardar", {"texto": HANDOFF_BIEN}), ("handoff", {}))
        self.assertFalse(r[3]["result"]["isError"], r[3])
        leido = texto(r[4])
        self.assertEqual((leido["agente"], leido["existe"], leido["problemas"]), ("ventas", True, []))
        self.assertIn("Llamar a Acme", leido["texto"])
        self.assertEqual(open(os.path.join(self.cfg.memoria("ventas"), "handoff_latest.md")).read(), HANDOFF_BIEN)

    def test_handoff_mal_formado_no_se_guarda(self):
        self.preparar()
        antes = open(os.path.join(self.cfg.memoria("ventas"), "handoff_latest.md")).read()
        r = self.charla(("handoff_guardar", {"texto": "## Hecho\n- algo\n" + "relleno " * 10}),
                        ("handoff_guardar", {"texto": HANDOFF_BIEN.replace("Precio fijo.", "token sk-ant-api03-" + "b" * 40)}))
        print("\n  handoff sin secciones ->", r[3]["result"]["content"][0]["text"][:160])
        self.assertTrue(r[3]["result"]["isError"])
        self.assertIn("falta la sección", r[3]["result"]["content"][0]["text"])
        self.assertTrue(r[4]["result"]["isError"])
        self.assertEqual(open(os.path.join(self.cfg.memoria("ventas"), "handoff_latest.md")).read(), antes)

    def test_handoff_de_otro_solo_el_coordinador(self):
        self.preparar()
        r = self.charla(("handoff", {"agente": "coordinador"}))
        self.assertTrue(r[3]["result"]["isError"])
        r = self.charla(("handoff", {"agente": "ventas"}), agente="coordinador")
        print("\n  coordinador lee el handoff de ventas ->", r[3]["result"]["content"][0]["text"][:100])
        self.assertFalse(r[3]["result"]["isError"])
        self.assertEqual(texto(r[3])["agente"], "ventas")


if __name__ == "__main__":
    unittest.main()
