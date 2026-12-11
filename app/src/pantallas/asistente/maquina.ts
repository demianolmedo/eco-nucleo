/**
 * Máquina de estados del asistente de instalación (DISENO 4.1). Lógica pura, sin React: qué paso sigue, cuándo se puede
 * continuar y qué agentes trae cada plantilla. El estado vive en el núcleo (registro/asistente.json) para que cerrar la
 * app y reabrirla vuelva al mismo paso; la ventana guarda cada paso al completarlo.
 */
import type { EstadoAsistente, Instalacion, Plantilla, SesionMotor } from "../../api/esquemas";
import { es, t } from "../../textos/es";
import { nombreInterno } from "../ficha/borrador";

export type Paso = 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9;
export const TOTAL = 9;
/** Codex se muestra en el paso 3 pero queda apagado con "Pronto" hasta la fase 8 (su adaptador). */
export const CODEX_ACTIVO = false;
/** Al sumar el quinto agente aparece la línea de gasto (DISENO 4.1, paso 6). No hay tope. */
export const AVISO_GASTO_DESDE = 5;

export interface AgenteBorrador { nombre_visible: string; que_hace: string; clave?: string }

/** Las tres plantillas del paso 6. Los valores seguros de la ficha (nivel "Lee y pide permiso", sin herramientas de
 * datos, sin canal) los pone el núcleo al armar config.json desde plantillas/equipos/<id>.json. */
export const PLANTILLAS: Record<EstadoAsistente["plantilla"], AgenteBorrador[]> = {
  uno: [{ nombre_visible: "Asistente", que_hace: "Te ayuda con lo de todos los días" }],
  chico: [
    { nombre_visible: "Coordinador", que_hace: "Reparte el trabajo" },
    { nombre_visible: "Ventas", que_hace: "Propuestas y seguimiento" },
    { nombre_visible: "Administración", que_hace: "Facturas y pagos" },
  ],
  vacio: [{ nombre_visible: "", que_hace: "" }],
};

/** Nombres internos únicos: si dos se llaman igual, el segundo lleva "-2". */
export function conNombres(ags: AgenteBorrador[]): EstadoAsistente["agentes"] {
  const usados = new Set<string>();
  return ags.map((a) => {
    // el núcleo acepta nombres internos de hasta 25 caracteres (config.validar)
    const base = nombreInterno(a.nombre_visible || "agente").slice(0, 25).replace(/-+$/, "") || "agente";
    let n = base, i = 2;
    while (usados.has(n)) n = `${base.slice(0, 22)}-${i++}`;
    usados.add(n);
    return { nombre: n, nombre_visible: a.nombre_visible.trim().slice(0, 40), que_hace: a.que_hace.trim().slice(0, 80), ...(a.clave ? { clave: a.clave } : {}) };
  });
}

export interface Contexto {
  estado: EstadoAsistente;
  instalacion: Instalacion | null;
  sesion: SesionMotor | null;
  agentes: AgenteBorrador[];
}

/** ¿Se puede apretar el botón principal en este paso? */
export function puedeContinuar(paso: Paso, c: Contexto): boolean {
  switch (paso) {
    case 3: return c.estado.motor === "claude" || CODEX_ACTIVO;
    case 4: return c.instalacion?.etapa === "listo";
    case 5: return !!c.sesion && c.sesion.sesion !== "sin-sesion";
    case 6: return c.agentes.length > 0 && c.agentes.every((a) => a.nombre_visible.trim().length > 0);
    default: return true;
  }
}

export function siguiente(paso: Paso): Paso { return Math.min(TOTAL, paso + 1) as Paso; }
export function anterior(paso: Paso): Paso {
  // del paso 5 en adelante, "Atrás" no vuelve a instalar: el motor ya quedó instalado
  if (paso === 5) return 3;
  return Math.max(1, paso - 1) as Paso;
}
/** "Atrás" no aparece en la bienvenida ni en el final. */
export const conAtras = (paso: Paso) => paso !== 1 && paso !== TOTAL;

/** El paso 5 ofrece primero la clave si les escribe también el equipo (DISENO 4.1, paso 2). */
export const clavePrimero = (e: EstadoAsistente) => e.quien === "equipo";
/** El aviso de cuenta aparece una sola vez, en el paso 5, en modo personal (DISENO 7.8). */
export const mostrarAvisoCuenta = (e: EstadoAsistente) => e.quien === "yo" && !e.aviso_visto;

/** Renglones del paso 4 según la etapa del núcleo: cuáles están hechos y cuál está en curso. */
export function renglonesInstalacion(i: Instalacion | null): ("hecho" | "en-curso" | "")[] {
  const e = i?.etapa ?? "quieto";
  if (e === "listo") return ["hecho", "hecho", "hecho"];
  if (e === "descargando") return ["en-curso", "", ""];
  if (e === "firma") return ["hecho", "en-curso", ""];
  if (e === "instalando") return ["hecho", "hecho", "en-curso"];
  if (e === "error") return i?.error === "sin-internet" ? ["", "", ""] : ["hecho", "", ""];
  return ["", "", ""];
}

// ---------- fase 11b: plantillas por rubro ----------
export type Momento6 = EstadoAsistente["momento_6"];
/** "Atrás" retrocede dentro del paso 6 antes de volver al 5. */
export function momentoAnterior(m: Momento6): Momento6 | null { return m === "equipo" ? "preguntas" : m === "preguntas" ? "elegir" : null; }

/** Los agentes de una plantilla de rubro, con su clave (así el núcleo les da el nivel, las herramientas y las reglas). */
export const agentesDeRubro = (p: Plantilla): AgenteBorrador[] => p.agentes.map((a) => ({ nombre_visible: a.nombre_visible, que_hace: a.funcion, clave: a.clave }));
/** Las tareas que siguen en pie: las encendidas cuyo agente todavía está en la lista (si se borra un agente, se van sus tareas). */
export function tareasVivas(p: Plantilla | null, agentes: AgenteBorrador[], encendidas: string[]): string[] {
  if (!p) return [];
  const claves = new Set(agentes.map((a) => a.clave).filter(Boolean));
  return p.tareas.filter((x) => claves.has(x.agente) && encendidas.includes(x.clave)).map((x) => x.clave);
}
export const tareasVisibles = (p: Plantilla | null, agentes: AgenteBorrador[]) => {
  const claves = new Set(agentes.map((a) => a.clave).filter(Boolean));
  return p ? p.tareas.filter((x) => claves.has(x.agente)) : [];
};

/** Cuándo corre una tarea, en palabras (DISENO 4.1): "Lunes a viernes, 08:30", "El día 1 de cada mes, 09:00". */
export function cuandoEnPalabras(cron: string): string {
  const [mi, ho, dm, , ds] = cron.trim().split(/\s+/);
  const hora = `${ho.padStart(2, "0")}:${mi.padStart(2, "0")}`;
  const C = es.asistente.rubro.cuando, D = es.extra.dias;
  let cuando: string;
  if (dm !== "*" && ds === "*") cuando = t(C.diaMes, { n: dm });
  else if (ds === "*") cuando = C.todos;
  else if (ds === "1-5") cuando = C.lunesAViernes;
  else if (ds === "1-6") cuando = es.extra.lunesASabado;
  else if (/^\d$/.test(ds)) cuando = t(C.cada, { dia: D[Number(ds) % 7] });
  else if (/^\d(,\d)+$/.test(ds)) {
    const n = ds.split(",").map((x) => D[Number(x) % 7]);
    cuando = t(C.cada, { dia: t(es.extra.diasY, { a: n.slice(0, -1).join(", "), b: n[n.length - 1] }) });
  } else cuando = cron;
  return t(C.hora, { cuando, hora });
}
