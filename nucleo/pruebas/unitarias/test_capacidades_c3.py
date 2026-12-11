"""Fase C3: instalar, quitar, prender y apagar desde Agentes (spec 4d, criterios 43-45 y 49-51, y lo acordado con el panel).
Una sola puerta: la solicitud con "datos" (lo que firma la huella); con el sí verificado, la orden para el panel; el
avance del panel pasa a la solicitud; al terminar, el registro y a quién se le da; a los 60 s sin empezar, "no_empezo"."""
import hashlib, json, os, time
from base import K
from servicio_base import ConServicio
from panel_falso import PanelFalso
from test_capacidades import entrada, escribir
from eco_kit.comun import capacidades, config, verificacion


def isla():
    return {"version": 1, "capacidades": [
        entrada("blender-app", tipo="app", nombre="Blender", nivel="fabricante", programa="blender", estado="disponible", version="5.2",
                descarga_mb=300, disco_mb=1200),
        entrada("blender", nombre="Blender (skill)", programa="blender", estado="disponible", version="1.0", descarga_mb=1, disco_mb=2),
        entrada("blender-conector", tipo="conector", nombre="Blender (conector)", nivel="fabricante", programa="blender", estado="disponible",
                version="1.0", accede={"casa": "nada", "red": "local", "escribe_en": ["Documentos"]}, herramientas=[{"nombre": "ejecutar", "que": "corre código en Blender"}]),
        entrada("gimp", tipo="app", nombre="GIMP", nivel="revisado", instalada_por="nexos", aprobo="dueño", desde="2026-12-10T10:00:00Z", se_quita=True,
                version="2.10", version_nueva="3.0"),
        entrada("firefox", tipo="app", nombre="Firefox", nivel="sistema", instalada_por="sistema"),
        entrada("computadora", tipo="conector", nombre="Esta computadora", fija=True),
        entrada("calendario", tipo="conector", nombre="Calendario", nivel="fabricante", instalada_por="nexos", estado="apagada"),
        entrada("paquete-inkscape", tipo="app", nombre="Inkscape", nivel="sin_revisar", estado="disponible", version="1.4", descarga_mb=80, disco_mb=300),
    ]}


def canon(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


class C3(ConServicio):
    def setUp(self):
        super().setUp()
        os.rmdir(self.cfg.r("kit"))
        os.symlink(K, self.cfg.r("kit"))
        escribir(self.cfg, isla())
        self.panel = PanelFalso().__enter__()
        self.addCleanup(self.panel.__exit__)

    def pedir_sol(self, cuerpo):
        return self.pedir("POST", "/v1/capacidades/solicitudes", cuerpo)

    def confirmar(self, sol):
        self.panel.aprobar(sol)
        return self.pedir("POST", f"/v1/solicitudes/{sol['id']}/aviso", {})[1]

    def ejecucion(self, *ej):
        os.makedirs(self.cfg.r("panel"), exist_ok=True)
        r = capacidades.ruta_ejecucion(self.cfg)
        with open(r + ".tmp", "w") as f:
            json.dump({"version": 1, "ejecuciones": list(ej)}, f)
        os.chmod(r + ".tmp", 0o640)
        os.replace(r + ".tmp", r)
        capacidades.seguir_ordenes(config.cargar(self.cfg.raiz))

    def sol(self, sid):
        return self.pedir("GET", f"/v1/solicitudes/{sid}")[1]

    def test_instalar_un_programa_entero_de_punta_a_punta(self):
        st, r, _ = self.pedir_sol({"accion": "instalar", "capacidades": ["blender-conector", "blender-app", "blender"], "programa": "blender"})
        self.assertEqual(st, 202, r)
        sol = r["solicitud"]
        self.assertEqual(sol["titulo"], "Instalar Blender")
        self.assertFalse(any("Pesa" in l for l in sol["detalle"]))            # el conector no está medido: sin peso
        self.assertIn("Lo van a usar: la app y la skill, todos; el conector, solo Nexo", sol["detalle"])
        pub = json.load(open(verificacion.ruta_publica(self.cfg)))["solicitudes"][0]
        datos = pub["datos"]
        self.assertEqual(datos, {"accion": "instalar", "capacidades": ["blender", "blender-app", "blender-conector"], "programa": "blender",
                                 "versiones": {"blender": "1.0", "blender-app": "5.2", "blender-conector": "1.0"}, "para": None, "pide": "dueño"})
        self.assertEqual(pub["huella"], hashlib.sha256(canon({"tipo": "instalar", "datos": datos})).hexdigest())   # el panel la recalcula
        self.assertFalse(os.path.exists(capacidades.ruta_ordenes(self.cfg)))     # sin el sí, ninguna orden
        r = self.confirmar(sol)
        self.assertEqual(r["estado"], "en_curso")
        orden = json.load(open(capacidades.ruta_ordenes(self.cfg)))["ordenes"][0]
        self.assertEqual((orden["id"], orden["huella"], orden["programa"]), (sol["id"], sol["huella"], "blender"))
        self.ejecucion({"id": sol["id"], "estado": "en_cola"})
        self.assertEqual(self.sol(sol["id"])["ejecucion"], {"estado": "en_cola"})
        self.ejecucion({"id": sol["id"], "estado": "instalando", "etapa": "bajando", "avance": 42})
        self.assertEqual(self.sol(sol["id"])["ejecucion"]["avance"], 42)
        self.ejecucion({"id": sol["id"], "estado": "instalando", "etapa": "armando", "avance": 80})
        self.assertNotIn("avance", self.sol(sol["id"])["ejecucion"])            # avance solo bajando (nada inventado)
        self.ejecucion({"id": sol["id"], "estado": "lista", "generacion": 97, "terminada": "2026-12-10T15:00:00Z"})
        s = self.sol(sol["id"])
        self.assertEqual((s["estado"], s["ejecucion"]["generacion"]), ("aplicada", 97))
        reg = capacidades.leer_registro(self.cfg)["capacidades"]["blender-conector"]
        self.assertEqual((reg["puerta"], reg["pide"], reg["solicitud"], reg["aprobo"]), ("agentes", "dueño", sol["id"], "dueño (isla, verificado)"))

    def test_lo_van_a_usar_elegido_en_agentes_y_lo_que_pide_un_agente(self):
        st, r, _ = self.pedir_sol({"accion": "instalar", "capacidades": ["blender-conector"], "para": ["ventas"]})
        sol = r["solicitud"]
        self.assertIn("Lo van a usar: Ventas", sol["detalle"])
        self.confirmar(sol)
        self.ejecucion({"id": sol["id"], "estado": "lista", "generacion": 98})
        self.assertEqual(capacidades.elegidas(config.cargar(self.cfg.raiz))["blender-conector"], ["ventas"])
        # I4: lo pide un agente: el conector nace para Nexo y para él, y la tarjeta lo dice
        st, r, _ = self.pedir_sol({"accion": "instalar", "capacidades": ["blender-app"], "pide": "ventas", "motivo": "para los renders"})
        self.assertIn("Lo pide Ventas: para los renders", r["solicitud"]["detalle"])
        self.assertEqual(self.pedir_sol({"accion": "instalar", "capacidades": ["paquete-inkscape"], "pide": "ventas"})[0], 422)   # sin revisar
        st, r, _ = self.pedir_sol({"accion": "instalar", "capacidades": ["paquete-inkscape"]})                 # la persona sí puede
        self.assertEqual(st, 202)
        self.assertIn("Pesa 80 MB para bajar y 300 MB en el disco", r["solicitud"]["detalle"])

    def test_quitar_y_lo_que_no_se_puede(self):
        nope = lambda c: self.pedir_sol(c)[0]
        self.assertEqual(nope({"accion": "quitar", "capacidades": ["firefox"]}), 422)          # viene con el sistema
        self.assertEqual(nope({"accion": "quitar", "capacidades": ["computadora"]}), 422)      # fija
        self.assertEqual(nope({"accion": "quitar", "capacidades": ["blender-app"]}), 422)      # no está instalada
        self.assertEqual(nope({"accion": "quitar", "capacidades": ["gimp"], "programa": "blender"}), 422)
        self.assertEqual(nope({"accion": "instalar", "capacidades": ["gimp"]}), 422)           # ya está
        self.assertEqual(nope({"accion": "prender", "capacidades": ["gimp"]}), 422)            # ya está prendida
        self.assertEqual(nope({"accion": "apagar", "capacidades": ["computadora"]}), 422)
        self.assertEqual(nope({"accion": "instalar", "capacidades": ["no-existe"]}), 404)
        capacidades.guardar_elegidas(config.cargar(self.cfg.raiz), {"gimp": ["ventas"]})
        st, r, _ = self.pedir_sol({"accion": "quitar", "capacidades": ["gimp"]})
        self.assertEqual(st, 202)
        self.assertIn("GIMP la usan: Ventas", r["solicitud"]["detalle"])
        self.confirmar(r["solicitud"])
        d = isla()                                   # el panel reescribe capacidades.json ANTES de decir "lista"
        d["capacidades"] = [c for c in d["capacidades"] if c["id"] != "gimp"]
        escribir(self.cfg, d)
        self.ejecucion({"id": r["solicitud"]["id"], "estado": "lista", "generacion": 99})
        self.assertNotIn("gimp", capacidades.elegidas(config.cargar(self.cfg.raiz)))             # se olvida la asignación
        self.assertTrue(capacidades.leer_registro(self.cfg)["capacidades"]["gimp"]["quitada"])
        st, r, _ = self.pedir_sol({"accion": "prender", "capacidades": ["calendario"]})
        self.assertEqual((st, r["solicitud"]["titulo"]), (202, "Prender Calendario"))

    def test_fallo_y_no_empezo(self):
        st, r, _ = self.pedir_sol({"accion": "instalar", "capacidades": ["blender-app"]})
        self.confirmar(r["solicitud"])
        self.ejecucion({"id": r["solicitud"]["id"], "estado": "fallo", "error": "la orden no coincide con lo que se confirmó"})
        s = self.sol(r["solicitud"]["id"])
        self.assertEqual((s["estado"], s["motivo"]), ("fallo", "la orden no coincide con lo que se confirmó"))
        st, r, _ = self.pedir_sol({"accion": "instalar", "capacidades": ["blender"]})
        self.confirmar(r["solicitud"])
        capacidades.seguir_ordenes(config.cargar(self.cfg.raiz), ahora=time.time() + 30)
        self.assertEqual(self.sol(r["solicitud"]["id"])["estado"], "en_curso")
        capacidades.seguir_ordenes(config.cargar(self.cfg.raiz), ahora=time.time() + 61)
        s = self.sol(r["solicitud"]["id"])
        self.assertEqual((s["estado"], s["motivo"]), ("no_empezo", "No se pudo empezar. Pídelo de nuevo."))

    def test_una_instalacion_larga_con_el_servicio_apagado_no_queda_en_no_empezo(self):
        """El servicio a pedido se apaga a los 5 minutos sin uso y Blender puede tardar más: al volver, una orden con una
        entrada del panel ("en_cola" detrás de otra, "instalando" o "lista") nunca pasa a no_empezo."""
        t0 = time.time()
        st, r1, _ = self.pedir_sol({"accion": "instalar", "capacidades": ["blender-app"]})
        st, r2, _ = self.pedir_sol({"accion": "instalar", "capacidades": ["blender"]})
        a, b = r1["solicitud"], r2["solicitud"]
        self.confirmar(a)
        self.confirmar(b)
        self.ejecucion({"id": a["id"], "estado": "instalando", "etapa": "bajando", "avance": 10}, {"id": b["id"], "estado": "en_cola"})
        cfg = config.cargar(self.cfg.raiz)
        capacidades.seguir_ordenes(cfg, ahora=t0 + 11 * 60)          # vuelve a los 11 minutos
        self.assertEqual((self.sol(a["id"])["estado"], self.sol(b["id"])["estado"]), ("en_curso", "en_curso"))
        self.assertEqual(self.sol(b["id"])["ejecucion"], {"estado": "en_cola"})   # en cola, sin etapa
        self.ejecucion({"id": a["id"], "estado": "lista", "generacion": 120}, {"id": b["id"], "estado": "instalando", "etapa": "armando"})
        capacidades.seguir_ordenes(cfg, ahora=t0 + 25 * 60)
        self.assertEqual((self.sol(a["id"])["estado"], self.sol(b["id"])["estado"]), ("aplicada", "en_curso"))
        self.ejecucion({"id": a["id"], "estado": "lista", "generacion": 120}, {"id": b["id"], "estado": "lista", "generacion": 121})
        capacidades.seguir_ordenes(cfg, ahora=t0 + 40 * 60)
        self.assertEqual(self.sol(b["id"])["estado"], "aplicada")

    def test_la_ruta_vieja_de_instalar_va_por_la_solicitud_y_sin_el_si_nada(self):
        st, r, _ = self.pedir("POST", "/v1/capacidades/blender-app/instalar", {})
        self.assertEqual((st, r["estado"]), (202, "en_la_isla"))
        self.assertFalse(os.path.exists(capacidades.ruta_pedidos(self.cfg)))
        r = self.pedir("POST", f"/v1/solicitudes/{r['solicitud']['id']}/aviso", {})[1]      # el aviso solo, sin el sí
        self.assertEqual(r["estado"], "esperando")
        self.assertFalse(os.path.exists(capacidades.ruta_ordenes(self.cfg)))

    def test_actualizar_por_la_misma_puerta(self):
        self.assertEqual(self.pedir_sol({"accion": "actualizar", "capacidades": ["blender-app"]})[0], 422)      # no está instalada
        self.assertEqual(self.pedir_sol({"accion": "actualizar", "capacidades": ["calendario"]})[0], 422)       # sin versión nueva
        capacidades.guardar_elegidas(config.cargar(self.cfg.raiz), {"gimp": ["ventas"]})
        st, r, _ = self.pedir_sol({"accion": "actualizar", "capacidades": ["gimp"], "para": "todos"})
        self.assertEqual(st, 202, r)
        sol = r["solicitud"]
        self.assertEqual(sol["titulo"], "Actualizar GIMP: de 2.10 a 3.0")
        with open(verificacion.ruta_publica(self.cfg)) as f:
            pub = json.load(f)["solicitudes"][0]
        self.assertEqual(pub["datos"], {"accion": "actualizar", "capacidades": ["gimp"], "programa": None, "versiones": {"gimp": "3.0"},
                                        "desde": {"gimp": "2.10"}, "para": None, "pide": "dueño"})
        self.assertEqual(pub["huella"], hashlib.sha256(canon({"tipo": "actualizar", "datos": pub["datos"]})).hexdigest())
        self.assertEqual(self.confirmar(sol)["estado"], "en_curso")
        with open(capacidades.ruta_ordenes(self.cfg)) as f:
            orden = json.load(f)["ordenes"][-1]
        self.assertEqual((orden["accion"], orden["versiones"]), ("actualizar", {"gimp": "3.0"}))
        self.ejecucion({"id": sol["id"], "estado": "instalando", "etapa": "bajando", "avance": 10})
        self.ejecucion({"id": sol["id"], "estado": "lista", "generacion": 104})
        self.assertEqual(self.sol(sol["id"])["estado"], "aplicada")
        reg = capacidades.leer_registro(self.cfg)["capacidades"]["gimp"]
        self.assertEqual((reg["version"], reg["solicitud_actualizar"]), ("3.0", sol["id"]))
        self.assertEqual(capacidades.elegidas(config.cargar(self.cfg.raiz))["gimp"], ["ventas"])                # a quién se le da, igual

    def _con(self, *extra):
        d = isla()
        d["capacidades"] += list(extra)
        escribir(self.cfg, d)

    def test_permiso_por_herramienta_de_un_conector(self):
        self._con(entrada("firefox-conector", tipo="conector", nombre="Firefox", nivel="fabricante", instalada_por="nexos",
                          herramientas=[{"nombre": "leer_pagina", "que": "lee la página abierta"},
                                        {"nombre": "escribir_archivo", "que": "Guarda archivos en Descargas.", "importante": True, "nivel": "siempre"}]))
        hs = {h["nombre"]: h for h in next(c for c in capacidades.leer(self.cfg)["capacidades"] if c["id"] == "firefox-conector")["herramientas"]}
        self.assertEqual((hs["leer_pagina"]["nivel"], hs["escribir_archivo"]["nivel"], hs["escribir_archivo"]["importante"]), ("importante", "siempre", True))
        no = lambda c: self.pedir_sol({"accion": "permiso", **c})[0]
        self.assertEqual(no({"capacidades": ["firefox-conector"], "herramienta": "escribir_archivo", "nivel": "siempre"}), 422)   # ya está así
        self.assertEqual(no({"capacidades": ["firefox-conector"], "herramienta": "no-existe", "nivel": "apagada"}), 422)
        self.assertEqual(no({"capacidades": ["gimp"], "herramienta": "x", "nivel": "apagada"}), 422)                       # no es conector
        self.assertEqual(no({"capacidades": ["blender-conector"], "herramienta": "ejecutar", "nivel": "apagada"}), 422)    # no instalado
        self.assertEqual(no({"capacidades": ["firefox-conector"], "herramienta": "escribir_archivo", "nivel": "apagada", "pide": "ventas"}), 422)
        st, r, _ = self.pedir_sol({"accion": "permiso", "capacidades": ["firefox-conector"], "herramienta": "escribir_archivo", "nivel": "apagada"})
        self.assertEqual(st, 202, r)
        sol = r["solicitud"]
        self.assertEqual(sol["titulo"], "Firefox: «escribir_archivo» apagada")
        self.assertIn("Ningún agente va a poder usarla: guarda archivos en Descargas", sol["detalle"])
        with open(verificacion.ruta_publica(self.cfg)) as f:
            pub = json.load(f)["solicitudes"][0]
        self.assertEqual(pub["datos"], {"accion": "permiso", "capacidades": ["firefox-conector"], "herramienta": "escribir_archivo",
                                        "nivel": "apagada", "desde": "siempre", "pide": "dueño"})
        self.assertEqual(pub["huella"], hashlib.sha256(canon({"tipo": "permiso", "datos": pub["datos"]})).hexdigest())
        self.assertEqual(self.confirmar(sol)["estado"], "en_curso")
        with open(capacidades.ruta_ordenes(self.cfg)) as f:
            orden = json.load(f)["ordenes"][-1]
        self.assertEqual((orden["accion"], orden["herramienta"], orden["nivel"]), ("permiso", "escribir_archivo", "apagada"))
        self.ejecucion({"id": sol["id"], "estado": "lista", "generacion": 112})
        self.assertEqual(self.sol(sol["id"])["estado"], "aplicada")
        self.assertEqual(capacidades.leer_registro(self.cfg)["capacidades"]["firefox-conector"]["permisos"], {"escribir_archivo": "apagada"})

    def test_quitar_una_skill_propia_y_nada_mas_de_por_fuera(self):
        self._con(entrada("mi-receta", nombre="Mi receta", nivel="persona", instalada_por="por_fuera", se_quita=True),
                  entrada("app-suelta", tipo="app", nombre="App suelta", nivel="persona", instalada_por="por_fuera", se_quita=True),
                  entrada("skill-nexos", nombre="De NexOS", instalada_por="nexos"))                       # sin se_quita: se apaga
        self.assertEqual(self.pedir_sol({"accion": "quitar", "capacidades": ["app-suelta"]})[0], 422)
        self.assertEqual(self.pedir_sol({"accion": "quitar", "capacidades": ["skill-nexos"]})[0], 422)
        st, r, _ = self.pedir_sol({"accion": "quitar", "capacidades": ["mi-receta"]})
        self.assertEqual(st, 202, r)
        self.assertIn("Queda guardada por si la querés de vuelta", r["solicitud"]["detalle"])

    def test_no_ofrecer_mas(self):
        """La tercera respuesta de la tarjeta de una propuesta de instalar (de Nexo o de un agente): queda rechazada y no
        se propone otra vez; la persona sí la puede pedir, y "volver a ofrecer" lo deshace."""
        st, r, _ = self.pedir_sol({"accion": "instalar", "capacidades": ["paquete-inkscape"], "pide": "nexo"})
        self.assertEqual(st, 202, r)
        sol = r["solicitud"]
        self.panel.rechazar(sol, como="no_ofrecer")
        r = self.pedir("POST", f"/v1/solicitudes/{sol['id']}/aviso", {})[1]
        self.assertEqual(r["estado"], "rechazada")
        self.assertTrue(r["motivo"].endswith("no ofrecer más"))
        with open(self.cfg.r("compartido", "capacidades-no-ofrecer.json")) as f:
            self.assertEqual(json.load(f)["ids"], ["paquete-inkscape"])
        st, r, _ = self.pedir_sol({"accion": "instalar", "capacidades": ["paquete-inkscape"], "pide": "nexo"})
        self.assertEqual(st, 422)
        self.assertIn("no se la ofrezcan más", r["error"])
        caps = {c["id"]: c for c in self.pedir("GET", "/v1/capacidades?por_pagina=100")[1]["items"]}
        self.assertTrue(caps["paquete-inkscape"]["no_ofrecer"])
        self.assertEqual(self.pedir_sol({"accion": "instalar", "capacidades": ["paquete-inkscape"]})[0], 202)        # la persona sí
        self.assertEqual(self.pedir("POST", "/v1/capacidades/paquete-inkscape/ofrecer", {})[0], 200)
        self.assertEqual(self.pedir_sol({"accion": "instalar", "capacidades": ["paquete-inkscape"], "pide": "nexo"})[0], 202)

    def test_no_ofrecer_en_lo_que_pidio_el_duenio_es_un_no_comun(self):
        sol = self.pedir_sol({"accion": "instalar", "capacidades": ["paquete-inkscape"]})[1]["solicitud"]
        self.panel.rechazar(sol, como="no_ofrecer")
        self.assertEqual(self.pedir("POST", f"/v1/solicitudes/{sol['id']}/aviso", {})[1]["estado"], "rechazada")
        self.assertFalse(os.path.exists(self.cfg.r("compartido", "capacidades-no-ofrecer.json")))
