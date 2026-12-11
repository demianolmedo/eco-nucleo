"""Fase 9: lo que la app le entrega al núcleo. desde_app (el paquete firmado que trae cada versión de la app) y E5 (el
catálogo de herramientas y las skills de fábrica con su suma: un catálogo alterado se rechaza al arrancar). Las tres pruebas
de paquetes (firma alterada, rota, buena) por este camino las corre la e2e (prueba_punta_a_punta.py, --desde-app)."""
import json, os, shutil, subprocess, tarfile, tempfile, unittest, unittest.mock
from base import ConRaiz, K
from eco_kit.instalador import actualizar


class DesdeApp(ConRaiz):
    def paquete(self, carpeta, version):
        os.makedirs(carpeta, exist_ok=True)
        ruta = os.path.join(carpeta, f"kit-ecosistema-{version}.tar.gz")
        with tarfile.open(ruta, "w:gz"):
            pass
        open(ruta + ".sig", "w").write("firma")
        return ruta

    def test_entrega_solo_la_mas_nueva_no_rechazada_y_mayor_que_la_instalada(self):
        rec = tempfile.mkdtemp(prefix="ecoapp-")
        os.rmdir(self.cfg.r("kit"))
        os.symlink(K, self.cfg.r("kit"))
        try:
            inst = actualizar.instalada(self.cfg)
            mayor = ".".join(str(int(x) + (1 if i == 2 else 0)) for i, x in enumerate(inst.split(".")))
            self.paquete(rec, inst)                       # la misma: no
            self.paquete(rec, "0.0.1")                    # más vieja: no
            self.assertIsNone(actualizar.desde_app(self.cfg, rec))
            self.paquete(rec, mayor)
            v = actualizar.desde_app(self.cfg, rec)
            print(f"\n  instalada {inst}; la app trae {inst}, 0.0.1 y {mayor} -> entrega {v}")
            self.assertEqual(v, mayor)
            self.assertTrue(os.path.exists(self.cfg.r("entrada", f"kit-ecosistema-{mayor}.tar.gz.sig")))
            self.assertEqual(actualizar.desde_app(self.cfg, rec), mayor)   # idempotente: no la copia dos veces
            e = actualizar._leer(self.cfg)
            e.setdefault("rechazadas", []).append(mayor)
            actualizar._guardar(self.cfg, e)
            self.assertIsNone(actualizar.desde_app(self.cfg, rec))         # una rechazada no vuelve
        finally:
            shutil.rmtree(rec, ignore_errors=True)


class Catalogo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="ecoe5-")
        self.kit = os.path.join(self.tmp, "kit")
        shutil.copytree(K, self.kit, ignore=shutil.ignore_patterns("__pycache__", "pruebas", ".git*"),
                        ignore_dangling_symlinks=True)  # en Linux bin/eco-anfitrion apunta a un binario que no se compiló ahí

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_e5_catalogo_alterado_rechazado_al_arrancar(self):
        n = actualizar.sumar_catalogo(self.kit)
        self.assertEqual(actualizar.verificar_catalogo(self.kit), "")
        cat = os.path.join(self.kit, "herramientas", "catalogo.json")
        d = json.load(open(cat))
        json.dump(d + [{"id": "colada", "nombre": "Herramienta colada"}] if isinstance(d, list) else {**d, "colada": {"nombre": "x"}}, open(cat, "w"))
        motivo = actualizar.verificar_catalogo(self.kit)
        print(f"\n  {len(n)} archivos con suma; catálogo alterado -> {motivo!r}")
        self.assertIn("catalogo.json no coincide", motivo)
        # al arrancar: `eco servicio correr` en una raíz cuyo kit/ tiene el catálogo alterado no arranca
        raiz = os.path.join(self.tmp, "equipo")
        os.makedirs(raiz)
        os.symlink(self.kit, os.path.join(raiz, "kit"))
        env = {**os.environ, "ECO_RAIZ": raiz}
        env.pop("ECO_AGENTE", None)
        subprocess.run([os.path.join(K, "eco"), "servicio", "iniciar", "--llave-stdin"], input="a" * 64, capture_output=True, text=True, env=env, timeout=30)
        r = subprocess.run([os.path.join(K, "eco"), "servicio", "correr"], capture_output=True, text=True, env=env, timeout=30)
        print(f"  eco servicio correr -> código {r.returncode}: {(r.stdout + r.stderr).strip()[-160:]}")
        self.assertEqual(r.returncode, 3)
        self.assertFalse(os.path.exists(os.path.join(raiz, "servicio.json")))
        # una skill de fábrica de más también
        actualizar.sumar_catalogo(self.kit)
        os.makedirs(os.path.join(self.kit, "plantillas", "skills", "colada"))
        open(os.path.join(self.kit, "plantillas", "skills", "colada", "SKILL.md"), "w").write("# skill colada\n")
        self.assertIn("de más o de menos", actualizar.verificar_catalogo(self.kit))


class Desinstalar(ConRaiz):
    def test_desde_app_conserva_la_carpeta_y_pide_la_llave(self):
        from eco_kit.servicio import llave_dueno
        from eco_kit.instalador import desinstalar
        llave = "d" * 64
        llave_dueno.guardar_huella(self.cfg, llave_dueno.huella_de(llave))
        os.makedirs(self.cfg.memoria("ventas"), exist_ok=True)
        open(os.path.join(self.cfg.memoria("ventas"), "acme.md"), "w").write("Acme paga a 30 días.\n")
        os.rmdir(self.cfg.r("kit"))
        os.symlink(K, self.cfg.r("kit"))
        antes = sorted(os.listdir(self.cfg.raiz))
        env = {**os.environ, "ECO_RAIZ": self.cfg.raiz}
        env.pop("ECO_AGENTE", None)
        r = subprocess.run([os.path.join(K, "eco"), "desinstalar", "--desde-app"], input="otra" * 16, capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(r.returncode, 3)                                  # sin la llave del dueño: no
        with unittest.mock.patch.object(desinstalar.launchd, "descargar"), unittest.mock.patch.object(desinstalar.launchd, "sistema", return_value=False):
            raiz = desinstalar.desde_app(self.cfg, borrar_credenciales=False, eco=lambda *a: None)
        despues = sorted(os.listdir(self.cfg.raiz))
        print(f"\n  desinstalar desde la app: carpeta {raiz} sigue: {os.path.isdir(raiz)}; memoria intacta: "
              f"{open(os.path.join(self.cfg.memoria('ventas'), 'acme.md')).read().strip()!r}; llave del dueño olvidada: "
              f"{not os.path.exists(self.cfg.r('servicio', 'llave.huella'))}")
        self.assertEqual(raiz, self.cfg.raiz)
        print(f"  antes {antes} -> después {despues}")
        self.assertTrue(set(antes) <= set(despues))                        # nada de lo que había se fue (suma VOLVER-ATRAS.md)
        self.assertFalse(os.path.exists(self.cfg.r("servicio", "llave.huella")))
        self.assertIn("App desinstalada", open(self.cfg.r("VOLVER-ATRAS.md")).read())


if __name__ == "__main__":
    unittest.main()
