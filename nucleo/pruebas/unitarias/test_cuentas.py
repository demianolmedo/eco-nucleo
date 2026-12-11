"""Fase 8b: cuentas (comun/cuentas.py) y E19: cada clave en su entrada del llavero, nada se copia entre cuentas, ninguna clave
en la configuración, en registros, en errores ni en argumentos de procesos; quitar una cuenta borra su entrada. Llavero aparte."""
import copy, json, os, subprocess, sys, tempfile, threading, time, unittest
from unittest import mock
from base import ConRaiz, EJ, K
from eco_kit.comun import config, cuentas, cupo, cambio_cuenta
from eco_kit.mac import credenciales, llavero, sesion, despiertos
from eco_kit.servicio import rutas


@unittest.skipUnless(sys.platform == "darwin", "llavero de macOS")
class E19(ConRaiz):
    def setUp(self):
        super().setUp()
        self.kc = os.path.join(tempfile.mkdtemp(), "prueba.keychain-db")
        subprocess.run(["/usr/bin/security", "create-keychain", "-p", "prueba-no-secreta", self.kc], check=True, capture_output=True)
        d = copy.deepcopy(EJ)
        d.update(esquema=2, credenciales_en="llavero", avisos={"canal": "ninguno"}, pruebas={"llavero": self.kc},
                 cuentas=[{"id": "clave-a", "tipo": "clave-anthropic", "etiqueta": "Clave A"},
                          {"id": "clave-b", "tipo": "clave-anthropic", "etiqueta": "Clave B"}])
        d["agentes"][1].update(respaldo=[{"cuenta": "clave-a", "modelo": "haiku"}, {"cuenta": "clave-b", "modelo": "haiku"}])
        self.assertEqual(config.validar(d), [])
        json.dump(d, open(self.cfg.r("config.json"), "w"))
        self.cfg = config.Cfg(d, self.cfg.raiz)
        self.llaves = {c: "-".join(("sk", "prueba", c, os.urandom(10).hex())) for c in ("clave-a", "clave-b")}  # armadas al correr

    def tearDown(self):
        subprocess.run(["/usr/bin/security", "delete-keychain", self.kc], capture_output=True)
        super().tearDown()

    def test_e19_tres_cambios_sin_rastro_y_quitar_borra_la_entrada(self):
        vistos, parar = [], threading.Event()

        def mirar():
            while not parar.is_set():
                vistos.append(subprocess.run(["ps", "-axww", "-o", "command="], capture_output=True, text=True).stdout)
        t = threading.Thread(target=mirar)
        t.start()
        try:
            for c, v in self.llaves.items():
                credenciales.guardar_de_cuenta(self.cfg, c, v)
            usadas = []
            with mock.patch.object(sesion, "abierta", lambda cfg, n: True), mock.patch.object(sesion, "estado", lambda cfg, n: "libre"), \
                    mock.patch.object(despiertos, "dormir", lambda *a, **k: (True, "dormido")), \
                    mock.patch.object(despiertos, "despertar", lambda cfg, n, espera_s=None: (usadas.append(credenciales.leer_modelo(cfg, n)), (True, "ok"))[1]):
                ahora = time.time()
                for i, (agotar, ahora) in enumerate((("clave-a", ahora), (None, ahora + cupo.REINTENTO_S + 5), ("clave-a", ahora + cupo.REINTENTO_S + 10))):
                    if agotar:
                        cupo.marcar_agotada(self.cfg, agotar, ahora=ahora)
                    r = cambio_cuenta.revisar(self.cfg, "ventas", ahora, lambda x: None)
                    print(f"\n  cambio {i + 1}: {r['accion']} -> activa {cuentas.activa(self.cfg, 'ventas')[0]}" if i == 0 else
                          f"  cambio {i + 1}: {r['accion']} -> activa {cuentas.activa(self.cfg, 'ventas')[0]}")
                    self.assertTrue(r["hecho"])
            self.assertEqual([u == self.llaves["clave-b"] for u in usadas], [True, False, True])  # cada vez, la llave de su cuenta
        finally:
            parar.set()
            t.join()
        for c, v in self.llaves.items():
            g = subprocess.run(["grep", "-rlF", v, self.cfg.raiz], capture_output=True, text=True)
            print(f"  grep -rl <llave de {c}> en la raíz (registros incluidos): {len(g.stdout.split())} archivos; en ps: "
                  f"{sum(v in x for x in vistos)} de {len(vistos)} muestras")
            self.assertEqual(g.stdout, "")
            self.assertFalse(any(v in x for x in vistos))
        self.assertNotIn("sk-", open(self.cfg.r("config.json")).read())
        # quitar clave-b: el plan la saca de la configuración y del respaldo; el latido borra su entrada del llavero
        d = rutas._transformar(self.cfg, copy.deepcopy(self.cfg.d), {"tipo": "cuenta-quitar", "agente": None, "cambios": {"id": "clave-b"}})
        self.assertEqual([r["cuenta"] for r in d["agentes"][1]["respaldo"]], ["clave-a"])
        cuentas.marcar_para_borrar(self.cfg, "clave-b")
        antes = llavero.leer(self.cfg, "cuenta-clave-b", "modelo") == self.llaves["clave-b"]
        self.assertEqual(cuentas.limpiar_quitadas(self.cfg), [])                   # todavía está en la configuración: espera
        self.cfg = config.Cfg(d, self.cfg.raiz)
        self.assertEqual(cuentas.limpiar_quitadas(self.cfg), ["clave-b"])
        despues = llavero.leer(self.cfg, "cuenta-clave-b", "modelo")
        r = subprocess.run(["/usr/bin/security", "find-generic-password", "-a", "cuenta-clave-b.modelo", "-s", llavero.servicio(self.cfg), self.kc],
                           capture_output=True, text=True)
        print(f"  quitar clave-b: entrada antes={antes}; después: security find-generic-password -> código {r.returncode} "
              f"({r.stderr.strip()[:80]}); clave-a sigue: {llavero.leer(self.cfg, 'cuenta-clave-a', 'modelo') == self.llaves['clave-a']}")
        self.assertTrue(antes)
        self.assertEqual((despues, r.returncode), ("", llavero.NO_EXISTE))
        self.assertEqual(llavero.leer(self.cfg, "cuenta-clave-a", "modelo"), self.llaves["clave-a"])


class Quitar(ConRaiz):
    def test_la_unica_cuenta_de_un_agente_no_se_quita(self):
        d = copy.deepcopy(EJ)
        d.update(esquema=2, cuentas=[{"id": "sola", "tipo": "plan-claude", "etiqueta": "S"}])
        d["agentes"][1].update(respaldo=[{"cuenta": "sola", "modelo": "sonnet"}])
        cfg = config.Cfg(d, self.cfg.raiz)
        from eco_kit.comun.salida import ErrorUso
        with self.assertRaises(ErrorUso) as cm:
            rutas._transformar(cfg, copy.deepcopy(d), {"tipo": "cuenta-quitar", "agente": None, "cambios": {"id": "sola"}})
        self.assertIn("única cuenta de ventas", str(cm.exception))


if __name__ == "__main__":
    unittest.main()


from servicio_base import ConServicio


class Api(ConServicio):
    extra = {**ConServicio.extra, "esquema": 2, "credenciales_en": "archivo", "avisos": {"canal": "ninguno"}}

    def test_rutas_de_cuentas_y_cupo(self):
        from test_cupo import con_cuentas, linea_estado
        d = json.load(open(self.cfg.r("config.json")))
        con_cuentas(d)
        d["pruebas"] = self.cfg.d.get("pruebas")
        os.rmdir(self.cfg.r("kit"))
        os.symlink(K, self.cfg.r("kit"))
        open(self.cfg.r("AUTORIZACION.md"), "w").write("Autorización de prueba del dueño para cambiar cuentas en una raíz temporal.\n")
        json.dump(d, open(self.cfg.r("config.json"), "w"))
        self.cfg = config.Cfg(d, self.cfg.raiz)
        linea_estado(self.cfg, "plan-a", cinco=64, semana=20, renueva5=int(time.time()) + 3600, renueva7=int(time.time()) + 86400)
        st, c, _ = self.pedir("GET", "/v1/cuentas")
        a = next(x for x in c if x["id"] == "plan-a")
        print(f"\n  GET /v1/cuentas -> plan-a: {json.dumps({k: a[k] for k in ('papel', 'suscripcion', 'cupo', 'agentes')}, ensure_ascii=False)[:260]}")
        self.assertEqual((st, a["cupo"]["pct"], a["agentes"]), (200, 64.0, ["ventas"]))
        st, c, _ = self.pedir("GET", "/v1/cuentas/chatgpt-a/cupo")
        print(f"  GET /v1/cuentas/chatgpt-a/cupo -> {st} {c}")
        self.assertEqual((st, c["medido"], c["pct"], c["umbral"]), (200, False, None, 90))
        st, c, _ = self.pedir("GET", "/v1/agentes/ventas/cuenta")
        print(f"  GET /v1/agentes/ventas/cuenta -> {st} {c}")
        self.assertEqual((st, c["cuenta"], c["principal"], c["sin_cupo"]), (200, "plan-a", True, False))
        st, c, _ = self.pedir("PUT", "/v1/cupo", {"umbral": 85})
        self.assertEqual(st, 202, c)
        self.assertEqual(config.cargar(self.cfg.raiz).d["cupo"], {"umbral": 85})
        self.assertEqual(self.pedir("PUT", "/v1/cupo", {"umbral": 40})[0], 422)
        st, c, _ = self.pedir("PUT", "/v1/cupo", {"automatico": False})
        self.assertEqual(st, 202, c)
        self.assertEqual(config.cargar(self.cfg.raiz).d["cupo"], {"umbral": 85, "automatico": False})
        self.assertEqual(self.pedir("PUT", "/v1/cupo", {})[0], 422)
        st, c, _ = self.pedir("PUT", "/v1/cuentas/plan-b", {"etiqueta": "Pro de Ana", "principal": True})
        nueva = config.cargar(self.cfg.raiz)
        print(f"  PUT /v1/cuentas/plan-b {{etiqueta, principal}} -> {st}; cuentas: {[(x['id'], x['etiqueta']) for x in nueva.cuentas][:2]}; "
              f"orden de ventas: {[r['cuenta'] for r in nueva.agente('ventas')['respaldo']]}")
        self.assertEqual(st, 202, c)
        self.assertEqual((nueva.cuentas[0]["id"], nueva.cuentas[0]["etiqueta"]), ("plan-b", "Pro de Ana"))
        self.assertEqual([r["cuenta"] for r in nueva.agente("ventas")["respaldo"]], ["plan-b", "plan-a"])
        self.assertEqual(self.pedir("PUT", "/v1/cuentas/no-existe", {"etiqueta": "x"})[0], 404)
        self.assertEqual(self.pedir("PUT", "/v1/cuentas/plan-b", {})[0], 422)
        st, c, _ = self.pedir("DELETE", "/v1/cuentas/plan-a")
        self.assertEqual(st, 202, c)
        nueva = config.cargar(self.cfg.raiz)
        self.assertEqual([r["cuenta"] for r in nueva.agente("ventas")["respaldo"]], ["plan-b"])
        self.assertIn("plan-a", json.load(open(self.cfg.r("registro", "cuentas", "por-borrar.json"))))
