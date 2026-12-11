"""NexOS: motores a pedido (Claude Code y Codex se bajan cuando la persona los elige, por la puerta única) y el login sin
terminal (el panel corre el login de su conexión; el núcleo le habla por el socket verificado, con el sí de la isla)."""
import json, os, time
from servicio_base import ConServicio
from panel_falso import PanelFalso
from test_capacidades import entrada, escribir
from test_capacidades_c3 import isla
from eco_kit.comun import capacidades, config, sesion_panel


def con_motores():
    d = isla()
    d["capacidades"] += [entrada("motor-claude", tipo="motor", motor="claude", nombre="Claude Code", nivel="fabricante", de="Anthropic",
                                 estado="disponible", version="2.1.330", descarga_mb=384, disco_mb=390, instalada_por="nexos", se_quita=True),
                         entrada("motor-codex", tipo="motor", motor="codex", nombre="Codex", nivel="fabricante", de="OpenAI", estado="disponible", instalada_por="nexos", se_quita=True)]
    return d


class MotoresAPedido(ConServicio):
    def setUp(self):
        super().setUp()
        escribir(self.cfg, con_motores())
        self.cfg = config.cargar(self.cfg.raiz)
        self.panel = PanelFalso().__enter__()
        self.addCleanup(self.panel.__exit__)

    def confirmar(self, sol):
        self.panel.aprobar(sol)
        return self.pedir("POST", f"/v1/solicitudes/{sol['id']}/aviso", {})[1]

    def conexiones(self, estado="sin-sesion"):
        os.makedirs(self.cfg.r("panel"), exist_ok=True)
        with open(self.cfg.r("panel", "conexiones.json"), "w") as f:
            json.dump({"version": 1, "conexiones": [{"id": "claude-casa", "motor": "claude", "origen": "equipo", "etiqueta": "Claude", "estado": estado}]}, f)

    def test_el_motor_no_es_una_capacidad_de_agente(self):
        ids = [c["id"] for c in self.pedir("GET", "/v1/capacidades?por_pagina=100")[1]["items"]]
        self.assertNotIn("motor-claude", ids)
        self.assertEqual(set(capacidades.motores_isla(self.cfg)), {"claude", "codex"})

    def test_solo_la_persona_lo_pide(self):
        for pide in ("nexo", "ventas"):
            st, r, _ = self.pedir("POST", "/v1/capacidades/solicitudes", {"accion": "instalar", "capacidades": ["motor-claude"], "pide": pide})
            self.assertEqual(st, 422, r)
        self.assertEqual(self.pedir("POST", "/v1/capacidades/solicitudes", {"accion": "prender", "capacidades": ["motor-claude"]})[0], 422)

    def test_el_asistente_baja_el_motor_por_la_puerta(self):
        self.assertEqual(self.pedir("GET", "/v1/motores/claude/instalar")[1]["etapa"], "quieto")
        st, r, _ = self.pedir("POST", "/v1/motores/claude/instalar", {})
        self.assertEqual((st, r["estado"]), (202, "en_la_isla"))
        sol = r["solicitud"]
        self.assertEqual(sol["titulo"], "Instalar Claude Code")
        self.assertIn("Pesa 384 MB para bajar y 390 MB en el disco", sol["detalle"])
        self.assertIn("Lo van a usar: los agentes que piensan con Claude Code", sol["detalle"])
        self.assertEqual(self.pedir("GET", "/v1/motores/claude/instalar")[1].get("en_la_isla"), sol["id"])
        self.confirmar(sol)
        self.ejecucion(sol["id"], {"estado": "instalando", "etapa": "bajando", "avance": 30})
        self.assertEqual(self.pedir("GET", "/v1/motores/claude/instalar")[1]["etapa"], "descargando")
        self.ejecucion(sol["id"], {"estado": "instalando", "etapa": "aplicando"})
        self.assertEqual(self.pedir("GET", "/v1/motores/claude/instalar")[1]["etapa"], "instalando")
        d = con_motores()
        next(c for c in d["capacidades"] if c["id"] == "motor-claude")["estado"] = "prendida"
        escribir(self.cfg, d)
        self.ejecucion(sol["id"], {"estado": "lista", "generacion": 130})
        self.assertEqual(self.pedir("GET", "/v1/motores/claude/instalar")[1]["etapa"], "listo")
        m = next(x for x in self.pedir("GET", "/v1/motores")[1] if x["id"] == "claude")
        self.assertEqual((m["instalado"], m["firma_ok"]), (True, True))

    def ejecucion(self, sid, e):
        r = capacidades.ruta_ejecucion(self.cfg)
        with open(r + ".tmp", "w") as f:
            json.dump({"version": 1, "ejecuciones": [{"id": sid, **e}]}, f)
        os.chmod(r + ".tmp", 0o640)
        os.replace(r + ".tmp", r)
        capacidades.seguir_ordenes(config.cargar(self.cfg.raiz))

    def test_se_quita_si_ningun_agente_piensa_con_el(self):
        d = con_motores()
        for c in d["capacidades"]:
            if c.get("tipo") == "motor":
                c["estado"] = "prendida"
        escribir(self.cfg, d)
        with open(self.cfg.r("panel", "conexiones.json"), "w") as f:      # el panel publica una conexión por motor instalado
            json.dump({"version": 1, "elegida": "claude-casa", "conexiones": [
                {"id": "claude-casa", "motor": "claude", "origen": "equipo", "etiqueta": "Claude", "estado": "lista"},
                {"id": "codex-casa", "motor": "codex", "origen": "equipo", "etiqueta": "Codex", "estado": "sin-sesion"}]}, f)
        st, r, _ = self.pedir("POST", "/v1/capacidades/solicitudes", {"accion": "quitar", "capacidades": ["motor-claude"]})
        self.assertEqual(st, 422, r)                                        # los agentes piensan con Claude
        self.assertIn("lo usan", r["error"])
        st, r, _ = self.pedir("POST", "/v1/capacidades/solicitudes", {"accion": "quitar", "capacidades": ["motor-codex"]})
        self.assertEqual(st, 202, r)                                        # nadie piensa con Codex: se quita (con su conexión)

    def test_cancelar_un_cambio_trabado(self):
        sol = self.pedir("POST", "/v1/motores/claude/instalar", {})[1]["solicitud"]
        self.assertEqual(self.pedir("POST", f"/v1/solicitudes/{sol['id']}/cancelar", {})[0], 422)        # todavía no está en curso
        self.confirmar(sol)
        st, r, _ = self.pedir("POST", f"/v1/solicitudes/{sol['id']}/cancelar", {})
        self.assertEqual(st, 202, r)
        c = r["solicitud"]
        self.assertEqual((c["tipo"], c["titulo"]), ("cancelar", "Cancelar: Instalar Claude Code"))
        with open(self.cfg.r("compartido", "solicitudes.json")) as f:
            self.assertEqual(next(x for x in json.load(f)["solicitudes"] if x["id"] == c["id"])["datos"], {"orden": sol["id"]})
        self.assertEqual(self.confirmar(c)["estado"], "aplicada")           # sin ejecutor: lo para el panel
        self.assertEqual(self.pedir("GET", f"/v1/solicitudes/{sol['id']}")[1]["estado"], "en_curso")

    def test_el_id_que_ve_la_app_y_un_enlace_largo(self):
        self.conexiones()
        sol = self.pedir("POST", "/v1/conexiones/equipo-claude-casa/sesion", {})[1]["solicitud"]     # el id de GET /v1/conexiones
        self.confirmar(sol)
        self.assertEqual(self.pedir("GET", "/v1/conexiones/equipo-claude-casa/sesion")[1]["estado"], "esperando_codigo")
        largo = "https://claude.ai/oauth/authorize?" + "a=b&" * 400
        self.assertEqual(sesion_panel._limpia({"conexion": "x", "estado": "esperando_navegador", "enlace": largo[:2000]}, "x")["enlace"], largo[:2000])
        self.assertNotIn("enlace", sesion_panel._limpia({"conexion": "x", "estado": "esperando_navegador", "enlace": "http://claude.ai/x"}, "x"))

    def test_login_sin_terminal_con_el_si_de_la_isla(self):
        self.conexiones()
        st, r, _ = self.pedir("POST", "/v1/motores/claude/sesion", {})
        self.assertEqual(st, 202, r)                                       # la llave sola no abre un login
        sol = r["solicitud"]
        self.assertEqual((sol["tipo"], sol["titulo"]), ("sesion", "Iniciar sesión en Claude: Claude"))
        self.assertFalse(any(q.get("pregunta") == "sesion_iniciar" for q in self.panel.preguntas))
        self.confirmar(sol)
        e = self.pedir("GET", "/v1/motores/claude/sesion")[1]
        self.assertEqual((e["sesion"], e["esperando"], e["url"]), ("sin-sesion", True, "https://claude.ai/oauth/authorize?code=true&client_id=prueba"))
        e = self.pedir("POST", "/v1/motores/claude/sesion/codigo", {"codigo": "bueno-123456"})[1]
        self.assertEqual((e["sesion"], e["esperando"]), ("suscripcion", False))
        self.assertEqual(self.panel.codigos, ["bueno-123456"])           # el código pasó al panel
        guardado = []
        for base, _, archivos in os.walk(self.cfg.raiz):
            for a in archivos:
                try:
                    with open(os.path.join(base, a), errors="ignore") as f:
                        if "bueno-123456" in f.read():
                            guardado.append(a)
                except OSError:
                    pass
        self.assertEqual(guardado, [])                                     # ni en archivos ni en el registro
        act = [x["resumen"] for x in self.pedir("GET", "/v1/actividad?por_pagina=100")[1]["items"]]
        self.assertIn("Inició sesión en Claude, conexión claude-casa", act)

    def test_la_sesion_vence_y_cancelar_la_cierra(self):
        self.conexiones()
        sol = self.pedir("POST", "/v1/conexiones/claude-casa/sesion", {})[1]["solicitud"]
        self.confirmar(sol)
        self.assertEqual(self.pedir("GET", "/v1/conexiones/claude-casa/sesion")[1]["estado"], "esperando_codigo")
        self.assertEqual(sesion_panel.vencer(self.cfg, time.time() + 601), ["claude-casa"])
        self.assertEqual(self.panel.preguntas[-1]["pregunta"], "sesion_cancelar")
        self.assertEqual(self.pedir("GET", "/v1/conexiones/claude-casa/sesion")[1]["estado"], "cancelada")
        sol = self.pedir("POST", "/v1/conexiones/claude-casa/sesion", {})[1]["solicitud"]
        self.confirmar(sol)
        self.assertEqual(self.pedir("DELETE", "/v1/conexiones/claude-casa/sesion")[1]["estado"], "cancelada")
        self.assertEqual(self.panel.sesiones["claude-casa"], "cancelada")
        self.assertEqual(self.pedir("POST", "/v1/conexiones/no-existe/sesion", {})[0], 404)
