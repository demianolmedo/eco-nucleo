"""Eventos del núcleo para la ventana (SSE, PLAN 2.4).

Tipos: cerebro.busqueda, cerebro.nota, agente.estado, a2a.mensaje, aprobacion.nueva, aprobacion.resuelta,
plan.avance, tarea.cambio.

- Las acciones del servicio publican directo (aprobacion.resuelta, plan.avance, tarea.cambio).
- Un vigía (Vigia) mira cada 2 s los registros del kit y convierte lo nuevo en eventos: a2a.log, permisos.json,
  pistas.jsonl, el estado de cada agente, las notas del cerebro y las tareas fijas. Solo lee.
- Topes (E14): cada suscriptor tiene una cola de 200 eventos (si se llena, se descartan los más viejos y se avisa con
  `perdidos`); hay un máximo de suscriptores a la vez.
"""
import collections, json, os, re, threading, time

TIPOS = ("cerebro.busqueda", "cerebro.nota", "agente.estado", "a2a.mensaje", "aprobacion.nueva", "aprobacion.resuelta",
         "plan.avance", "tarea.cambio",
         "agente.creado", "agente.cambiado", "borrador.listo", "permisos.ampliados",   # NexOS, pedido 8 (y los del MCP, pedido 7)
         "motor.instalar",          # fase 5: el avance de la instalación del motor (sin él, la instalación real se cortaba)
         "app.ir_a")                # el "Ver" de la isla con la app abierta (panel/app-ir-a.json)
# Todo `publicar("<tipo>", ...)` del núcleo tiene que estar acá: lo controla test_eventos_tipos.Auditoria.
# Los que el MCP deja en registro/eventos-externos.jsonl (corre en otro proceso) y el vigía reenvía tal cual
EXTERNOS = ("agente.creado", "agente.cambiado", "borrador.listo", "permisos.ampliados", "tarea.cambio")
COLA_MAX = 200
SUSCRIPTORES_MAX = 8


class Bus:
    def __init__(self):
        self.lock = threading.Lock()
        self.subs = []
        self.n = 0

    def publicar(self, tipo, datos):
        if tipo not in TIPOS:
            raise ValueError(f"evento desconocido: {tipo}")
        with self.lock:
            self.n += 1
            ev = {"id": self.n, "tipo": tipo, "t": time.time(), "datos": datos}
            for s in self.subs:
                if len(s["cola"]) >= COLA_MAX:
                    s["cola"].popleft()
                    s["perdidos"] += 1
                s["cola"].append(ev)
                s["hay"].set()
        return ev

    def suscribir(self):
        with self.lock:
            if len(self.subs) >= SUSCRIPTORES_MAX:
                return None
            s = {"cola": collections.deque(), "hay": threading.Event(), "perdidos": 0}
            self.subs.append(s)
            return s

    def soltar(self, s):
        with self.lock:
            if s in self.subs:
                self.subs.remove(s)

    def tomar(self, s, espera=15):
        """Eventos pendientes del suscriptor (lista; vacía si pasó la espera)."""
        s["hay"].wait(espera)
        with self.lock:
            evs = list(s["cola"])
            s["cola"].clear()
            s["hay"].clear()
            perdidos, s["perdidos"] = s["perdidos"], 0
        return evs, perdidos


def formato_sse(ev):
    return f"id: {ev['id']}\nevent: {ev['tipo']}\ndata: {json.dumps(ev['datos'], ensure_ascii=False)}\n\n".encode()


A2A = re.compile(r"^(\S+ \S+) ACEPTADO de=(\S+) para=(\S+) id=(\d+)(?: respuesta-a=\d+)? :: (.*?)(?: \[identidad no verificada\])?$")


class Vigia(threading.Thread):
    """Lee los registros del kit y publica lo nuevo. No escribe nada."""

    def __init__(self, cfg, bus, cada=2.0):
        super().__init__(daemon=True, name="eco-eventos")
        self.cfg, self.bus, self.cada = cfg, bus, cada
        self.parar = threading.Event()
        self.pos = {}
        self.estados = {}
        self.pedidos = None
        self.notas = None
        self.tareas = None

    def _nuevas_lineas(self, ruta):
        try:
            tam = os.path.getsize(ruta)
        except OSError:
            self.pos[ruta] = 0  # todavía no existe: cuando aparezca, se lee desde el principio
            return []
        ini = self.pos.get(ruta)
        if ini is None or ini > tam:
            self.pos[ruta] = tam if ini is None else 0  # al arrancar no se repite la historia; si rotó, desde el principio
            return []
        with open(ruta, errors="ignore") as f:
            f.seek(ini)
            datos = f.read(256 * 1024)
            self.pos[ruta] = f.tell()
        return datos.splitlines()

    def una_vuelta(self):
        cfg = self.cfg
        for l in self._nuevas_lineas(cfg.r("registro", "a2a.log")):
            m = A2A.match(l)
            if m:
                self.bus.publicar("a2a.mensaje", {"de": m.group(2), "para": m.group(3), "id": int(m.group(4)), "asunto": m.group(5)[:120]})
        for l in self._nuevas_lineas(cfg.r("registro", "eventos-externos.jsonl")):   # pedido 8: lo que cambió el MCP
            try:
                d = json.loads(l)
            except ValueError:
                continue
            if isinstance(d, dict) and d.get("tipo") in EXTERNOS and isinstance(d.get("datos"), dict):
                self.bus.publicar(d["tipo"], {k: v for k, v in d["datos"].items() if isinstance(v, (str, int, float, bool)) or v is None})
        for l in self._nuevas_lineas(cfg.r("registro", "pistas.jsonl")):
            try:
                d = json.loads(l)
                self.bus.publicar("cerebro.busqueda", {"agente": d.get("agente"), "punteros": len(d.get("punteros") or [])})
            except ValueError:
                pass
        try:
            with open(cfg.r("registro", "permisos.json")) as f:
                ped = json.load(f).get("pedidos", {})
        except (OSError, ValueError):
            ped = {}
        estados = {k: p.get("estado") for k, p in ped.items()}
        if self.pedidos is not None:
            for k, e in estados.items():
                if k not in self.pedidos and e == "abierto":
                    self.bus.publicar("aprobacion.nueva", {"id": k, "agente": ped[k].get("agente")})
                elif k in self.pedidos and self.pedidos[k] == "abierto" and e != "abierto":
                    self.bus.publicar("aprobacion.resuelta", {"id": k, "estado": e})
        self.pedidos = estados
        from ..mac import despiertos, sesion
        from ..comun import apedido
        for n in cfg.nombres():
            try:
                e = apedido.estado(cfg, n)  # NexOS pedido 6: a pedido, el estado sale de los turnos y la cola
                if e is None:
                    e = despiertos.estado_de(cfg, n)
                    e = sesion.estado_contrato(cfg, n) if e == "despierto" else e
            except Exception:
                e = "caido"
            if self.estados.get(n) != e:
                if n in self.estados:
                    self.bus.publicar("agente.estado", {"agente": n, "estado": e})
                self.estados[n] = e
        notas = {}
        for base, _, archs in os.walk(cfg.r("cerebro")):
            for a in archs:
                if a.endswith(".md"):
                    p = os.path.join(base, a)
                    try:
                        notas[p] = os.path.getmtime(p)
                    except OSError:
                        pass
        if self.notas is not None:
            for p, m in notas.items():
                if self.notas.get(p) != m:
                    self.bus.publicar("cerebro.nota", {"ruta": os.path.relpath(p, cfg.raiz)})
        self.notas = notas
        try:
            with open(cfg.r("registro", "tareas-fijas.json")) as f:
                tareas = json.load(f)
        except (OSError, ValueError):
            tareas = {}
        firma = {k: json.dumps(v, sort_keys=True) for k, v in tareas.items()}
        if self.tareas is not None and firma != self.tareas:
            for k in set(firma) | set(self.tareas):
                if firma.get(k) != self.tareas.get(k):
                    self.bus.publicar("tarea.cambio", {"id": k, "existe": k in firma})
        self.tareas = firma

    def run(self):
        while not self.parar.is_set():
            try:
                self.una_vuelta()
            except Exception:
                pass
            self.parar.wait(self.cada)
