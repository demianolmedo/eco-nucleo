"""Doble de la API de Telegram para las pruebas: guarda lo que se le manda y devuelve las respuestas que se le encolan."""
import http.server, json, threading, urllib.parse


class Doble:
    def __init__(self):
        self.enviados, self.cola, self.n = [], [], 0
        self.llaves_buenas, self.offsets = set(), []   # fase 5: getMe acepta solo estas llaves; offsets confirmados
        doble = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                datos = urllib.parse.parse_qs(self.rfile.read(int(self.headers.get("Content-Length", 0))).decode())
                metodo = self.path.rsplit("/", 1)[-1]
                if metodo == "sendMessage":
                    doble.enviados.append(datos.get("text", [""])[0])
                    cuerpo = {"ok": True, "result": {}}
                elif metodo == "getMe":
                    llave = self.path.split("/bot", 1)[-1].rsplit("/", 1)[0]
                    cuerpo = {"ok": True, "result": {"id": 1, "is_bot": True, "username": "equipo_prueba_bot"}} if llave in doble.llaves_buenas \
                        else {"ok": False, "error_code": 401, "description": "Unauthorized"}
                elif metodo == "getUpdates":
                    desde = int(datos.get("offset", ["0"])[0])
                    if desde:
                        doble.offsets.append(desde)
                    cuerpo = {"ok": True, "result": [u for u in doble.cola if u["update_id"] >= desde]}
                else:
                    cuerpo = {"ok": False, "description": "método desconocido"}
                b = json.dumps(cuerpo).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def llega(self, de_id, texto, chat=None, nombre=None):
        """Simula un mensaje que alguien le manda al bot. `chat` (fase 5): "private" (por defecto con nombre) o "group"."""
        self.n += 1
        m = {"from": {"id": de_id}, "text": texto}
        if chat or nombre:
            m["from"]["first_name"] = nombre or "Persona"
            m["chat"] = {"id": de_id if (chat or "private") == "private" else -100123, "type": chat or "private"}
        self.cola.append({"update_id": self.n, "message": m})

    def cerrar(self):
        self.srv.shutdown()
