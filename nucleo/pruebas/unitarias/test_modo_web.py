"""NexOS, pedido 5 (criterio 41): el servicio sirve la interfaz en su mismo puerto y la abre con un pase de un solo uso que
se cambia por una cookie HttpOnly. La llave nunca va en la URL ni en la página. Un pase usado o vencido no entra. Con la
cookie, lo que cambia algo tiene que venir del mismo origen. Sin --interfaz, nada cambia."""
import http.client, json, os, subprocess, time
from base import ConRaiz, K
from eco_kit.servicio import servidor, web, llave_dueno


class ConInterfaz(ConRaiz):
    interfaz = True

    def setUp(self):
        super().setUp()
        self.dist = os.path.join(self.tmp, "dist")
        os.makedirs(os.path.join(self.dist, "assets"))
        with open(os.path.join(self.dist, "index.html"), "w") as f:
            f.write('<!doctype html><html><head><meta charset="utf-8"><title>Agentes</title></head><body><div id="raiz"></div></body></html>')
        with open(os.path.join(self.dist, "assets", "app.js"), "w") as f:
            f.write("console.log('hola')")
        llave_dueno.guardar_huella(self.cfg, llave_dueno.huella_de("llave-de-prueba-" + "x" * 30))
        self.srv = servidor.Servidor(self.cfg.raiz, interfaz=self.dist if self.interfaz else None)
        self.srv.arrancar(en_hilo=True)
        self.origen = f"http://127.0.0.1:{self.srv.puerto}"

    def tearDown(self):
        try:
            self.srv.parar()
        except Exception:
            pass
        super().tearDown()

    def pedir(self, metodo, ruta, cabeceras=None, cuerpo=None):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.puerto, timeout=20)
        h = {"Host": f"127.0.0.1:{self.srv.puerto}", **(cabeceras or {})}
        datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
        if datos:
            h["Content-Type"] = "application/json"
        c.request(metodo, ruta, body=datos, headers=h)
        r = c.getresponse()
        cuerpo = r.read()
        c.close()
        return r.status, dict(r.getheaders()), cuerpo

    def sesion(self):
        st, h, _ = self.pedir("GET", "/abrir?pase=" + web.nuevo_pase(self.cfg))
        self.assertEqual(st, 303)
        return h["Set-Cookie"].split(";")[0]


class ModoWeb(ConInterfaz):
    def test_la_interfaz_se_sirve_sin_llave_y_con_la_marca(self):
        st, h, cuerpo = self.pedir("GET", "/")
        print("\n  GET / ->", st, h.get("Content-Type"), "| CSP:", h.get("Content-Security-Policy")[:60], "…")
        self.assertEqual(st, 200)
        self.assertIn(b'<meta name="eco-servicio" content="web">', cuerpo)
        self.assertIn("frame-ancestors 'none'", h["Content-Security-Policy"])
        self.assertEqual(self.pedir("GET", "/assets/app.js")[1]["Content-Type"], "text/javascript; charset=utf-8")
        self.assertEqual(self.pedir("GET", "/equipo/ventas")[0], 200)                    # ruta de la interfaz: index.html
        for malo in ("/../config.json", "/%2e%2e/config.json", "/assets/../../config.json", "/no-existe.js"):
            self.assertEqual(self.pedir("GET", malo)[0], 404, malo)
        self.assertEqual(self.pedir("GET", "/v1/estado")[0], 401)                        # la API sigue cerrada

    def test_pase_de_un_solo_uso_y_cookie(self):
        pase = web.nuevo_pase(self.cfg, "/equipo/ventas")
        self.assertNotIn(pase, open(self.cfg.r("servicio", "pases.json")).read())       # en el disco, solo la huella
        st, h, _ = self.pedir("GET", "/abrir?pase=" + pase)
        print("\n  /abrir con el pase ->", st, h.get("Location"), "|", h.get("Set-Cookie").split("=")[0], h.get("Set-Cookie").split(";", 1)[1])
        self.assertEqual((st, h["Location"]), (303, "/#/equipo/ventas"))
        self.assertIn("HttpOnly", h["Set-Cookie"])
        self.assertIn("SameSite=Strict", h["Set-Cookie"])
        cookie = h["Set-Cookie"].split(";")[0]
        self.assertEqual(self.pedir("GET", "/abrir?pase=" + pase)[0], 401)              # usado dos veces: no entra
        self.assertEqual(self.pedir("GET", "/v1/estado", {"Cookie": cookie})[0], 200)
        self.assertEqual(self.pedir("GET", "/v1/estado", {"Cookie": "eco_sesion=otra-cosa-cualquiera"})[0], 401)

    def test_pase_vencido(self):
        pase = web.nuevo_pase(self.cfg, ahora=time.time() - web.PASE_S - 1)
        self.assertEqual(self.pedir("GET", "/abrir?pase=" + pase)[0], 401)
        self.assertEqual(self.pedir("GET", "/abrir?pase=inventado-" + "z" * 30)[0], 401)
        self.assertEqual(self.pedir("GET", "/abrir")[0], 401)

    def test_con_la_cookie_cambiar_exige_el_mismo_origen(self):
        cookie = self.sesion()
        cambio = ("PUT", "/v1/ajustes", {"conversaciones_en_buscador": False})
        self.assertEqual(self.pedir(cambio[0], cambio[1], {"Cookie": cookie}, cambio[2])[0], 401)                       # sin Origin
        self.assertEqual(self.pedir(cambio[0], cambio[1], {"Cookie": cookie, "Origin": "http://evil.example"}, cambio[2])[0], 403)
        st, _, c = self.pedir(cambio[0], cambio[1], {"Cookie": cookie, "Origin": self.origen}, cambio[2])
        self.assertEqual(st, 200, c)
        st, _, c = self.pedir("POST", "/v1/plan/aprobar", {"Cookie": cookie, "Origin": self.origen}, {"huella": "a" * 64})
        print("\n  aprobar con la sesión web (sin plan) ->", st, c[:80])
        self.assertNotIn(st, (401, 403))                                                    # la sesión cuenta como el dueño
        log = open(self.cfg.r("registro", "servicio.log")).read()
        self.assertNotIn(cookie.split("=")[1], log)

    def test_host_ajeno_sigue_cerrado(self):
        self.assertEqual(self.pedir("GET", "/", {"Host": "evil.example"})[0], 403)


class SinInterfaz(ConInterfaz):
    interfaz = False

    def test_nada_cambia(self):
        self.assertEqual(self.pedir("GET", "/")[0], 401)
        pase = web.nuevo_pase(self.cfg)
        self.assertEqual(self.pedir("GET", "/abrir?pase=" + pase)[0], 401)
        self.assertEqual(self.pedir("GET", "/v1/estado", {"Origin": f"http://127.0.0.1:{self.srv.puerto}"})[0], 403)   # su origen no vale


class Apagado(ConRaiz):
    def test_se_apaga_sin_uso(self):
        llave_dueno.guardar_huella(self.cfg, llave_dueno.huella_de("llave-de-prueba-" + "x" * 30))
        srv = servidor.Servidor(self.cfg.raiz, inactivo_min=0.02)   # 1,2 segundos
        srv.arrancar(en_hilo=True)
        limite = time.time() + 10
        while os.path.exists(self.cfg.r("servicio.json")) and time.time() < limite:
            time.sleep(0.2)
        self.assertFalse(os.path.exists(self.cfg.r("servicio.json")))
        self.assertIn("APAGADO sin uso", open(self.cfg.r("registro", "servicio.log")).read())


class Orden(ConRaiz):
    def test_eco_servicio_pase(self):
        env = {**os.environ, "ECO_RAIZ": self.cfg.raiz}
        eco = os.path.join(K, "eco")
        r = subprocess.run([eco, "servicio", "pase"], env={**env, "ECO_AGENTE": "coordinador"}, capture_output=True, text=True)
        self.assertEqual(r.returncode, 3)
        r = subprocess.run([eco, "servicio", "pase"], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)                                          # el servicio no corre
        with open(self.cfg.r("servicio.json"), "w") as f:
            json.dump({"puerto": 45678}, f)
        r = subprocess.run([eco, "servicio", "pase", "--ruta", "/equipo/ventas"], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertRegex(r.stdout.strip(), r"^http://127\.0\.0\.1:45678/abrir\?pase=[A-Za-z0-9_-]{40,}$")
        r = subprocess.run([eco, "servicio", "pase", "--ruta", "../x"], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


class ConTema(ConInterfaz):
    """10g: la paleta de la instalación (NexOS: Noche y naranja) redefine los tokens sin tocar la app."""
    def setUp(self):
        ConRaiz.setUp(self)
        self.dist = os.path.join(self.tmp, "dist")
        os.makedirs(self.dist)
        with open(os.path.join(self.dist, "index.html"), "w") as f:
            f.write('<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="/assets/app.css"></head><body></body></html>')
        self.tema = os.path.join(self.tmp, "nexos.css")
        with open(self.tema, "w") as f:
            f.write(":root { --acento: #FF7A1A; --fondo: #0E1116; }\n")
        llave_dueno.guardar_huella(self.cfg, llave_dueno.huella_de("llave-de-prueba-" + "x" * 30))
        self.srv = servidor.Servidor(self.cfg.raiz, interfaz=self.dist, tema=self.tema)
        self.srv.arrancar(en_hilo=True)
        self.origen = f"http://127.0.0.1:{self.srv.puerto}"

    def test_la_hoja_va_despues_de_la_de_la_app(self):
        st, _, cuerpo = self.pedir("GET", "/")
        html = cuerpo.decode()
        print("\n  index con --tema ->", html.replace("\n", " ")[:260])
        self.assertLess(html.index('href="/assets/app.css"'), html.index('href="/tema.css"'))   # la del tema pisa los tokens
        st, h, cuerpo = self.pedir("GET", "/tema.css")
        self.assertEqual((st, h["Content-Type"]), (200, "text/css; charset=utf-8"))
        self.assertIn(b"--acento: #FF7A1A", cuerpo)

    def test_sin_tema_no_hay_hoja(self):
        self.srv.tema = None
        _, _, cuerpo = self.pedir("GET", "/")
        self.assertNotIn(b"tema.css", cuerpo)
        self.assertEqual(self.pedir("GET", "/tema.css")[0], 404)
