"""Servicio HTTP local del núcleo (PLAN 2.4). Biblioteca estándar, sin dependencias.

- Escucha SOLO en 127.0.0.1, en un puerto libre al azar (E1). Deja puerto y pid en <raíz>/servicio.json (600).
- Un hilo por conexión, con tope (E14): si hay más de HILOS_MAX pedidos a la vez, responde 503.
- Orden de las comprobaciones, igual para todas las rutas (E2):
  1. Host distinto de 127.0.0.1:<puerto> o localhost:<puerto> -> 403.
  2. Origin presente y fuera de la lista de la app -> 403. (Sin Origin: un cliente que no es un navegador; sigue.)
  3. Sin `Authorization: Bearer <llave del dueño>` o con otra llave -> 401. Queda en registro/servicio.log.
     Modo web (NexOS, pedido 5; servicio/web.py): con `--interfaz <carpeta>` sirve también la interfaz en su mismo puerto y
     acepta, en lugar de la llave, la cookie de una sesión abierta con un pase de un solo uso. Con la cookie, un pedido que
     no es GET tiene que traer Origin igual al del servicio.
  4. Cuerpo de más de CUERPO_MAX bytes -> 413.
  5. Ruta desconocida -> 404; método no permitido -> 405.
  6. Cuerpo que no valida contra su esquema -> 422.
- Nunca devuelve un secreto: los errores no repiten lo recibido y el registro guarda solo método, ruta y motivo.
"""
import http.server, json, os, re, socket, socketserver, stat, sys, threading, time, urllib.parse
from ..comun import config
from ..comun.salida import anotar
from . import eventos, llave_dueno, rutas, validar, web

HILOS_MAX = 16
CUERPO_MAX = 256 * 1024
ORIGENES_APP = ("tauri://localhost", "http://tauri.localhost", "https://tauri.localhost")
# Fase 9, modo asistente: sin config.json (app recién instalada) solo se atiende lo que el asistente necesita. Nada de latido,
# sesiones ni vigía hasta que el plan del asistente deja el equipo.
RUTAS_ASISTENTE = {("GET", "/v1/estado"), ("GET", "/v1/motores"), ("POST", "/v1/motores/{m}/instalar"), ("GET", "/v1/motores/{m}/instalar"),
                   ("POST", "/v1/motores/{m}/sesion"), ("GET", "/v1/motores/{m}/sesion"), ("POST", "/v1/motores/{m}/sesion/codigo"),
                   ("GET", "/v1/asistente"), ("PUT", "/v1/asistente"), ("POST", "/v1/asistente/equipo"), ("POST", "/v1/asistente/probar"),
                   ("GET", "/v1/plantillas"), ("GET", "/v1/plantillas/{id}"), ("POST", "/v1/telegram/validar"),
                   ("POST", "/v1/telegram/detectar"), ("POST", "/v1/telegram/confirmar"), ("POST", "/v1/credenciales"),
                   ("GET", "/v1/plan"), ("POST", "/v1/plan/aprobar"), ("POST", "/v1/plan/aplicar"), ("GET", "/v1/eventos"),
                   # fase C3: el primer plan del asistente también espera el sí de la isla
                   ("GET", "/v1/solicitudes/{sol}"), ("POST", "/v1/solicitudes/{sol}/aviso"), ("POST", "/v1/solicitudes/{sol}/descartar"),
                   ("POST", "/v1/solicitudes/{sol}/cancelar")}


# En NexOS, solo con la sesión de la app (el pase), nunca con la llave sola (auditoría final, A4)
SOLO_SESION = {"/v1/maquina", "/v1/maquina/ajustes"}


class Servidor(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, raiz, puerto=0, prueba=False, origenes_extra=(), interfaz=None, inactivo_min=None, tema=None):
        self.raiz = raiz
        self.cfg = config.cargar(raiz) if config.hay_equipo(raiz) else config.Cfg(config.base_asistente(raiz), raiz)
        self.prueba = prueba
        self.origenes = set(ORIGENES_APP) | set(origenes_extra)
        self.cupos = threading.BoundedSemaphore(HILOS_MAX)
        self.bus = eventos.Bus()
        self.tabla = rutas.compilar(rutas.TABLA + (rutas.SOLO_PRUEBA if prueba else []))
        super().__init__(("127.0.0.1", puerto), Manejador)
        self.puerto = self.server_address[1]
        self.vigia = None
        # pedido 5: la interfaz servida aquí mismo; su origen es el del servicio
        self.interfaz = os.path.realpath(interfaz) if interfaz else None
        self.tema = os.path.realpath(tema) if tema and self.interfaz else None   # 10g: la paleta de la instalación (un .css)
        self.propios = {f"http://127.0.0.1:{self.puerto}", f"http://localhost:{self.puerto}"} if self.interfaz else set()
        self.origenes |= self.propios
        self.sesiones = web.Sesiones()
        self.inactivo_s = float(inactivo_min) * 60 if inactivo_min else None
        self.ultimo, self.abiertos = time.time(), 0

    @property
    def modo_asistente(self):
        return not config.hay_equipo(self.raiz)

    def con_equipo(self):
        """Cuando el plan del asistente deja config.json: la configuración real y el vigía de eventos, sin reiniciar."""
        if self.vigia is None and not self.modo_asistente:
            self.cfg = config.cargar(self.raiz)
            self.vigia = eventos.Vigia(self.cfg, self.bus)
            self.vigia.start()

    def server_bind(self):
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 0)
        super().server_bind()

    def registrar(self, linea):
        anotar(self.cfg.r("registro", "servicio.log"), linea)

    def escribir_estado(self):
        fd = os.open(self.cfg.r("servicio.json.tmp"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump({"puerto": self.puerto, "host": "127.0.0.1", "pid": os.getpid(), "desde": time.time(), "version": rutas.VERSION}, f)
        os.replace(self.cfg.r("servicio.json.tmp"), self.cfg.r("servicio.json"))

    def arrancar(self, en_hilo=False):
        for d in ("registro", "servicio"):
            os.makedirs(self.cfg.r(d), mode=0o700, exist_ok=True)
        self.escribir_estado()
        self.con_equipo()
        self.registrar(f"ARRANQUE 127.0.0.1:{self.puerto} pid {os.getpid()}" + (" con la interfaz web" if self.interfaz else ""))
        if self.inactivo_s:
            threading.Thread(target=self._cerrar_sin_uso, daemon=True, name="eco-inactivo").start()
        self._parar_caps = threading.Event()
        threading.Thread(target=self._vigilar_capacidades, daemon=True, name="eco-capacidades").start()
        if en_hilo:
            t = threading.Thread(target=self.serve_forever, daemon=True, name="eco-servicio")
            t.start()
            return t
        self.serve_forever()

    # /conversaciones/<agente>-<n>: una conversación puntual (la misma forma que acepta el pase del modo web, sin "?")
    RUTA_IR_A = re.compile(r"^/(nexo(/[a-z]{1,20})?|conversaciones(/[a-z0-9][a-z0-9-]{0,24}-[0-9]{1,9})?|capacidades|equipo)$")

    def _ir_a(self, visto):
        """El panel deja <raíz>/panel/app-ir-a.json ({"version": 1, "ruta", "pedido": ISO}) cuando la persona toca "Ver" en la
        isla con la app abierta; la app va a esa sección (evento app.ir_a). Solo rutas conocidas y pedidos de hace menos de
        un minuto; mismo trato que los otros archivos del panel (sin enlaces ni archivos que cualquiera escriba)."""
        r = os.path.join(self.raiz, "panel", "app-ir-a.json")
        try:
            st = os.lstat(r)
        except OSError:
            return visto
        marca = (st.st_mtime_ns, st.st_size, st.st_ino)
        if marca == visto:
            return visto
        if not stat.S_ISREG(st.st_mode) or st.st_mode & stat.S_IWOTH or st.st_size > 4096 or time.time() - st.st_mtime > 60:
            return marca
        with open(r) as f:
            d = json.load(f)
        if isinstance(d, dict) and d.get("version") == 1 and isinstance(d.get("ruta"), str) and self.RUTA_IR_A.match(d["ruta"]):
            self.bus.publicar("app.ir_a", {"ruta": d["ruta"]})
        return marca

    def _vigilar_capacidades(self, cada=2.0):
        """Fase I1: cuando el panel deja un panel/capacidades.json nuevo (por su vuelta de 5 minutos o por un refrescar),
        el registro y compartido/capacidades-asignadas.json se ponen al día enseguida (una skill nueva entra en pide_ok sin
        esperar al latido). Solo mira la fecha del archivo; escribe solo si algo cambió."""
        from ..comun import capacidades
        visto = None
        ir_a = None
        ultimo_error = None
        while not self._parar_caps.wait(cada):
            try:
                ir_a = self._ir_a(ir_a)        # el "Ver" de la isla con la app abierta
            except Exception as ex:            # noqa: BLE001 — nunca en silencio: una línea en el registro (una vez por error)
                motivo = f"{type(ex).__name__}: {str(ex)[:120]}"
                if motivo != ultimo_error:
                    self.registrar(f"IR_A no se pudo: {motivo}")
                    ultimo_error = motivo
                try:
                    st = os.lstat(os.path.join(self.raiz, "panel", "app-ir-a.json"))
                    ir_a = (st.st_mtime_ns, st.st_size, st.st_ino)       # el mismo archivo no se reintenta cada 2 s
                except OSError:
                    pass
            try:
                from ..comun import sesion_panel
                sesion_panel.vencer(self.cfg)     # login sin terminal: la sesión abierta vence a los 10 minutos
            except Exception:                      # noqa: BLE001
                pass
            try:
                if not self.modo_asistente:
                    capacidades.seguir_ordenes(config.cargar(self.raiz))   # fase C3: el avance del panel y el "no_empezo"
            except Exception as ex:      # noqa: BLE001
                self.registrar(f"ORDENES no se pudieron seguir: {type(ex).__name__}")
            try:
                if self.modo_asistente:
                    continue
                st = os.stat(capacidades.ruta(self.cfg))
                marca = (st.st_mtime_ns, st.st_size, st.st_ino)
            except OSError:
                continue
            if marca == visto:
                continue
            visto = marca
            try:
                capacidades.escribir_asignadas(config.cargar(self.raiz))
            except Exception as ex:      # noqa: BLE001 — un archivo raro del panel no tumba el servicio
                self.registrar(f"CAPACIDADES no se pudo poner al día: {type(ex).__name__}")

    def _solicitudes_vivas(self):
        """Hay una solicitud esperando el sí o una orden del panel en curso (el núcleo tiene que anotar cómo termina)."""
        try:
            from ..comun import verificacion
            ahora = time.time()
            return any((s["estado"] == "esperando" and s.get("vence_t", 0) > ahora)
                       or (s["estado"] in ("aplicando", "en_curso") and ahora - s.get("ordenada_t", s.get("creada_t", 0)) < 2 * 3600)
                       for s in verificacion._leer(self.cfg)["solicitudes"].values())
        except Exception:      # noqa: BLE001 — sin poder leerlas, se apaga como siempre
            return False

    def _cerrar_sin_uso(self):
        """Pedido 5 (sin costo en reposo): sin pedidos ni ventanas escuchando eventos durante `inactivo_s`, se apaga solo."""
        while True:
            time.sleep(min(30, self.inactivo_s / 4))
            if self.abiertos == 0 and time.time() - self.ultimo >= self.inactivo_s:
                if self._solicitudes_vivas():    # auditoría final, M3: con una solicitud esperando o una orden en curso, sigue
                    continue
                self.registrar(f"APAGADO sin uso hace {int(self.inactivo_s // 60)} min")
                threading.Thread(target=self.parar, daemon=True).start()
                return

    def parar(self):
        if self.vigia:
            self.vigia.parar.set()
        if getattr(self, "_parar_caps", None):
            self._parar_caps.set()
        self.shutdown()
        self.server_close()
        try:
            os.remove(self.cfg.r("servicio.json"))
        except OSError:
            pass


class Manejador(http.server.BaseHTTPRequestHandler):
    server_version = "eco"
    sys_version = ""
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass  # nada de cuerpos ni cabeceras en ningún registro

    # ---- salida ----
    def _cors(self):
        o = self.headers.get("Origin")
        if o and o in self.server.origenes:
            self.send_header("Access-Control-Allow-Origin", o)
            self.send_header("Vary", "Origin")

    def _json(self, estado, cuerpo):
        datos = json.dumps(cuerpo, ensure_ascii=False).encode()
        self.send_response(estado)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self._cors()
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(datos)

    def _rechazo(self, estado, motivo):
        self.server.registrar(f"RECHAZO {estado} {self.command} {urllib.parse.urlsplit(self.path).path[:120]} ({motivo}) "
                              f"desde {self.client_address[0]}")
        self.close_connection = True
        self._json(estado, {"error": motivo})

    # ---- comprobaciones comunes ----
    def _host_ok(self):
        h = self.headers.get("Host", "")
        return h in (f"127.0.0.1:{self.server.puerto}", f"localhost:{self.server.puerto}")

    def _origen_ok(self):
        o = self.headers.get("Origin")
        return o is None or o in self.server.origenes

    def _llave(self):
        return llave_dueno.de_cabecera(self.headers.get("Authorization"))

    def _atender(self):
        if not self.server.cupos.acquire(blocking=False):
            return self._rechazo(503, "demasiados pedidos a la vez")
        try:
            self._atender_con_cupo()
        finally:
            self.server.cupos.release()

    def _atender_con_cupo(self):
        self.server.ultimo = time.time()
        if not self._host_ok():
            return self._rechazo(403, "host ajeno")
        if not self._origen_ok():
            return self._rechazo(403, "origen ajeno")
        ruta_pedida = urllib.parse.urlsplit(self.path).path
        if self.server.interfaz and not ruta_pedida.startswith("/v1/") and self.command in ("GET", "HEAD"):
            if ruta_pedida == "/tema.css" and self.server.tema:
                return self._archivo(self.server.tema, "text/css", False)
            return self._abrir() if ruta_pedida == "/abrir" else self._interfaz(ruta_pedida)
        if self.command == "OPTIONS":  # preflight del navegador desde un origen permitido: sin llave, sin datos
            self.send_response(204)
            self._cors()
            self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.send_header("Access-Control-Max-Age", "600")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        llave = self._llave()
        if not llave or not llave_dueno.es_del_dueno(self.server.cfg, llave):
            if not self._sesion_ok():
                return self._rechazo(401, "falta la llave del dueño o no es la suya")
            llave = web.SesionVerificada()   # aprobar y deshacer la vuelven a comprobar
        try:
            largo = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._rechazo(400, "Content-Length inválido")
        if largo > CUERPO_MAX or self.headers.get("Transfer-Encoding"):
            return self._rechazo(413, f"el cuerpo pasa de {CUERPO_MAX // 1024} KB")
        partes = urllib.parse.urlsplit(self.path)
        ruta = partes.path
        enc = rutas.buscar(self.server.tabla, self.command, ruta)
        if enc[0] is None:
            return self._rechazo(enc[1], "ruta desconocida" if enc[1] == 404 else "método no permitido")
        fn, params, esquema, obligatorios, patron = enc
        if self.command == "GET" and patron in SOLO_SESION and not isinstance(llave, web.SesionVerificada):
            # auditoría final, A4: en NexOS la bitácora del equipo se lee solo desde la app (la sesión del pase que abre el
            # panel), no con la llave sola: quien consiga la llave no lee lo que hace la persona
            from ..comun import verificacion
            if verificacion.activa(self.server.cfg):
                return self._rechazo(403, "lo que Nexo sabe del equipo se ve solo desde la app")
        self.server.con_equipo()
        if self.server.modo_asistente and (self.command, patron) not in RUTAS_ASISTENTE:
            return self._json(409, {"error": "todavía no hay equipo: primero el asistente de instalación", "modo": "asistente"})
        if patron == "/v1/eventos":
            return self._sse()
        try:
            q = {}
            for k, vs in urllib.parse.parse_qs(partes.query, keep_blank_values=True, max_num_fields=20).items():
                if len(vs) != 1:
                    raise validar.Invalido("consulta: cada parámetro va una sola vez")
                q[k] = vs[0]
        except ValueError as ex:
            return self._json(422, {"error": "consulta inválida" if not isinstance(ex, validar.Invalido) else str(ex)})
        cuerpo = None
        if largo:
            crudo = self.rfile.read(largo)
            if (self.headers.get("Content-Type") or "").split(";")[0].strip() != "application/json":
                return self._rechazo(415, "el cuerpo va en application/json")
            try:
                cuerpo = json.loads(crudo.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                return self._json(422, {"error": "el cuerpo no es JSON"})
        try:
            if esquema is not None:
                cuerpo = validar.validar(esquema, cuerpo if cuerpo is not None else {}, obligatorios)
            elif cuerpo is not None:
                raise validar.Invalido("esta ruta no lleva cuerpo")
            if self.command == "GET" and q and patron not in LISTADOS:
                raise validar.Invalido("esta ruta no lleva parámetros")
            if fn in rutas.NECESITA_LLAVE:
                res = fn(self.server, params, q, cuerpo, llave=llave)
            else:
                res = fn(self.server, params, q, cuerpo)
            return self._json(200, res)
        except validar.Invalido as ex:
            return self._json(422, {"error": str(ex)})
        except rutas.Respuesta as r:
            return self._json(r.estado, r.cuerpo)
        except Exception as ex:
            self.server.registrar(f"ERROR {self.command} {ruta[:120]}: {type(ex).__name__}")
            from ..comun.salida import ErrorUso, Negado
            if isinstance(ex, (ErrorUso, Negado)):
                return self._json(409, {"error": str(ex)[:300]})
            return self._json(500, {"error": "error interno (detalle en registro/servicio.log)"})

    # ---- modo web (pedido 5) ----
    def _sesion_ok(self):
        """Cookie de una sesión válida y, si el pedido cambia algo, Origin igual al del servicio (el navegador lo manda)."""
        if not self.server.interfaz or not self.server.sesiones.valida(web.cookie_de(self.headers.get("Cookie"))):
            return False
        o = self.headers.get("Origin")
        if self.command in ("GET", "HEAD"):
            return o is None or o in self.server.propios
        return o in self.server.propios

    def _abrir(self):
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query, max_num_fields=4)
        ruta = web.usar_pase(self.server.cfg, (q.get("pase") or [None])[0])
        if ruta is None:
            self.server.registrar(f"RECHAZO 401 GET /abrir (pase usado, vencido o inválido) desde {self.client_address[0]}")
            cuerpo = "<!doctype html><meta charset=utf-8><title>Agentes</title><p>Este enlace ya se usó o venció. Vuelve a abrir la app desde el escritorio.</p>".encode()
            self.send_response(401)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(cuerpo)
            return
        t = self.server.sesiones.nueva()
        self.server.registrar(f"SESION WEB abierta con un pase ({ruta or '/'})")
        self.send_response(303)
        self.send_header("Set-Cookie", f"{web.COOKIE}={t}; HttpOnly; SameSite=Strict; Path=/")
        self.send_header("Location", "/#" + (ruta or "/equipo"))   # la interfaz enruta por el hash
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _interfaz(self, ruta):
        a = web.archivo(self.server.interfaz, ruta)
        if a is None:
            return self._json(404, {"error": "no existe"})
        destino, tipo = a
        return self._archivo(destino, tipo, os.path.basename(destino) == "index.html")

    def _archivo(self, destino, tipo, es_index):
        try:
            with open(destino, "rb") as f:
                datos = f.read()
        except OSError:
            return self._json(404, {"error": "no existe"})
        if es_index:
            datos = web.con_meta(datos.decode("utf-8"), tema=bool(self.server.tema)).encode()
        self.send_response(200)
        self.send_header("Content-Type", tipo + ("; charset=utf-8" if tipo.startswith("text/") else ""))
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-store" if es_index else "max-age=3600")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; "
                         "connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(datos)

    def _sse(self):
        s = self.server.bus.suscribir()
        if s is None:
            return self._rechazo(503, "demasiados suscriptores de eventos")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self._cors()
        self.end_headers()
        self.close_connection = True
        self.server.abiertos += 1
        limite = time.time() + 3600  # una conexión dura a lo sumo una hora; la ventana se reconecta
        try:
            self.wfile.write(b": conectado\n\n")
            self.wfile.flush()
            while time.time() < limite:
                evs, perdidos = self.server.bus.tomar(s, espera=15)
                if perdidos:
                    self.wfile.write(f"event: perdidos\ndata: {perdidos}\n\n".encode())
                for ev in evs:
                    self.wfile.write(eventos.formato_sse(ev))
                if not evs and not perdidos:
                    self.wfile.write(b": latido\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            self.server.bus.soltar(s)
            self.server.abiertos -= 1
            self.server.ultimo = time.time()

    do_GET = do_POST = do_PUT = do_DELETE = do_OPTIONS = do_PATCH = do_HEAD = _atender


LISTADOS = {"/v1/aprobaciones", "/v1/conexiones", "/v1/capacidades", "/v1/capacidades/programas", "/v1/solicitudes", "/v1/conversaciones", "/v1/maquina", "/v1/capacidades/{cap}/agentes", "/v1/agentes/{n}/capacidades", "/v1/tareas", "/v1/actividad", "/v1/memoria/notas", "/v1/memoria/papelera", "/v1/agentes", "/v1/agentes/{n}/permisos",
            "/v1/agentes/{n}/personas",
            "/v1/motores", "/v1/motores/{m}/sesion"}  # NexOS 10g: ?todos=1 y ?cuenta=<id>; cada ruta rechaza los demás


def _vigilar_padre():
    """Fase 9: si la app lo lanzó (ECO_APP_PADRE = pid de la app), el servicio se cierra cuando la app muere, aunque la maten
    sin que llegue a cerrarlo (señal, cuelgue). Sin esa variable (latido, pruebas), no hace nada."""
    try:
        padre = int(os.environ.get("ECO_APP_PADRE", "0"))
    except ValueError:
        return
    if padre <= 1:
        return

    def mirar():
        while True:
            time.sleep(2)
            if os.getppid() != padre:
                os._exit(0)
    threading.Thread(target=mirar, daemon=True, name="eco-padre").start()


def main(argv):
    """eco servicio iniciar --huella <hex> | iniciar --llave-stdin | correr [--puerto N] | estado | raiz-app"""
    from ..comun.salida import ErrorUso
    if argv[:1] == ["raiz-app"]:  # fase 9: la raíz del equipo de la app (la carpeta por usuario del aislamiento)
        from ..comun import aislamiento
        print(os.path.join(aislamiento.crear_carpeta_usuario(), "equipo"))
        return 0
    raiz = os.environ.get("ECO_RAIZ")
    if raiz and not config.hay_equipo(raiz):  # fase 9: app recién instalada, antes del asistente
        os.makedirs(raiz, mode=0o700, exist_ok=True)
        cfg = config.Cfg(config.base_asistente(os.path.abspath(raiz)), os.path.abspath(raiz))
        for d in ("registro", "servicio"):
            os.makedirs(cfg.r(d), mode=0o700, exist_ok=True)
    else:
        cfg = config.cargar()
    if argv[:1] == ["iniciar"] and "--llave-stdin" in argv:
        # fase 9: la app pasa la llave por la entrada estándar (nunca en argumentos); aquí solo se calcula y guarda su huella
        if os.environ.get("ECO_AGENTE"):
            from ..comun.salida import Negado
            raise Negado("la llave del dueño la carga la app; un agente no puede")
        llave = sys.stdin.read().strip()
        if not 32 <= len(llave) <= 512 or any(c.isspace() for c in llave):
            raise ErrorUso("la llave del dueño llega por la entrada estándar: de 32 a 512 caracteres, sin espacios")
        llave_dueno.guardar_huella(cfg, llave_dueno.huella_de(llave))
        print("huella de la llave del dueño guardada (la llave no se guarda en el núcleo)")
        return 0
    if argv[:1] == ["iniciar"]:
        if "--huella" not in argv:
            raise ErrorUso("uso: eco servicio iniciar --huella <sha256 de la llave del dueño>")
        if os.environ.get("ECO_AGENTE"):
            from ..comun.salida import Negado
            raise Negado("la llave del dueño la carga la app; un agente no puede")
        h = argv[argv.index("--huella") + 1]
        llave_dueno.guardar_huella(cfg, h)
        print("huella de la llave del dueño guardada (solo la huella; la llave no pasa por el núcleo)")
        return 0
    if argv[:1] == ["correr"]:
        _vigilar_padre()
        from ..instalador import actualizar  # E5: el catálogo firmado se comprueba al arrancar
        kit_propio = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
        for kit in dict.fromkeys([kit_propio, cfg.r("kit")]):
            motivo = actualizar.verificar_catalogo(kit) if os.path.isdir(kit) else ""
            if motivo:
                anotar(cfg.r("registro", "servicio.log"), f"NO ARRANCA (E5): {motivo} en {kit}")
                from ..comun.salida import Negado
                raise Negado(f"no arranco: {motivo} (E5). Reinstala la app o vuelve a la versión anterior.")
        if not llave_dueno.huella_guardada(cfg):
            raise ErrorUso("falta la huella de la llave del dueño: primero `eco servicio iniciar --huella <hex>`")
        puerto = int(argv[argv.index("--puerto") + 1]) if "--puerto" in argv else 0
        dev = [os.environ["ECO_ORIGEN_DEV"]] if os.environ.get("ECO_ORIGEN_DEV") else []
        interfaz = argv[argv.index("--interfaz") + 1] if "--interfaz" in argv else None   # pedido 5: la carpeta app/dist
        if interfaz and not os.path.isfile(os.path.join(interfaz, "index.html")):
            raise ErrorUso("--interfaz: la carpeta de la interfaz compilada (con index.html)")
        inactivo = argv[argv.index("--inactivo-min") + 1] if "--inactivo-min" in argv else None
        tema = argv[argv.index("--tema") + 1] if "--tema" in argv else None   # 10g: la paleta de la instalación
        if tema and (not interfaz or not tema.endswith(".css") or not os.path.isfile(tema)):
            raise ErrorUso("--tema: un archivo .css, y solo junto con --interfaz")
        if inactivo is not None and not (inactivo.isdigit() and 1 <= int(inactivo) <= 1440):
            raise ErrorUso("--inactivo-min: de 1 a 1440")
        Servidor(cfg.raiz, puerto, origenes_extra=dev, interfaz=interfaz, inactivo_min=inactivo, tema=tema).arrancar()
        return 0
    if argv[:1] == ["pase"]:
        # pedido 5: un pase de un solo uso para abrir la interfaz web; lo pide el lanzador, nunca un agente
        if os.environ.get("ECO_AGENTE"):
            from ..comun.salida import Negado
            raise Negado("el pase para abrir la app lo pide el lanzador; un agente no puede")
        ruta = argv[argv.index("--ruta") + 1] if "--ruta" in argv and argv.index("--ruta") + 1 < len(argv) else None
        try:
            with open(cfg.r("servicio.json")) as f:
                puerto = int(json.load(f)["puerto"])
        except (OSError, ValueError, KeyError):
            print("el servicio no está corriendo: arráncalo con `eco servicio correr --interfaz <carpeta>`", file=sys.stderr)
            return 1
        try:
            pase = web.nuevo_pase(cfg, ruta)
        except ValueError as ex:
            raise ErrorUso(f"--ruta: {ex}")
        print(f"http://127.0.0.1:{puerto}/abrir?pase={pase}")
        return 0
    if argv[:1] == ["estado"]:
        try:
            with open(cfg.r("servicio.json")) as f:
                print(f.read())
            return 0
        except OSError:
            print("el servicio no está corriendo")
            return 1
    print("uso: eco servicio iniciar --huella <hex> | correr [--puerto N] [--interfaz <carpeta> [--tema <archivo.css>]] [--inactivo-min N] | "
          "pase [--ruta /equipo/<agente>] | estado", file=sys.stderr)
    return 2
