/**
 * Núcleo de mentira de Cuentas y modelos (fase 8b, API.md 12): cuentas con su cupo, el umbral del cambio automático,
 * la cuenta con la que corre cada agente y los planes de sumar, editar y quitar una cuenta.
 *
 * Banderas de la URL (solo en el doble):
 *   ?cuentas_limite   todas las cuentas sin cupo: franja "Ninguna cuenta tiene cupo"
 *   ?cupo_error       la primera cuenta no pudo leer su cupo
 *   ?sesion_vencida   la segunda cuenta tiene que iniciar sesión otra vez
 *   ?sin_cuentas      todavía no hay cuentas (vacío)
 *   ?nexos            como en NexOS: sin cuentas propias y con las conexiones que informa el panel de la isla (solo lectura)
 */
import type { Cuenta, CuentaAgente, Cupo, Motor, SesionCodex } from "./esquemas";

export interface BanderasCuentas { limite?: boolean; error?: boolean; vencida?: boolean; vacio?: boolean; panel?: boolean;
  /** ?local_preparando: el modelo local se está bajando en el primer arranque (42 %). */
  localPreparando?: boolean }

/** Ecosistema isla y app, fase 2: lo que el núcleo arma con panel/conexiones.json (forma de GET /v1/cuentas). */
export const CONEXIONES_PANEL: Cuenta[] = [
  { id: "equipo-claude", tipo: "equipo", etiqueta: "Claude", motor: "claude", origen: "equipo", estado: "lista", modelo: "Sonnet",
    papel: "principal", elegida: true, en_uso: true, agentes: ["coordinador", "ventas", "soporte", "administracion"], suscripcion: false, solo_lectura: true },
  { id: "equipo-codex", tipo: "equipo", etiqueta: "Codex", motor: "codex", origen: "equipo", estado: "sin-sesion", modelo: null,
    papel: "respaldo", elegida: false, en_uso: false, agentes: [], suscripcion: false, solo_lectura: true },
  { id: "incluida-local", tipo: "local", etiqueta: "Modelo local", motor: "local", origen: "incluida", estado: "lista", modelo: "qwen3:4b",
    papel: "respaldo", elegida: false, en_uso: false, agentes: [], suscripcion: false, solo_lectura: true },
  { id: "servidor-empresa", tipo: "servidor", etiqueta: "Servidor de la empresa", motor: "servidor", origen: "servidor", estado: "lista", modelo: "llama3.1:8b",
    papel: "respaldo", elegida: false, en_uso: false, agentes: [], suscripcion: false, solo_lectura: true },
];
const AHORA = Date.UTC(2026, 10, 27, 13, 0, 0);
const en = (h: number) => new Date(AHORA + h * 3600_000).toISOString();

function inicial(b: BanderasCuentas): Cuenta[] {
  if (b.vacio) return [];
  const lim = b.limite;
  const c: Cuenta[] = [
    { id: "mi-plan", tipo: "plan-claude", etiqueta: "Mi plan", motor: "claude", papel: "principal", en_uso: true, suscripcion: true, agentes: ["coordinador", "ventas"],
      cupo: { medido: true, pct: lim ? 100 : 68, agotada: lim, ventanas: { five_hour: { pct: lim ? 100 : 68, renueva: en(1) }, seven_day: { pct: lim ? 96 : 41, renueva: en(71) } }, renueva: en(1) } },
    { id: "plan-b", tipo: "plan-claude", etiqueta: "Plan B", motor: "claude", papel: "respaldo", en_uso: false, suscripcion: true, agentes: [],
      cupo: { medido: true, pct: lim ? 100 : 84, agotada: lim, ventanas: { seven_day: { pct: lim ? 100 : 84, renueva: en(30) } }, renueva: en(30) } },
    { id: "clave-api", tipo: "clave-anthropic", etiqueta: "Clave de la empresa", motor: "claude", papel: "respaldo", en_uso: lim ? false : false, suscripcion: false, agentes: [],
      cupo: { medido: true, estimado: true, pct: lim ? 100 : 20, agotada: lim, gasto: lim ? 60 : 12, tope: 60, renueva: en(24 * 4) } },
    { id: "mi-chatgpt", tipo: "chatgpt", etiqueta: "Mi ChatGPT", motor: "codex", papel: "respaldo", en_uso: true, suscripcion: true, agentes: ["administracion"],
      cupo: { medido: false, pct: lim ? 100 : null, agotada: lim, renueva: lim ? en(2) : null } },
  ];
  if (b.error) c[0].cupo = { ...c[0].cupo!, error: true };
  if (b.vencida) c[1].cupo = { ...c[1].cupo!, sesion_vencida: true };
  return c;
}

function huella(s: string) { let h = 0x811c9dc5; for (const ch of s) { h ^= ch.charCodeAt(0); h = Math.imul(h, 0x01000193) >>> 0; } return (h.toString(16) + "00000000").slice(0, 8); }

export function crearDobleCuentas(b: BanderasCuentas) {
  let codexBajado = false;
  const sesiones = new Map<string, "esperando_codigo" | "lista" | "fallo" | "cancelada">();
  let cuentas = inicial(b);
  let umbral = 90, automatico = true;
  const planes = new Map<string, () => void>();
  const plan = (texto: string, aplicar: () => void) => {
    const h = huella(texto + Date.now() + Math.random());
    planes.set(h, aplicar);
    return { propuesta: "cuentas-" + h, plan: { huella: h, acciones: [{ cuentas: texto }], texto } };
  };
  const logins = new Map<string, number>();
  const sesionCodex = (cuenta: string): SesionCodex => {
    const desde = logins.get(cuenta);
    if (desde === undefined) return { sesion: "sin-sesion", esperando: false, error: false, url: null, codigo: null };
    const listo = Date.now() - desde > 3000;
    return listo ? { sesion: "suscripcion", esperando: false, error: false, url: null, codigo: null }
      : { sesion: "sin-sesion", esperando: true, error: false, url: "https://auth.openai.com/codex/device", codigo: "AB12-CD34E" };
  };
  const buscar = (id: string) => { const c = cuentas.find((x) => x.id === id); if (!c) throw new Error("404 no existe esa cuenta"); return c; };
  return {
    cuentas: () => [...cuentas.map((c) => ({ ...c })), ...(b.panel ? CONEXIONES_PANEL.map((c) => (b.localPreparando && c.origen === "incluida" ? { ...c, estado: "preparando" as const, avance: 42 } : { ...c })) : [])],
    cupo: (id: string) => ({ ...(buscar(id).cupo as Cupo), id, umbral, automatico }),
    cupoCambio: (c: { umbral?: number; automatico?: boolean }) => {
      if (c.umbral === undefined && c.automatico === undefined) throw new Error("422 vacío");
      if (c.umbral !== undefined && !(c.umbral >= 50 && c.umbral <= 100)) throw new Error("422 umbral");
      return plan(`cambio automático: ${c.automatico === false ? "apagado" : "activado"}${c.umbral ? `, al ${c.umbral} %` : ""}`, () => { if (c.umbral !== undefined) umbral = c.umbral; if (c.automatico !== undefined) automatico = c.automatico; });
    },
    sumar: (c: { id: string; tipo: Cuenta["tipo"]; etiqueta: string }) => {
      if (cuentas.some((x) => x.id === c.id)) throw new Error("422 ya existe");
      const motor = c.tipo === "chatgpt" || c.tipo === "clave-openai" ? "codex" : c.tipo === "local" ? "local" : "claude";
      const sus = c.tipo === "plan-claude" || c.tipo === "chatgpt";
      return plan(`sumar la cuenta ${c.etiqueta}`, () => {
        cuentas = [...cuentas, { ...c, motor, papel: cuentas.length ? "respaldo" : "principal", en_uso: false, suscripcion: sus, agentes: [],
          cupo: sus ? { medido: false, pct: null } : { medido: true, estimado: true, pct: 0, gasto: 0, tope: 60 } }];
      });
    },
    editar: (id: string, x: { etiqueta?: string; principal?: boolean }) => {
      const c = buscar(id);
      return plan(x.principal ? `hacer principal ${c.etiqueta}` : `renombrar ${c.etiqueta} a ${x.etiqueta}`, () => {
        cuentas = cuentas.map((k) => (k.id === id ? { ...k, etiqueta: x.etiqueta ?? k.etiqueta, papel: x.principal ? "principal" : k.papel } : x.principal ? { ...k, papel: "respaldo" } : k));
      });
    },
    quitar: (id: string) => { const c = buscar(id); return plan(`quitar la cuenta ${c.etiqueta}`, () => { cuentas = cuentas.filter((k) => k.id !== id); }); },
    // NexOS 10g: inicio de sesión de Codex por código de dispositivo. La doble "aprueba" sola a los 3 s, como si la persona
    // hubiera escrito el código en la página.
    iniciarSesionCodex: (cuenta: string) => { logins.set(cuenta, Date.now()); return sesionCodex(cuenta); },
    sesionCodex: (cuenta: string) => sesionCodex(cuenta),
    motoresTodos: (claude: Motor): Motor[] => [{ ...claude, alcance: "app" },
      // NexOS, motores a pedido: Codex todavía no está; se baja por la puerta (capacidad "motor-codex")
      b.panel && !codexBajado ? { id: "codex", instalado: false, version: null, ruta: null, firma_ok: false, sesion: "sin-sesion", alcance: "app", capacidad: "motor-codex", descarga_mb: 120 }
        : { id: "codex", instalado: true, version: "0.172.0", ruta: null, firma_ok: false, sesion: "sin-sesion", alcance: "app" },
      // NexOS (con el panel): Antigravity no se ofrece si el panel no lo trae (la imagen pública no lo trae)
      ...(b.panel ? [] : [{ id: "antigravity" as const, instalado: false, version: null, ruta: null, firma_ok: false, sesion: "sin-sesion" as const, alcance: "generar" as const }]),
      { id: "local", instalado: true, version: null, ruta: null, firma_ok: false, sesion: "clave", alcance: "generar" }],
    bajarCodex: () => { codexBajado = true; },
    /** NexOS, login sin terminal de una cuenta del panel: lo que haría el panel (pide el código; "bueno-123456" lo termina). */
    sesionPanel: {
      abrir: (id: string) => { sesiones.set(id, "esperando_codigo"); },
      estado: (id: string) => {
        const e = sesiones.get(id) ?? "cancelada";
        const cx = CONEXIONES_PANEL.find((c) => c.id === id);
        return { conexion: id, estado: e, pide_codigo: e === "esperando_codigo",
          ...(e === "esperando_codigo" ? (cx?.motor === "codex" ? { enlace: "https://auth.openai.com/codex/device", codigo_usuario: "QRST-WXYZ" } : { enlace: "https://claude.ai/oauth/authorize?code=true" }) : {}) };
      },
      codigo: (id: string, codigo: string) => {
        const ok = codigo === "bueno-123456";
        sesiones.set(id, ok ? "lista" : "fallo");
        const cx = CONEXIONES_PANEL.find((c) => c.id === id);
        if (ok && cx) cx.estado = "lista";
        return { conexion: id, estado: ok ? "lista" : "fallo", pide_codigo: false, ...(ok ? {} : { error: "el código no sirvió" }) };
      },
      cancelar: (id: string) => { sesiones.set(id, "cancelada"); return { conexion: id, estado: "cancelada", pide_codigo: false }; },
    },
    esSuHuella: (h: string) => planes.has(h),
    aprobar: (h: string) => { const f = planes.get(h); if (!f) throw new Error("409 plan"); planes.delete(h); f(); return { aprobado: true, huella: h }; },
    agente: (n: string): CuentaAgente => {
      const enRespaldo = n === "administracion";
      return { agente: n, cuenta: enRespaldo ? "mi-chatgpt" : "mi-plan", modelo: enRespaldo ? "gpt-5" : "sonnet", motor: enRespaldo ? "codex" : "claude", principal: !enRespaldo,
        orden: [{ cuenta: "mi-plan", modelo: "sonnet" }, { cuenta: "plan-b", modelo: "sonnet" }, { cuenta: "mi-chatgpt", modelo: "gpt-5" }],
        desde: enRespaldo ? en(-1) : null, motivo: enRespaldo ? "Mi plan llegó al 90 %" : null, vuelve: enRespaldo ? en(1) : null, sin_cupo: !!b.limite, sin_cupo_vuelve: b.limite ? en(1) : null };
    },
  };
}
export type DobleCuentas = ReturnType<typeof crearDobleCuentas>;
