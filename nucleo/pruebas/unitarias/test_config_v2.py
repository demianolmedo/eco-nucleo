"""Fase 3: configuración versión 2 (PLAN 2.5, 2.6 y 2.8), lectura compatible de la versión 1 y rutas opcionales (7e)."""
import copy, os, pwd, sys, tempfile, unittest
from base import EJ, ConRaiz
from eco_kit.comun import config, aislamiento
from eco_kit.comun.politica import Politica, PERMITIR, PROHIBIR, PEDIR


def v2(f=None):
    d = copy.deepcopy(EJ)
    d["esquema"] = 2
    if f:
        f(d)
    return d


class Version2(unittest.TestCase):
    def test_v1_se_sigue_leyendo_con_los_valores_de_antes(self):
        self.assertEqual(config.validar(EJ), [])
        c = config.Cfg(EJ, "/tmp/x")
        a = c.agente("ventas")
        self.assertEqual((a["nivel"], a["canal_via"], a["siempre_despierto"], a["motor"], a["herramientas"]), ("libre", "oficial", True, None, []))
        self.assertEqual(c.despiertos_max, 3)
        self.assertEqual(a["identidad"]["nombre_visible"], "Ventas")

    def test_v2_valida_y_tiene_sus_valores(self):
        d = v2(lambda d: d["agentes"][1].update(identidad={"nombre_visible": "Ventas Norte", "tono": "Cercano", "presentacion": "Hola", "foto": "foto.png"},
                                                herramientas=["internet", "a2a"], nivel="lee", canal_via="puente", motor="claude"))
        self.assertEqual(config.validar(d), [])
        c = config.Cfg(d, "/tmp/x")
        self.assertEqual((c.despiertos_max, c.agente("coordinador")["siempre_despierto"], c.agente("ventas")["siempre_despierto"]), (4, True, False))
        self.assertEqual(c.agente("auditor")["nivel"], "pide")

    def test_codex_tiene_adaptador_desde_la_fase_8(self):
        from eco_kit.motores import base, codex
        d = v2(lambda d: d["agentes"][1].update(motor="codex"))
        self.assertEqual(config.validar(d), [])
        self.assertIs(base.de(config.Cfg(d, "/tmp/x"), "ventas"), codex.MOTOR)
        with self.assertRaises(base.MotorNoDisponible):
            base.modulo("otro")

    def test_casos_invalidos_nuevos(self):
        casos = [
            (lambda d: d["agentes"][1].update(motor="gpt"), "motor desconocido"),
            (lambda d: d["agentes"][1].update(nivel="todo"), "nivel debe ser lee, pide o libre"),
            (lambda d: d["agentes"][1].update(canal_via="otro"), "canal_via debe ser oficial o puente"),
            (lambda d: d["agentes"][1].update(identidad={"nombre_visible": "x", "clave": "y"}), "identidad es un objeto"),
            (lambda d: d["agentes"][1].update(identidad={"foto": "/etc/passwd"}), "identidad.foto"),
            (lambda d: d["agentes"][1].update(herramientas=["no-existe"]), "no está en el catálogo"),
            (lambda d: d["agentes"][1].update(respaldo=[{"cuenta": "nadie", "modelo": "opus"}]), "no está en cuentas"),
            (lambda d: d.update(cuentas=[{"id": "a", "tipo": "plan-claude", "etiqueta": "x", "token": "sk"}]), "nunca la credencial"),
            (lambda d: d.update(cuentas=[{"id": "a", "tipo": "chatgpt", "motor": "claude"}]), "es del motor codex"),
            (lambda d: d.update(despiertos_max=0), "despiertos_max"),
            (lambda d: [d.update(despiertos_max=1), d["agentes"][1].update(siempre_despierto=True)], "siempre despiertos"),
            (lambda d: d["agentes"][1].update(reglas=["a" * 300]), "reglas es una lista"),
        ]
        for f, texto in casos:
            errores = config.validar(v2(f))
            self.assertTrue(any(texto in e for e in errores), (texto, errores))

    def test_sin_tope_de_agentes_20_validan(self):
        def f(d):
            for i in range(17):
                d["agentes"].append({"nombre": f"area{i}", "rol": "area", "funcion": "x", "canal": "ninguno"})
        d = v2(f)
        self.assertEqual(config.validar(d), [])
        self.assertEqual(len(config.Cfg(d, "/tmp/x").agentes), 20)
        self.assertFalse(hasattr(config, "MAX_AGENTES"))

    def test_cuentas_y_respaldo(self):
        d = v2(lambda d: [d.update(cuentas=[{"id": "principal", "tipo": "plan-claude", "etiqueta": "Mi plan"}]),
                          d["agentes"][1].update(respaldo=[{"cuenta": "principal", "modelo": "sonnet"}])])
        self.assertEqual(config.validar(d), [])

    def test_telemetria_apagada_choca_con_el_canal(self):
        """Pendiente 1.2.x: apagar el tráfico no esencial deja sin canal a los agentes con Telegram."""
        d = v2(lambda d: d.update(claude_entorno={"DISABLE_TELEMETRY": "1"}))
        self.assertTrue(any("DISABLE_TELEMETRY apaga" in e for e in config.validar(d)))
        def sin_canal(d):
            for a in d["agentes"]:
                a["canal"] = "ninguno"
            d["personas"] = []
            d["avisos"] = {"canal": "ninguno"}
            d["claude_entorno"] = {"DISABLE_TELEMETRY": "1"}
        self.assertEqual(config.validar(v2(sin_canal)), [])

    def test_raiz_por_defecto_v2_es_por_usuario(self):
        c = config.Cfg(v2(), None)
        u = pwd.getpwuid(os.getuid()).pw_name
        if sys.platform.startswith("linux"):  # pedido 1 de NexOS: XDG (linux/rutas.py)
            from eco_kit.linux import rutas
            self.assertEqual(c.raiz, os.path.join(rutas.carpeta_usuario(), "ejemplo"))
        else:
            self.assertEqual(c.raiz, f"/Users/Shared/AgentesNexo-{u}/ejemplo")


class RutasOpcionales(ConRaiz):
    """7e: ESTUDIO y TRABAJOS salieron de politica.py (eran /Library/Otra-Empresa/estudio y /opt/otra-empresa/estudio-trabajos)."""

    def test_sin_configurar_no_permite_nada_sobre_las_rutas_fijas_de_antes(self):
        v = Politica(self.cfg, "ventas")
        for ruta in ("/Library/Otra-Empresa/estudio/bin/estudio-x", "/opt/otra-empresa/estudio-trabajos/a.txt"):
            self.assertNotEqual(v.evaluar("Read", {"file_path": ruta})[0], PERMITIR, ruta)
            self.assertNotEqual(v.evaluar("Write", {"file_path": ruta})[0], PERMITIR, ruta)
        self.assertNotEqual(v.evaluar("Bash", {"command": "python3 /opt/otra-empresa/estudio-trabajos/x.py"})[0], PERMITIR)

    def test_configuradas_permiten_lo_mismo_que_antes_y_solo_ahi(self):
        d = copy.deepcopy(EJ)
        d["rutas"] = {"estudio": "estudio", "trabajos": "trabajos"}
        self.assertEqual(config.validar(d), [])
        cfg = config.Cfg(d, self.cfg.raiz)
        for x in ("estudio/bin", "trabajos/.claves"):
            os.makedirs(cfg.r(*x.split("/")))
        open(cfg.r("estudio", "bin", "estudio-cortar"), "w").close()
        v = Politica(cfg, "ventas")
        self.assertEqual(v.evaluar("Read", {"file_path": cfg.r("estudio", "LEEME.md")})[0], PERMITIR)
        self.assertEqual(v.evaluar("Write", {"file_path": cfg.r("trabajos", "salida.mp4")})[0], PERMITIR)
        self.assertEqual(v.evaluar("Read", {"file_path": cfg.r("trabajos", ".claves", "k")})[0], PROHIBIR)
        self.assertEqual(v.evaluar("Bash", {"command": "estudio-cortar x"})[0], PERMITIR)
        self.assertEqual(v.evaluar("Bash", {"command": ". " + cfg.r("estudio", "entorno.sh")})[0], PERMITIR)
        # las rutas de antes siguen sin nada
        self.assertNotEqual(v.evaluar("Write", {"file_path": "/opt/otra-empresa/estudio-trabajos/a.txt"})[0], PERMITIR)


if __name__ == "__main__":
    unittest.main()
