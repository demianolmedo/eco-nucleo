"""NexOS, pedido 8: un cliente suscrito a /v1/eventos recibe "agente creado", "agente cambiado" y "borrador listo", vengan de
la app (un plan aplicado) o del MCP (que corre en otro proceso y los deja en registro/eventos-externos.jsonl). Y
GET /v1/agentes/{n}/borrador devuelve el borrador que dejó un agente, para "Ajustar"."""
import json, os, socket, time
from servicio_base import ConServicio
from base import K
from eco_kit.comun import origen
from eco_kit.mcp import equipo

ROL = {"tipo": "area", "funcion": "Revisa los precios de los proveedores", "reglas": [], "respaldo": []}


class EventosDelEquipo(ConServicio):
    def setUp(self):
        super().setUp()
        os.rmdir(self.cfg.r("kit"))
        os.symlink(K, self.cfg.r("kit"))
        open(self.cfg.r("AUTORIZACION.md"), "w").write("Autorización de prueba del dueño, con fecha y alcance de la prueba unitaria.\n")
        self.s = socket.create_connection(("127.0.0.1", self.srv.puerto), timeout=20)
        self.s.sendall(f"GET /v1/eventos HTTP/1.1\r\nHost: 127.0.0.1:{self.srv.puerto}\r\nAuthorization: Bearer {self.llave}\r\n\r\n".encode())
        time.sleep(3)   # el vigía toma la posición de los registros

    def tearDown(self):
        self.s.close()
        super().tearDown()

    def leer_hasta(self, *tipos, segundos=20):
        datos, limite = b"", time.time() + segundos
        while not all(f"event: {t}".encode() in datos for t in tipos) and time.time() < limite:
            try:
                datos += self.s.recv(65536)
            except socket.timeout:
                break
        return datos.decode(errors="ignore")

    def aplicar_por_api(self, metodo, ruta, cuerpo):
        st, c, _ = self.pedir(metodo, ruta, cuerpo)
        self.assertEqual(st, 202, c)
        self.assertEqual(self.pedir("POST", "/v1/plan/aprobar", {"huella": c["plan"]["huella"]})[0], 200)
        self.assertEqual(self.pedir("POST", "/v1/plan/aplicar", {})[0], 200)

    def test_los_tres_eventos_desde_la_app_y_desde_el_mcp(self):
        self.aplicar_por_api("POST", "/v1/agentes", {"nombre": "precios", "rol": ROL})            # la app crea
        self.aplicar_por_api("PUT", "/v1/agentes/precios/ficha", {"rol": {**ROL, "funcion": "Precios los lunes"}})   # la app cambia
        cfg = self.cfg.__class__(json.load(open(self.cfg.r("config.json"))), self.cfg.raiz)
        r = equipo.cambiar(cfg, cfg.coordinador, "ficha", "ventas", {"nivel": "libre-carpeta"})   # un agente deja un borrador
        self.assertEqual(r["estado"], "borrador")
        datos = self.leer_hasta("agente.creado", "agente.cambiado", "borrador.listo")
        eventos = [b for b in datos.split("\n\n") if b.startswith("id:") or "\nevent:" in b]
        print("\n  eventos recibidos por el cliente suscrito:")
        for b in eventos:
            ev = [l for l in b.splitlines() if l.startswith("event:") or l.startswith("data:")]
            if any(t in b for t in ("agente.creado", "agente.cambiado", "borrador.listo")):
                print("   ", " | ".join(ev))
        self.assertIn('event: agente.creado\ndata: {"agente": "precios", "cambio": "crear"}', datos)
        self.assertIn('event: agente.cambiado\ndata: {"agente": "precios", "cambio": "ficha"}', datos)
        self.assertIn("event: borrador.listo", datos)
        self.assertIn(f'"propuesta": "{r["propuesta"]}"', datos)

    def test_borrador_para_ajustar(self):
        cfg = self.cfg.__class__(json.load(open(self.cfg.r("config.json"))), self.cfg.raiz)
        self.assertEqual(self.pedir("GET", "/v1/agentes/ventas/borrador")[0], 404)
        r = equipo.cambiar(cfg, cfg.coordinador, "ficha", "ventas", {"rol": {"funcion": "Ventas y cobranza"}})
        st, b, _ = self.pedir("GET", "/v1/agentes/ventas/borrador")
        print("\n  GET /v1/agentes/ventas/borrador ->", st, b)
        self.assertEqual((st, b["propuesta"], b["tipo"], b["cambios"]), (200, r["propuesta"], "ficha", {"rol": {"funcion": "Ventas y cobranza"}}))
        r2 = equipo.cambiar(cfg, cfg.coordinador, "crear", None, {"nombre": "precios", "rol": ROL})
        st, b, _ = self.pedir("GET", "/v1/agentes/precios/borrador")        # el agente todavía no existe: el borrador sí
        self.assertEqual((st, b["propuesta"], b["tipo"]), (200, r2["propuesta"], "crear"))
        self.assertEqual(self.pedir("GET", "/v1/agentes/precios/borrador", llave="otra-llave-que-no-es-del-dueno-123")[0], 401)
