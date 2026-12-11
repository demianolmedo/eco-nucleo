/**
 * Único punto de la ventana que habla con el núcleo. Valida con zod TODO lo que sale y TODO lo que entra.
 * Elige el núcleo con la variable VITE_NUCLEO: "doble" (por defecto en la fase 2, sin red) o "real"
 * (HTTP solo a 127.0.0.1, con la llave del dueño; lo conecta la fase 3).
 * Nunca registra el cuerpo de un pedido ni de una respuesta: pueden llevar datos del usuario o una llave.
 */
import { z } from "zod";
import { crearDoble, type OpcionesDoble } from "./doble";
import { crearDobleAsistente, type BanderasAsistente } from "./doble-asistente";
import { crearDobleCuentas, type BanderasCuentas } from "./doble-cuentas";
import { crearIslaDoble } from "./doble-isla";
import { conversacionDoble } from "./doble-conversaciones";
import {
  AccionAgente, AccionTarea, Ajustes, Cuenta, Credencial, Decision, NotaCompleta, NuevaTarea, Significado, Tarea, Equipo, ESQUEMA_DE, Estado, Evento, Ficha, Herramienta, Listado, Motor, NombreAgente, ParamsListado,
  PlanPropuesto, PlanCapacidad, BorradorAgente, Solicitud, EnLaIsla, ConversacionDetalle, AjustesMaquina, SesionConexion, type Recurso, type RespuestaListado, type TipoDe,
  BotValidado, CambioAsistente, Detectado, EstadoAsistente, Instalacion, PruebaInstalacion, SesionMotor, SesionCodex, Plantilla, PlantillaResumen, CupoCuenta, CuentaAgente,
} from "./esquemas";

export class ErrorNucleo extends Error {
  /** `estado` y `cuerpo`: la respuesta del núcleo cuando no fue 2xx (por ejemplo, el 409 de "Deshacer todo" con su lista de cambios). */
  constructor(public tipo: "red" | "respuesta" | "pedido" | "auth", mensaje: string, public estado?: number, public cuerpo?: unknown) { super(mensaje); this.name = "ErrorNucleo"; }
}

export interface Transporte {
  get(ruta: string, consulta?: URLSearchParams): Promise<unknown>;
  post(ruta: string, cuerpo: unknown): Promise<unknown>;
  put?(ruta: string, cuerpo: unknown): Promise<unknown>;
  borrar?(ruta: string): Promise<unknown>;
  /** Eventos del núcleo (SSE). Devuelve la función para dejar de escuchar. */
  eventos?(alLlegar: (e: unknown) => void): () => void;
}

/** Transporte real: solo 127.0.0.1; el puerto y la llave los da Tauri desde el llavero (fase 3).
 * Modo web (NexOS, pedido 5): `llave` es null. La página la sirve el propio servicio, así que los pedidos van al mismo origen y
 * los autentica la cookie de sesión (HttpOnly: este código no la ve). Nunca hay una llave en la página ni en la URL. */
export function transporteReal(puerto: number | (() => Promise<number>), llave: (() => Promise<string>) | null): Transporte {
  const valido = (n: number) => Number.isInteger(n) && n >= 1024 && n <= 65535;
  if (typeof puerto === "number" && !valido(puerto)) throw new ErrorNucleo("pedido", "puerto inválido");
  // dentro de Tauri el puerto llega cuando el núcleo terminó de arrancar (nucleo_conexion): se pide una vez y se recuerda
  let cacheBase: Promise<string> | null = null;
  const baseDe = () => (cacheBase ??= (async () => {
    const n = typeof puerto === "number" ? puerto : await puerto();
    if (!valido(n)) throw new ErrorNucleo("pedido", "puerto inválido");
    return llave ? `http://127.0.0.1:${n}` : window.location.origin;   // modo web: el mismo origen que sirvió la página (la cookie es de ese origen)
  })().catch((e) => { cacheBase = null; throw e; }));
  const auth = async (): Promise<Record<string, string>> => (llave ? { Authorization: `Bearer ${await llave()}` } : {});
  const credenciales: RequestCredentials = llave ? "omit" : "same-origin";
  async function pedir(ruta: string, init: RequestInit): Promise<unknown> {
    let r: Response;
    const base = await baseDe();
    try {
      r = await fetch(base + ruta, { ...init, headers: { ...init.headers, ...(await auth()) }, credentials: credenciales, redirect: "error" });
    } catch { throw new ErrorNucleo("red", "sin conexión con el núcleo"); }
    if (r.status === 401) throw new ErrorNucleo("auth", llave ? "llave rechazada" : "la sesión venció: vuelve a abrir la app desde el escritorio");
    if (!r.ok) {
      let cuerpo: unknown;
      try { if ((r.headers.get("content-type") ?? "").startsWith("application/json")) cuerpo = await r.json(); } catch { /* sin cuerpo legible */ }
      throw new ErrorNucleo("respuesta", `estado ${r.status}`, r.status, cuerpo);
    }
    const tipo = r.headers.get("content-type") ?? "";
    if (!tipo.startsWith("application/json")) throw new ErrorNucleo("respuesta", "tipo inesperado");
    return r.json();
  }
  return {
    get: (ruta, consulta) => pedir(ruta + (consulta?.toString() ? "?" + consulta : ""), { method: "GET" }),
    post: (ruta, cuerpo) => pedir(ruta, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo) }),
    put: (ruta, cuerpo) => pedir(ruta, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo) }),
    borrar: (ruta) => pedir(ruta, { method: "DELETE" }),
    // SSE con fetch (EventSource no deja mandar la llave en un encabezado). Se reconecta a los 2 s si se corta.
    eventos(alLlegar) {
      let vivo = true, ctl: AbortController | null = null;
      (async function bucle() {
        while (vivo) {
          try {
            ctl = new AbortController();
            const r = await fetch((await baseDe()) + "/v1/eventos", { headers: { ...(await auth()), Accept: "text/event-stream" }, signal: ctl.signal, credentials: credenciales });
            const lector = r.body!.pipeThrough(new TextDecoderStream()).getReader();
            let resto = "";
            for (;;) {
              const { value, done } = await lector.read(); if (done) break;
              resto += value;
              const bloques = resto.split("\n\n"); resto = bloques.pop() ?? "";
              for (const b of bloques) {
                const lineas = b.split("\n");
                const tipo = lineas.find((l) => l.startsWith("event:"))?.slice(6).trim();
                const datos = lineas.filter((l) => l.startsWith("data:")).map((l) => l.slice(5).trim()).join("\n");
                if (tipo && datos) { try { alLlegar({ ...JSON.parse(datos), tipo }); } catch { /* evento que no es JSON: se ignora */ } }
              }
            }
          } catch { /* corte: se reintenta */ }
          if (vivo) await new Promise((ok) => setTimeout(ok, 2000));
        }
      })();
      return () => { vivo = false; ctl?.abort(); };
    },
  };
}

/** Transporte doble: el núcleo de mentira detrás de las mismas rutas. */
export function transporteDoble(op?: OpcionesDoble & { asistente?: BanderasAsistente; cuentas?: BanderasCuentas; islaEspera?: boolean }): Transporte & { doble: ReturnType<typeof crearDoble> } {
  const d = crearDoble(op);
  const isla = crearIslaDoble({ espera: op?.islaEspera });
  // NexOS (fase C3): lo que se aprueba queda como solicitud y se aplica con el sí de la isla
  const conIsla = (tipo: "plan" | "asignar" | "aceptar" | "deshacer" | "aprobacion" | "tarea", titulo: string, detalle: string[], accion: () => unknown) =>
    op?.apedido ? Promise.resolve(isla.solicitar(tipo, titulo, detalle, accion)) : Promise.resolve(accion());
  const asis = crearDobleAsistente(op?.asistente ?? {});
  const cue = crearDobleCuentas(op?.cuentas ?? {});
  const tarde = <T,>(f: () => T, ms = op?.espera ?? 0) => new Promise<T>((ok, mal) => setTimeout(() => { try { ok(f()); } catch (e) { mal(new ErrorNucleo("respuesta", String((e as Error).message).slice(0, 60))); } }, ms));
  const falla = (e: unknown) => Promise.reject(e instanceof ErrorNucleo ? e : new ErrorNucleo("respuesta", "el núcleo rechazó el pedido"));
  return {
    doble: d,
    put(ruta, cuerpo) {
      const m = /^\/v1\/agentes\/([a-z0-9-]+)\/ficha$/.exec(ruta);
      if (m) return d.guardarFicha(m[1], cuerpo).catch(falla);
      const nm = /^\/v1\/memoria\/notas\/(N-\d+)$/.exec(ruta);
      if (nm) return d.editarNota(nm[1], (cuerpo as { texto: string }).texto).catch(falla);
      if (ruta === "/v1/ajustes") return d.guardarAjustes(cuerpo as never);
      if (ruta === "/v1/asistente") return tarde(() => asis.guardar(cuerpo as never), 0);
      const dc = /^\/v1\/capacidades\/([a-z0-9][a-z0-9._-]{0,60})\/agentes$/.exec(ruta);
      if (dc) return tarde(() => d.asignaciones.dar(dc[1], cuerpo as never));
      if (ruta === "/v1/capacidades/asignaciones") return tarde(() => {
        const cambios = (cuerpo as { cambios: { capacidad: string; agente?: string; dar?: boolean; todos?: boolean }[] }).cambios;
        const p = d.asignaciones.preparar(cambios);
        return isla.solicitar("asignar", cambios.length > 1 ? `Confirmar ${cambios.length} cambios` : p.lineas[0], p.lineas, p.aplicar);
      });
      if (ruta === "/v1/maquina/ajustes" && typeof (cuerpo as { nombres_archivos?: boolean }).nombres_archivos === "boolean") return tarde(() => {
        const v = (cuerpo as { nombres_archivos: boolean }).nombres_archivos;
        if (v === d.maquina.ajustes().nombres_archivos) return { nombres_archivos: v, sin_cambios: true };
        return isla.solicitar("vigia", v ? "Nexo ve los nombres de tus archivos" : "Nexo deja de ver los nombres de tus archivos",
          [v ? "Al motor de la nube le llegan los nombres de lo que bajas y guardas" : "Al motor le llega solo cuántos archivos llegaron, sin sus nombres"], () => d.maquina.ponerNombres(v));
      });
      if (ruta === "/v1/maquina/ajustes") return tarde(() => {
        const activo = (cuerpo as { activo: boolean }).activo;
        if (activo === d.maquina.ajustes().activo) return { activo, sin_cambios: true };
        return isla.solicitar("vigia", activo ? "Nexo mira el equipo" : "Nexo deja de mirar el equipo",
          activo ? ["Anota qué apps usas, qué se instala, los errores, la red, los USB y las descargas, en este equipo", "No sale del equipo"]
            : ["Deja de anotar lo que pasa en el equipo", "Lo que ya anotó queda hasta que lo borres"], () => d.maquina.poner(activo));
      });
      if (ruta === "/v1/cupo") return tarde(() => cue.cupoCambio(cuerpo as { umbral?: number; automatico?: boolean }));
      const ce = /^\/v1\/cuentas\/([a-z0-9-]+)$/.exec(ruta);
      if (ce) return tarde(() => cue.editar(ce[1], cuerpo as never));
      return falla(new ErrorNucleo("pedido", "ruta desconocida"));
    },
    borrar(ruta) {
      const sxb = /^\/v1\/conexiones\/([a-z0-9-]+)\/sesion$/.exec(ruta);
      if (sxb) return tarde(() => cue.sesionPanel.cancelar(sxb[1]));
      const cq = /^\/v1\/cuentas\/([a-z0-9-]+)$/.exec(ruta);
      if (cq) return tarde(() => cue.quitar(cq[1]));
      const nm = /^\/v1\/memoria\/notas\/(N-\d+)$/.exec(ruta);
      return nm ? d.olvidarNota(nm[1]).catch(falla) : Promise.resolve({ ok: true });
    },
    eventos(alLlegar) {
      const f = (e: Event) => alLlegar(JSON.parse(JSON.stringify((e as CustomEvent).detail)));
      d.equipoD.eventos.addEventListener("evento", f);
      return () => d.equipoD.eventos.removeEventListener("evento", f);
    },
    get(ruta, consulta) {
      // C2/C4: las capacidades de un agente y los agentes de una capacidad (listados del doble)
      const ca2 = /^\/v1\/agentes\/([a-z0-9-]+)\/capacidades$/.exec(ruta), ac2 = /^\/v1\/capacidades\/([a-z0-9][a-z0-9._-]{0,60})\/agentes$/.exec(ruta);
      if (ca2 || ac2) {
        const q = consulta ?? new URLSearchParams();
        const filtros: Record<string, string> = {};
        q.forEach((v, k) => { if (!["pagina", "por_pagina", "buscar", "orden"].includes(k)) filtros[k] = v; });
        if (ca2) filtros.agente = ca2[1]; else filtros.cap = ac2![1];
        return d.listar(ca2 ? "capacidades-agente" : "agentes-capacidad", { pagina: Number(q.get("pagina") ?? 1), por_pagina: Number(q.get("por_pagina") ?? 25) as 25,
          buscar: q.get("buscar") ?? "", orden: q.get("orden") ?? undefined, filtros });
      }
      if (ruta === "/v1/maquina/ajustes") return tarde(() => d.maquina.ajustes());
      const sxg = /^\/v1\/conexiones\/([a-z0-9-]+)\/sesion$/.exec(ruta);
      if (sxg) return tarde(() => cue.sesionPanel.estado(sxg[1]));
      const cv = /^\/v1\/conversaciones\/([a-z0-9][a-z0-9-]{0,50})$/.exec(ruta);
      if (cv) return tarde(() => { const c = conversacionDoble(cv[1]); if (!c) throw new Error("404 no existe"); return c; });
      const so = /^\/v1\/solicitudes\/(s-[0-9a-f]{12})$/.exec(ruta);
      if (so) return isla.obtener(so[1]).catch(falla);
      const fm = /^\/v1\/agentes\/([a-z0-9-]+)\/(ficha|permisos|personas)$/.exec(ruta);
      if (fm && fm[2] === "ficha") return d.ficha(fm[1]).catch(falla);
      if (ruta === "/v1/papelera") return d.papelera();
      const nm = /^\/v1\/memoria\/notas\/(N-\d+)$/.exec(ruta);
      if (nm) return d.nota(nm[1]).catch(falla);
      if (ruta === "/v1/memoria/significado") return d.significado();
      if (ruta === "/v1/ajustes") return d.ajustes();
      if (ruta === "/v1/asistente") return tarde(() => asis.estado());
      if (ruta === "/v1/plantillas") return tarde(() => asis.plantillas());
      if (ruta === "/v1/cuentas") return tarde(() => cue.cuentas());
      const cc = /^\/v1\/cuentas\/([a-z0-9-]+)\/cupo$/.exec(ruta);
      if (cc) return tarde(() => cue.cupo(cc[1]));
      const ca = /^\/v1\/agentes\/([a-z0-9-]+)\/cuenta$/.exec(ruta);
      if (ca) return tarde(() => cue.agente(ca[1]));
      const pl = /^\/v1\/plantillas\/([a-z-]+)$/.exec(ruta);
      if (pl) return tarde(() => asis.plantilla(pl[1]));
      if (ruta === "/v1/motores/claude/instalar") return tarde(() => asis.instalacion(), 0);
      if (ruta === "/v1/motores/claude/sesion") return tarde(() => asis.sesionEstado(), 0);
      if (ruta === "/v1/motores/codex/sesion") return tarde(() => cue.sesionCodex(consulta?.get("cuenta") ?? "principal"), 0);
      if (ruta === "/v1/motores" && consulta?.get("todos") === "1") return tarde(() => cue.motoresTodos(asis.motor()));
      if (ruta === "/v1/motores") return tarde(() => [asis.motor()]);
      const m = /^\/v1\/(estado|motores|equipo|herramientas|cuentas|aprobaciones|tareas|memoria\/notas|memoria\/entidades|memoria\/papelera|actividad|agentes|conexiones|capacidades|capacidades\/programas|conversaciones|maquina)$/.exec(ruta) ?? (fm ? [ruta, fm[2]] : null);
      if (!m) return Promise.reject(new ErrorNucleo("pedido", "ruta desconocida"));
      const r = m[1];
      if (r === "estado") return d.estado();
      if (r === "motores") return d.motores();
      if (r === "equipo") return d.equipo();
      if (r === "herramientas") return d.herramientas();
      if (r === "cuentas") return d.cuentas();
      const q = consulta ?? new URLSearchParams();
      const filtros: Record<string, string> = {};
      q.forEach((v, k) => { if (!["pagina", "por_pagina", "buscar", "orden"].includes(k)) filtros[k] = v; });
      if (fm) filtros.agente = fm[1];
      const recurso = (r === "memoria/notas" ? "notas" : r === "memoria/entidades" ? "entidades" : r === "memoria/papelera" ? "papelera-notas" : r === "capacidades/programas" ? "programas" : r) as Recurso;
      return d.listar(recurso, {
        pagina: Number(q.get("pagina") ?? 1), por_pagina: Number(q.get("por_pagina") ?? 25) as 25,
        buscar: q.get("buscar") ?? "", orden: q.get("orden") ?? undefined, filtros,
      });
    },
    post(ruta, cuerpo) {
      const c = (cuerpo ?? {}) as Record<string, string>;
      if (ruta === "/v1/agentes") return d.crearAgente(cuerpo).catch(falla);
      // NexOS, motores a pedido: el motor se baja por la puerta (tarjeta en la isla; lo instala el sistema)
      if (ruta === "/v1/capacidades/solicitudes" && (cuerpo as { capacidades?: string[] }).capacidades?.[0] === "motor-codex")
        return tarde(() => isla.solicitar("instalar", "Instalar Codex", ["Codex (motor, del fabricante)", "Pesa 120 MB para bajar"], () => cue.bajarCodex(),
          [{ estado: "en_cola" }, ...[10, 20, 30, 40, 50, 60, 70, 80, 90].map((avance) => ({ estado: "instalando" as const, etapa: "bajando" as const, avance })), { estado: "instalando", etapa: "aplicando" }]));
      const sx = /^\/v1\/conexiones\/([a-z0-9-]+)\/sesion(\/codigo)?$/.exec(ruta);
      if (sx && sx[2]) return tarde(() => cue.sesionPanel.codigo(sx[1], (cuerpo as { codigo: string }).codigo));
      if (sx) return tarde(() => isla.solicitar("sesion", `Iniciar sesión: ${sx[1]}`, ["Se abre el inicio de sesión oficial"], () => cue.sesionPanel.abrir(sx[1])));
      if (ruta === "/v1/capacidades/solicitudes") return tarde(() => {
        const p = d.asignaciones.prepararC3(cuerpo as never);
        return isla.solicitar((cuerpo as { accion: "instalar" }).accion, p.titulo, p.lineas, p.aplicar, p.pasos);
      });
      const of = /^\/v1\/capacidades\/([a-z0-9][a-z0-9._-]{0,60})\/ofrecer$/.exec(ruta);
      if (of) return tarde(() => d.asignaciones.ofrecer(of[1]), 0);
      const ci = /^\/v1\/capacidades\/([a-z0-9][a-z0-9._-]{0,60})\/instalar$/.exec(ruta);
      if (ci) return tarde(() => d.pedirInstalar(ci[1]));
      const acp = /^\/v1\/capacidades\/([a-z0-9][a-z0-9._-]{0,60})\/aceptar$/.exec(ruta);
      if (acp) return tarde(() => { const c = d.asignaciones.puedeAceptar(acp[1]); return conIsla("aceptar", `Aceptar la skill ${c.nombre}`, [], () => d.asignaciones.aceptar(acp[1])); });
      const sc = /^\/v1\/solicitudes\/(s-[0-9a-f]{12})\/cancelar$/.exec(ruta);
      if (sc) return tarde(() => isla.solicitar("cancelar", `Cancelar: ${isla.titulo(sc[1])}`, ["Se detiene lo que está haciendo el sistema"], () => isla.pararCambio(sc[1])));
      const sd = /^\/v1\/solicitudes\/(s-[0-9a-f]{12})\/descartar$/.exec(ruta);
      if (sd) return tarde(() => isla.descartar(sd[1]), 0);
      if (ruta === "/v1/maquina/borrar") return tarde(() => {
        const que = (cuerpo as { borrar: string }).borrar;
        return isla.solicitar("vigia_borrar", que === "todo" ? "Borrar lo que Nexo anotó del equipo" : `Borrar lo anotado el ${que}`,
          ["No se puede deshacer", "Nexo deja de recordarlo, también lo que te contestó con eso", "Los diarios del cerebro quedan: se borran aparte",
            "Lo que ya te contestó un motor de la nube queda en la conversación de ese motor"], () => d.maquina.borrar(que));
      });
      if (ruta === "/v1/capacidades/refrescar") return tarde(() => ({ pedido: true }), 0);
      const ac = /^\/v1\/agentes\/([a-z0-9-]+)\/accion$/.exec(ruta);
      if (ac) return d.accion(ac[1], c.accion).catch(falla);
      if (ruta === "/v1/plan/aprobar" && asis.esSuHuella(c.huella)) return tarde(() => asis.aprobar());
      if (ruta === "/v1/plan/aprobar" && cue.esSuHuella(c.huella)) return tarde(() => conIsla("plan", "Confirmar el cambio de cuentas", [], () => cue.aprobar(c.huella)));
      if (ruta === "/v1/plan/aprobar" && d.asignaciones.esSuHuella(c.huella)) return tarde(() => d.asignaciones.aprobar(c.huella));
      if (ruta === "/v1/cuentas") return tarde(() => cue.sumar(cuerpo as never));
      if (ruta === "/v1/plan/aplicar" && asis.aprobado()) return tarde(() => asis.aplicar(), 900);
      if (ruta === "/v1/plan/aprobar") return op?.apedido ? conIsla("plan", "Confirmar el cambio", [], () => d.aprobar(c.huella)) : d.aprobar(c.huella).catch(falla);
      if (ruta === "/v1/motores/claude/instalar") return tarde(() => asis.instalar());
      if (ruta === "/v1/motores/claude/sesion") return tarde(() => asis.iniciarSesion());
      if (ruta === "/v1/motores/claude/sesion/codigo") return tarde(() => asis.codigo(c.codigo));
      if (ruta === "/v1/motores/codex/sesion") return tarde(() => cue.iniciarSesionCodex(c.cuenta ?? "principal"));
      if (ruta === "/v1/telegram/validar") return tarde(() => asis.validarBot(c.agente, c.valor));
      if (ruta === "/v1/telegram/detectar") return tarde(() => asis.detectar(c.agente));
      if (ruta === "/v1/telegram/confirmar") return tarde(() => asis.confirmar(c.agente, Number(c.id)));
      if (ruta === "/v1/asistente/equipo") return tarde(() => asis.planEquipo());
      if (ruta === "/v1/asistente/probar") return tarde(() => asis.probar(), 600);
      if (ruta === "/v1/credenciales" && c.tipo !== "bot-telegram") return tarde(() => asis.guardarClave());
      if (ruta === "/v1/plan/aplicar") return Promise.resolve({ ok: true }); // en el doble, aprobar ya aplica
      if (ruta === "/v1/plan/deshacer" && (cuerpo as { todo?: boolean })?.todo) {
        if (op?.asistente?.deshacerConflicto && !(cuerpo as { forzar?: boolean }).forzar)
          return Promise.reject(new ErrorNucleo("respuesta", "estado 409", 409, { error: "la configuración cambió después de aplicar este plan", cambios: ["agente ventas: cambió funcion"] }));
        return tarde(() => asis.deshacerTodo());
      }
      if (ruta === "/v1/plan/deshacer") return op?.apedido ? conIsla("deshacer", "Deshacer el último paso", [], () => d.deshacer()) : d.deshacer();
      if (ruta === "/v1/prueba/decir") { d.equipoD.decir(c.de, c.para, c.texto); return Promise.resolve({ ok: true }); }
      const ap = /^\/v1\/aprobaciones\/(P-\d+)$/.exec(ruta);
      // A4: en NexOS darle un permiso a un agente (una vez o siempre) se confirma en la isla
      if (ap && op?.apedido && (c.decision === "una-vez" || c.decision === "siempre"))
        return conIsla("aprobacion", `Permiso ${c.decision === "siempre" ? "siempre" : "una vez"}`, [], () => d.decidir(ap[1], c.decision, "app"));
      if (ap) return d.decidir(ap[1], c.decision, (c.por as "app" | "telegram") ?? "app", (cuerpo as { ficha?: unknown }).ficha).catch(falla);
      if (ruta === "/v1/tareas" && op?.apedido) return conIsla("tarea", "Tarea nueva", [], () => d.crearTarea(cuerpo as never));   // A4
      if (ruta === "/v1/tareas") return d.crearTarea(cuerpo as never).catch(falla);
      const ta = /^\/v1\/tareas\/(T-\d+)$/.exec(ruta);
      if (ta && op?.apedido && (c.accion === "reanudar" || c.accion === "reasignar"))   // A4
        return conIsla("tarea", c.accion === "reanudar" ? "Reanudar la tarea" : "Reasignar la tarea", [], () => d.accionTarea(ta[1], c.accion, c.agente));
      if (ta) return d.accionTarea(ta[1], c.accion, c.agente).catch(falla);
      const de = /^\/v1\/memoria\/notas\/(N-\d+)\/deshacer$/.exec(ruta);
      if (de) return d.deshacerNota(de[1]);
      const re = /^\/v1\/memoria\/papelera\/(N-\d+)\/recuperar$/.exec(ruta);
      if (re) return d.recuperarNota(re[1]).catch(falla);
      if (ruta === "/v1/memoria/agregar") return d.agregarNota(c.texto ?? c.nombre_archivo ?? "").catch(falla);
      if (ruta === "/v1/memoria/significado") return d.activarSignificado(Boolean((cuerpo as { activar: boolean }).activar));
      return Promise.resolve({ ok: true });
    },
  };
}

const RUTA_DE: Record<Recurso, string> = {
  aprobaciones: "/v1/aprobaciones", tareas: "/v1/tareas", notas: "/v1/memoria/notas", actividad: "/v1/actividad", agentes: "/v1/agentes",
  permisos: "/v1/agentes/{agente}/permisos", personas: "/v1/agentes/{agente}/personas",
  entidades: "/v1/memoria/entidades", "papelera-notas": "/v1/memoria/papelera", conexiones: "/v1/conexiones", capacidades: "/v1/capacidades",
  "capacidades-agente": "/v1/agentes/{agente}/capacidades", "agentes-capacidad": "/v1/capacidades/{cap}/agentes", programas: "/v1/capacidades/programas", conversaciones: "/v1/conversaciones", maquina: "/v1/maquina",
};

function validar<T>(esquema: z.ZodType<T>, valor: unknown): T {
  const r = esquema.safeParse(valor);
  if (!r.success) throw new ErrorNucleo("respuesta", "la respuesta del núcleo no cumple el esquema");
  return r.data;
}

export function crearCliente(t: Transporte) {
  /** Fase C3: espera el sí de la isla para una solicitud. Avisa a la ventana ("Confírmalo en la isla") con un evento y
   * consulta el estado hasta que se aplica, se descarta, vence o la isla dice que no. */
  async function esperarIsla(s: Solicitud): Promise<Solicitud> {
    const avisar = (activo: boolean, sol: Solicitud) => window.dispatchEvent(new CustomEvent("eco:isla", { detail: { activo, solicitud: sol } }));
    avisar(true, s);
    try {
      const fin = Date.now() + 15 * 60_000;
      for (;;) {
        await new Promise((ok) => setTimeout(ok, 600));
        const x = validar(Solicitud, await t.get(`/v1/solicitudes/${s.id}`));
        if (x.estado === "aplicada") return x;
        if (x.estado === "en_curso") avisar(true, x);       // fase C3: el panel lo está haciendo (en cola, bajando...)
        else if (x.estado !== "esperando" && x.estado !== "aplicando") throw new ErrorNucleo("respuesta", x.motivo ?? (x.estado === "descartada" ? "cancelado" : "la isla no lo confirmó"));
        if (Date.now() > fin) throw new ErrorNucleo("respuesta", "venció sin confirmar en la isla");
      }
    } finally { avisar(false, s); }
  }
  return {
    estado: async () => validar(Estado, await t.get("/v1/estado")),
    motores: async () => validar(z.array(Motor).max(4), await t.get("/v1/motores")),
    equipo: async () => validar(Equipo, await t.get("/v1/equipo")),
    herramientas: async () => validar(z.array(Herramienta).max(500), await t.get("/v1/herramientas")).map((h) => ({ ...h, que: h.que ?? h.que_permite })),
    cuentas: async () => validar(z.array(Cuenta).max(50), await t.get("/v1/cuentas")),
    async listar<R extends Recurso>(recurso: R, params: ParamsListado): Promise<RespuestaListado<TipoDe[R]>> {
      const p = ParamsListado.safeParse(params);
      if (!p.success) throw new ErrorNucleo("pedido", "parámetros de listado inválidos");
      const q = new URLSearchParams({ pagina: String(p.data.pagina), por_pagina: String(p.data.por_pagina) });
      if (p.data.buscar) q.set("buscar", p.data.buscar);
      if (p.data.orden) q.set("orden", p.data.orden);
      for (const [k, v] of Object.entries(p.data.filtros)) if (v) q.set(k, v);
      const esquema = Listado(ESQUEMA_DE[recurso]) as unknown as z.ZodType<RespuestaListado<TipoDe[R]>>;
      let ruta = RUTA_DE[recurso];
      if (ruta.includes("{agente}")) {
        const ag = NombreAgente.safeParse(p.data.filtros.agente);
        if (!ag.success) throw new ErrorNucleo("pedido", "falta el agente");
        ruta = ruta.replace("{agente}", ag.data); q.delete("agente");
      }
      if (ruta.includes("{cap}")) {
        const cap = p.data.filtros.cap ?? "";
        if (!/^[a-z0-9][a-z0-9._-]{0,60}$/.test(cap)) throw new ErrorNucleo("pedido", "falta la capacidad");
        ruta = ruta.replace("{cap}", cap); q.delete("cap");
      }
      return validar(esquema, await t.get(ruta, q));
    },
    /** C2/C4: dar o quitar una capacidad de la isla a un agente, o dejarla "para todos". Solo el dueño: devuelve el plan
     * (que se aprueba con su llave, como todo cambio) y queda en la auditoría del núcleo. */
    async darCapacidad(cap: string, c: { agente: string; dar: boolean } | { todos: true }) {
      if (!/^[a-z0-9][a-z0-9._-]{0,60}$/.test(cap)) throw new ErrorNucleo("pedido", "capacidad inválida");
      if (!t.put) throw new ErrorNucleo("pedido", "sin escritura");
      return validar(PlanCapacidad, await t.put(`/v1/capacidades/${cap}/agentes`, c));
    },
    /** "Instalar": el núcleo no instala. Deja el pedido y la isla abre su tarjeta, que sigue pidiendo el sí del dueño. */
    async pedirInstalar(cap: string) {
      if (!/^[a-z0-9][a-z0-9._-]{0,60}$/.test(cap)) throw new ErrorNucleo("pedido", "capacidad inválida");
      return validar(z.object({ id: z.string(), pedido: z.string(), estado: z.literal("en_la_isla") }), await t.post(`/v1/capacidades/${cap}/instalar`, {}));
    },
    /** Fase I1: el dueño acepta una skill de afuera (o la que cambió). Hasta entonces no la usa nadie. */
    async aceptarCapacidad(cap: string) {
      if (!/^[a-z0-9][a-z0-9._-]{0,60}$/.test(cap)) throw new ErrorNucleo("pedido", "capacidad inválida");
      const r = await t.post(`/v1/capacidades/${cap}/aceptar`, {});
      const isla = EnLaIsla.safeParse(r);
      if (isla.success) { await esperarIsla(isla.data.solicitud); return { id: cap, aceptada: "" }; }
      return validar(z.object({ id: z.string(), aceptada: z.string() }), r);
    },
    /** Fase I1: al abrir Capacidades, que el panel vuelva a mirar el sistema (a lo sumo una vez por minuto). */
    /** Deshace "No ofrecer más": Nexo la puede volver a proponer (instalarla igual pide el sí de la isla). */
    async volverAOfrecer(cap: string) {
      if (!/^[a-z0-9][a-z0-9._-]{0,60}$/.test(cap)) throw new ErrorNucleo("pedido", "capacidad inválida");
      return validar(z.object({ id: z.string(), no_ofrecer: z.boolean() }), await t.post(`/v1/capacidades/${cap}/ofrecer`, {}));
    },
    async refrescarCapacidades() {
      return validar(z.object({ pedido: z.boolean() }), await t.post("/v1/capacidades/refrescar", {}));
    },
    async conversacion(id: string) {
      if (!/^[a-z0-9][a-z0-9-]{0,50}$/.test(id)) throw new ErrorNucleo("pedido", "conversación inválida");
      return validar(ConversacionDetalle, await t.get(`/v1/conversaciones/${id}`));
    },
    async ficha(nombre: string) {
      const n = NombreAgente.parse(nombre);
      return validar(Ficha, await t.get(`/v1/agentes/${n}/ficha`));
    },
    /** NexOS, pedido 8: el borrador que dejó un agente para ese nombre (null si no hay). */
    async borradorDe(nombre: string): Promise<BorradorAgente | null> {
      const n = NombreAgente.parse(nombre);
      try { return validar(BorradorAgente, await t.get(`/v1/agentes/${n}/borrador`)); }
      catch (e) { if (e instanceof ErrorNucleo && e.estado === 404) return null; throw e; }
    },
    /** Propone el cambio de la ficha: devuelve el plan, que el dueño aprueba con `aprobar(huella)`. */
    async guardarFicha(nombre: string, ficha: Ficha) {
      const n = NombreAgente.parse(nombre);
      const f = Ficha.safeParse(ficha);
      if (!f.success || !t.put) throw new ErrorNucleo("pedido", "ficha inválida");
      // La API recibe un subconjunto de la ficha (API.md 5): sin `nombre`, `escritura` ni la lista de permitidos del canal.
      const cuerpo: Record<string, unknown> = { identidad: f.data.identidad, rol: f.data.rol, herramientas: f.data.herramientas, nivel: f.data.nivel };
      if (f.data.canal.tipo === "telegram" && f.data.canal.via) cuerpo.canal = { via: f.data.canal.via };
      return validar(PlanPropuesto, await t.put(`/v1/agentes/${n}/ficha`, cuerpo));
    },
    async crearAgente(ficha: Ficha) {
      const f = Ficha.safeParse(ficha);
      if (!f.success) throw new ErrorNucleo("pedido", "ficha inválida");
      const { nombre, identidad, rol, herramientas, nivel } = f.data;
      return validar(PlanPropuesto, await t.post("/v1/agentes", { nombre, identidad, rol, herramientas, nivel }));
    },
    async accionAgente(nombre: string, accion: AccionAgente) {
      const n = NombreAgente.parse(nombre);
      const a = AccionAgente.parse(accion);
      return validar(PlanPropuesto, await t.post(`/v1/agentes/${n}/accion`, a === "duplicar" ? { accion: a, nombre: `${n}-copia`.slice(0, 40) } : { accion: a }));
    },
    /** Aprueba y aplica un plan (solo el dueño: la llave va en el transporte). */
    async aprobar(huella: string) {
      if (!/^[a-f0-9]{8,64}$/.test(huella)) throw new ErrorNucleo("pedido", "huella inválida");
      const r = await t.post("/v1/plan/aprobar", { huella });
      // NexOS (fase C3): la llave sola no aprueba; el núcleo deja una solicitud y la aplica él con el sí de la isla
      const isla = EnLaIsla.safeParse(r);
      if (isla.success) { await esperarIsla(isla.data.solicitud); return; }
      await t.post("/v1/plan/aplicar", {}); // API.md 6: aplica el plan aprobado vigente
    },
    async deshacer() {
      const isla = EnLaIsla.safeParse(await t.post("/v1/plan/deshacer", {}));
      if (isla.success) await esperarIsla(isla.data.solicitud);
    },
    /** Fase C3: varios cambios de Capacidades juntos, en una sola solicitud (una tarjeta en la isla). Espera el sí. */
    async asignarCapacidades(cambios: ({ capacidad: string; agente: string; dar: boolean } | { capacidad: string; todos: true })[]) {
      if (!t.put) throw new ErrorNucleo("pedido", "sin escritura");
      if (!cambios.length || cambios.length > 50 || cambios.some((c) => !/^[a-z0-9][a-z0-9._-]{0,60}$/.test(c.capacidad))) throw new ErrorNucleo("pedido", "cambios inválidos");
      const r = validar(EnLaIsla, await t.put("/v1/capacidades/asignaciones", { cambios }));
      await esperarIsla(r.solicitud);
    },
    /** Fase C3: instalar, quitar, prender o apagar (un programa entero o una parte). Espera el sí de la isla y que el
     * panel termine. `para`: lo que eligió la persona en "Lo van a usar" (sin eso, la regla de fábrica). */
    async solicitarCapacidad(c: { accion: "instalar" | "quitar" | "prender" | "apagar" | "permiso"; capacidades: string[]; programa?: string; para?: "todos" | string[];
      herramienta?: string; nivel?: "importante" | "siempre" | "apagada" }) {
      if (!c.capacidades.length || c.capacidades.some((x) => !/^[a-z0-9][a-z0-9._-]{0,60}$/.test(x))) throw new ErrorNucleo("pedido", "capacidades inválidas");
      const r = validar(EnLaIsla, await t.post("/v1/capacidades/solicitudes", { ...c, pide: "dueño" }));
      return esperarIsla(r.solicitud);
    },
    /** Lo que Nexo sabe del equipo: si mira, cuánto ocupa lo anotado y los problemas abiertos. */
    async maquinaAjustes() {
      return validar(AjustesMaquina, await t.get("/v1/maquina/ajustes"));
    },
    /** "Nexo mira el equipo": prender o apagar. Con un cambio, espera el sí de la isla. */
    async mirarEquipo(activo: boolean) {
      if (!t.put) throw new ErrorNucleo("pedido", "sin escritura");
      const r = await t.put("/v1/maquina/ajustes", { activo });
      const isla = EnLaIsla.safeParse(r);
      if (isla.success) await esperarIsla(isla.data.solicitud);
    },
    /** M1: si al motor de la nube le llegan los nombres de los archivos. Con un cambio, espera el sí de la isla. */
    async nombresArchivos(v: boolean) {
      if (!t.put) throw new ErrorNucleo("pedido", "sin escritura");
      const isla = EnLaIsla.safeParse(await t.put("/v1/maquina/ajustes", { nombres_archivos: v }));
      if (isla.success) await esperarIsla(isla.data.solicitud);
    },
    /** "Borrar lo anotado": todo o un día (AAAA-MM-DD). Espera el sí de la isla. */
    async borrarEquipo(que: "todo" | string) {
      if (que !== "todo" && !/^\d{4}-\d{2}-\d{2}$/.test(que)) throw new ErrorNucleo("pedido", "día inválido");
      await esperarIsla(validar(EnLaIsla, await t.post("/v1/maquina/borrar", { borrar: que })).solicitud);
    },
    /** M4: cancelar un cambio trabado (en cola o en curso). Arma la solicitud "cancelar" y espera el sí de la isla. */
    async cancelarCambio(id: string) {
      if (!/^s-[0-9a-f]{12}$/.test(id)) throw new ErrorNucleo("pedido", "solicitud inválida");
      await esperarIsla(validar(EnLaIsla, await t.post(`/v1/solicitudes/${id}/cancelar`, {})).solicitud);
    },
    async descartarSolicitud(id: string) {
      if (!/^s-[0-9a-f]{12}$/.test(id)) throw new ErrorNucleo("pedido", "solicitud inválida");
      return validar(Solicitud, await t.post(`/v1/solicitudes/${id}/descartar`, {}));
    },
    // ---------- fase 7 ----------
    /** Decide un pedido: "una-vez", "siempre", "no", o "aprobar" una propuesta (que devuelve un plan). Si ya estaba resuelto, no se aplica dos veces. */
    async decidir(id: string, decision: "una-vez" | "siempre" | "no" | "aprobar", ficha?: Ficha): Promise<Decision | PlanPropuesto> {
      if (!/^P-\d{1,7}$/.test(id)) throw new ErrorNucleo("pedido", "pedido inválido");
      // al aprobar una propuesta de agente, va la ficha con las correcciones del dueño
      const f = ficha ? Ficha.safeParse(ficha) : null;
      if (f && !f.success) throw new ErrorNucleo("pedido", "ficha inválida");
      // la ficha va con el mismo subconjunto que POST /v1/agentes (API.md 5)
      const fc = f?.success ? (({ nombre, identidad, rol, herramientas, nivel }) => ({ nombre, identidad, rol, herramientas, nivel }))(f.data) : null;
      const r = await t.post(`/v1/aprobaciones/${id}`, fc ? { decision, ficha: fc } : { decision });
      // auditoría final, A4: en NexOS darle un permiso a un agente se confirma en la isla
      const isla = EnLaIsla.safeParse(r);
      if (isla.success) { await esperarIsla(isla.data.solicitud); return { estado: "aprobada" as const, ya_resuelta: false, por: "app" as const }; }
      const pl = PlanPropuesto.safeParse(r);
      return pl.success ? pl.data : validar(Decision, r);
    },
    async crearTarea(nt: NuevaTarea) {
      const v = NuevaTarea.safeParse(nt);
      if (!v.success) throw new ErrorNucleo("pedido", "tarea inválida");
      const r = await t.post("/v1/tareas", v.data);
      const isla = EnLaIsla.safeParse(r);      // A4: en NexOS una tarea nueva se confirma en la isla
      if (isla.success) { await esperarIsla(isla.data.solicitud); return null; }
      return validar(Tarea, r);
    },
    async accionTarea(id: string, accion: z.infer<typeof AccionTarea>, agente?: string) {
      if (!/^T-\d{1,7}$/.test(id)) throw new ErrorNucleo("pedido", "tarea inválida");
      const r = await t.post(`/v1/tareas/${id}`, { accion: AccionTarea.parse(accion), ...(agente ? { agente: NombreAgente.parse(agente) } : {}) });
      const isla = EnLaIsla.safeParse(r);      // A4: reanudar o reasignar, en NexOS, con el sí de la isla
      if (isla.success) { await esperarIsla(isla.data.solicitud); return null; }
      return validar(Tarea, r);
    },
    async nota(id: string) {
      if (!/^N-\d{1,7}$/.test(id)) throw new ErrorNucleo("pedido", "nota inválida");
      return validar(NotaCompleta, await t.get(`/v1/memoria/notas/${id}`));
    },
    async editarNota(id: string, texto: string) {
      if (!/^N-\d{1,7}$/.test(id) || texto.length > 200000 || !t.put) throw new ErrorNucleo("pedido", "nota inválida");
      await t.put(`/v1/memoria/notas/${id}`, { texto });
    },
    async deshacerNota(id: string) { if (!/^N-\d{1,7}$/.test(id)) throw new ErrorNucleo("pedido", "nota inválida"); await t.post(`/v1/memoria/notas/${id}/deshacer`, {}); },
    async recuperarNota(id: string) { if (!/^N-\d{1,7}$/.test(id)) throw new ErrorNucleo("pedido", "nota inválida"); await t.post(`/v1/memoria/papelera/${id}/recuperar`, {}); },
    /** Agregar al cerebro: un texto pegado o un archivo (hasta 5 MB). Va a "Por ordenar" y un agente lo ordena. */
    async agregarNota(a: { texto: string } | { nombre_archivo: string; contenido_base64: string }) {
      if ("texto" in a ? !a.texto.trim() || a.texto.length > 200000 : !/^[^/\\]{1,120}$/.test(a.nombre_archivo) || a.contenido_base64.length > 7_000_000) throw new ErrorNucleo("pedido", "contenido inválido");
      await t.post("/v1/memoria/agregar", a);
    },
    significado: async () => validar(Significado, await t.get("/v1/memoria/significado")),
    activarSignificado: async (activar: boolean) => validar(Significado, await t.post("/v1/memoria/significado", { activar })),
    ajustes: async () => validar(Ajustes, await t.get("/v1/ajustes")),
    async guardarAjustes(a: Partial<Ajustes>) { if (!t.put) throw new ErrorNucleo("pedido", "sin transporte"); return validar(Ajustes, await t.put("/v1/ajustes", Ajustes.partial().parse(a))); },
    /** Olvidar una nota: el núcleo la pasa a la papelera por 30 días (no se borra). */
    async olvidarNota(id: string) {
      if (!/^N-\d{1,7}$/.test(id) || !t.borrar) throw new ErrorNucleo("pedido", "nota inválida");
      await t.borrar(`/v1/memoria/notas/${id}`);
    },
    async papelera() {
      return validar(z.array(z.object({ nombre: NombreAgente, nombre_visible: z.string().max(200), cuando: z.string().max(40) })).max(500), await t.get("/v1/papelera"));
    },
    /** Escucha los eventos del núcleo, validados con zod; los que no cumplen el esquema se descartan. */
    eventos(alLlegar: (e: Evento) => void): () => void {
      if (!t.eventos) return () => {};
      return t.eventos((x) => { const e = Evento.safeParse(x); if (e.success) alLlegar(e.data); });
    },
    // ---------- fase 8b: cuentas y modelos ----------
    cupoCuenta: async (id: string) => validar(CupoCuenta, await t.get(`/v1/cuentas/${encodeURIComponent(id)}/cupo`)),
    cuentaAgente: async (n: string) => validar(CuentaAgente, await t.get(`/v1/agentes/${NombreAgente.parse(n)}/cuenta`)),
    /** PUT /v1/cupo: el umbral (50 a 100) y/o "Cambio automático" (automatico: false = nadie cambia de cuenta solo; los avisos siguen). */
    async cambiarCupo(c: { umbral?: number; automatico?: boolean }) {
      if (!t.put || (c.umbral === undefined && c.automatico === undefined) || (c.umbral !== undefined && (!Number.isInteger(c.umbral) || c.umbral < 50 || c.umbral > 100)))
        throw new ErrorNucleo("pedido", "cambio de cupo inválido");
      return validar(PlanPropuesto, await t.put("/v1/cupo", c));
    },
    async sumarCuenta(c: { id: string; tipo: z.infer<typeof Cuenta>["tipo"]; etiqueta: string }) {
      if (!/^[a-z0-9][a-z0-9-]{0,30}$/.test(c.id) || !c.etiqueta.trim() || c.etiqueta.length > 40) throw new ErrorNucleo("pedido", "cuenta inválida");
      return validar(PlanPropuesto, await t.post("/v1/cuentas", { id: c.id, tipo: c.tipo, etiqueta: c.etiqueta.trim() }));
    },
    async editarCuenta(id: string, x: { etiqueta?: string; principal?: true }) {
      if (!t.put || (x.etiqueta !== undefined && (!x.etiqueta.trim() || x.etiqueta.length > 40))) throw new ErrorNucleo("pedido", "cambio inválido");
      return validar(PlanPropuesto, await t.put(`/v1/cuentas/${encodeURIComponent(id)}`, x));
    },
    async quitarCuenta(id: string) {
      if (!t.borrar) throw new ErrorNucleo("pedido", "sin transporte");
      return validar(PlanPropuesto, await t.borrar(`/v1/cuentas/${encodeURIComponent(id)}`));
    },
    // ---------- fase 5: asistente ----------
    asistente: async () => validar(EstadoAsistente, await t.get("/v1/asistente")),
    async guardarAsistente(c: z.input<typeof CambioAsistente>) {
      const v = CambioAsistente.safeParse(c);
      if (!v.success || !t.put) throw new ErrorNucleo("pedido", "estado del asistente inválido");
      return validar(EstadoAsistente, await t.put("/v1/asistente", v.data));
    },
    /** En NexOS (motores a pedido) contesta "en la isla": la app avisa "Confírmalo en la isla" y sigue el avance con GET. */
    instalarMotor: async () => {
      const r = await t.post("/v1/motores/claude/instalar", {});
      const isla = EnLaIsla.safeParse(r);
      if (isla.success) { void esperarIsla(isla.data.solicitud).catch(() => {}); return { etapa: "quieto" as const, error: null, version: null, en_la_isla: isla.data.solicitud.id }; }
      return validar(Instalacion, r);
    },
    instalacion: async () => validar(Instalacion, await t.get("/v1/motores/claude/instalar")),
    /** En NexOS (login sin terminal): primero el sí de la isla; después el panel abre el login y la app sigue su estado. */
    iniciarSesion: async () => {
      const r = await t.post("/v1/motores/claude/sesion", {});
      const isla = EnLaIsla.safeParse(r);
      if (isla.success) { await esperarIsla(isla.data.solicitud); return validar(SesionMotor, await t.get("/v1/motores/claude/sesion")); }
      return validar(SesionMotor, r);
    },
    /** NexOS: iniciar sesión en una cuenta del panel (Cuentas). Espera el sí de la isla y devuelve el estado del login. */
    async sesionConexion(id: string) {
      if (!/^[a-z0-9][a-z0-9-]{0,30}$/.test(id)) throw new ErrorNucleo("pedido", "conexión inválida");
      await esperarIsla(validar(EnLaIsla, await t.post(`/v1/conexiones/${id}/sesion`, {})).solicitud);
      return validar(SesionConexion, await t.get(`/v1/conexiones/${id}/sesion`));
    },
    async estadoSesionConexion(id: string) {
      if (!/^[a-z0-9][a-z0-9-]{0,30}$/.test(id)) throw new ErrorNucleo("pedido", "conexión inválida");
      return validar(SesionConexion, await t.get(`/v1/conexiones/${id}/sesion`));
    },
    /** El código que pega la persona: solo pasa (el núcleo no lo guarda). */
    async codigoSesionConexion(id: string, codigo: string) {
      if (!/^[a-z0-9][a-z0-9-]{0,30}$/.test(id) || !codigo.trim() || codigo.length > 512) throw new ErrorNucleo("pedido", "código inválido");
      return validar(SesionConexion, await t.post(`/v1/conexiones/${id}/sesion/codigo`, { codigo: codigo.trim() }));
    },
    async cancelarSesionConexion(id: string) {
      if (!/^[a-z0-9][a-z0-9-]{0,30}$/.test(id) || !t.borrar) throw new ErrorNucleo("pedido", "conexión inválida");
      return validar(SesionConexion, await t.borrar(`/v1/conexiones/${id}/sesion`));
    },
    sesionMotor: async () => validar(SesionMotor, await t.get("/v1/motores/claude/sesion")),
    // NexOS 10g: Codex inicia sesión por código de dispositivo, en la carpeta de la cuenta (API.md 4)
    iniciarSesionCodex: async (cuenta: string) => validar(SesionCodex, await t.post("/v1/motores/codex/sesion", { cuenta })),
    sesionCodex: async (cuenta: string) => validar(SesionCodex, await t.get("/v1/motores/codex/sesion", new URLSearchParams({ cuenta }))),
    motoresTodos: async () => validar(z.array(Motor).max(4), await t.get("/v1/motores", new URLSearchParams({ todos: "1" }))),
    async pegarCodigo(codigo: string) {
      const c = codigo.trim();
      if (!/^[A-Za-z0-9#_-]{6,200}$/.test(c)) throw new ErrorNucleo("pedido", "código con formato inválido");
      return validar(SesionMotor, await t.post("/v1/motores/claude/sesion/codigo", { codigo: c }));
    },
    /** Valida la llave con getMe y la guarda en credenciales/ (API.md 13). La llave no vuelve: solo su huella. */
    async validarBot(agente: string, valor: string) {
      const n = NombreAgente.parse(agente), v = valor.trim();
      if (!/^\d{6,12}:[A-Za-z0-9_-]{30,50}$/.test(v)) throw new ErrorNucleo("pedido", "llave del bot con formato inválido"); // nunca incluye el valor
      return validar(BotValidado, await t.post("/v1/telegram/validar", { agente: n, valor: v }));
    },
    detectarDueno: async (agente: string) => validar(Detectado, await t.post("/v1/telegram/detectar", { agente: NombreAgente.parse(agente) })),
    async confirmarDueno(agente: string, id: number) {
      if (!Number.isInteger(id) || id <= 0) throw new ErrorNucleo("pedido", "identificador inválido");
      await t.post("/v1/telegram/confirmar", { agente: NombreAgente.parse(agente), id });
    },
    /** "Deshacer todo" (fase 11b): con la llave del dueño. Si la configuración cambió después, el núcleo responde 409 con la
     * lista de cambios y no pisa nada: se devuelve { cambios } para que la ventana pregunte "¿Deshacer igual?". */
    async deshacerTodo(forzar = false): Promise<{ deshecho: true } | { cambios: string[] }> {
      try {
        const isla = EnLaIsla.safeParse(await t.post("/v1/plan/deshacer", forzar ? { todo: true, forzar: true } : { todo: true }));
        if (isla.success) await esperarIsla(isla.data.solicitud);   // NexOS: con el sí de la isla
        return { deshecho: true };
      }
      catch (e) {
        const c = e instanceof ErrorNucleo && e.estado === 409 ? (e.cuerpo as { cambios?: unknown })?.cambios : undefined;
        if (Array.isArray(c)) return { cambios: c.filter((x): x is string => typeof x === "string").map((x) => x.slice(0, 200)).slice(0, 20) };
        throw e;
      }
    },
    planEquipo: async () => validar(PlanPropuesto, await t.post("/v1/asistente/equipo", {})),
    plantillas: async () => validar(z.array(PlantillaResumen).max(20), await t.get("/v1/plantillas")),
    async plantilla(id: string) {
      if (!/^[a-z][a-z0-9-]{1,30}$/.test(id)) throw new ErrorNucleo("pedido", "plantilla inválida");
      return validar(Plantilla, await t.get(`/v1/plantillas/${id}`));
    },
    probarInstalacion: async () => validar(PruebaInstalacion, await t.post("/v1/asistente/probar", {})),
    async guardarCredencial(c: z.input<typeof Credencial>): Promise<void> {
      const v = Credencial.safeParse(c);
      if (!v.success) throw new ErrorNucleo("pedido", "credencial con formato inválido"); // el mensaje nunca incluye el valor
      await t.post("/v1/credenciales", v.data);
    },
  };
}
export type Cliente = ReturnType<typeof crearCliente>;

/**
 * El cliente de la app. Con VITE_NUCLEO=real habla con el núcleo (fase 3); si no, con el doble.
 * En el doble, `?agentes=N` en la URL arma un equipo de N agentes (para las capturas de 1 a 20).
 */
export function clienteDeLaApp(): Cliente {
  // dentro del .app siempre el núcleo real; el núcleo de mentira queda para el navegador y las pruebas
  if (enWeb()) return crearCliente(transporteWeb());
  const modo = enTauri() ? "real" : (import.meta.env.VITE_NUCLEO ?? "doble");
  if (modo === "real") return crearCliente(transporteDesdeEntorno());
  const q = new URLSearchParams(window.location.search || window.location.hash.split("?")[1] || "");
  const n = q.has("agentes") ? Number(q.get("agentes")) : 4;
  const nexos = q.has("nexos");   // ecosistema isla y app: a pedido y con el archivo del panel (como en NexOS)
  // capacidades (fase C1): ?capacidades_sin_datos (sin archivo o viejo) y ?capacidades_version (la isla es más nueva)
  const capacidades = !nexos ? undefined : q.has("capacidades_sin_datos") ? "sin_datos" as const : q.has("capacidades_version") ? "version_distinta" as const : "ok" as const;
  const cuentas = { limite: q.has("cuentas_limite"), error: q.has("cupo_error"), vencida: q.has("sesion_vencida"), vacio: q.has("sin_cuentas") || nexos, panel: nexos, localPreparando: q.has("local_preparando") };
  const asistente = { deshacerConflicto: q.has("deshacer_conflicto"), plantillasFalla: q.has("plantillas_falla"), memoriaGb: Number(q.get("memoria")) || undefined, asistente: q.has("asistente"), motorInstalado: q.has("motor_instalado"), fallaRed: q.has("falla_red"), firmaMala: q.has("firma_mala"), sinMensaje: q.has("sin_mensaje"), pruebaFalla: q.has("prueba_falla") };
  const t = transporteDoble({ espera: 160, agentes: Number.isInteger(n) && n >= 0 && n <= 20 ? n : 4, ollamaCaido: q.has("ollama_caido"), falla: q.has("falla"), asistente, cuentas, apedido: nexos, capacidades, islaEspera: q.has("isla_espera"), maquinaVacia: q.has("maquina_vacia") });
  // Solo en el doble: mandar un mensaje a2a de prueba desde las pruebas (equivale a POST /v1/prueba/decir del núcleo de prueba).
  (window as unknown as { __nucleoDoble?: unknown }).__nucleoDoble = {
    decir: (de: string, para: string, texto = "Prueba") => t.post("/v1/prueba/decir", { de, para, texto }),
    actividad: (resumen: string) => t.doble.actividadNueva(resumen),
    /** La misma decisión llegada por Telegram (doble de Telegram). */
    telegram: (id: string, decision: string) => t.doble.decidir(id, decision, "telegram"),
  };
  return crearCliente(t);
}

/** Dentro del .app (Tauri): el puerto y la llave los da Rust (fase 9, app-pruebas). La llave se lee del llavero UNA vez y queda
 * solo en la memoria de esta ventana (nunca en localStorage ni en un registro). Mientras el núcleo arranca, se reintenta cada 500 ms. */
export const enTauri = () => typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;

/** Modo web (NexOS, pedido 5): la página la sirvió el servicio del núcleo, que agrega <meta name="eco-servicio">. Solo vale si el
 * origen es 127.0.0.1 o localhost con un puerto: la misma interfaz servida desde otro lado no habla con nadie. */
export const enWeb = () => {
  if (typeof document === "undefined" || enTauri()) return false;
  if (document.querySelector('meta[name="eco-servicio"]')?.getAttribute("content") !== "web") return false;
  return /^http:\/\/(127\.0\.0\.1|localhost):\d{4,5}$/.test(window.location.origin);
};
function transporteWeb(): Transporte {
  return transporteReal(Number(window.location.port), null);
}
function transporteTauri(): Transporte {
  let llave: Promise<string> | null = null;
  const conexion = async (): Promise<number> => {
    const { invoke } = await import("@tauri-apps/api/core");
    for (let i = 0; i < 240; i++) {   // hasta 2 minutos
      const c = await invoke<{ puerto: number | null; arrancando: boolean; error: string | null }>("nucleo_conexion");
      if (c.puerto) return c.puerto;
      if (c.error) throw new ErrorNucleo("red", "el núcleo no arrancó");   // el detalle queda en Rust: aquí no se muestra
      await new Promise((ok) => setTimeout(ok, 500));
    }
    throw new ErrorNucleo("red", "el núcleo tarda demasiado en arrancar");
  };
  const leerLlave = () => (llave ??= import("@tauri-apps/api/core").then(({ invoke }) => invoke<string>("nucleo_llave"))
    .catch(() => { llave = null; throw new ErrorNucleo("auth", "sin llave del dueño"); }));
  return transporteReal(conexion, leerLlave);
}

/** Núcleo real: puerto y llave salen de la configuración de la ventana (en desarrollo, de variables de Vite; en Tauri, del llavero, fase 9). */
function transporteDesdeEntorno(): Transporte {
  if (enTauri()) return transporteTauri();
  const puerto = Number(import.meta.env.VITE_NUCLEO_PUERTO);
  const llave = String(import.meta.env.VITE_NUCLEO_LLAVE ?? "");
  if (!llave) throw new ErrorNucleo("auth", "falta la llave del dueño");
  return transporteReal(puerto, async () => llave);
}
