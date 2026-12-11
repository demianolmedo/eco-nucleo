/**
 * Núcleo de mentira: responde como la API local (PLAN 2.4) con datos inventados, 1.000 filas por listado.
 * Semilla fija: los mismos datos en cada carga, para que recargar muestre lo mismo. Sin nombres de clientes reales.
 * Hace del lado "servidor" lo que hará el núcleo: buscar sin tildes, filtrar, contar, ordenar y paginar.
 */
import { NOMBRE_APP } from "../marca";
import { crearEquipoDoble } from "./doble-equipo";
import { CONEXIONES_PANEL } from "./doble-cuentas";
import { CAPACIDADES_ISLA, capacidadesDoble, crearAsignacionesDoble, programasDoble } from "./doble-capacidades";
import { conversacionesDoble } from "./doble-conversaciones";
import { crearDobleMaquina } from "./doble-maquina";
import { normalizar } from "../util/texto";
import type {
  Actividad, AgenteEquipo, Ajustes, Aprobacion, Capacidad, Cuenta, Decision, Entidad, Equipo, Estado, Ficha, Herramienta, Motor, Nota, NotaCompleta, NotaPapelera, NuevaTarea, ParamsListado, Recurso, RespuestaListado, Significado, Tarea, TipoDe,
} from "./esquemas";

export const AHORA = Date.parse("2026-11-27T10:00:00-04:00");
const HORA = 3600e3, DIA = 24 * HORA;

function generador(semilla: number) {
  let s = semilla >>> 0;
  return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; };
}
const elegir = <T,>(az: () => number, xs: readonly T[]): T => xs[Math.floor(az() * xs.length)];
const iso = (ms: number) => new Date(ms).toISOString().replace("Z", "+00:00");

export const AGENTES = [
  { nombre: "coordinador", visible: "Coordinador" },
  { nombre: "ventas", visible: "Ventas" },
  { nombre: "administracion", visible: "Administración" },
  { nombre: "revisor", visible: "Revisor" },
] as const;
export const nombreVisible = (n: string) => AGENTES.find((a) => a.nombre === n)?.visible ?? n;

const QUIERE = [
  ["Enviar un correo a un cliente nuevo", "Respondió la consulta de precios"],
  ["Leer la carpeta Facturas", "Necesita el total del mes"],
  ["Borrar archivos viejos de su carpeta", "Ocupan espacio y ya están archivados"],
  ["Escribirle a un proveedor por Telegram", "Falta confirmar la entrega"],
  ["Instalar una herramienta de planillas", "Para armar el informe semanal"],
  ["Cambiar un dato en la planilla de cobranza", "El pago entró ayer"],
  ["Buscar en internet la tarifa de envíos", "Cotización pedida por Ventas"],
] as const;
const TAREAS = ["Informe de cobranza", "Seguimiento a Comercial Ejemplo", "Ordenar notas nuevas", "Resumen del día", "Revisar borrador de propuesta", "Preparar agenda del lunes", "Actualizar precios 2027", "Responder consultas pendientes", "Conciliar pagos de noviembre", "Revisión semanal de tareas"] as const;
const TEMAS = ["ventas", "clientes", "precios", "proveedores", "cobranza", "equipo", "procesos"] as const;
const NOTAS = ["Precios 2027", "Distribuidora Modelo", "Reunión con Ferretería Ejemplo", "Proceso de cobranza", "Lista de proveedores", "Ideas de campaña", "Política de devoluciones", "Horarios de atención", "Plantilla de propuesta", "Resumen del trimestre"] as const;
const RESUMENES = ["Le pasó el pedido de cotización", "Terminó el informe de cobranza", "Pidió permiso para enviar un correo", "Anotó un cliente nuevo", "Buscó en el cerebro: precios", "Recordatorio de la tarea fija", "Respondió por Telegram"] as const;

function crear() {
  const az = generador(20261127);
  const aprobaciones: Aprobacion[] = [];
  for (let n = 1; n <= 1000; n++) {
    const [quiere, porque] = elegir(az, QUIERE);
    const tipo: Aprobacion["tipo"] = n === 1000 ? "propuesta-agente" : n === 999 ? "propuesta-habilidad" : "permiso";
    const irreversible = /Enviar|Borrar|Escribirle|Instalar|Cambiar/.test(quiere);
    aprobaciones.push({
      id: "P-" + n, n, agente: elegir(az, AGENTES).nombre, tipo,
      quiere: tipo === "propuesta-agente" ? "Crear el agente Cobranza" : tipo === "propuesta-habilidad" ? "Aprender: armar una propuesta" : quiere,
      porque, accion: "eco permiso --agente " + elegir(az, AGENTES).nombre + " --accion " + n,
      irreversible: tipo === "permiso" && irreversible,
      estado: n > 985 ? "pendiente" : az() < 0.8 ? "aprobada" : "rechazada",
      cuando: iso(AHORA - (1000 - n) * 2.1 * HORA - Math.floor(az() * HORA)),
    });
  }
  const tareas: Tarea[] = [];
  for (let n = 1; n <= 1000; n++) {
    const r = az();
    tareas.push({
      id: "T-" + n, n, titulo: elegir(az, TAREAS), agente: elegir(az, AGENTES).nombre,
      estado: n > 990 ? "en-curso" : r < 0.05 ? "en-espera" : r < 0.12 ? "fija" : "hecha",
      desde: iso(AHORA - (1000 - n) * 3 * HORA - Math.floor(az() * HORA)),
      repetir: r >= 0.05 && r < 0.12 ? elegir(az, ["Cada día 09:00", "Cada semana 08:30"]) : "",
    });
  }
  const notas: Nota[] = [];
  const FUENTES = ["indice", "memorias", "cerebro", "cerebro", "cerebro", "handoff", "consulto"] as const;
  for (let n = 1; n <= 2400; n++) { // unas 1.000 del cerebro común ("De la empresa") y el resto de cada agente
    const quien = elegir(az, AGENTES).nombre, fuente = elegir(az, FUENTES), conv = az() < 0.6;
    notas.push({
      fuente, agente: fuente === "cerebro" ? undefined : quien, tipo: fuente === "memorias" ? elegir(az, ["persona", "proyecto", "forma", "referencia"] as const) : undefined,
      reemplazada: n % 97 === 0 ? true : undefined,
      vino: { quien: nombreVisible(quien), desde: conv ? "conversacion" : "archivo", ref: fuente === "consulto" ? "Mensaje: ¿qué precio le dimos a este cliente?" : conv ? "Conversación por Telegram" : "precios-2027.xlsx" },
      id: "N-" + n, titulo: elegir(az, NOTAS) + (n > 10 ? " " + n : ""),
      carpeta: elegir(az, ["por-ordenar", "proyectos", "areas", "recursos", "archivo", "diario"] as const),
      tema: elegir(az, TEMAS), quien, origen: elegir(az, ["conversacion", "archivo", "agente"] as const),
      fecha: iso(AHORA - (1000 - n) * 5 * HORA),
    });
  }
  const actividad: Actividad[] = [];
  for (let n = 1; n <= 1000; n++) {
    const de = elegir(az, AGENTES).nombre;
    actividad.push({
      id: "A-" + n, hora: iso(AHORA - (1000 - n) * 0.6 * HORA), de,
      para: elegir(az, [...AGENTES.map((a) => a.nombre).filter((x) => x !== de), "tu"]),
      tipo: elegir(az, ["mensaje", "accion", "aviso"] as const), resumen: elegir(az, RESUMENES),
    });
  }
  // fase 8b: cambios de cuenta y avisos de cupo de ejemplo (los "Últimos cambios" de Cuentas y el filtro de Actividad)
  const CAMBIOS = [
    ["administracion", "cambio-cuenta", "Administración pasó a Mi ChatGPT. Vuelve a las 10:00."], ["ventas", "aviso", "Mi plan va en 90 %"],
    ["ventas", "cambio-cuenta", "Ventas volvió a Mi plan"], ["ventas", "cambio-cuenta", "Ventas pasó a Clave de la empresa. Vuelve a las 14:00."],
    ["coordinador", "aviso", "Plan B va en 80 %"], ["coordinador", "cambio-cuenta", "Coordinador volvió a Mi plan"],
  ] as const;
  CAMBIOS.forEach(([de, tipo, resumen], i) => actividad.push({ id: "A-" + (1001 + i), hora: iso(AHORA - (CAMBIOS.length - i) * 0.4 * HORA + HORA * 0.05), de, para: "tu", tipo, resumen }));
  const pa = aprobaciones.find((a) => a.n === 1000)!, ph = aprobaciones.find((a) => a.n === 999)!;
  Object.assign(pa, { agente: "coordinador", quiere: "Crear el agente Cobranza", porque: "Le dijiste: necesito uno que siga los pagos atrasados", accion: "eco agente proponer --ficha cobranza.json",
    ficha: { nombre: "cobranza", identidad: { nombre_visible: "Cobranza", foto: "figura-3", tono: "cercano", presentacion: "Hola, soy Cobranza. Te ayudo con los pagos pendientes." },
      rol: { tipo: "area", funcion: "Recuerda pagos atrasados y avisa a Administración", reglas: ["Nunca promete descuentos", "Escribe a clientes solo con permiso"], respaldo: [{ cuenta: "mi-plan", modelo: "media" }] },
      herramientas: ["carpeta", "memoria-empresa", "a2a", "planillas"], escritura: [], nivel: "lee-pide", permisos_extra: [], canal: { tipo: "ninguno", via: null, permitidos: [] } } });
  Object.assign(ph, { agente: "ventas", quiere: "Aprender: armar una propuesta", porque: "Lo pidió tres veces esta semana", accion: "eco skill proponer --nombre armar-propuesta",
    habilidad: { nombre: "armar-propuesta", texto: "---\nname: armar-propuesta\ndescription: Usar cuando un cliente pide una propuesta.\n---\n\n1. Lee la consulta y los precios vigentes del cerebro.\n2. Arma el borrador con la plantilla de la empresa.\n3. Pásalo al Revisor antes de enviarlo.\nNo envía, no paga y no borra sin permiso." } });
  // conversaciones (fuente del buscador, marcadas y siempre al final)
  for (let n = 1001; n <= 1006; n++) notas.push({ id: "N-" + n, titulo: "Conversación con " + nombreVisible(elegir(az, AGENTES).nombre) + " sobre precios " + n, carpeta: "diario", tema: "precios", quien: "coordinador", origen: "conversacion", fecha: iso(AHORA - (n - 1000) * HORA), fuente: "cerebro", vino: { quien: "Coordinador", desde: "conversacion", ref: "Telegram, hoy" } });
  const entidades: Entidad[] = Array.from({ length: 1000 }, (_, i) => ({ id: "e-" + (i + 1), nombre: (i % 3 === 0 ? ["Ana Prueba", "Luis Ejemplo", "Carla Modelo", "Pedro Muestra"][i % 4] : ["Comercial Ejemplo", "Distribuidora Modelo", "Ferretería Ejemplo", "Taller Muestra"][i % 4]) + " " + (i + 1), tipo: i % 3 === 0 ? "persona" as const : "empresa" as const, notas: 1 + ((i * 7) % 23) }));
  return { aprobaciones, tareas, notas, actividad, entidades, "papelera-notas": [] as NotaPapelera[] };
}

type Fila = Record<string, unknown>;
interface Config { buscarEn: (r: Fila) => unknown[]; fecha: string; filtros: string[]; orden: string[]; ordenInicial: string }
const CONFIG: Record<Recurso, Config> = {
  aprobaciones: { buscarEn: (r) => [r.id, r.quiere, r.porque, nombreVisible(String(r.agente))], fecha: "cuando", filtros: ["estado", "tipo", "agente", "fecha"], orden: ["n", "agente", "cuando"], ordenInicial: "cuando:desc" },
  tareas: { buscarEn: (r) => [r.id, r.titulo, r.repetir, nombreVisible(String(r.agente))], fecha: "desde", filtros: ["estado", "agente", "fecha"], orden: ["titulo", "agente", "estado", "desde"], ordenInicial: "desde:desc" },
  notas: { buscarEn: (r) => [r.titulo, r.tema, nombreVisible(String(r.quien))], fecha: "fecha", filtros: ["carpeta", "tema", "quien", "fecha", "fuente", "agente", "tipo", "vista"], orden: ["titulo", "carpeta", "tema", "fecha"], ordenInicial: "fecha:desc" },
  actividad: { buscarEn: (r) => [r.resumen, nombreVisible(String(r.de)), r.para], fecha: "hora", filtros: ["tipo", "de", "fecha"], orden: ["hora", "de"], ordenInicial: "hora:desc" },
  agentes: { buscarEn: (r) => [r.nombre_visible, r.funcion, r.rol], fecha: "", filtros: ["estado", "rol"], orden: ["nombre_visible", "estado"], ordenInicial: "nombre_visible:asc" },
  permisos: { buscarEn: (r) => [r.permiso, r.quien], fecha: "desde", filtros: ["agente", "fecha"], orden: ["permiso", "desde"], ordenInicial: "desde:desc" },
  personas: { buscarEn: (r) => [r.nombre, r.id], fecha: "", filtros: ["agente"], orden: ["nombre"], ordenInicial: "nombre:asc" },
  entidades: { buscarEn: (r) => [r.nombre], fecha: "", filtros: ["tipo"], orden: ["nombre", "notas"], ordenInicial: "nombre:asc" },
  "papelera-notas": { buscarEn: (r) => [r.titulo], fecha: "cuando", filtros: ["fecha"], orden: ["titulo", "cuando"], ordenInicial: "cuando:desc" },
  capacidades: { buscarEn: (r) => [r.nombre, r.de ?? "", ...((r.puede as unknown as string[]) ?? [])], fecha: "", filtros: ["tipo", "estado", "nivel", "grupo", "revisar"], orden: ["nombre", "tipo", "estado", "nivel"], ordenInicial: "nombre:asc" },
  conversaciones: { buscarEn: (r) => [String(r.pedido_corto), String(r.nombre_visible)], fecha: "cuando", filtros: ["agente", "canal", "estado", "fecha"], orden: ["cuando", "agente", "estado"], ordenInicial: "cuando:desc" },
  maquina: { buscarEn: (r) => [String(r.que)], fecha: "", filtros: ["tema", "grav", "dia"], orden: ["cuando", "tema", "grav"], ordenInicial: "cuando:desc" },
  programas: { buscarEn: (r) => [r.nombre, ...((r.partes as unknown as { nombre: string; de?: string | null; puede: string[] }[]) ?? []).flatMap((c) => [c.nombre, c.de ?? "", ...c.puede])], fecha: "", filtros: ["grupo", "estado", "tipos", "extra", "origen", "puede_sumar", "revisar"], orden: ["nombre", "estado"], ordenInicial: "nombre:asc" },
  "capacidades-agente": { buscarEn: (r) => [r.nombre, r.de ?? "", ...((r.puede as unknown as string[]) ?? [])], fecha: "", filtros: ["tipo", "tiene", "estado"], orden: ["nombre", "tipo", "tiene"], ordenInicial: "nombre:asc" },
  "agentes-capacidad": { buscarEn: (r) => [r.nombre_visible, r.nombre], fecha: "", filtros: ["tiene", "rol"], orden: ["nombre_visible", "tiene"], ordenInicial: "nombre_visible:asc" },
  conexiones: { buscarEn: (r) => [r.etiqueta, r.modelo ?? "", r.motor], fecha: "", filtros: ["origen", "estado", "motor"], orden: ["etiqueta", "estado", "origen"], ordenInicial: "etiqueta:asc" },
};

function pasaFiltro(r: Fila, campo: string, valor: string, cfg: Config): boolean {
  if (campo === "fecha") {
    const dias = valor === "hoy" ? 1 : Number(valor);
    return Number.isFinite(dias) && AHORA - Date.parse(String(r[cfg.fecha])) <= dias * DIA;
  }
  if (campo === "tipo" && valor === "propuesta") return String(r.tipo).startsWith("propuesta");
  if (campo === "agente" && "fuente" in r) return r.fuente === "cerebro" || r.agente === valor; // el cerebro común lo ve todo agente
  if (campo === "vista") return valor === "empresa" ? r.fuente === "cerebro" || r.fuente === undefined : r.fuente !== "cerebro";
  const v = r[campo] as unknown;
  return Array.isArray(v) ? v.map(String).includes(valor) : String(v) === valor;   // un campo lista (los tipos de un programa)
}

export interface OpcionesDoble { espera?: number; falla?: boolean; vacio?: boolean; agentes?: number; ollamaCaido?: boolean; apedido?: boolean; maquinaVacia?: boolean;
  /** Capacidades (fase C1): cómo está el archivo de la isla. Sin esto, la app de escritorio (sin isla). */
  capacidades?: "ok" | "sin_datos" | "version_distinta";
  /** Banderas de Cuentas: con `panel`, GET /v1/conexiones lista las conexiones del panel de la isla. */
  cuentas?: { panel?: boolean; localPreparando?: boolean } }

/** Crea un núcleo de mentira. `espera` simula la latencia; `falla` y `vacio` fuerzan esos estados. */
export function crearDoble(op: OpcionesDoble = {}) {
  const datos = crear();
  // lo que pasa ahora queda siempre después de los datos de ejemplo (que llegan hasta AHORA)
  let tic = 0;
  const ahora = () => iso(Math.max(Date.now(), AHORA) + ++tic * 1000);
  const ajustes: Ajustes = { conversaciones_en_buscador: true, despiertos_max: 4, obsidian: false };
  const significado: Significado = { activo: false, instalado: false, disponible: true, tamano_mb: 621, modelo: "embeddinggemma" };
  const textos = new Map<string, string>();
  const historial = new Map<string, string[]>(); // cambios de cada nota, para "Deshacer un cambio" (en el núcleo es el git del kit)
  const equipoD = crearEquipoDoble(op.agentes ?? 4);
  // C2/C4: quién tiene cada capacidad de la isla (regla de fábrica y lo que dio el dueño)
  const maquina = crearDobleMaquina({ vacia: op.maquinaVacia });
  const asignaciones = crearAsignacionesDoble(() => equipoD.agentes().map((a) => ({ nombre: a.nombre, nombre_visible: a.nombre_visible, rol: a.rol })));
  const conPara = (xs: Capacidad[]) => xs.map((c) => {
    if (c.tipo === "fabrica" || c.estado === "disponible" || c.estado === "apagada") { const para = c.tipo === "fabrica" ? "todos" as const : []; return { ...c, para, usan: para === "todos" ? equipoD.agentes().length : 0 }; }
    const para = asignaciones.para(c);
    return { ...c, para, usan: para === "todos" ? equipoD.agentes().length : para.length, revisar: asignaciones.revisar(c) };
  });
  const conGrupo = (xs: Capacidad[]) => {
    const g = new Map<string, { grupo: "programa" | "general" | "para_instalar"; de: string }>();
    for (const f of programasDoble(xs)) for (const c of f.partes) g.set(c.id, { grupo: f.grupo, de: f.id });
    return xs.map((c) => ({ ...c, grupo: g.get(c.id)?.grupo ?? "general", programa_de: g.get(c.id)?.de ?? null, se_da: c.tipo !== "fabrica" && !c.fija && c.nivel !== "otro_programa" && c.estado !== "disponible" && !c.revisar }));
  };
  const pedidos: string[] = [];
  // ecosistema isla y app, fase 1: a pedido, el que no tiene turno está "listo" (el núcleo hace lo mismo en comun/apedido.py)
  const aPedido = (xs: AgenteEquipo[]) => (op.apedido ? xs.map((a) => (a.estado === "dormido" ? { ...a, estado: "listo" as const } : a)) : xs);
  const papeleraNotas = new Map<string, Nota>();
  // cada mensaje a2a queda en Actividad y avisa "nueva"
  equipoD.eventos.addEventListener("evento", (e) => {
    const ev = (e as CustomEvent).detail;
    if (ev.tipo !== "a2a.mensaje") return;
    const n = datos.actividad.length + 1;
    datos.actividad.push({ id: "A-" + n, hora: ahora(), de: ev.de, para: ev.para, tipo: "mensaje", resumen: ev.asunto });
    equipoD.emitir({ tipo: "actividad.nueva", id: "A-" + n });
  });
  const dormir = () => new Promise<void>((ok) => setTimeout(ok, op.espera ?? 0));
  async function responder<T>(valor: () => T): Promise<unknown> {
    await dormir();
    if (op.falla) throw new Error("doble: fallo simulado");
    return JSON.parse(JSON.stringify(valor())); // como si viniera por la red
  }

  function listar<R extends Recurso>(recurso: R, p: Required<Omit<ParamsListado, "orden">> & { orden?: string }): RespuestaListado<TipoDe[R]> {
    const cfg = CONFIG[recurso];
    const agente = p.filtros.agente ?? "";
    const dinamicas: Partial<Record<Recurso, () => Fila[]>> = {
      agentes: () => aPedido(equipoD.agentes()) as unknown as Fila[],
      conexiones: () => (op.cuentas?.panel ? CONEXIONES_PANEL.map((c) => (op.cuentas?.localPreparando && c.origen === "incluida" ? { ...c, estado: "preparando" as const, avance: 42 } : c)) : []) as unknown as Fila[],
      capacidades: () => conGrupo(conPara(capacidadesDoble(op.capacidades ?? "sin_datos").items)) as unknown as Fila[],
      conversaciones: () => conversacionesDoble() as unknown as Fila[],
      maquina: () => maquina.eventos() as unknown as Fila[],
      programas: () => programasDoble(conPara(capacidadesDoble(op.capacidades ?? "sin_datos").items)) as unknown as Fila[],
      "capacidades-agente": () => (op.capacidades === "ok" ? asignaciones.deAgente(agente) : []) as unknown as Fila[],
      "agentes-capacidad": () => (op.capacidades === "ok" ? asignaciones.agentesDe(p.filtros.cap ?? "") : []) as unknown as Fila[],
      permisos: () => equipoD.permisosDe(agente) as unknown as Fila[],
      personas: () => equipoD.personasDe(agente) as unknown as Fila[],
    };
    const todas = op.vacio ? [] : dinamicas[recurso] ? dinamicas[recurso]!() : (datos[recurso as keyof typeof datos] as unknown as Fila[]);
    if (recurso === "permisos" || recurso === "personas" || recurso === "capacidades-agente") delete p.filtros.agente; // ya filtrado por agente
    if (recurso === "agentes-capacidad") delete p.filtros.cap;
    const q = normalizar(p.buscar);
    const filtros = Object.entries(p.filtros).filter(([k]) => cfg.filtros.includes(k));
    const pasaBusq = (r: Fila) => !q || cfg.buscarEn(r).some((v) => normalizar(v).includes(q));
    const pasaTodo = (r: Fila, salvo?: string) => filtros.every(([k, v]) => k === salvo || pasaFiltro(r, k, v, cfg));
    const base = todas.filter(pasaBusq);
    const res = base.filter((r) => pasaTodo(r));
    // conteos por valor de cada filtro, sin contar el propio filtro (así un chip dice cuántos verías al tocarlo)
    const conteos: Record<string, Record<string, number>> = {};
    for (const k of cfg.filtros) {
      if (k === "fecha") continue;
      const c: Record<string, number> = {};
      for (const r of base) if (pasaTodo(r, k)) { const x = r[k] as unknown; for (const v of (Array.isArray(x) ? x : [x]).map(String)) c[v] = (c[v] ?? 0) + 1; }
      if (k === "tipo" && recurso === "aprobaciones") c.propuesta = (c["propuesta-agente"] ?? 0) + (c["propuesta-habilidad"] ?? 0);
      conteos[k] = c;
    }
    const [campo, dir] = (p.orden && cfg.orden.includes(p.orden.split(":")[0]) ? p.orden : cfg.ordenInicial).split(":");
    const s = dir === "asc" ? 1 : -1;
    res.sort((a, b) => {
      const x = a[campo], y = b[campo];
      if (typeof x === "number" && typeof y === "number") return (x - y) * s;
      const ORDEN_ESTADO = ["trabajando", "pide-permiso", "esperando-respuesta", "esperando", "sin-cupo", "pausa", "detenido", "dormido"];
      if (campo === "estado" && recurso === "agentes") return (ORDEN_ESTADO.indexOf(String(x)) - ORDEN_ESTADO.indexOf(String(y))) * s;
      const vx = campo === "agente" || campo === "de" ? nombreVisible(String(x)) : String(x);
      const vy = campo === "agente" || campo === "de" ? nombreVisible(String(y)) : String(y);
      return vx.localeCompare(vy, "es", { numeric: true }) * s;
    });
    let busqueda: RespuestaListado<unknown>["busqueda"];
    if (recurso === "notas") {
      // las conversaciones dicen lo que se habló, no lo que quedó decidido: siempre después de las notas, y solo con el interruptor encendido
      const conv = res.filter((r) => r.origen === "conversacion");
      const resto = res.filter((r) => r.origen !== "conversacion");
      res.length = 0; res.push(...resto, ...(ajustes.conversaciones_en_buscador ? conv : []));
      if (p.buscar) busqueda = significado.activo && !op.ollamaCaido ? { modo_usado: "significado" } : significado.activo ? { modo_usado: "palabras", motivo: "El buscador por significado no responde" } : { modo_usado: "palabras" };
    }
    const total = res.length;
    const pmax = Math.max(1, Math.ceil(total / p.por_pagina));
    const pagina = Math.min(p.pagina, pmax);
    return { items: res.slice((pagina - 1) * p.por_pagina, pagina * p.por_pagina) as unknown as TipoDe[R][], total, pagina, por_pagina: p.por_pagina, conteos, ...(busqueda ? { busqueda } : {}) };
  }

  const estado: Estado = { version: "0.1.0", raiz: `/Users/Shared/${NOMBRE_APP}-usuario/mi-empresa`, salud: "ok", detenidos: 0 };
  const motores: Motor[] = [
    { id: "claude", instalado: true, version: "2.1.329", ruta: `/Users/Shared/${NOMBRE_APP}-usuario/motores/claude`, firma_ok: true, sesion: "suscripcion" },
    { id: "codex", instalado: false, version: null, ruta: null, firma_ok: false, sesion: "sin-sesion" },
  ];
  const _equipoViejo: Equipo = {
    despiertos_max: 4,
    agentes: AGENTES.map((a, i) => ({
      nombre: a.nombre, nombre_visible: a.visible, rol: i === 0 ? "coordinador" : i === 3 ? "revisor" : "area",
      funcion: ["Reparte el trabajo y responde primero", "Atiende consultas y cotiza", "Factura y sigue la cobranza", "Revisa antes de enviar"][i],
      motor: "claude", estado: (["trabajando", "esperando", "pide-permiso", "dormido"] as const)[i], siempre_despierto: i === 0,
      canal: i < 2 ? { tipo: "telegram", via: "oficial" } : { tipo: "ninguno", via: null },
      herramientas: ["carpeta", "memoria", "agentes"], enlaces: i === 0 ? [{ a: "ventas", mensajes_hoy: 12, ultimo: "Cotización pedida" }] : [],
    })),
  };
  // Catálogo (DISENO 4.3 y 7.3; S12 de la fase 1): 6 propias y, en Trabajo, Calendar y Sheets disponibles; Gmail, Outlook y Excel no.
  const herramientas: Herramienta[] = [
    { id: "carpeta", grupo: "basicas", nombre: "Su carpeta", disponible: true, motivo: null, que: "Lee y escribe archivos en su propia carpeta" },
    { id: "internet", grupo: "basicas", nombre: "Buscar en internet", disponible: true, motivo: null, que: "Busca y lee páginas públicas" },
    { id: "memoria-empresa", grupo: "basicas", nombre: "Memoria de la empresa", disponible: true, motivo: null, que: "Busca y anota en el cerebro común" },
    { id: "a2a", grupo: "basicas", nombre: "Hablar con otros agentes", disponible: true, motivo: null, que: "Les pasa trabajo y preguntas" },
    { id: "tareas", grupo: "basicas", nombre: "Tareas programadas", disponible: true, motivo: null, que: "Repite una tarea cada día o cada semana" },
    { id: "calendario", grupo: "trabajo", nombre: "Google Calendar", disponible: true, motivo: null, que: "Ve tu agenda y propone reuniones", lee: "tus eventos" },
    { id: "planillas", grupo: "trabajo", nombre: "Google Sheets", disponible: true, motivo: null, que: "Lee planillas que compartas", lee: "las planillas que elijas" },
    { id: "correo", grupo: "trabajo", nombre: "Gmail", disponible: false, motivo: "Google pide una auditoría paga" },
    { id: "outlook", grupo: "trabajo", nombre: "Outlook", disponible: false, motivo: "Necesita un administrador de empresa" },
    { id: "excel", grupo: "trabajo", nombre: "Excel", disponible: false, motivo: "Todavía no hay conector oficial" },
    { id: "base-datos", grupo: "datos", nombre: "Base de datos", disponible: true, motivo: null, que: "Consulta datos de la empresa", lee: "las tablas de clientes y pedidos" },
  ];
  const cuentas: Cuenta[] = [
    { id: "mi-plan", tipo: "plan-claude", etiqueta: "Mi plan", motor: "claude", papel: "principal", en_uso: true },
    { id: "clave-api", tipo: "clave-anthropic", etiqueta: "Clave de la empresa", motor: "claude", papel: "respaldo", en_uso: false },
  ];

  void _equipoViejo;
  return {
    asignaciones,
    maquina,
    estado: () => responder(() => (op.apedido || op.capacidades ? { ...estado, isla: true } : estado)),
    motores: () => responder(() => motores),
    equipo: () => responder(() => {
      const e = equipoD.equipo();
      if (!op.apedido) return e;
      const agentes = aPedido(e.agentes);
      const resumen: Record<string, number> = { total: agentes.length };
      for (const a of agentes) resumen[a.estado] = (resumen[a.estado] ?? 0) + 1;
      return { ...e, agentes, modo: "apedido" as const, resumen };
    }),
    ficha: (id: string) => responder(() => { const f = equipoD.ficha(id); if (!f) throw new Error("no existe"); return f; }),
    guardarFicha: (id: string, f: unknown) => responder(() => equipoD.guardarFicha(id, f as never)),
    crearAgente: (f: unknown) => responder(() => equipoD.crear(f as never)),
    accion: (id: string, a: string) => responder(() => equipoD.accion(id, a as never)),
    aprobar: (h: string) => responder(() => equipoD.aprobarYAplicar(h)),
    deshacer: () => responder(() => equipoD.deshacer()),
    papelera: () => responder(() => equipoD.papelera()),
    equipoD,
    // ---------- fase 7 ----------
    decidir: (id: string, decision: string, por: "app" | "telegram" = "app", ficha?: unknown) => responder((): Decision | ReturnType<typeof equipoD.crear> => {
      const a = datos.aprobaciones.find((x) => x.id === id); if (!a) throw new Error("no existe");
      if (a.estado !== "pendiente") return { estado: a.estado, ya_resuelta: true, por: a.por ?? "app" };
      if (decision === "siempre" && a.irreversible) throw new Error("422: lo irreversible no ofrece Siempre");
      if (decision === "aprobar" && a.tipo === "propuesta-agente" && a.ficha) { const plan = equipoD.crear((ficha ?? a.ficha) as Ficha); a.estado = "aprobada"; a.por = por; return plan; }
      if (decision === "aprobar" && a.tipo === "propuesta-habilidad") { a.estado = "aprobada"; a.por = por; return equipoD.instalarHabilidad(a.agente, a.habilidad?.nombre ?? "habilidad"); }
      a.estado = decision === "no" ? "rechazada" : "aprobada"; a.por = por;
      equipoD.emitir({ tipo: "aprobacion.resuelta", id });
      return { estado: a.estado, ya_resuelta: false, por };
    }),
    crearTarea: (t: NuevaTarea) => responder(() => {
      const n = datos.tareas.length + 1;
      const fila: Tarea = { id: "T-" + n, n, titulo: t.titulo, agente: t.agente, estado: t.cuando === "ahora" ? "en-curso" : "fija", desde: ahora(), repetir: t.cuando === "repetir" ? (t.repetir === "cada-semana" ? "Cada semana " : "Cada día ") + (t.hora ?? "09:00") : t.cuando === "una-vez" ? `Una vez ${t.fecha ?? ""} ${t.hora ?? ""}`.trim() : "", cuando: t.cuando, hora: t.hora };
      datos.tareas.push(fila); equipoD.emitir({ tipo: "tarea.cambio", id: fila.id });
      return fila;
    }),
    accionTarea: (id: string, accion: string, agente?: string) => responder(() => {
      const t = datos.tareas.find((x) => x.id === id); if (!t) throw new Error("no existe");
      if (accion === "parar") t.estado = "parada"; else if (accion === "reanudar") t.estado = "en-curso"; else if (accion === "reasignar" && agente) t.agente = agente;
      equipoD.emitir({ tipo: "tarea.cambio", id });
      return t;
    }),
    nota: (id: string) => responder((): NotaCompleta => {
      const n = datos.notas.find((x) => x.id === id); if (!n) throw new Error("no existe");
      return { ...n, nombra: ["Comercial Ejemplo", "Ana Prueba"], texto: textos.get(id) ?? `# ${n.titulo}\n\nNota de ejemplo del tema ${n.tema}.\n\n- Precio de lista vigente desde noviembre.\n- Revisar con Administración antes de cotizar.` };
    }),
    editarNota: (id: string, texto: string) => responder(() => {
      const antes = textos.get(id) ?? ""; historial.set(id, [...(historial.get(id) ?? []), antes]); textos.set(id, texto); return { ok: true };
    }),
    deshacerNota: (id: string) => responder(() => { const h = historial.get(id) ?? []; const t = h.pop(); if (t === undefined) return { ok: false }; if (t) textos.set(id, t); else textos.delete(id); return { ok: true }; }),
    olvidarNota: (id: string) => responder(() => {
      const i = datos.notas.findIndex((x) => x.id === id); if (i < 0) throw new Error("no existe");
      const [n] = datos.notas.splice(i, 1);
      datos["papelera-notas"].push({ id: n.id, titulo: n.titulo, cuando: iso(Date.now()), vence: iso(Date.now() + 30 * DIA) });
      papeleraNotas.set(n.id, n);
      return { ok: true };
    }),
    recuperarNota: (id: string) => responder(() => {
      const n = papeleraNotas.get(id); if (!n) throw new Error("no está en la papelera");
      datos.notas.push(n); papeleraNotas.delete(id);
      datos["papelera-notas"].splice(datos["papelera-notas"].findIndex((x) => x.id === id), 1);
      return { ok: true };
    }),
    agregarNota: (texto: string) => responder(() => {
      const n = datos.notas.length + 2000;
      datos.notas.push({ id: "N-" + n, titulo: texto.split("\n")[0].slice(0, 80) || "Nota nueva", carpeta: "por-ordenar", tema: "sin-tema", quien: "coordinador", origen: "archivo", fecha: iso(Date.now()), fuente: "cerebro", vino: { quien: "Tú", desde: "archivo", ref: "Agregada desde la app" } });
      textos.set("N-" + n, texto);
      return { ok: true, id: "N-" + n };
    }),
    significado: () => responder(() => ({ ...significado, disponible: !op.ollamaCaido })),
    activarSignificado: (activar: boolean) => responder(() => { significado.activo = activar; significado.instalado = significado.instalado || activar; return { ...significado, disponible: !op.ollamaCaido }; }),
    ajustes: () => responder(() => ajustes),
    guardarAjustes: (a: Partial<Ajustes>) => responder(() => Object.assign(ajustes, a)),
    /** Solo en el doble: agrega una fila a Actividad (las pruebas mandan un texto con <script>). */
    actividadNueva: (resumen: string, de = "ventas") => {
      const n = datos.actividad.length + 1;
      datos.actividad.push({ id: "A-" + n, hora: ahora(), de, para: "tu", tipo: "mensaje", resumen });
      equipoD.emitir({ tipo: "actividad.nueva", id: "A-" + n });
    },
    herramientas: () => responder(() => herramientas),
    /** "Instalar": en el doble queda anotado (el núcleo deja el pedido y la isla abre su tarjeta). */
    pedirInstalar(id: string) {
      const c = CAPACIDADES_ISLA.find((x) => x.id === id);
      if (!c || op.capacidades !== "ok") throw new Error("404 no está en el catálogo");
      if (c.estado !== "disponible") throw new Error("422 ya está instalada");
      if (!pedidos.includes(id)) pedidos.push(id);
      return { id, pedido: new Date(AHORA).toISOString(), estado: "en_la_isla" as const };
    },
    pedidosInstalar: () => [...pedidos],
    cuentas: () => responder(() => cuentas),
    listar: <R extends Recurso>(recurso: R, p: Required<Omit<ParamsListado, "orden">> & { orden?: string }) => responder(() => {
      const capFiltro = p.filtros.cap;      // listar() lo saca de los filtros
      const r = listar(recurso, p);
      if (recurso === "programas") {
        const control = capacidadesDoble(op.capacidades ?? "sin_datos").items.find((c) => c.rol === "control_apps");
        return { ...r, items: (r.items as unknown as { partes: Capacidad[] }[]).map((f) => ({ ...f, partes: conGrupo(f.partes) })), isla: { ...capacidadesDoble(op.capacidades ?? "sin_datos").isla, hay_isla: true },
          control_apps: control ? { id: control.id, nombre: control.nombre, estado: control.estado, para: "todos" } : null };
      }
      if (recurso === "agentes-capacidad") {
        const c = CAPACIDADES_ISLA.find((x) => x.id === capFiltro);
        return c ? { ...r, capacidad: { id: c.id, para: asignaciones.para(c) } } : r;
      }
      if (recurso !== "capacidades") return r;
      const isla = capacidadesDoble(op.capacidades ?? "sin_datos").isla;
      return { ...r, isla: { ...isla, hay_isla: !!(op.apedido || op.capacidades) } };
    }),
  };
}
export type Doble = ReturnType<typeof crearDoble>;
