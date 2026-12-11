"""Fase 9: Exportar e importar equipo (comun/paquete_equipo.py). Sin credenciales nunca; la memoria solo si se marca; al
importar, todo se valida y entra como propuesta con su plan."""
import copy, io, json, os, shutil, tarfile, tempfile, unittest
from base import ConRaiz, EJ, K
from servicio_base import ConServicio
from eco_kit.comun import config, paquete_equipo as pe
from eco_kit.mac import credenciales

LLAVE = "-".join(("sk", "ant", "api03", "PRUEBA" + "x" * 30))   # armada por partes: no es una llave


class Exportar(ConRaiz):
    def setUp(self):
        super().setUp()
        d = copy.deepcopy(EJ)
        d.update(esquema=2, credenciales_en="archivo")
        json.dump(d, open(self.cfg.r("config.json"), "w"))
        self.cfg = config.Cfg(d, self.cfg.raiz)
        credenciales._escribir(self.cfg.llave_modelo("ventas"), LLAVE)          # la llave existe en la raíz
        os.makedirs(self.cfg.memoria("ventas"), exist_ok=True)
        open(os.path.join(self.cfg.memoria("ventas"), "cliente-acme.md"), "w").write("Acme paga a 30 días.\n")
        self.salida = tempfile.mkdtemp(prefix="ecoexp-")

    def tearDown(self):
        shutil.rmtree(self.salida, ignore_errors=True)
        super().tearDown()

    def bytes_del_paquete(self, ruta):
        todo = open(ruta, "rb").read()
        with tarfile.open(ruta) as tf:
            todo += b"".join(tf.extractfile(m).read() for m in tf if m.isfile())
        return todo

    def test_exportar_sin_llaves_con_huella_y_memoria_solo_si_se_marca(self):
        r = pe.exportar(self.cfg, self.salida)
        r2 = pe.exportar(self.cfg, os.path.join(self.salida, "con"), memoria=True)
        for x in (r, r2):
            n = self.bytes_del_paquete(x["ruta"]).count(LLAVE.encode())
            print(f"\n  {os.path.basename(x['ruta'])} (memoria={x['memoria']}, {x['archivos']} archivos, huella {x['huella'][:16]}…): "
                  f"la llave de prueba aparece {n} veces")
            self.assertEqual(n, 0)
            self.assertEqual(oct(os.stat(x["ruta"]).st_mode & 0o777), "0o600")
        p, p2 = pe.leer(r["ruta"]), pe.leer(r2["ruta"])
        self.assertEqual(p["memoria"], {})
        self.assertIn("agentes/ventas/cliente-acme.md", p2["memoria"])
        self.assertNotIn("raiz", p["config"])
        self.assertNotIn("pruebas", p["config"])
        self.assertEqual(p["huella"], r["huella"])

    def test_memoria_con_una_llave_no_se_exporta(self):
        open(os.path.join(self.cfg.memoria("ventas"), "pegado.md"), "w").write(f"me pasaron esto: {LLAVE}\n")
        with self.assertRaises(pe.PaqueteInvalido) as cm:
            pe.exportar(self.cfg, self.salida, memoria=True)
        print(f"\n  memoria con una llave pegada -> {cm.exception}")
        self.assertNotIn(LLAVE, str(cm.exception))
        self.assertEqual(os.listdir(self.salida), [])
        pe.exportar(self.cfg, self.salida)                                     # sin memoria, sí

    def test_paquetes_hostiles_se_rechazan(self):
        r = pe.exportar(self.cfg, self.salida)

        def armar(nombre, cambiar):
            with tarfile.open(r["ruta"]) as tf:
                miembros = [(m, tf.extractfile(m).read()) for m in tf]
            ruta = os.path.join(self.salida, nombre + pe.EXT)
            with tarfile.open(ruta, "w:gz") as tf:
                for m, b in cambiar(miembros):
                    m.size = len(b)
                    tf.addfile(m, io.BytesIO(b))
            return ruta

        casos = {
            "alterado": lambda ms: [(m, b.replace(b'"agentes": [', b'"agentes": [{"nombre": "intruso", "rol": "area", "funcion": "x", '
                                                               b'"nivel": "libre", "admin": true}, ', 1) if m.name == "config.json" else b) for m, b in ms],
            "ruta-afuera": lambda ms: ms + [(tarfile.TarInfo("../../fuera.md"), b"x")],
            "con-llave": lambda ms: ms + [(tarfile.TarInfo("memoria/agentes/ventas/x.md"), LLAVE.encode())],
        }
        enlace = tarfile.TarInfo("memoria/agentes/ventas/enlace.md")
        enlace.type, enlace.linkname = tarfile.SYMTYPE, "/etc/passwd"
        casos["enlace"] = lambda ms: ms + [(enlace, b"")]
        print()
        for nombre, cambiar in casos.items():
            with self.assertRaises(pe.PaqueteInvalido) as cm:
                pe.leer(armar(nombre, cambiar))
            print(f"  paquete {nombre}: rechazado ({cm.exception})")


class Importar(ConServicio):
    extra = {**ConServicio.extra, "esquema": 2, "credenciales_en": "archivo", "avisos": {"canal": "ninguno"}}

    def test_importar_en_otra_raiz_muestra_el_plan_y_pide_aprobacion(self):
        os.rmdir(self.cfg.r("kit"))
        os.symlink(K, self.cfg.r("kit"))
        open(self.cfg.r("AUTORIZACION.md"), "w").write("Autorización de prueba del dueño para importar un equipo en una raíz temporal.\n")
        # el paquete sale de OTRO equipo: con un agente más, en "libre"
        otro = copy.deepcopy(self.cfg.d)
        otro["agentes"].append({"nombre": "cobranzas", "rol": "area", "funcion": "Cobra las facturas vencidas", "canal": "ninguno",
                                "nivel": "libre", "herramientas": ["tareas"]})
        tmp = tempfile.mkdtemp(prefix="ecoimp-")
        try:
            cfg_otro = config.Cfg({**otro, "raiz": os.path.join(tmp, "otra")}, os.path.join(tmp, "otra"))
            os.makedirs(cfg_otro.r("registro"))
            r = pe.exportar(cfg_otro, tmp)
            antes = open(self.cfg.r("config.json")).read()
            st, c, _ = self.pedir("POST", "/v1/equipo/importar", {"ruta": r["ruta"]})
            print(f"\n  POST /v1/equipo/importar -> {st}; huella {c.get('huella', '')[:16]}…; propuesta {c.get('propuesta')}; "
                  f"acciones del plan: {len(c['plan']['acciones'])}")
            print("  permisos que muestra:", [(x["agente"], x["nivel"]) for x in c["permisos"]])
            self.assertEqual(st, 202, c)
            self.assertEqual(c["huella"], r["huella"])
            self.assertIn(("cobranzas", "libre"), [(x["agente"], x["nivel"]) for x in c["permisos"]])
            self.assertTrue(any("cobranzas" in a["que"] for a in c["plan"]["acciones"]))
            self.assertTrue(c["plan"].get("huella"))
            print(f"  ¿cambió algo antes de aprobar? el equipo sigue con {len(json.loads(antes)['agentes'])} agentes (el plan espera la aprobación)")
            self.assertEqual(self.pedir("POST", "/v1/equipo/importar", {"ruta": "/etc/passwd"})[0], 422)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
