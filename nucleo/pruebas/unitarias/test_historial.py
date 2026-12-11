"""Historial de conversaciones (sección Conversaciones de la app): todo pedido, de todos los agentes y canales, con su
estado; un pedido que cambió de estado es una sola fila con su historia. Paginado, con buscador y filtros."""
from servicio_base import ConServicio
from eco_kit.comun import relevo, historial


class Historial(ConServicio):
    def setUp(self):
        super().setUp()
        relevo.anotar_turno(self.cfg, "coordinador", "claude", "armá el informe semanal", "Listo, lo dejé en Documentos", canal="isla", id_="p-1", cuando=1000)
        relevo.anotar_turno(self.cfg, "coordinador", "directo", "abrí la calculadora", "", canal="isla", estado="fallo", id_="p-2", error="no está instalada", cuando=1100)
        relevo.anotar_turno(self.cfg, "ventas", "claude", "mandá el presupuesto a Juan", "", canal="telegram", estado="pide_permiso", id_="t-9", cuando=1200)
        relevo.anotar_turno(self.cfg, "ventas", "claude", "mandá el presupuesto a Juan", "Enviado", canal="telegram", id_="t-9", cuando=1300)
        relevo.anotar_turno(self.cfg, "ventas", "codex", "un turno viejo", "sin canal", cuando=900)

    def test_una_fila_por_pedido_con_su_historia(self):
        filas = historial.conversaciones(self.cfg)
        self.assertEqual([f["id"] for f in filas], ["ventas-1", "coordinador-2", "coordinador-1", "ventas-3"])
        v = filas[0]
        self.assertEqual((v["estado"], v["canal"], v["respuesta"]), ("hecho", "telegram", "Enviado"))
        self.assertEqual([h["estado"] for h in v["historia"]], ["pide_permiso", "hecho"])
        self.assertEqual(filas[-1]["canal"], "otro")                       # un turno viejo, sin canal
        self.assertEqual(historial.una(self.cfg, "coordinador-2")["error"], "no está instalada")

    def test_api_paginada_con_filtros_y_detalle(self):
        st, r, _ = self.pedir("GET", "/v1/conversaciones?por_pagina=10")
        self.assertEqual((st, r["total"]), (200, 4))
        self.assertNotIn("respuesta", r["items"][0])                        # la lista va liviana
        self.assertEqual(r["conteos"]["canal"], {"telegram": 1, "isla": 2, "otro": 1})
        st, r, _ = self.pedir("GET", "/v1/conversaciones?agente=coordinador&estado=fallo")
        self.assertEqual([x["id"] for x in r["items"]], ["coordinador-2"])
        st, r, _ = self.pedir("GET", "/v1/conversaciones?buscar=PRESUPUESTO")
        self.assertEqual([x["id"] for x in r["items"]], ["ventas-1"])
        st, r, _ = self.pedir("GET", "/v1/conversaciones/ventas-1")
        self.assertEqual((st, r["pedido"], len(r["historia"])), (200, "mandá el presupuesto a Juan", 2))
        self.assertEqual(self.pedir("GET", "/v1/conversaciones/nadie-1")[0], 404)


class IrA(ConServicio):
    """El "Ver" de la isla con la app abierta: panel/app-ir-a.json -> evento app.ir_a (solo rutas conocidas y recientes)."""
    def test_la_app_va_a_la_seccion(self):
        import json, os, time
        vistos = []
        self.srv.bus.publicar = lambda tipo, datos: vistos.append((tipo, datos))
        os.makedirs(self.cfg.r("panel"), exist_ok=True)
        def pedir(ruta):
            with open(self.cfg.r("panel", "app-ir-a.json"), "w") as f:
                json.dump({"version": 1, "ruta": ruta, "pedido": "2026-12-10T15:00:00Z"}, f)
            os.chmod(self.cfg.r("panel", "app-ir-a.json"), 0o640)
            st = os.stat(self.cfg.r("panel", "app-ir-a.json"))
            os.utime(self.cfg.r("panel", "app-ir-a.json"), ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000))
        fin = time.time() + 6
        pedir("/nexo/equipo")
        while time.time() < fin and not vistos:
            time.sleep(0.2)
        self.assertIn(("app.ir_a", {"ruta": "/nexo/equipo"}), vistos)
        vistos.clear()
        vistos.clear()
        pedir("/conversaciones/ventas-12")                       # una conversación puntual
        fin = time.time() + 6
        while time.time() < fin and not vistos:
            time.sleep(0.2)
        self.assertIn(("app.ir_a", {"ruta": "/conversaciones/ventas-12"}), vistos)
        vistos.clear()
        for mala in ("/conversaciones?cv_agente=ventas&id=ventas-12", "/conversaciones/ventas-x", "/conversaciones/Ventas-1"):
            self.assertIsNone(self.srv.RUTA_IR_A.match(mala), mala)
        pedir("/../afuera")                                     # una ruta que no conoce: nada
        time.sleep(2.5)
        self.assertEqual([v for v in vistos if v[0] == "app.ir_a"], [])
