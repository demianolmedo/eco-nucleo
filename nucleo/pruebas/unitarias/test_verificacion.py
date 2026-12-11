"""Fase C3: verificación por retorno con la isla (decisión de seguridad del 10-dic-2026).

Criterios de Fable: (1) un pedido con la llave y sin la isla no hace nada y queda anotado; (2) un socket falso con el
mismo nombre se rechaza; (3) un sí reutilizado o con más de 2 minutos no vale; (4) si la solicitud cambió después del sí,
no vale; (5) con el panel detenido, nada se aprueba. (El 6, leer la llave desde un agente abre la tarjeta de los frenos,
es del panel.) Y los de la principal: proponer no cambia config.json ni capacidades-asignadas.json; descartar deja todo
como estaba; un sí verificado aplica exactamente lo que se propuso. Además: Deshacer, el primer plan del asistente, los
cambios juntos en una sola solicitud y el camino del MCP por pedido del dueño."""
import hashlib, json, os
from base import K
from servicio_base import ConServicio
from panel_falso import PanelFalso
from test_capacidades import escribir
from test_capacidades_asignar import isla
from eco_kit.comun import capacidades, config, verificacion
from test_asistente import ConKit


def sha(ruta):
    with open(ruta, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


class Base(ConServicio):
    PANEL = {}

    def setUp(self):
        super().setUp()
        os.rmdir(self.cfg.r("kit"))
        os.symlink(K, self.cfg.r("kit"))
        open(self.cfg.r("AUTORIZACION.md"), "w").write("Autorización de prueba del dueño, con fecha y alcance de la prueba unitaria.\n")
        escribir(self.cfg, isla())
        self.panel = PanelFalso(**self.PANEL).__enter__()
        self.addCleanup(self.panel.__exit__)
        capacidades.escribir_asignadas(config.cargar(self.cfg.raiz))

    def asignadas(self):
        return json.load(open(capacidades.ruta_asignadas(self.cfg)))

    def proponer_dar(self, cap="blender-conector", agente="ventas"):
        st, r, _ = self.pedir("PUT", f"/v1/capacidades/{cap}/agentes", {"agente": agente, "dar": True})
        self.assertEqual(st, 202, r)
        return r["solicitud"]

    def aviso(self, sol):
        return self.pedir("POST", f"/v1/solicitudes/{sol['id']}/aviso", {})[1]

    def log(self):
        try:
            return open(self.cfg.r("registro", "aprobaciones-verificacion.log")).read()
        except OSError:
            return ""


class Criterios(Base):
    def test_1_con_la_llave_y_sin_la_isla_no_hace_nada_y_queda_anotado(self):
        antes_conf, antes_asig = sha(self.cfg.r("config.json")), self.asignadas()
        sol = self.proponer_dar()
        r = self.aviso(sol)                                        # el aviso solo, con la llave, sin el sí de la isla
        self.assertEqual(r["estado"], "esperando")
        self.assertIn("no tiene un sí", r["motivo"])
        self.assertEqual((sha(self.cfg.r("config.json")), self.asignadas()), (antes_conf, antes_asig))
        self.assertIn(f"RECHAZADA {sol['id']}", self.log())
        # aprobar un plan con la llave tampoco aprueba: queda una solicitud y no hay plan.aprobado
        st, c, _ = self.pedir("PUT", "/v1/agentes/ventas/ficha", {"identidad": {"nombre_visible": "Ventas Norte", "tono": "formal"}})
        st, r, _ = self.pedir("POST", "/v1/plan/aprobar", {"huella": c["plan"]["huella"]})
        self.assertEqual((st, r["estado"]), (202, "en_la_isla"))
        self.assertFalse(os.path.exists(self.cfg.r("plan.aprobado")))
        self.assertEqual(self.pedir("POST", "/v1/plan/aplicar", {})[0], 409)
        self.assertEqual(sha(self.cfg.r("config.json")), antes_conf)

    def test_3_un_si_reutilizado_o_vencido_no_vale(self):
        sol = self.proponer_dar()
        self.panel.aprobar(sol)
        self.assertEqual(self.aviso(sol)["estado"], "aplicada")
        n = len(open(self.cfg.r("registro", "capacidades-cambios.jsonl")).readlines())
        self.assertEqual(self.aviso(sol)["estado"], "aplicada")    # un segundo aviso no ejecuta otra vez
        self.assertEqual(len(open(self.cfg.r("registro", "capacidades-cambios.jsonl")).readlines()), n)
        sol2 = self.proponer_dar("calendario-x" if False else "blender-conector", "auditor")
        self.assertEqual(self.aviso(sol2)["estado"], "esperando")  # el sí de la otra no sirve para esta
        self.panel.aprobar(sol2, hace_s=130)
        r = self.aviso(sol2)
        self.assertEqual(r["estado"], "esperando")
        self.assertIn("venció", r["motivo"])
        self.assertNotIn("auditor", self.asignadas()["capacidades"]["blender-conector"])

    def test_4_si_la_solicitud_cambio_despues_del_si_no_vale(self):
        sol = self.proponer_dar()
        self.panel.aprobar(sol, huella="f" * 64)                    # la isla aprobó otra cosa
        r = self.aviso(sol)
        self.assertIn("huella no coincide", r["motivo"])
        self.assertNotIn("ventas", self.asignadas()["capacidades"]["blender-conector"])
        # un plan: se propone otro cambio después del sí (la configuración propuesta cambia): no se aplica
        st, c, _ = self.pedir("PUT", "/v1/agentes/ventas/ficha", {"identidad": {"nombre_visible": "Ventas Norte", "tono": "formal"}})
        st, r, _ = self.pedir("POST", "/v1/plan/aprobar", {"huella": c["plan"]["huella"]})
        plan_sol = r["solicitud"]
        self.panel.aprobar(plan_sol)
        antes = sha(self.cfg.r("config.json"))
        self.pedir("PUT", "/v1/agentes/ventas/ficha", {"identidad": {"nombre_visible": "Otro nombre", "tono": "formal"}})
        r = self.aviso(plan_sol)
        self.assertEqual(r["estado"], "fallo")
        self.assertIn("cambió", r["motivo"])
        self.assertEqual(sha(self.cfg.r("config.json")), antes)

    def test_principal_proponer_no_cambia_nada_descartar_lo_deja_igual_y_el_si_aplica_lo_mismo(self):
        conf, asig = sha(self.cfg.r("config.json")), self.asignadas()
        st, c, _ = self.pedir("PUT", "/v1/agentes/ventas/ficha", {"identidad": {"nombre_visible": "Ventas Norte", "tono": "formal"}, "nivel": "lee-pide"})
        self.assertEqual(st, 202)
        self.proponer_dar()
        self.assertEqual((sha(self.cfg.r("config.json")), self.asignadas()), (conf, asig))     # 1) proponer no cambia nada
        self.assertTrue(os.path.exists(self.cfg.r("config.propuesta.json")))
        st, r, _ = self.pedir("POST", "/v1/plan/aprobar", {"huella": c["plan"]["huella"]})
        sol = r["solicitud"]
        st, r, _ = self.pedir("POST", f"/v1/solicitudes/{sol['id']}/descartar", {})
        self.assertEqual(r["estado"], "descartada")                                            # 2) descartar
        self.assertFalse(os.path.exists(self.cfg.r("config.propuesta.json")))
        self.assertFalse(os.path.exists(self.cfg.r("plan.json")))
        self.assertEqual(sha(self.cfg.r("config.json")), conf)
        self.panel.aprobar(sol)
        self.assertEqual(self.aviso(sol)["estado"], "descartada")                              # ni con un sí después
        # 3) el sí verificado aplica exactamente lo propuesto
        st, c, _ = self.pedir("PUT", "/v1/agentes/ventas/ficha", {"identidad": {"nombre_visible": "Ventas Norte", "tono": "formal"}, "nivel": "lee-pide"})
        propuesto = sha(self.cfg.r("config.propuesta.json"))
        st, r, _ = self.pedir("POST", "/v1/plan/aprobar", {"huella": c["plan"]["huella"]})
        self.panel.aprobar(r["solicitud"])
        r = self.aviso(r["solicitud"])
        self.assertEqual(r["estado"], "aplicada", r)
        self.assertEqual(sha(self.cfg.r("config.json")), propuesto)
        self.assertEqual(json.load(open(self.cfg.r("plan.aprobado")))["via"], "la isla (sí verificado por el socket del panel)")
        v = next(a for a in json.load(open(self.cfg.r("config.json")))["agentes"] if a["nombre"] == "ventas")
        self.assertEqual(v["identidad"]["nombre_visible"], "Ventas Norte")

    def test_varios_cambios_juntos_en_una_sola_solicitud(self):
        st, r, _ = self.pedir("PUT", "/v1/capacidades/asignaciones", {"cambios": [
            {"capacidad": "blender-conector", "agente": "ventas", "dar": True},
            {"capacidad": "blender-conector", "agente": "auditor", "dar": True},
            {"capacidad": "documentos", "agente": "ventas", "dar": False}]})
        self.assertEqual(st, 202, r)
        sol = r["solicitud"]
        self.assertEqual(sol["titulo"], "Confirmar 3 cambios")
        self.assertEqual(len(sol["detalle"]), 3)
        pub = json.load(open(verificacion.ruta_publica(self.cfg)))
        self.assertEqual([x["id"] for x in pub["solicitudes"]], [sol["id"]])                   # lo que ve la isla
        self.assertEqual(len(pub["solicitudes"][0]["datos"]["cambios"]), 3)    # A1: el panel escribe la tarjeta desde los datos
        self.panel.aprobar(sol)
        self.assertEqual(self.aviso(sol)["estado"], "aplicada")
        a = self.asignadas()
        self.assertTrue({"ventas", "auditor"} <= set(a["capacidades"]["blender-conector"]))
        self.assertNotIn("documentos", a["agentes"]["ventas"]["skills"])
        self.assertEqual(json.load(open(verificacion.ruta_publica(self.cfg)))["solicitudes"], [])
        self.assertEqual(self.pedir("PUT", "/v1/capacidades/asignaciones", {"cambios": [{"capacidad": "computadora", "agente": "ventas", "dar": False}]})[0], 422)

    def test_darla_uno_por_uno_a_todos_no_la_pasa_a_todos(self):
        """Decisión del 10-dic: lo que se da a mano no le llega a un agente nuevo sin que se elija "todos"."""
        cfg = config.cargar(self.cfg.raiz)
        otros = [n for n in cfg.nombres() if n != cfg.coordinador]
        st, r, _ = self.pedir("PUT", "/v1/capacidades/asignaciones", {"cambios": [{"capacidad": "blender-conector", "agente": n, "dar": True} for n in otros]})
        self.panel.aprobar(r["solicitud"])
        self.assertEqual(self.aviso(r["solicitud"])["estado"], "aplicada")
        para = capacidades.elegidas(config.cargar(self.cfg.raiz))["blender-conector"]
        self.assertEqual(sorted(para), sorted(cfg.nombres()))                                # la tienen todos...
        self.assertNotEqual(para, "todos")                                                   # ...pero como lista elegida
        st, r, _ = self.pedir("PUT", "/v1/capacidades/asignaciones", {"cambios": [{"capacidad": "blender-conector", "todos": True}]})
        self.panel.aprobar(r["solicitud"])
        self.aviso(r["solicitud"])
        self.assertEqual(capacidades.elegidas(config.cargar(self.cfg.raiz))["blender-conector"], "todos")

    def test_deshacer_tambien_con_el_si_de_la_isla(self):
        antes = sha(self.cfg.r("config.json"))
        st, c, _ = self.pedir("PUT", "/v1/agentes/ventas/ficha", {"identidad": {"nombre_visible": "Ventas Norte", "tono": "formal"}})
        st, r, _ = self.pedir("POST", "/v1/plan/aprobar", {"huella": c["plan"]["huella"]})
        self.panel.aprobar(r["solicitud"])
        self.assertEqual(self.aviso(r["solicitud"])["estado"], "aplicada")
        self.assertNotEqual(sha(self.cfg.r("config.json")), antes)
        st, r, _ = self.pedir("POST", "/v1/plan/deshacer", {"todo": True})
        self.assertEqual((st, r["estado"]), (202, "en_la_isla"))
        self.assertNotEqual(sha(self.cfg.r("config.json")), antes)                           # sin el sí, nada
        self.panel.aprobar(r["solicitud"])
        self.assertEqual(self.aviso(r["solicitud"])["estado"], "aplicada")
        self.assertEqual(sha(self.cfg.r("config.json")), antes)                              # volvió la de antes


class SocketFalso(Base):
    PANEL = {"pid": 1}               # systemd dice que el panel es otro proceso: el que contesta es un impostor

    def test_2_un_socket_falso_con_el_mismo_nombre_se_rechaza(self):
        sol = self.proponer_dar()
        self.panel.aprobar(sol)
        r = self.aviso(sol)
        self.assertIn("del otro lado no está el panel", r["motivo"])
        self.assertNotIn("ventas", self.asignadas()["capacidades"]["blender-conector"])
        self.assertIn("RECHAZADA", self.log())


class PanelDetenido(Base):
    PANEL = {"corriendo": False}

    def test_5_con_el_panel_detenido_nada_se_aprueba(self):
        sol = self.proponer_dar()
        self.panel.aprobar(sol)
        r = self.aviso(sol)
        self.assertIn("no está corriendo", r["motivo"])
        self.assertNotIn("ventas", self.asignadas()["capacidades"]["blender-conector"])


class PidDelPanel(Base):
    def test_systemd_la_unidad_tiene_que_venir_de_la_imagen(self):
        from unittest import mock
        self.panel._pid.stop()
        try:
            def salida(texto):
                return mock.patch("subprocess.run", lambda *a, **k: type("R", (), {"stdout": texto})())
            with salida("MainPID=4242\nFragmentPath=/etc/systemd/user/nexos-panel.service\nDropInPaths=\n"):
                self.assertEqual(verificacion.pid_del_panel(), (4242, None))
            with salida("MainPID=4242\nFragmentPath=/var/tmp/afuera/systemd/user/nexos-panel.service\nDropInPaths=\n"):
                self.assertIsNone(verificacion.pid_del_panel()[0])
            with salida("MainPID=4242\nFragmentPath=/etc/systemd/user/nexos-panel.service\nDropInPaths=/var/tmp/afuera/systemd/user/nexos-panel.service.d/a.conf\n"):
                self.assertIsNone(verificacion.pid_del_panel()[0])
            with salida("MainPID=0\nFragmentPath=/etc/systemd/user/nexos-panel.service\n"):
                self.assertEqual(verificacion.pid_del_panel(), (None, "el panel no está corriendo"))
        finally:
            self.panel._pid.start()


class PrimerPlanDelAsistente(ConKit):
    def test_el_primer_plan_espera_el_si_y_despues_arranca_igual(self):
        with PanelFalso() as panel:
            os.remove(self.cfg.r("config.json")) if os.path.exists(self.cfg.r("config.json")) else None
            ags = [{"nombre": "coordinador", "nombre_visible": "Coordinador", "que_hace": "Reparte el trabajo"}]
            self.pedir("PUT", "/v1/asistente", {"paso": 6, "quien": "yo", "plantilla": "chico", "agentes": ags})
            st, plan, _ = self.pedir("POST", "/v1/asistente/equipo", {})
            self.assertEqual(st, 202, plan)
            self.assertFalse(os.path.exists(self.cfg.r("config.json")))                # proponer no crea el equipo
            st, r, _ = self.pedir("POST", "/v1/plan/aprobar", {"huella": plan["plan"]["huella"]})
            self.assertEqual(st, 202)
            panel.aprobar(r["solicitud"])
            r = self.pedir("POST", f"/v1/solicitudes/{r['solicitud']['id']}/aviso", {})[1]
            self.assertEqual(r["estado"], "aplicada", r)
            self.assertTrue(config.hay_equipo(self.cfg.raiz))
            self.assertTrue(os.path.isfile(self.cfg.r("agentes", "coordinador", "CLAUDE.md")))      # el plan se aplicó
            self.assertEqual(json.load(open(self.cfg.r("registro", "config-del-plan.json")))["anterior"], None)   # Deshacer vuelve al asistente


from test_mcp_equipo import EquipoPorMcp as _Mcp, ROL  # noqa: E402
from eco_kit.comun import origen  # noqa: E402


class McpConVerificacion(ConServicio):
    """El camino interno del MCP (pedido del dueño, decidido el 9-dic) sigue aplicando directo; quitar sigue siendo un
    borrador que el dueño confirma, y ahora con el sí de la isla (la papelera recién con el sí)."""
    mcp, agente, por_api = _Mcp.mcp, _Mcp.agente, _Mcp.por_api

    def setUp(self):
        super().setUp()
        os.rmdir(self.cfg.r("kit"))
        os.symlink(K, self.cfg.r("kit"))
        open(self.cfg.r("AUTORIZACION.md"), "w").write("Autorización de prueba del dueño, con fecha y alcance de la prueba unitaria.\n")
        d = json.load(open(self.cfg.r("config.json")))
        d["agentes"][0]["nivel"] = "libre"
        json.dump(d, open(self.cfg.r("config.json"), "w"), indent=1)
        self.por_api("PUT", "/v1/agentes/ventas/ficha", {"identidad": {"nombre_visible": "Ventas", "tono": "cercano"}})

    def test_pedido_del_dueno_directo_y_quitar_con_el_si_de_la_isla(self):
        with PanelFalso() as panel:
            origen.marcar(self.cfg, "coordinador", "isla", "t-1", "creá un agente de precios")
            err, r = self.mcp("crear_agente", {"ficha": {"nombre": "precios", "rol": ROL, "identidad": {"nombre_visible": "Precios", "tono": "cercano", "presentacion": "Reviso precios."}}})
            self.assertFalse(err, r)
            self.assertEqual(r["estado"], "aplicado")
            self.assertIsNotNone(self.agente("precios"))
            self.assertFalse(os.path.exists(self.cfg.r("config.propuesta.json")))
            err, r = self.mcp("quitar_agente", {"agente": "precios"})
            self.assertEqual(r["estado"], "borrador")
            st, c, _ = self.pedir("POST", "/v1/plan", {"propuesta": r["propuesta"]})
            self.assertEqual(st, 201, c)
            self.assertIsNotNone(self.agente("precios"))                                  # proponer no quita
            self.assertFalse(os.path.exists(self.cfg.r("servicio", "papelera", "precios.json")))
            st, s, _ = self.pedir("POST", "/v1/plan/aprobar", {"huella": c["plan"]["huella"]})
            self.assertEqual(st, 202)
            panel.aprobar(s["solicitud"])
            self.assertEqual(self.pedir("POST", f"/v1/solicitudes/{s['solicitud']['id']}/aviso", {})[1]["estado"], "aplicada")
            self.assertIsNone(self.agente("precios"))
            self.assertTrue(os.path.exists(self.cfg.r("servicio", "papelera", "precios.json")))
