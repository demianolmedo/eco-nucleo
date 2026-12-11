"""NexOS 10g (criterio 40, iniciar sesión sin terminal): cada motor abre su flujo oficial y la app muestra lo que hace falta.
Codex: `codex login --device-auth` en la carpeta de la cuenta, con el enlace y el código de un solo uso (con codex-falso)."""
import os, time
from base import ConRaiz, K
from eco_kit.motores import codex


class LoginCodex(ConRaiz):
    extra = {"pruebas": {"codex_bin": os.path.join(K, "pruebas", "codex-falso")}}

    def tearDown(self):
        codex.cancelar_login(self.cfg, "principal")
        super().tearDown()

    def test_enlace_y_codigo_y_sesion_al_aprobar(self):
        e = codex.MOTOR.iniciar_sesion(self.cfg, "principal")
        print("\n  iniciar ->", e)
        self.assertEqual((e["url"], e["codigo"], e["esperando"], e["sesion"]), ("https://auth.openai.com/codex/device", "FALS-0001X", True, "sin-sesion"))
        pid = codex._logins[(self.cfg.raiz, "principal")]["proc"].pid
        self.assertEqual(codex.MOTOR.iniciar_sesion(self.cfg, "principal")["codigo"], "FALS-0001X")   # no lanza otro
        self.assertEqual(codex._logins[(self.cfg.raiz, "principal")]["proc"].pid, pid)
        d = codex.dir_cuenta(self.cfg, "principal")
        self.assertEqual(oct(os.stat(d).st_mode & 0o777), "0o700")
        open(os.path.join(d, "aprobar-falso"), "w").close()   # la persona aprobó en el navegador
        for _ in range(50):
            e = codex.MOTOR.estado_inicio(self.cfg, "principal")
            if not e["esperando"]:
                break
            time.sleep(0.1)
        self.assertEqual((e["sesion"], e["esperando"], e["error"], e["codigo"]), ("suscripcion", False, False, None))

    def test_el_codigo_no_queda_en_ningun_registro(self):
        codex.MOTOR.iniciar_sesion(self.cfg, "principal")
        for base, _, archs in os.walk(self.cfg.raiz):
            for a in archs:
                with open(os.path.join(base, a), "rb") as f:
                    self.assertNotIn(b"FALS-0001X", f.read(), os.path.join(base, a))


from servicio_base import ConServicio


class PorLaApi(ConServicio):
    extra = {"pruebas": {**ConServicio.extra["pruebas"], "codex_bin": os.path.join(K, "pruebas", "codex-falso")}}

    def tearDown(self):
        codex.cancelar_login(self.cfg, "principal")
        super().tearDown()

    def test_motores_sin_y_con_todos(self):
        c, r, _ = self.pedir("GET", "/v1/motores")
        self.assertEqual((c, sorted(m["id"] for m in r)), (200, ["claude", "codex"]))   # la ventana de hoy no cambia
        self.assertTrue(all("alcance" not in m for m in r))
        c, r, _ = self.pedir("GET", "/v1/motores?todos=1")
        print("\n  /v1/motores?todos=1 ->", [(m["id"], m["alcance"], m["sesion"]) for m in r])
        self.assertEqual({m["id"]: m["alcance"] for m in r}, {"claude": "app", "codex": "app", "antigravity": "generar", "local": "generar"})

    def test_login_de_codex_por_la_api(self):
        c, r, _ = self.pedir("POST", "/v1/motores/codex/sesion", {"cuenta": "principal"})
        self.assertEqual((c, r["codigo"], r["esperando"]), (202, "FALS-0001X", True))
        c, r, _ = self.pedir("GET", "/v1/motores/codex/sesion?cuenta=principal")
        self.assertEqual((c, r["codigo"]), (200, "FALS-0001X"))
        c, r, _ = self.pedir("GET", "/v1/motores/codex/sesion?cuenta=../x")
        self.assertEqual(c, 422)
        c, r, _ = self.pedir("POST", "/v1/motores/codex/sesion", {"cuenta": "Mala Cuenta"})
        self.assertEqual(c, 422)
