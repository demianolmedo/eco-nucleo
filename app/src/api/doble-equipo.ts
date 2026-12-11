/**
 * Núcleo de mentira, parte del equipo (fase 6): agentes, fichas, planes (proponer, aprobar, aplicar, deshacer), papelera,
 * acciones (crear, duplicar, pausar, reanudar, quitar, recuperar) y eventos en vivo, con las mismas formas que la API real
 * (PLAN 2.4 y 2.5, y lo acordado con la fase 3: `{propuesta, plan}` con huella).
 * Datos inventados. Ningún nombre de cliente real.
 */
import type { AccionAgente, AgenteEquipo, Equipo, Evento, Ficha, PermisoExtra, PersonaCanal, PlanPropuesto } from "./esquemas";

const NOMBRES: [string, string, string][] = [
  ["coordinador", "Coordinador", "Reparte el trabajo y responde primero"],
  ["ventas", "Ventas", "Atiende consultas y cotiza"],
  ["administracion", "Administración", "Factura y sigue la cobranza"],
  ["revisor", "Revisor", "Revisa antes de enviar"],
  ["cobranza", "Cobranza", "Recuerda pagos pendientes"],
  ["soporte", "Soporte", "Responde dudas de clientes"],
  ["compras", "Compras", "Pide precios a proveedores"],
  ["marketing", "Marketing", "Prepara publicaciones"],
  ["logistica", "Logística", "Sigue envíos y entregas"],
  ["personal", "Personal", "Lleva vacaciones y horarios"],
  ["legal", "Legal", "Revisa contratos"],
  ["contabilidad", "Contabilidad", "Cierra el mes"],
  ["produccion", "Producción", "Ordena los pedidos del taller"],
  ["calidad", "Calidad", "Registra reclamos"],
  ["diseno", "Diseño", "Arma presentaciones"],
  ["redes", "Redes", "Contesta mensajes de redes"],
  ["agenda", "Agenda", "Coordina reuniones"],
  ["investigacion", "Investigación", "Busca información de mercado"],
  ["inventario", "Inventario", "Cuenta existencias"],
  ["atencion", "Atención", "Recibe pedidos nuevos"],
];
const ESTADOS_4: AgenteEquipo["estado"][] = ["trabajando", "esperando", "pide-permiso", "dormido"];
const HERR = ["carpeta", "internet", "memoria-empresa", "a2a", "tareas", "base-datos", "calendario", "planillas"];
const ASUNTOS = ["Cotización pedida", "Factura de noviembre", "Revisar propuesta", "Cliente nuevo", "Envío demorado", "Precio actualizado"];

/** Huella corta y estable (no criptográfica: es un doble). */
function huella(s: string): string {
  let h1 = 0x811c9dc5, h2 = 0x01000193;
  for (let i = 0; i < s.length; i++) { h1 = Math.imul(h1 ^ s.charCodeAt(i), 16777619) >>> 0; h2 = Math.imul(h2 + s.charCodeAt(i), 2246822519) >>> 0; }
  return (h1.toString(16).padStart(8, "0") + h2.toString(16).padStart(8, "0"));
}
const copia = <T,>(x: T): T => JSON.parse(JSON.stringify(x));

export function crearEquipoDoble(cantidad = 4) {
  const n = Math.max(0, Math.min(NOMBRES.length, cantidad));
  const despiertosMax = 4;
  const fichas = new Map<string, Ficha>();
  const estados = new Map<string, AgenteEquipo["estado"]>();
  const enlaces = new Map<string, Map<string, { n: number; ultimo: string }>>();
  const permisos = new Map<string, PermisoExtra[]>();
  const personas = new Map<string, PersonaCanal[]>();
  const papelera: { ficha: Ficha; estado: AgenteEquipo["estado"]; cuando: number }[] = [];
  const eventos = new EventTarget();
  const emitir = (e: Evento) => eventos.dispatchEvent(new CustomEvent("evento", { detail: e }));

  function fichaNueva(nombre: string, visible: string, funcion: string, i: number): Ficha {
    return {
      nombre,
      identidad: { nombre_visible: visible, foto: null, tono: i % 3 === 1 ? "formal" : "cercano", presentacion: `Hola, soy ${visible}. ${funcion}.` },
      rol: { tipo: i === 0 ? "coordinador" : i === 3 ? "revisor" : "area", funcion, reglas: i === 0 ? ["Responde primero y reparte", "Nada sale sin el Revisor"] : ["Pide permiso antes de enviar"], respaldo: [{ cuenta: "mi-plan", modelo: "media" }, { cuenta: "clave-api", modelo: "media" }, { cuenta: "mi-chatgpt", modelo: "media" }] },
      herramientas: HERR.slice(0, 3 + (i % 4)).filter((h) => h !== "base-datos" || i % 2 === 0),
      escritura: [],
      nivel: i === 0 ? "libre-carpeta" : "lee-pide",
      permisos_extra: [],
      canal: i < 2 ? { tipo: "telegram", via: "oficial", permitidos: [100000001, 100000002] } : { tipo: "ninguno", via: null, permitidos: [] },
    };
  }
  for (let i = 0; i < n; i++) {
    const [id, vis, fun] = NOMBRES[i];
    fichas.set(id, fichaNueva(id, vis, fun, i));
    estados.set(id, n === 4 ? ESTADOS_4[i] : i < despiertosMax - 1 ? (["trabajando", "esperando", "pide-permiso"] as const)[i % 3] : i === despiertosMax - 1 ? "trabajando" : "dormido");
    permisos.set(id, Array.from({ length: i === 1 ? 14 : i % 3 }, (_, k) => ({ id: `${id}-p${k + 1}`, permiso: ["Leer la carpeta Facturas", "Enviar correos a clientes conocidos", "Escribir en la planilla de precios", "Usar la tarifa de envíos"][k % 4] + (k > 3 ? ` (${k + 1})` : ""), desde: new Date(Date.parse("2026-11-01T10:00:00Z") + k * 864e5).toISOString().replace("Z", "+00:00"), quien: "Tú" })));
    personas.set(id, i < 2 ? Array.from({ length: i === 0 ? 12 : 2 }, (_, k) => ({ id: 100000001 + k, nombre: ["Dueño", "Ana Prueba", "Luis Ejemplo", "Carla Modelo"][k % 4] + (k > 3 ? ` ${k + 1}` : "") })) : []);
  }
  // quién habló con quién hoy: el coordinador con casi todos, y algunos pares entre sí
  const ids = [...fichas.keys()];
  const hablar = (a: string, b: string, k: number, asunto: string) => {
    if (!enlaces.has(a)) enlaces.set(a, new Map());
    const m = enlaces.get(a)!, prev = m.get(b);
    m.set(b, { n: (prev?.n ?? 0) + k, ultimo: asunto });
  };
  ids.slice(1).forEach((b, i) => { if (estados.get(b) !== "dormido") hablar(ids[0], b, [16, 7, 3, 9, 2][i % 5], ASUNTOS[i % ASUNTOS.length]); });
  if (ids.includes("ventas") && ids.includes("administracion")) hablar("ventas", "administracion", 4, "Factura de noviembre");

  function agenteDe(id: string): AgenteEquipo {
    const f = fichas.get(id)!;
    const salen = [...(enlaces.get(id) ?? new Map()).entries()].map(([a, v]) => ({ a, mensajes_hoy: v.n, ultimo: v.ultimo }));
    return {
      nombre: id, nombre_visible: f.identidad.nombre_visible, rol: f.rol.tipo, funcion: f.rol.funcion, motor: "claude",
      estado: estados.get(id)!, siempre_despierto: f.rol.tipo === "coordinador", canal: { tipo: f.canal.tipo, via: f.canal.via },
      herramientas: f.herramientas, enlaces: salen, cerebro: { busco_hoy: (id.length * 3) % 11, anoto_hoy: id.length % 4 },
      en_respaldo: id === "administracion" ? true : undefined,
      ultima_vez: new Date(Date.parse("2026-11-27T10:00:00-04:00") - [...fichas.keys()].indexOf(id) * 3600e3).toISOString().replace("Z", "+00:00"),
    };
  }
  function equipo(): Equipo {
    // despiertos primero, después el resto (DISENO 4.2)
    const lista = [...fichas.keys()].map(agenteDe).sort((x, y) => Number(x.estado === "dormido") - Number(y.estado === "dormido"));
    return { agentes: lista, despiertos_max: despiertosMax, cerebro: { notas: 412, semantico: false } };
  }

  // ---------- Planes ----------
  type Pendiente = { huella: string; texto: string[]; aplicar: () => () => void };
  const pendientes = new Map<string, Pendiente>();
  const hechos: (() => void)[] = []; // deshacer, del más nuevo al más viejo
  let contador = 0;
  function proponer(texto: string[], aplicar: () => () => void): PlanPropuesto {
    contador++;
    const h = huella(texto.join("|") + contador);
    const propuesta = "plan-" + contador;
    pendientes.set(h, { huella: h, texto, aplicar });
    return { propuesta, plan: { huella: h, acciones: texto.map((t) => ({ tipo: "cambio", detalle: t })), texto } };
  }
  const TONO: Record<string, string> = { cercano: "Cercano", formal: "Formal", directo: "Directo", otro: "Otro" };
  const NIVEL: Record<string, string> = { "solo-lee": "Solo lee", "lee-pide": "Lee y pide permiso para cambiar", "libre-carpeta": "Trabaja libre en su carpeta" };
  function diferencias(a: Ficha, b: Ficha): string[] {
    const t: string[] = [];
    if (a.identidad.nombre_visible !== b.identidad.nombre_visible) t.push(`Nombre: ${a.identidad.nombre_visible} → ${b.identidad.nombre_visible}`);
    if (a.identidad.tono !== b.identidad.tono) t.push(`Tono: ${TONO[a.identidad.tono]} → ${TONO[b.identidad.tono]}`);
    if (a.identidad.presentacion !== b.identidad.presentacion) t.push("Cómo se presenta: texto nuevo");
    if (a.identidad.foto !== b.identidad.foto) t.push("Foto nueva");
    if (a.rol.tipo !== b.rol.tipo) t.push(`Tipo: ${a.rol.tipo} → ${b.rol.tipo}`);
    if (a.rol.funcion !== b.rol.funcion) t.push(`Qué hace: ${b.rol.funcion}`);
    if (JSON.stringify(a.rol.reglas) !== JSON.stringify(b.rol.reglas)) t.push(`Sus reglas: ${b.rol.reglas.length}`);
    if (JSON.stringify(a.rol.respaldo) !== JSON.stringify(b.rol.respaldo)) t.push("Cuenta y modelo, o el orden de respaldo");
    for (const h of b.herramientas) if (!a.herramientas.includes(h)) t.push(`Se enciende: ${h}`);
    for (const h of a.herramientas) if (!b.herramientas.includes(h)) t.push(`Se apaga: ${h}`);
    if (a.nivel !== b.nivel) t.push(`Nivel: ${NIVEL[b.nivel]}`);
    if (JSON.stringify(a.canal) !== JSON.stringify(b.canal)) t.push("Canal");
    return t;
  }
  function guardarFicha(id: string, parcial: Partial<Ficha>): PlanPropuesto {
    const actual = fichas.get(id);
    if (!actual) throw new Error("no existe");
    // como la API real: recibe un subconjunto y lo mezcla con la ficha actual
    const nueva: Ficha = { ...copia(actual), ...copia(parcial), nombre: id, canal: parcial.canal ? { ...actual.canal, ...parcial.canal } : actual.canal } as Ficha;
    const texto = diferencias(actual, nueva);
    return proponer(texto.length ? texto : ["Sin cambios"], () => { const antes = copia(actual); fichas.set(id, copia(nueva)); return () => fichas.set(id, antes); });
  }
  function libre(base: string): string { let s = base, i = 2; while (fichas.has(s)) s = `${base}-${i++}`; return s; }
  function crear(parcial: Partial<Ficha>): PlanPropuesto {
    const base: Ficha = { nombre: "agente", identidad: { nombre_visible: "", foto: null, tono: "cercano", presentacion: "" }, rol: { tipo: "area", funcion: "", reglas: [], respaldo: [] }, herramientas: [], escritura: [], nivel: "lee-pide", permisos_extra: [], canal: { tipo: "ninguno", via: null, permitidos: [] } };
    const f: Ficha = { ...base, ...copia(parcial) } as Ficha;
    const id = libre(f.nombre || "agente");
    // E4: un agente nuevo nace con permisos mínimos aunque el borrador pida otra cosa
    const segura: Ficha = { ...copia(f), nombre: id, nivel: f.nivel === "libre-carpeta" ? "lee-pide" : f.nivel, permisos_extra: [], escritura: [] };
    return proponer([`Agente nuevo: ${segura.identidad.nombre_visible}`, `Nivel: ${NIVEL[segura.nivel]}`, `Herramientas: ${segura.herramientas.length}`], () => {
      fichas.set(id, segura); estados.set(id, "esperando"); permisos.set(id, []); personas.set(id, []);
      return () => { fichas.delete(id); estados.delete(id); };
    });
  }
  function accion(id: string, a: AccionAgente): PlanPropuesto {
    if (a === "recuperar") {
      const i = papelera.findIndex((p) => p.ficha.nombre === id);
      if (i < 0) throw new Error("no está en la papelera");
      const item = papelera[i];
      return proponer([`Recuperar: ${item.ficha.identidad.nombre_visible}`], () => {
        papelera.splice(papelera.indexOf(item), 1); fichas.set(item.ficha.nombre, item.ficha); estados.set(item.ficha.nombre, item.estado);
        return () => { fichas.delete(item.ficha.nombre); papelera.push(item); };
      });
    }
    const f = fichas.get(id); if (!f) throw new Error("no existe");
    if (a === "duplicar") {
      // copia rol, reglas, herramientas y permisos; no copia el canal ni la memoria
      const d: Ficha = { ...copia(f), nombre: libre(id + "-copia"), identidad: { ...f.identidad, nombre_visible: `Copia de ${f.identidad.nombre_visible}`, foto: null }, canal: { tipo: "ninguno", via: null, permitidos: [] } };
      return crear(d);
    }
    if (a === "pausar" || a === "reanudar") {
      const nuevo = a === "pausar" ? "pausa" : "esperando";
      return proponer([`${a === "pausar" ? "Pausar" : "Reanudar"}: ${f.identidad.nombre_visible}`], () => {
        const antes = estados.get(id)!; estados.set(id, nuevo); emitir({ tipo: "agente.estado", agente: id, estado: nuevo });
        return () => { estados.set(id, antes); emitir({ tipo: "agente.estado", agente: id, estado: antes }); };
      });
    }
    // quitar: carpeta y memoria a la papelera de 30 días
    return proponer([`Quitar: ${f.identidad.nombre_visible}`, "Su carpeta y su memoria van a la papelera por 30 días"], () => {
      const item = { ficha: f, estado: estados.get(id)!, cuando: Date.now() };
      fichas.delete(id); estados.delete(id); papelera.push(item);
      return () => { papelera.splice(papelera.indexOf(item), 1); fichas.set(id, f); estados.set(id, item.estado); };
    });
  }
  function aprobarYAplicar(h: string): { ok: true } {
    const p = pendientes.get(h); if (!p) throw new Error("plan desconocido");
    pendientes.delete(h);
    hechos.push(p.aplicar());
    emitir({ tipo: "plan.avance", propuesta: h });
    return { ok: true };
  }
  function deshacer(): { ok: boolean } { const f = hechos.pop(); if (f) f(); return { ok: !!f }; }

  /** Habilidad aprobada: el núcleo la instala en la carpeta de skills del agente (de solo lectura para él). */
  const habilidades = new Map<string, string[]>();
  function instalarHabilidad(agente: string, nombre: string): PlanPropuesto {
    return proponer([`Instalar la habilidad ${nombre} en ${fichas.get(agente)?.identidad.nombre_visible ?? agente}`], () => {
      habilidades.set(agente, [...(habilidades.get(agente) ?? []), nombre]);
      return () => habilidades.set(agente, (habilidades.get(agente) ?? []).filter((x) => x !== nombre));
    });
  }

  /** a2a: un agente le escribe a otro. Si el destino duerme, se despierta (PLAN 2.6). */
  function decir(de: string, para: string, asunto: string) {
    if (!fichas.has(de) || !fichas.has(para)) return;
    hablar(de, para, 1, asunto);
    emitir({ tipo: "a2a.mensaje", de, para, asunto });
    if (estados.get(para) === "dormido") { estados.set(para, "trabajando"); emitir({ tipo: "agente.estado", agente: para, estado: "trabajando" }); }
  }

  return {
    instalarHabilidad, habilidadesDe: (id: string) => habilidades.get(id) ?? [],
    equipo, ficha: (id: string) => copia(fichas.get(id) ?? null), guardarFicha, crear, accion, aprobarYAplicar, deshacer, decir, eventos, emitir,
    papelera: () => papelera.map((p) => ({ nombre: p.ficha.nombre, nombre_visible: p.ficha.identidad.nombre_visible, cuando: new Date(p.cuando).toISOString() })),
    permisosDe: (id: string) => permisos.get(id) ?? [],
    personasDe: (id: string) => personas.get(id) ?? [],
    agentes: () => equipo().agentes,
    estadoDe: (id: string) => estados.get(id),
  };
}
export type EquipoDoble = ReturnType<typeof crearEquipoDoble>;
