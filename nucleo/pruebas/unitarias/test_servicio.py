"""Fase 3: la API local (PLAN 2.4) contra una raíz temporal. Sin tokens: claude-falso y la llave de prueba en memoria."""
import hashlib, json, os, socket, subprocess, sys, threading, time, unittest
from servicio_base import ConServicio, K
from eco_kit.servicio import eventos


def _pedidos(cfg, n=1000):
    """n pedidos de permiso de prueba en registro/permisos.json (el mismo formato que deja mac/permisos.py)."""
    ped = {}
    for i in range(1, n + 1):
        ped[f"P-{i}"] = {"agente": ("ventas", "coordinador", "auditor")[i % 3], "herramienta": "Bash",
                         "entrada": {"command": f"python3 /opt/informes/informe-{i}.py", "description": ("Facturación" if i % 10 == 0 else "Informe") + f" número {i}"},
                         "accion": f"python3 /opt/informes/informe-{i}.py", "huella": f"{i:016x}", "clase": "dueno",
                         "estado": "abierto" if i > 980 else ("rechazado" if i % 7 == 0 else "aprobado una vez"),
                         "creado": time.time() - (n - i) * 60, "enviado_a": "dueno"}
    os.makedirs(cfg.r("registro"), exist_ok=True)
    with open(cfg.r("registro", "permisos.json"), "w") as f:
        json.dump({"n": n, "pedidos": ped, "una_vez": {}, "prohibidos": []}, f)


class Acceso(ConServicio):
    def test_sin_llave_401(self):
        st, c, _ = self.pedir("GET", "/v1/estado", llave=False)
        self.assertEqual(st, 401)
        self.assertNotIn(self.llave, json.dumps(c))
        st, _, _ = self.pedir("GET", "/v1/estado", llave="otra-llave-que-no-es-del-dueno")
        self.assertEqual(st, 401)

    def test_origen_ajeno_403_y_el_de_la_app_pasa(self):
        st, _, _ = self.pedir("GET", "/v1/estado", cabeceras={"Origin": "https://sitio-ajeno.example"})
        self.assertEqual(st, 403)
        st, _, h = self.pedir("GET", "/v1/estado", cabeceras={"Origin": "tauri://localhost"})
        self.assertEqual(st, 200)
        self.assertEqual(h.get("Access-Control-Allow-Origin"), "tauri://localhost")

    def test_host_ajeno_403(self):
        st, _, _ = self.pedir("GET", "/v1/estado", cabeceras={"Host": "atacante.example"})
        self.assertEqual(st, 403)

    def test_preflight_sin_llave_solo_para_la_app(self):
        st, _, h = self.pedir("OPTIONS", "/v1/aprobaciones", llave=False, cabeceras={"Origin": "tauri://localhost"})
        self.assertEqual(st, 204)
        self.assertIn("Authorization", h.get("Access-Control-Allow-Headers", ""))
        st, _, _ = self.pedir("OPTIONS", "/v1/aprobaciones", llave=False, cabeceras={"Origin": "https://ajeno.example"})
        self.assertEqual(st, 403)

    def test_cuerpo_invalido_422(self):
        st, c, _ = self.pedir("POST", "/v1/plan/aprobar", {"huella": "corta"})
        self.assertEqual(st, 422)
        st, c, _ = self.pedir("POST", "/v1/plan/aprobar", {"huella": "a" * 64, "extra": 1})
        self.assertEqual(st, 422)
        self.assertIn("no permitidos", c["error"])
        st, _, _ = self.pedir("POST", "/v1/plan/aprobar", crudo=b"{no es json")
        self.assertEqual(st, 422)
        st, _, _ = self.pedir("GET", "/v1/aprobaciones?por_pagina=33")
        self.assertEqual(st, 422)

    def test_falso_agente_que_aprueba_recibe_401_y_queda_registrado(self):
        """Un proceso con el entorno de un agente (ECO_AGENTE) intenta aprobar el plan: no tiene la llave."""
        codigo = ("import json,sys,urllib.request,urllib.error\n"
                  "r=urllib.request.Request(sys.argv[1],data=json.dumps({'huella':'a'*64}).encode(),method='POST',headers={'Content-Type':'application/json'})\n"
                  "try:\n urllib.request.urlopen(r); print(200)\nexcept urllib.error.HTTPError as e: print(e.code)\n")
        env = {**os.environ, "ECO_AGENTE": "ventas", "ECO_RAIZ": self.cfg.raiz}
        r = subprocess.run([sys.executable, "-c", codigo, f"http://127.0.0.1:{self.srv.puerto}/v1/plan/aprobar"], capture_output=True, text=True, env=env, timeout=30)
        self.assertEqual(r.stdout.strip(), "401")
        log = open(self.cfg.r("registro", "servicio.log")).read()
        self.assertIn("RECHAZO 401 POST /v1/plan/aprobar", log)
        self.assertNotIn(self.llave, log)
        self.assertFalse(os.path.exists(self.cfg.r("plan.aprobado")))


class Listados(ConServicio):
    def test_aprobaciones_1000_total_y_tiempo(self):
        _pedidos(self.cfg)
        t0 = time.perf_counter()
        st, c, _ = self.pedir("GET", "/v1/aprobaciones?por_pagina=25&pagina=2&buscar=facturacion")
        ms = (time.perf_counter() - t0) * 1000
        self.assertEqual(st, 200)
        self.assertEqual(c["total"], 100)             # 1 de cada 10 dice "Facturación" (con tilde; se busca sin tilde)
        self.assertEqual((c["pagina"], c["por_pagina"], len(c["items"])), (2, 25, 25))
        self.assertLess(ms, 300)
        print(f"\n  /v1/aprobaciones con 1000 pedidos: total={c['total']} pagina=2 items={len(c['items'])} en {ms:.1f} ms")
        st, c, _ = self.pedir("GET", "/v1/aprobaciones?por_pagina=100&estado=pendiente&orden=n:asc")
        self.assertEqual((c["total"], c["items"][0]["id"]), (20, "P-981"))
        self.assertEqual(c["conteos"]["estado"]["pendiente"], 20)

    def test_forma_de_la_ventana(self):
        _pedidos(self.cfg, 3)
        st, c, _ = self.pedir("GET", "/v1/aprobaciones")
        a = c["items"][0]
        self.assertEqual(set(a), {"id", "n", "agente", "tipo", "quiere", "porque", "accion", "irreversible", "estado", "cuando"})
        self.assertRegex(a["id"], r"^P-\d+$")


class Equipo(ConServicio):
    def test_equipo_con_enlaces_y_cerebro(self):
        hora = time.strftime("%Y-%m-%d %H:%M:%S")
        with open(self.cfg.r("registro", "a2a.log"), "w") as f:
            f.write(f"{hora} ACEPTADO de=coordinador para=ventas id=1 :: Pedido de cotización\n")
            f.write(f"{hora} ACEPTADO de=ventas para=coordinador id=2 respuesta-a=1 :: Lista la cotización\n")
        st, c, _ = self.pedir("GET", "/v1/equipo")
        self.assertEqual(st, 200)
        v = next(a for a in c["agentes"] if a["nombre"] == "ventas")
        self.assertEqual(v["enlaces"], [{"a": "coordinador", "mensajes_hoy": 2, "ultimo": "Lista la cotización"}])
        self.assertIn("busco_hoy", v["cerebro"])
        self.assertIn("notas", c["cerebro"])
        self.assertEqual(c["despiertos_max"], 3)  # configuración versión 1: todos despiertos, como el kit

    def test_ficha_con_cinco_fuentes(self):
        from eco_kit.comun import buscador
        buscador.registrar_pista(self.cfg, "ventas", "¿cuánto cuesta el envío?", ["cerebro/estado_vigente.md"])
        st, c, _ = self.pedir("GET", "/v1/agentes/ventas/ficha")
        self.assertEqual(st, 200)
        self.assertEqual(set(c["memoria"]), {"indice", "memorias", "cerebro", "handoff", "consulto"})
        self.assertEqual(c["memoria"]["consulto"]["ultimos"][0]["mensaje"], "¿cuánto cuesta el envío?")
        self.assertEqual(self.pedir("GET", "/v1/agentes/nadie/ficha")[0], 404)


class RutasFase6(ConServicio):
    def test_agentes_permisos_personas_papelera(self):
        st, c, _ = self.pedir("GET", "/v1/agentes?por_pagina=10&rol=area&orden=nombre_visible:asc")
        self.assertEqual((st, c["total"], c["items"][0]["nombre"]), (200, 1, "ventas"))
        self.assertIn("en_respaldo", c["items"][0])
        st, c, _ = self.pedir("GET", "/v1/agentes/ventas/personas")
        self.assertEqual(c["items"], [{"id": 100000002, "nombre": "Luis Gómez"}])
        st, c, _ = self.pedir("GET", "/v1/agentes/coordinador/personas")
        self.assertEqual(c["items"][0]["id"], 100000001)
        os.makedirs(self.cfg.r("permisos-ampliados"), exist_ok=True)
        json.dump([{"herramienta": "Bash", "patron": "python3 /opt/x.py*"}], open(self.cfg.r("permisos-ampliados", "ventas.json"), "w"))
        st, c, _ = self.pedir("GET", "/v1/agentes/ventas/permisos")
        self.assertEqual((c["total"], c["items"][0]["quien"]), (1, "Coordinador"))
        self.assertEqual(self.pedir("GET", "/v1/papelera")[1], [])
        h = self.pedir("GET", "/v1/herramientas")[1]
        self.assertEqual(next(x for x in h if x["id"] == "excel")["motivo"], "Todavía no hay conector oficial")
        self.assertEqual(next(x for x in h if x["id"] == "calendario")["lee"], "tus eventos")
        self.assertEqual(self.pedir("GET", "/v1/agentes/ventas/ficha")[1]["escritura"], [])


class Eventos(ConServicio):
    def test_sse_a2a(self):
        recibido = []
        s = socket.create_connection(("127.0.0.1", self.srv.puerto), timeout=20)
        s.sendall(f"GET /v1/eventos HTTP/1.1\r\nHost: 127.0.0.1:{self.srv.puerto}\r\nAuthorization: Bearer {self.llave}\r\n\r\n".encode())
        time.sleep(3)  # el vigía toma la posición del registro
        with open(self.cfg.r("registro", "a2a.log"), "a") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S") + " ACEPTADO de=coordinador para=ventas id=7 :: Hola\n")
        datos, limite = b"", time.time() + 15
        while b"a2a.mensaje" not in datos and time.time() < limite:
            try:
                datos += s.recv(4096)
            except socket.timeout:
                break
        s.close()
        self.assertIn(b"event: a2a.mensaje", datos)
        self.assertIn('"asunto": "Hola"'.encode(), datos)


class Planes(ConServicio):
    def _instalar_base(self):
        os.rmdir(self.cfg.r("kit"))
        os.symlink(K, self.cfg.r("kit"))
        open(self.cfg.r("AUTORIZACION.md"), "w").write("Autorización de prueba del dueño, con fecha y alcance de la prueba unitaria.\n")

    def test_ficha_put_propuesta_plan_y_aprobacion_con_llave(self):
        self._instalar_base()
        st, c, _ = self.pedir("PUT", "/v1/agentes/ventas/ficha", {"identidad": {"nombre_visible": "Ventas Norte", "tono": "formal"}, "nivel": "lee-pide"})
        self.assertEqual(st, 202, c)
        self.assertRegex(c["propuesta"], r"^pr-[0-9a-f]{12}$")
        h = c["plan"]["huella"]
        d = json.load(open(self.cfg.r("config.json")))
        v = next(a for a in d["agentes"] if a["nombre"] == "ventas")
        self.assertEqual((v["identidad"]["nombre_visible"], v["nivel"], d["esquema"]), ("Ventas Norte", "pide", 2))
        self.assertEqual(self.pedir("POST", "/v1/plan/aprobar", {"huella": "b" * 64})[0], 409)  # no es el plan vigente
        st, c, _ = self.pedir("POST", "/v1/plan/aprobar", {"huella": h})
        self.assertEqual((st, c["aprobado"]), (200, True))
        self.assertEqual(json.load(open(self.cfg.r("plan.aprobado")))["via"], "llave del dueño (app)")

    def test_crear_y_quitar_van_por_plan(self):
        self._instalar_base()
        st, c, _ = self.pedir("POST", "/v1/agentes", {"nombre": "cobranza", "rol": {"tipo": "area", "funcion": "Lleva la cobranza", "reglas": [], "respaldo": []},
                                                      "nivel": "libre-carpeta"})  # E4: aunque lo pida, nace en "pide"
        self.assertEqual(st, 202, c)
        d = json.load(open(self.cfg.r("config.json")))
        nuevo = next(a for a in d["agentes"] if a["nombre"] == "cobranza")
        self.assertEqual((nuevo["nivel"], nuevo["canal"]), ("pide", "ninguno"))  # E4: nace pidiendo permiso
        self.assertEqual(self.pedir("POST", "/v1/agentes/coordinador/accion", {"accion": "quitar"})[0], 409)
        st, c, _ = self.pedir("POST", "/v1/agentes/cobranza/accion", {"accion": "quitar"})
        self.assertEqual(st, 202, c)
        self.assertTrue(os.path.exists(self.cfg.r("servicio", "papelera", "cobranza.json")))


class Credenciales(ConServicio):
    def test_credencial_no_vuelve_y_solo_queda_en_credenciales(self):
        valor = "sk-prueba-" + hashlib.sha256(os.urandom(8)).hexdigest()
        st, c, _ = self.pedir("POST", "/v1/credenciales", {"tipo": "clave-anthropic", "cuenta": "ventas", "valor": valor})
        self.assertEqual(st, 201)
        self.assertNotIn(valor, json.dumps(c))
        donde = subprocess.run(["grep", "-rl", valor, self.cfg.raiz], capture_output=True, text=True).stdout.split()
        self.assertEqual([os.path.relpath(x, self.cfg.raiz).split(os.sep)[0] for x in donde], ["credenciales"])


class NadaEscribeMemoria(ConServicio):
    def test_servicio_y_vigia_no_tocan_memorias(self):
        def foto():
            res = {}
            for n in self.cfg.nombres():
                for base, _, archs in os.walk(self.cfg.memoria(n)):
                    for a in archs:
                        p = os.path.join(base, a)
                        res[p] = (os.path.getmtime(p), hashlib.sha256(open(p, "rb").read()).hexdigest())
            return res
        antes = foto()
        for ruta in ("/v1/estado", "/v1/equipo", "/v1/agentes/ventas/ficha", "/v1/memoria/notas", "/v1/aprobaciones", "/v1/actividad", "/v1/tareas"):
            self.assertEqual(self.pedir("GET", ruta)[0], 200, ruta)
        eventos.Vigia(self.cfg, self.srv.bus).una_vuelta()
        self.assertEqual(foto(), antes)


if __name__ == "__main__":
    unittest.main()
