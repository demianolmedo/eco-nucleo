"""Auditoría final de Fable antes de compartir la imagen (10-dic-2026): A1 (todas las solicitudes con "datos"), A2 (lo
que Nexo contesta con la bitácora no sale en el buscador común y "Borrar lo anotado" lo quita), A4 (con la llave sola no
se da un permiso, no se deja una tarea corriendo y no se lee la bitácora) y M3 (no se apaga con una orden en curso)."""
import json, os, time
from servicio_base import ConServicio
from panel_falso import PanelFalso
from test_capacidades import escribir
from test_capacidades_c3 import isla
from test_servicio import _pedidos
from eco_kit.comun import buscador, config, maquina, relevo, verificacion
from eco_kit.servicio import web


class Auditoria(ConServicio):
    def setUp(self):
        super().setUp()
        escribir(self.cfg, isla())
        self.cfg = config.cargar(self.cfg.raiz)
        self.panel = PanelFalso().__enter__()
        self.addCleanup(self.panel.__exit__)

    def confirmar(self, sol):
        self.panel.aprobar(sol)
        return self.pedir("POST", f"/v1/solicitudes/{sol['id']}/aviso", {})[1]

    def publicas(self):
        with open(verificacion.ruta_publica(self.cfg)) as f:
            return {s["id"]: s for s in json.load(f)["solicitudes"]}

    def test_a1_todas_las_solicitudes_llevan_datos(self):
        st, r, _ = self.pedir("PUT", "/v1/capacidades/asignaciones", {"cambios": [{"capacidad": "gimp", "agente": "ventas", "dar": False}]})
        self.assertEqual(st, 202, r)
        pub = self.publicas()[r["solicitud"]["id"]]
        self.assertEqual(pub["datos"], {"cambios": [{"capacidad": "gimp", "agente": "ventas", "dar": False, "todos": False}]})
        self.assertEqual(set(verificacion.CON_DATOS), set(verificacion.TIPOS))

    def test_a4_un_permiso_de_un_agente_va_por_la_isla(self):
        _pedidos(self.cfg, 990)
        st, r, _ = self.pedir("POST", "/v1/aprobaciones/P-985", {"decision": "siempre"})
        self.assertEqual(st, 202, r)                                    # la llave sola no lo da
        with open(self.cfg.r("registro", "permisos.json")) as f:
            self.assertEqual(json.load(f)["pedidos"]["P-985"]["estado"], "abierto")
        self.assertEqual(self.publicas()[r["solicitud"]["id"]]["datos"]["decision"], "siempre")
        self.assertEqual(self.confirmar(r["solicitud"])["estado"], "aplicada")
        with open(self.cfg.r("registro", "permisos.json")) as f:
            self.assertNotEqual(json.load(f)["pedidos"]["P-985"]["estado"], "abierto")
        st, r, _ = self.pedir("POST", "/v1/aprobaciones/P-986", {"decision": "no"})    # decir que no es directo
        self.assertEqual((st, r["estado"]), (200, "rechazada"))

    def test_a4_una_tarea_corriendo_va_por_la_isla(self):
        st, r, _ = self.pedir("POST", "/v1/tareas", {"agente": "ventas", "cron": "0 9 * * 1", "texto": "armar el informe semanal"})
        self.assertEqual(st, 202, r)
        self.assertEqual(self.pedir("GET", "/v1/tareas")[1]["total"], 0)
        self.confirmar(r["solicitud"])
        t = self.pedir("GET", "/v1/tareas")[1]["items"][0]
        self.assertEqual(self.pedir("POST", f"/v1/tareas/{t['id']}", {"accion": "parar"})[0], 200)       # parar: directo
        st, r, _ = self.pedir("POST", f"/v1/tareas/{t['id']}", {"accion": "reanudar"})
        self.assertEqual(st, 202)
        self.assertEqual(self.pedir("POST", "/v1/tareas", {"agente": "ventas", "cron": "no es cron", "texto": "x"})[0], 422)

    def test_a4_la_bitacora_solo_con_la_sesion_de_la_app(self):
        self.assertEqual(self.pedir("GET", "/v1/maquina")[0], 403)
        self.assertEqual(self.pedir("GET", "/v1/maquina/ajustes")[0], 403)
        self.srv.interfaz = self.cfg.raiz
        t = self.srv.sesiones.nueva()
        st, r, _ = self.pedir("GET", "/v1/maquina", llave=False, cabeceras={"Cookie": f"{web.COOKIE}={t}"})
        self.assertEqual(st, 200, r)

    def test_a2_lo_contestado_con_la_bitacora(self):
        coord = self.cfg.coordinador
        relevo.anotar_turno(self.cfg, coord, "claude", "[máquina] Ahora: disco al 91 %.\n[equipo] Ventas terminó \"x\".\n¿qué pasó ayer?",
                            "Bajaste prueba-vigia-7731.txt a Descargas.", canal="isla", maquina=True)
        t = relevo.turnos(self.cfg, coord)[-1]
        self.assertEqual((t["pedido"], t.get("maquina")), ("¿qué pasó ayer?", True))     # los renglones de contexto no se guardan
        self.assertFalse(os.path.exists(os.path.join(self.cfg.r("conversaciones"), coord)))
        res = buscador.buscar(self.cfg, "prueba-vigia-7731", timeout_sem=0.01)
        self.assertEqual({r[1] for r in res}, {"maquina"})                               # Nexo lo tiene
        area = next(n for n in self.cfg.nombres() if self.cfg.agente(n)["rol"] not in ("coordinador", "auditor"))
        self.assertEqual(buscador.buscar(self.cfg, "prueba-vigia-7731", buscador.fuentes_de(self.cfg, area), timeout_sem=0.01), [])
        self.assertEqual(maquina.borrar_contestado(self.cfg, "todo"), 1)
        self.assertEqual(relevo.turnos(self.cfg, coord)[-1]["respuesta"], maquina.BORRADO)
        hallado = []
        for base, _, archivos in os.walk(self.cfg.raiz):
            for a in archivos:
                if a.endswith((".md", ".jsonl")):
                    with open(os.path.join(base, a), errors="ignore") as f:
                        if "prueba-vigia-7731" in f.read():
                            hallado.append(os.path.relpath(os.path.join(base, a), self.cfg.raiz))
        self.assertEqual(hallado, [])

    def test_m3_no_se_apaga_con_una_solicitud_viva(self):
        self.assertFalse(self.srv._solicitudes_vivas())
        st, r, _ = self.pedir("POST", "/v1/capacidades/solicitudes", {"accion": "instalar", "capacidades": ["blender-app"]})
        self.assertTrue(self.srv._solicitudes_vivas())                                   # esperando el sí
        self.confirmar(r["solicitud"])
        self.assertTrue(self.srv._solicitudes_vivas())                                   # orden en curso

    def test_antigravity_solo_si_el_panel_lo_trae(self):
        """La imagen pública no trae Antigravity (decisión del dueño): en NexOS el núcleo no lo ofrece si el panel no lo trae."""
        ids = [m["id"] for m in self.pedir("GET", "/v1/motores?todos=1")[1]]
        self.assertNotIn("antigravity", ids)
        self.assertIn("local", ids)

    def test_antigravity_no_se_genera_en_nexos_sin_el_panel(self):
        from base import K
        from eco_kit.motores import base as motores
        res = motores.generar_todos(self.cfg, self.cfg.coordinador, kit=K)
        self.assertNotIn("antigravity", res)
        self.assertIn("claude", res)
        self.assertFalse(motores.ofrecido(self.cfg, "antigravity"))
        self.assertTrue(motores.ofrecido(self.cfg, "local"))
        from eco_kit.motores import antigravity
        with self.assertRaises(motores.MotorNoDisponible):
            antigravity.GENERADOR.generar(self.cfg, self.cfg.coordinador)
