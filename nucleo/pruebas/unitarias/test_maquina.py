"""Lo que Nexo sabe del equipo (conciencia de la máquina, fase 1): la bitácora del vigía en la ficha del coordinador, el
interruptor "Nexo mira el equipo" y "Borrar lo anotado" (los dos con el sí de la isla, verificado) y las novedades del
equipo para Nexo."""
import gzip, json, os, time
from base import K
from servicio_base import ConServicio
from panel_falso import PanelFalso
from test_capacidades import escribir
from test_capacidades_c3 import isla
from eco_kit.comun import config, maquina, relevo


def leer(r):
    with open(r) as f:
        return json.load(f)


def linea(t, tipo, que, **x):
    return json.dumps({"t": t, "tipo": tipo, "que": que, **x}, ensure_ascii=False) + "\n"


class Maquina(ConServicio):
    def setUp(self):
        super().setUp()
        os.rmdir(self.cfg.r("kit"))
        os.symlink(K, self.cfg.r("kit"))
        escribir(self.cfg, isla())
        self.panel = PanelFalso().__enter__()
        self.addCleanup(self.panel.__exit__)
        c = maquina.carpeta(self.cfg)
        os.makedirs(c)
        with open(os.path.join(c, "2026-12-10.jsonl"), "w") as f:
            f.write(linea(1765400000000, "app", "Abriste Firefox"))
            f.write(linea(1765400100000, "error", "Se cerró GIMP", grav="aviso", n=3, hasta=1765400200000))
            f.write("esto no es json\n")
            f.write(linea(1765400300000, "desconocido", "no entra"))
            f.write(linea(10 ** 18, "app", "un tiempo imposible"))
            f.write(linea(1765400400000, "usb", "Conectaste un pendrive\x07", grav="novedad"))
        with gzip.open(os.path.join(c, "2026-12-08.jsonl.gz"), "wt") as f:
            f.write(linea(1765200000000, "instalacion", "Se instaló Inkscape"))
        with open(os.path.join(c, "pendientes.json"), "w") as f:
            json.dump({"version": 1, "abiertos": {"gimp-cierra": {"tipo": "error", "que": "GIMP se cierra solo", "grav": "aviso",
                                                                  "primera": 1765400100000, "ultima": 1765400200000, "veces": 3}}}, f)

    def test_una_muestra_de_verdad_del_vigia_en_milisegundos(self):
        """Como lo escribe el vigía en la laptop (system-111): t, w y hasta en milisegundos epoch, campos propios de
        cada tipo. Si el formato cambia de unidad, esta prueba se rompe."""
        with open(os.path.join(maquina.carpeta(self.cfg), "2026-12-10.jsonl"), "a") as f:
            f.write(json.dumps({"t": 1796918157680, "w": 1796918159012, "tipo": "cierre", "que": "Se cerró Firefox (señal 11)",
                                "grav": "aviso", "app": "firefox", "prog": "firefox", "senal": 11, "pid": 4242, "mem_libre_mb": 812,
                                "lineas": ["segfault at 0"], "origen": "journald", "n": 2, "hasta": 1796918187680}, ensure_ascii=False) + "\n")
        st, r, _ = self.pedir("GET", "/v1/maquina?tema=errores&orden=cuando:desc")
        self.assertEqual(st, 200, r)
        e = r["items"][0]
        self.assertEqual((e["t"], e["hasta"], e["n"], e["que"]), (1796918157, 1796918187, 2, "Se cerró Firefox (señal 11)"))
        self.assertTrue(e["cuando"].startswith("2026-12-10T"), e["cuando"])
        self.assertEqual(self.pedir("GET", "/v1/maquina/ajustes")[1]["pendientes"][0]["primera"], 1765400100)

    def pedir(self, metodo, ruta, cuerpo=None, **k):
        """La bitácora se lee solo con la sesión de la app (A4): las lecturas de /v1/maquina van con la cookie."""
        if metodo == "GET" and ruta.startswith("/v1/maquina"):
            from eco_kit.servicio import web
            self.srv.interfaz = self.cfg.raiz
            k.update(llave=False, cabeceras={"Cookie": f"{web.COOKIE}={self.srv.sesiones.nueva()}"})
        return super().pedir(metodo, ruta, cuerpo, **k)

    def confirmar(self, sol):
        self.panel.aprobar(sol)
        return self.pedir("POST", f"/v1/solicitudes/{sol['id']}/aviso", {})[1]

    def test_la_bitacora_paginada_con_filtros_y_buscador(self):
        st, r, _ = self.pedir("GET", "/v1/maquina")
        self.assertEqual(st, 200, r)
        self.assertEqual([e["que"] for e in r["items"]], ["Conectaste un pendrive ", "Se cerró GIMP", "Abriste Firefox", "Se instaló Inkscape"])
        self.assertEqual(r["items"][1]["n"], 3)
        self.assertEqual(r["conteos"]["tema"], {"usb": 1, "errores": 1, "apps": 1, "instalaciones": 1})
        self.assertEqual(self.pedir("GET", "/v1/maquina?tema=errores")[1]["total"], 1)
        self.assertEqual(self.pedir("GET", "/v1/maquina?dia=2026-12-08")[1]["items"][0]["tipo"], "instalacion")
        self.assertEqual(self.pedir("GET", "/v1/maquina?buscar=gimp")[1]["total"], 1)
        self.assertEqual(self.pedir("GET", "/v1/maquina?dia=ayer")[0], 422)
        a = self.pedir("GET", "/v1/maquina/ajustes")[1]
        self.assertEqual((a["activo"], a["dias"], a["pendientes"][0]["que"]), (True, 2, "GIMP se cierra solo"))

    def test_apagar_solo_con_el_si_de_la_isla(self):
        st, r, _ = self.pedir("PUT", "/v1/maquina/ajustes", {"activo": False})
        self.assertEqual(st, 202, r)
        sol = r["solicitud"]
        self.assertEqual((sol["tipo"], sol["titulo"]), ("vigia", "Nexo deja de mirar el equipo"))
        self.assertFalse(os.path.exists(self.cfg.r("compartido", "vigia-ajustes.json")))     # sin el sí, nada
        pub = leer(self.cfg.r("compartido", "solicitudes.json"))["solicitudes"][0]
        self.assertEqual(pub["datos"], {"activo": False})
        self.assertEqual(self.confirmar(sol)["estado"], "aplicada")
        self.assertEqual(leer(self.cfg.r("compartido", "vigia-ajustes.json")), {"version": 1, "activo": False, "nombres_archivos": True})
        self.assertFalse(self.pedir("GET", "/v1/maquina/ajustes")[1]["activo"])
        self.assertTrue(self.pedir("PUT", "/v1/maquina/ajustes", {"activo": False})[1]["sin_cambios"])

    def test_el_aviso_sin_el_si_no_cambia_nada(self):
        sol = self.pedir("PUT", "/v1/maquina/ajustes", {"activo": False})[1]["solicitud"]
        r = self.pedir("POST", f"/v1/solicitudes/{sol['id']}/aviso", {})[1]                 # la llave sola no alcanza
        self.assertNotEqual(r["estado"], "aplicada")
        self.assertTrue(maquina.activo(self.cfg))

    def test_borrar_todo_o_un_dia(self):
        self.assertEqual(self.pedir("POST", "/v1/maquina/borrar", {"borrar": "2026-01-01"})[0], 422)    # ese día no hay nada
        self.assertEqual(self.pedir("POST", "/v1/maquina/borrar", {"borrar": "ayer"})[0], 422)
        st, r, _ = self.pedir("POST", "/v1/maquina/borrar", {"borrar": "2026-12-08"})
        self.assertEqual(st, 202)
        self.assertFalse(os.path.exists(self.cfg.r("compartido", "vigia-borrar.json")))
        self.confirmar(r["solicitud"])
        sol = self.pedir("POST", "/v1/maquina/borrar", {"borrar": "todo"})[1]["solicitud"]
        self.assertEqual(sol["titulo"], "Borrar lo que Nexo anotó del equipo")
        self.confirmar(sol)
        d = leer(self.cfg.r("compartido", "vigia-borrar.json"))
        self.assertEqual([p["borrar"] for p in d["pedidos"]], ["2026-12-08", "todo"])

    def test_en_la_app_de_escritorio_no(self):
        os.remove(self.cfg.r("panel", "capacidades.json"))
        os.environ.pop("ECO_VERIFICAR_ISLA", None)
        if maquina and not __import__("eco_kit.comun.verificacion", fromlist=["x"]).activa(self.cfg):
            self.assertEqual(self.pedir("PUT", "/v1/maquina/ajustes", {"activo": False})[0], 409)

    def test_las_novedades_de_los_otros_agentes(self):
        cfg = config.cargar(self.cfg.raiz)
        otro = next(n for n in cfg.nombres() if n != cfg.coordinador)
        relevo.anotar_turno(cfg, otro, "claude", "armá el informe de ventas", "listo", canal="app")
        relevo.anotar_turno(cfg, otro, "claude", "mandá el correo", "", canal="app", estado="pide_permiso", id_="p1")
        relevo.anotar_turno(cfg, cfg.coordinador, "claude", "hola", "hola", canal="isla")           # Nexo no se avisa a sí mismo
        relevo.anotar_turno(cfg, otro, "claude", "x", "", canal="app", estado="ahora_no", id_="p2")  # "Ahora no": no es novedad
        nov = leer(self.cfg.r("compartido", "equipo-novedades.json"))["novedades"]
        self.assertEqual([(n["agente"], n["estado"], n["texto"]) for n in nov],
                         [(otro, "termino", "armá el informe de ventas"), (otro, "espera", "mandá el correo")])

    def test_m1_nombres_de_archivos_y_lo_que_va_al_motor(self):
        a = self.pedir("GET", "/v1/maquina/ajustes")[1]
        self.assertEqual((a["nombres_archivos"], a["al_motor"]), (True, None))
        with open(os.path.join(maquina.carpeta(self.cfg), "al-motor.json"), "w") as f:
            json.dump({"version": 1, "motor": "claude", "nube": True, "nombres_archivos": True, "texto": "Le llega: lo que pasó desde tu último turno."}, f)
        self.assertEqual(self.pedir("GET", "/v1/maquina/ajustes")[1]["al_motor"]["texto"], "Le llega: lo que pasó desde tu último turno.")
        self.assertEqual(self.pedir("PUT", "/v1/maquina/ajustes", {"activo": False, "nombres_archivos": False})[0], 422)
        st, r, _ = self.pedir("PUT", "/v1/maquina/ajustes", {"nombres_archivos": False})
        self.assertEqual(st, 202, r)
        self.assertEqual(r["solicitud"]["titulo"], "Nexo deja de ver los nombres de tus archivos")
        self.confirmar(r["solicitud"])
        self.assertEqual(leer(self.cfg.r("compartido", "vigia-ajustes.json")), {"version": 1, "activo": True, "nombres_archivos": False})
