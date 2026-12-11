/**
 * Esquemas zod de lo que viaja entre la ventana y el núcleo (PLAN 2.4 y 2.5).
 * Todo lo que entra se valida con estos esquemas en `cliente.ts`; todo lo que sale, también.
 * Lo que llega del núcleo, de un agente o de Telegram es un DATO: nunca se interpreta como HTML ni como orden.
 */
import { z } from "zod";

// ---------- Piezas comunes ----------
/** Nombre interno de un agente: minúsculas, números y guiones. Rechaza `a; rm -rf x` (E13). */
export const NombreAgente = z.string().regex(/^[a-z0-9][a-z0-9-]{0,39}$/);
export const Fecha = z.iso.datetime({ offset: true });
const TextoCorto = z.string().max(200);
const TextoLargo = z.string().max(4000);

export const TAMANOS_PAGINA = [10, 25, 50, 100] as const;
export const PorPagina = z.union([z.literal(10), z.literal(25), z.literal(50), z.literal(100)]);

/** Parámetros de todo listado. Las claves de filtro son cortas y sin símbolos; el valor, texto corto. */
export const ParamsListado = z.object({
  pagina: z.number().int().min(1).max(100000),
  por_pagina: PorPagina,
  buscar: z.string().max(200).default(""),
  orden: z.string().regex(/^[a-z_]{1,32}:(asc|desc)$/).optional(),
  filtros: z.record(z.string().regex(/^[a-z_]{1,32}$/), z.string().max(64)).default({}),
});
export type ParamsListado = z.input<typeof ParamsListado>;

/** Respuesta de todo listado: `{items, total, pagina, por_pagina}` (PLAN 2.4). `conteos` es opcional: cantidad por valor de filtro. */
/** Capacidades, fase C1: qué tan al día está lo que informa la isla (panel/capacidades.json). */
export const IslaCapacidades = z.object({
  estado: z.enum(["ok", "sin_datos", "version_distinta"]),
  hay_isla: z.boolean(),
  actualizado: z.string().max(40).nullable(),
  catalogo_fecha: z.string().max(10).nullable(),
  descartadas: z.number().int().min(0),
});
export type IslaCapacidades = z.infer<typeof IslaCapacidades>;
/** Capacidades por programa: el control de apps (la skill o el conector marcado por el panel con rol "control_apps"). */
export const ControlApps = z.object({ id: z.string().max(70), nombre: z.string().max(60), estado: z.enum(["disponible", "prendida", "apagada", "con_problemas"]),
  para: z.union([z.literal("todos"), z.array(z.string().regex(/^[a-z0-9-]{1,40}$/)).max(500)]) });
export type ControlApps = z.infer<typeof ControlApps>;

export function Listado<T extends z.ZodTypeAny>(item: T) {
  return z.object({
    items: z.array(item).max(100),
    total: z.number().int().min(0),
    pagina: z.number().int().min(1),
    por_pagina: PorPagina,
    conteos: z.record(z.string(), z.record(z.string(), z.number().int().min(0))).optional(),
    /** Memoria: con qué buscó el núcleo; si cayó a palabras, el motivo. */
    busqueda: z.object({ modo_usado: z.enum(["palabras", "significado"]), motivo: z.string().max(200).optional() }).optional(),
    /** Capacidades (fase C1): el estado del archivo de la isla. */
    isla: IslaCapacidades.optional(),
    /** Capacidades por programa: la skill o el conector que abre y maneja las apps por la pantalla, y quién lo tiene. */
    control_apps: ControlApps.nullable().optional(),
    /** "Dar a…": para quién está hoy la capacidad ("todos", también los nuevos, o la lista elegida). */
    capacidad: z.object({ id: z.string().max(70), para: z.union([z.literal("todos"), z.array(z.string().regex(/^[a-z0-9-]{1,40}$/)).max(500)]) }).passthrough().optional(),
  });
}
export interface RespuestaListado<T> { items: T[]; total: number; pagina: number; por_pagina: 10 | 25 | 50 | 100; conteos?: Record<string, Record<string, number>>; busqueda?: { modo_usado: "palabras" | "significado"; motivo?: string }; isla?: IslaCapacidades; control_apps?: ControlApps | null; capacidad?: { id: string; para: "todos" | string[] } }

// ---------- GET /v1/estado ----------
export const Estado = z.object({
  version: z.string().regex(/^\d+\.\d+\.\d+/),
  raiz: z.string().max(500),
  salud: z.enum(["ok", "detenido", "sin-motor", "actualizando"]),
  detenidos: z.number().int().min(0),
  /** NexOS: hay isla (modo a pedido o archivos del panel). La app suma las secciones de la isla, como Capacidades. */
  isla: z.boolean().optional(),
});
export type Estado = z.infer<typeof Estado>;

// ---------- GET /v1/motores ----------
export const Motor = z.object({
  id: z.enum(["claude", "codex", "antigravity", "local"]),   // antigravity y local solo con ?todos=1 (NexOS 10g)
  instalado: z.boolean(),
  version: z.string().max(40).nullable(),
  ruta: z.string().max(500).nullable(),
  firma_ok: z.boolean(),
  sesion: z.enum(["sin-sesion", "suscripcion", "clave"]),
  alcance: z.enum(["app", "generar"]).optional(),   // con ?todos=1: "generar" = por ahora solo genera su configuración
  /** NexOS, motores a pedido: la capacidad que se instala por la puerta (con el sí de la isla) y su peso, si está medido */
  capacidad: z.string().max(70).optional(), descarga_mb: z.number().min(0).nullable().optional(),
});
export type Motor = z.infer<typeof Motor>;

// ---------- GET /v1/equipo ----------
/** Ecosistema isla y app, fase 1: a pedido (NexOS) un agente sin turno es "listo" y, si la conexión no anda, "sin-conexion". */
export const EstadoAgente = z.enum(["trabajando", "esperando", "esperando-respuesta", "pide-permiso", "dormido", "pausa", "sin-cupo", "detenido", "listo", "sin-conexion"]);
export const Canal = z.object({ tipo: z.enum(["telegram", "ninguno"]), via: z.enum(["oficial", "puente"]).nullable() });
export const AgenteEquipo = z.object({
  nombre: NombreAgente,
  nombre_visible: TextoCorto,
  rol: z.enum(["coordinador", "area", "revisor"]),
  funcion: TextoCorto,
  motor: z.enum(["claude", "codex", "local"]),
  estado: EstadoAgente,
  siempre_despierto: z.boolean(),
  canal: Canal,
  herramientas: z.array(z.string().regex(/^[a-z0-9-]{1,40}$/)).max(50),
  enlaces: z.array(z.object({ a: NombreAgente, mensajes_hoy: z.number().int().min(0), ultimo: TextoCorto.nullable() })).max(200),
  cerebro: z.object({ busco_hoy: z.number().int().min(0), anoto_hoy: z.number().int().min(0) }).optional(),
  en_respaldo: z.boolean().optional(),
  /** Última vez que trabajó (para elegir qué 12 puestos dibuja el mapa: despiertos primero, después los más recientes). */
  ultima_vez: Fecha.optional(),
});
export type AgenteEquipo = z.infer<typeof AgenteEquipo>;
export const Equipo = z.object({
  agentes: z.array(AgenteEquipo).max(500),
  despiertos_max: z.number().int().min(1).max(32),
  cerebro: z.object({ notas: z.number().int().min(0), semantico: z.boolean() }).optional(),
  /** Solo a pedido (NexOS): el equipo no tiene agentes prendidos; el encabezado cuenta estados, no despiertos. */
  modo: z.literal("apedido").optional(),
  resumen: z.record(z.string(), z.number().int().min(0)).optional(),
});
export type Equipo = z.infer<typeof Equipo>;

// ---------- Ficha (PLAN 2.5): 6 pestañas ----------
export const Ficha = z.object({
  nombre: NombreAgente,
  identidad: z.object({ nombre_visible: TextoCorto, foto: z.string().max(40).nullable(), tono: z.enum(["cercano", "formal", "directo", "otro"]), presentacion: TextoLargo }),
  rol: z.object({
    tipo: z.enum(["coordinador", "area", "revisor"]),
    funcion: TextoCorto,
    reglas: z.array(TextoCorto).max(50),
    respaldo: z.array(z.object({ cuenta: z.string().max(40), modelo: z.string().max(60) })).max(8),
  }),
  herramientas: z.array(z.string().regex(/^[a-z0-9-]{1,40}$/)).max(50),
  /** Herramientas de "Datos de la empresa" con escritura encendida (por defecto, ninguna: solo lectura). */
  escritura: z.array(z.string().regex(/^[a-z0-9-]{1,40}$/)).max(50).default([]),
  nivel: z.enum(["solo-lee", "lee-pide", "libre-carpeta"]),
  permisos_extra: z.array(TextoCorto).max(50),
  canal: Canal.extend({ permitidos: z.array(z.number().int().positive()).max(50) }),
});
export type Ficha = z.infer<typeof Ficha>;

/** Respuesta de PUT /v1/agentes/{n}/ficha, POST /v1/agentes y POST /v1/agentes/{n}/accion: un plan que el dueño aprueba. */
export const PlanPropuesto = z.object({
  propuesta: z.string().regex(/^[a-z0-9-]{1,60}$/),
  plan: z.object({
    huella: z.string().regex(/^[a-f0-9]{8,64}$/),
    acciones: z.array(z.unknown()).max(200),
    texto: z.union([z.string().max(200000), z.array(z.string().max(300)).max(100)]),
    aprobado: z.boolean().optional(),
  }),
});
export type PlanPropuesto = z.infer<typeof PlanPropuesto>;
export const AccionAgente = z.enum(["duplicar", "pausar", "reanudar", "quitar", "recuperar"]);
export type AccionAgente = z.infer<typeof AccionAgente>;

/** Permiso extra de un agente (pestaña Permisos): desde cuándo y quién lo dio. */
export const PermisoExtra = z.object({ id: z.string().regex(/^[a-z0-9-]{1,60}$/), permiso: TextoCorto, desde: Fecha, quien: TextoCorto });
export type PermisoExtra = z.infer<typeof PermisoExtra>;
/** Persona que puede escribirle a un agente por Telegram (lista de permitidos por id numérico, E10). */
export const PersonaCanal = z.object({ id: z.number().int().positive(), nombre: TextoCorto });
export type PersonaCanal = z.infer<typeof PersonaCanal>;

/** Eventos del núcleo (SSE /v1/eventos). */
export const Evento = z.discriminatedUnion("tipo", [
  z.object({ tipo: z.literal("agente.estado"), agente: NombreAgente, estado: EstadoAgente }),
  z.object({ tipo: z.literal("a2a.mensaje"), de: NombreAgente, para: NombreAgente, asunto: TextoCorto }),
  z.object({ tipo: z.literal("cerebro.busqueda"), agente: NombreAgente }),
  z.object({ tipo: z.literal("cerebro.nota"), agente: NombreAgente.optional(), ruta: z.string().max(500).optional() }),
  z.object({ tipo: z.literal("aprobacion.nueva"), id: z.string().max(20) }),
  z.object({ tipo: z.literal("aprobacion.resuelta"), id: z.string().max(20) }),
  z.object({ tipo: z.literal("plan.avance"), propuesta: z.string().max(80).optional(), fase: z.string().max(20).optional() }),
  z.object({ tipo: z.literal("tarea.cambio"), id: z.string().max(20) }),
  z.object({ tipo: z.literal("actividad.nueva"), id: z.string().max(20).optional() }),
  // NexOS, pedido 8: un agente creado o cambiado (por la app, la isla o el MCP) y un borrador que dejó un agente
  z.object({ tipo: z.literal("agente.creado"), agente: NombreAgente, cambio: z.string().max(20).optional() }),
  z.object({ tipo: z.literal("agente.cambiado"), agente: NombreAgente, cambio: z.string().max(20).optional() }),
  z.object({ tipo: z.literal("borrador.listo"), agente: NombreAgente, propuesta: z.string().regex(/^pr-[0-9a-f]{12}$/), cambio: z.string().max(20).optional(), de: NombreAgente.optional() }),
  z.object({ tipo: z.literal("permisos.ampliados"), texto: z.string().max(600), agente: NombreAgente.optional() }),
  // el "Ver" de la isla con la app ya abierta: el panel lo pide y la app va a esa sección
  z.object({ tipo: z.literal("app.ir_a"), ruta: z.string().regex(/^\/(nexo(\/[a-z]{1,20})?|conversaciones(\/[a-z0-9][a-z0-9-]{0,24}-\d{1,9})?|capacidades|equipo)$/) }),
]);
/** NexOS, pedido 8: el borrador que dejó un agente por el MCP (una propuesta sin plan), para "Ajustar" en la app. */
export const BorradorAgente = z.object({
  propuesta: z.string().regex(/^pr-[0-9a-f]{12}$/), tipo: z.enum(["crear", "ficha", "duplicar"]), agente: NombreAgente,
  cambios: z.record(z.string(), z.unknown()), creada: z.number().nullable().optional(),
});
export type BorradorAgente = z.infer<typeof BorradorAgente>;
export type Evento = z.infer<typeof Evento>;

// ---------- Plan del kit ----------
export const Plan = z.object({
  id: z.string().regex(/^[a-z0-9-]{1,40}$/),
  estado: z.enum(["propuesto", "aprobado", "aplicado", "deshecho"]),
  pasos: z.array(z.object({ descripcion: TextoCorto })).max(200),
});
export type Plan = z.infer<typeof Plan>;

// ---------- Listados ----------
export const Aprobacion = z.object({
  id: z.string().regex(/^P-\d{1,7}$/),
  n: z.number().int().min(1),
  agente: NombreAgente,
  tipo: z.enum(["permiso", "propuesta-agente", "propuesta-habilidad"]),
  quiere: TextoCorto,
  porque: TextoCorto,
  accion: TextoLargo,
  irreversible: z.boolean(),
  estado: z.enum(["pendiente", "aprobada", "rechazada"]),
  cuando: Fecha,
  /** Propuesta de agente: la ficha completa que armó el coordinador (borrador). */
  ficha: z.lazy(() => Ficha).optional(),
  /** Propuesta de habilidad: su nombre y su texto completo, para leerlo antes de aprobar. */
  habilidad: z.object({ nombre: TextoCorto, texto: z.string().max(20000) }).optional(),
  /** Quién la resolvió (la misma decisión puede llegar por Telegram y por la app). */
  por: z.enum(["app", "telegram", "terminal"]).optional(),
});
export type Aprobacion = z.infer<typeof Aprobacion>;

export const Tarea = z.object({
  id: z.string().regex(/^T-\d{1,7}$/),
  n: z.number().int().min(1),
  titulo: TextoCorto,
  agente: NombreAgente,
  estado: z.enum(["en-curso", "en-espera", "hecha", "fija", "parada"]),
  desde: Fecha,
  repetir: z.string().max(60),
  cuando: z.enum(["ahora", "repetir", "una-vez"]).optional(),
  hora: z.string().max(25).optional(),
});
export const NuevaTarea = z.object({
  titulo: z.string().trim().min(1).max(300),
  agente: NombreAgente,
  cuando: z.enum(["ahora", "repetir", "una-vez"]),
  repetir: z.enum(["cada-dia", "cada-semana"]).optional(),
  hora: z.string().regex(/^\d{2}:\d{2}$/).optional(),
  fecha: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional(),
});
export type NuevaTarea = z.infer<typeof NuevaTarea>;
export const AccionTarea = z.enum(["parar", "reanudar", "reasignar"]);
export type Tarea = z.infer<typeof Tarea>;

export const FuenteNota = z.enum(["indice", "memorias", "cerebro", "handoff", "consulto"]);
export type FuenteNota = z.infer<typeof FuenteNota>;
export const Nota = z.object({
  id: z.string().regex(/^N-\d{1,7}$/),
  titulo: TextoCorto,
  fuente: FuenteNota.optional(),
  agente: NombreAgente.optional(),
  tipo: z.enum(["persona", "proyecto", "forma", "referencia"]).optional(),
  reemplazada: z.boolean().optional(),
  /** De dónde vino: quién la escribió, cuándo y desde qué conversación o archivo. En "consulto", el mensaje que la disparó. */
  vino: z.object({ quien: TextoCorto, desde: z.enum(["conversacion", "archivo"]), ref: TextoCorto }).optional(),
  carpeta: z.enum(["por-ordenar", "proyectos", "areas", "recursos", "archivo", "diario"]),
  tema: z.string().max(40),
  quien: NombreAgente,
  origen: z.enum(["conversacion", "archivo", "agente"]),
  fecha: Fecha,
  /** Personas y empresas que nombra la nota. */
  nombra: z.array(TextoCorto).max(50).optional(),
});
export type Nota = z.infer<typeof Nota>;

export const Actividad = z.object({
  id: z.string().regex(/^A-\d{1,7}$/),
  hora: Fecha,
  de: NombreAgente,
  para: z.string().max(40),
  tipo: z.enum(["mensaje", "accion", "aviso", "cambio-cuenta"]),
  resumen: TextoCorto,
});
export type Actividad = z.infer<typeof Actividad>;

export const Herramienta = z.object({
  id: z.string().regex(/^[a-z0-9-]{1,40}$/),
  grupo: z.enum(["basicas", "trabajo", "datos"]),
  nombre: TextoCorto,
  disponible: z.boolean().default(true),
  motivo: TextoCorto.nullable().default(null),
  /** Una línea de qué le permite al agente (el núcleo la manda como `que_permite`). */
  que: TextoCorto.optional(),
  que_permite: TextoCorto.optional(),
  solo_lectura: z.boolean().optional(),
  /** Qué va a poder leer al encenderla. */
  lee: TextoCorto.optional(),
});
export type Herramienta = z.infer<typeof Herramienta>;

/** Cuentas: nunca traen la credencial (PLAN 2.8). */
/** Fase 8b: una ventana de cupo (semana o ventana corta), con su porcentaje y cuándo se renueva. Sin lectura, pct es null. */
const VentanaCupo = z.object({ pct: z.number().min(0).max(100).nullable(), renueva: Fecha.nullable().optional() });
export const Cupo = z.object({
  medido: z.boolean(), estimado: z.boolean().optional(), agotada: z.boolean().optional(),
  pct: z.number().min(0).max(100).nullable(),
  ventanas: z.object({ five_hour: VentanaCupo.optional(), seven_day: VentanaCupo.optional() }).partial().optional(),
  renueva: Fecha.nullable().optional(),
  gasto: z.number().min(0).nullable().optional(), tope: z.number().min(0).nullable().optional(),
  error: z.boolean().optional(), sesion_vencida: z.boolean().optional(),
});
export type Cupo = z.infer<typeof Cupo>;
export const Cuenta = z.object({
  id: z.string().regex(/^[a-z0-9-]{1,40}$/),
  tipo: z.enum(["plan-claude", "clave-anthropic", "chatgpt", "clave-openai", "local", "equipo", "servidor"]),
  etiqueta: z.string().max(40),
  motor: z.enum(["claude", "codex", "local", "antigravity", "servidor"]),
  papel: z.enum(["principal", "respaldo"]),
  en_uso: z.boolean(),
  suscripcion: z.boolean().optional(),
  agentes: z.array(NombreAgente).max(200).optional(),
  cupo: Cupo.optional(),
  /** Ecosistema isla y app, fase 2: solo con el archivo del panel de la isla. "propia" = cuenta del núcleo; las demás son
   * conexiones "de este equipo" (sesión iniciada en el equipo), "incluida" (el modelo local) o "servidor" (de la empresa). */
  origen: z.enum(["propia", "equipo", "incluida", "servidor"]).optional(),
  estado: z.enum(["lista", "preparando", "sin-sesion", "sin-cupo", "detenida", "error"]).optional(),
  /** "preparando": el modelo local se está bajando (primer arranque); el porcentaje. */
  avance: z.number().int().min(0).max(100).optional(),
  modelo: z.string().max(80).nullable().optional(),
  elegida: z.boolean().optional(),
  solo_lectura: z.boolean().optional(),
}).strict();
export type Cuenta = z.infer<typeof Cuenta>;
/** Una conexión que informa el panel de la isla (solo lectura): GET /v1/conexiones. */
export type Conexion = Cuenta & { origen: "equipo" | "incluida" | "servidor" };
/** GET /v1/cuentas/{id}/cupo: el cupo más el umbral del cambio automático. */
export const CupoCuenta = Cupo.extend({ id: z.string().max(40), umbral: z.number().int().min(50).max(100), automatico: z.boolean().default(true) });
/** GET /v1/agentes/{n}/cuenta: con qué cuenta y motor corre ahora, y el orden de respaldo. */
export const CuentaAgente = z.object({
  agente: NombreAgente, cuenta: z.string().max(40).nullable(), modelo: z.string().max(40).nullable(), motor: z.string().max(20).nullable().optional(),
  principal: z.boolean(), orden: z.array(z.object({ cuenta: z.string().max(40), modelo: z.string().max(40).nullable().optional() })).max(10),
  desde: Fecha.nullable().optional(), motivo: z.string().max(300).nullable().optional(), vuelve: Fecha.nullable().optional(),
  sin_cupo: z.boolean().optional(), sin_cupo_vuelve: Fecha.nullable().optional(),
});
export type CuentaAgente = z.infer<typeof CuentaAgente>;

/** POST /v1/credenciales: solo sale. El núcleo nunca la devuelve. */
export const Credencial = z.object({
  tipo: z.enum(["clave-anthropic", "clave-openai", "bot-telegram"]),
  cuenta: z.string().regex(/^[a-z0-9-]{1,40}$/),
  valor: z.string().min(8).max(300).regex(/^[\x21-\x7e]+$/),
});

/** Nota con su texto (GET /v1/memoria/notas/{id}). */
export const NotaCompleta = Nota.extend({ texto: z.string().max(200000) });
export type NotaCompleta = z.infer<typeof NotaCompleta>;
/** Persona o empresa del cerebro (el grafo, como lista). */
export const Entidad = z.object({ id: z.string().regex(/^[a-z0-9-]{1,80}$/), nombre: TextoCorto, tipo: z.enum(["persona", "empresa"]), notas: z.number().int().min(0) });
export type Entidad = z.infer<typeof Entidad>;
/** Nota en la papelera (recuperable 30 días). */
export const NotaPapelera = z.object({ id: z.string().regex(/^N-\d{1,7}$/), titulo: TextoCorto, cuando: Fecha, vence: Fecha });
export type NotaPapelera = z.infer<typeof NotaPapelera>;
/** Estado del buscador por significado (S11: embeddinggemma, 621 MB, con Ollama). */
export const Significado = z.object({ activo: z.boolean(), instalado: z.boolean(), disponible: z.boolean(), tamano_mb: z.number().int().min(0), modelo: z.string().max(80) });
export type Significado = z.infer<typeof Significado>;
export const Ajustes = z.object({ conversaciones_en_buscador: z.boolean(), despiertos_max: z.number().int().min(1).max(32), obsidian: z.boolean().optional() });
export type Ajustes = z.infer<typeof Ajustes>;
/** Resultado de decidir un pedido: si ya estaba resuelto (por Telegram o por la app), no se aplica dos veces. */
export const Decision = z.object({ estado: z.enum(["pendiente", "aprobada", "rechazada"]), ya_resuelta: z.boolean(), por: z.enum(["app", "telegram", "terminal"]).optional() });
export type Decision = z.infer<typeof Decision>;

/** Capacidades, fase C1 (solo lectura): skills, conectores y apps de la isla, más las herramientas de fábrica del núcleo. */
export const Capacidad = z.object({
  id: z.string().regex(/^[a-z0-9][a-z0-9._-]{0,70}$/),
  tipo: z.enum(["skill", "conector", "app", "fabrica"]),
  nombre: z.string().max(60),
  nivel: z.enum(["nexos", "fabricante", "revisado", "sin_revisar", "persona", "otro_programa", "sistema"]),
  de: z.string().max(80).nullable().optional(),
  puede: z.array(z.string().max(120)).max(6),
  estado: z.enum(["disponible", "prendida", "apagada", "con_problemas"]),
  version: z.string().max(30).nullable().optional(),
  version_nueva: z.string().max(30).nullable().optional(),
  peso_mb: z.number().min(0).nullable().optional(),
  fija: z.boolean(),
  /** C2/C4: quién la puede usar ("todos" o la lista de agentes). La decide el dueño; sin elección, la regla de fábrica. */
  para: z.union([z.literal("todos"), z.array(NombreAgente).max(500)]),
  usan: z.number().int().min(0).optional(),
  /** Avisos que el panel sumaba a `puede` (usa comandos, nombra direcciones de internet): van como marcas aparte. */
  avisos: z.array(z.enum(["usa_comandos", "nombra_direcciones"])).max(4).optional(),
  ultimo_uso: z.string().max(40).nullable().optional(),
  pide_ok: z.boolean().optional(),
  /** "No ofrecer más": la persona pidió que Nexo (o un agente) no se la proponga otra vez. */
  no_ofrecer: z.boolean().optional(),
  hay_actualizacion: z.boolean().optional(),
  /** Por programa: a qué programa pertenece (lo manda el panel), en qué grupo quedó y si el dueño la puede dar o quitar. */
  programa: z.string().regex(/^[a-z0-9][a-z0-9._-]{0,60}$/).nullable().optional(),
  programa_de: z.string().max(70).nullable().optional(),
  grupo: z.enum(["programa", "general", "para_instalar"]).optional(),
  control_pantalla: z.enum(["comprobado", "sin_probar", "no_anda"]).nullable().optional(),
  rol: z.literal("control_apps").nullable().optional(),
  se_da: z.boolean().optional(),
  /** Fase I1: por dónde entró (la tarjeta de NexOS, por fuera o con el sistema) y si pide el OK del dueño (una skill de
   * afuera sin aceptar, "nueva", o que cambió después de aceptarla, "cambio"). Mientras pide el OK no la usa nadie. */
  instalada_por: z.enum(["nexos", "por_fuera", "sistema"]).nullable().optional(),
  aprobo: z.string().max(60).nullable().optional(),
  desde: z.string().max(40).nullable().optional(),
  huella: z.string().regex(/^[0-9a-f]{64}$/).nullable().optional(),
  revisar: z.enum(["nueva", "cambio", "sin_huella"]).nullable().optional(),
  /** Fase C3, para la tarjeta: peso medido (sin medir, no se muestra), a qué accede, sus herramientas y si NexOS la quita. */
  descarga_mb: z.number().min(0).nullable().optional(), disco_mb: z.number().min(0).nullable().optional(),
  accede: z.object({ casa: z.enum(["nada", "solo_lectura", "completa"]).nullable(), red: z.enum(["ninguna", "local", "internet"]).nullable(),
    escribe_en: z.array(z.string().max(40)).max(10) }).nullable().optional(),
  herramientas: z.array(z.object({ nombre: z.string().max(60), que: z.string().max(160), importante: z.boolean().optional(),
    /** permiso por herramienta: de fábrica "importante"; "siempre" pregunta cada vez; "apagada" no la usa ningún agente */
    nivel: z.enum(["importante", "siempre", "apagada"]).optional() })).max(30).nullable().optional(),
  se_quita: z.boolean().nullable().optional(),
});
export type Capacidad = z.infer<typeof Capacidad>;
/** Qué pueden hacer los agentes con un programa, por vía, solo con lo comprobado. */
export const Forma = z.object({
  via: z.enum(["pantalla", "skill", "conector", "fabrica", "extra"]),
  estado: z.enum(["comprobado", "sin_probar", "no_anda", "sin_instalar", "app_apagada", "app_con_problemas", "disponible", "prendida", "apagada", "con_problemas", "nada_conocido"]),
  control: z.enum(["prendido", "apagado", "sin_dato"]).optional(),
});
export type Forma = z.infer<typeof Forma>;
/** Un renglón de GET /v1/capacidades/programas: un programa con lo que tiene y lo que puede tener, o una general. */
export const ProgramaCapacidad = z.object({
  id: z.string().regex(/^[a-z0-9][a-z0-9._-]{0,70}$/),
  nombre: z.string().max(60),
  grupo: z.enum(["programa", "general", "para_instalar"]),
  origen: z.enum(["sistema", "catalogo", "nucleo", "por_fuera"]),
  estado: Capacidad.shape.estado,
  tipos: z.array(Capacidad.shape.tipo).max(4),
  tiene_tipos: z.array(Capacidad.shape.tipo).max(4),
  extra: z.enum(["si", "no"]),
  puede_sumar: z.enum(["si", "no"]),
  revisar: z.enum(["si", "no"]).optional(),
  de: z.string().max(80).nullable().optional(),
  partes: z.array(Capacidad).max(20),
  tiene: z.array(z.string().max(70)).max(20),
  puede_tener: z.array(z.string().max(70)).max(20),
  formas: z.array(Forma).max(20),
});
export type ProgramaCapacidad = z.infer<typeof ProgramaCapacidad>;
/** C2: una capacidad de la isla en la ficha de un agente (GET /v1/agentes/{n}/capacidades). */
export const CapacidadAgente = z.object({
  id: Capacidad.shape.id, tipo: z.enum(["skill", "conector", "app"]), nombre: z.string().max(60), nivel: Capacidad.shape.nivel,
  de: z.string().max(80).nullable().optional(), puede: z.array(z.string().max(120)).max(6), estado: Capacidad.shape.estado,
  fija: z.boolean(), tiene: z.enum(["si", "no"]), revisar: z.enum(["nueva", "cambio", "sin_huella"]).nullable().optional(),
});
export type CapacidadAgente = z.infer<typeof CapacidadAgente>;
/** C4: un agente y si tiene una capacidad (GET /v1/capacidades/{id}/agentes, para "Dar a..."). */
export const AgenteDeCapacidad = z.object({ nombre: NombreAgente, nombre_visible: TextoCorto, rol: z.enum(["coordinador", "area", "revisor"]), tiene: z.enum(["si", "no"]) });
export type AgenteDeCapacidad = z.infer<typeof AgenteDeCapacidad>;
/** Lo que devuelve dar o quitar: un plan que aprueba el dueño, con quién la tenía antes y quién después. */
export const PlanCapacidad = z.object({
  propuesta: z.string().regex(/^[a-z0-9-]{1,60}$/),
  plan: z.object({ huella: z.string().regex(/^[a-f0-9]{8,64}$/) }).passthrough(),
  antes: z.union([z.literal("todos"), z.array(NombreAgente)]), despues: z.union([z.literal("todos"), z.array(NombreAgente)]),
});

/** Fase C3: una solicitud que espera el sí de la persona en la isla (verificado por el núcleo con el panel). */
export const Solicitud = z.object({
  id: z.string().regex(/^s-[0-9a-f]{12}$/),
  tipo: z.enum(["plan", "asignar", "aceptar", "instalar", "quitar", "prender", "apagar", "actualizar", "permiso", "deshacer", "vigia", "vigia_borrar", "aprobacion", "tarea", "sesion", "cancelar"]),
  titulo: z.string().max(120), detalle: z.array(z.string().max(200)).max(20).nullable().optional(),
  huella: z.string().regex(/^[0-9a-f]{64}$/), pide: z.string().max(80).nullable().optional(),
  creada: z.string().max(40), vence: z.string().max(40),
  estado: z.enum(["esperando", "aplicando", "en_curso", "aplicada", "rechazada", "descartada", "vencida", "fallo", "no_empezo"]),
  motivo: z.string().max(300).nullable().optional(), resuelta: z.string().max(40).nullable().optional(),
  /** Fase C3: el avance que informa el panel (en cola, bajando con su porcentaje real, armando, aplicando). */
  ejecucion: z.object({ estado: z.enum(["en_cola", "instalando", "quitando", "lista", "fallo"]), etapa: z.enum(["bajando", "armando", "aplicando"]).optional(),
    avance: z.number().int().min(0).max(100).optional(), generacion: z.number().int().min(0).optional(), error: z.string().max(200).optional() }).nullable().optional(),
});
export type Solicitud = z.infer<typeof Solicitud>;
export const EnLaIsla = z.object({ solicitud: Solicitud, estado: z.literal("en_la_isla") }).passthrough();

/** Historial: una conversación (un pedido, con su último estado). La lista va liviana; el detalle trae todo. */
const EstadoConversacion = z.enum(["hecho", "fallo", "pide_permiso", "ahora_no", "cancelado"]);
export const Conversacion = z.object({
  id: z.string().regex(/^[a-z0-9][a-z0-9-]{0,50}$/), agente: NombreAgente, nombre_visible: TextoCorto,
  canal: z.enum(["isla", "telegram", "app", "voz", "terminal", "agente", "otro"]), estado: EstadoConversacion,
  motor: z.string().max(24).nullable().optional(), cuando: z.string().max(40).nullable(), inicio: z.string().max(40).nullable().optional(),
  dia: z.string().max(10), pedido_corto: z.string().max(200), error: z.string().max(300).nullable().optional(),
});
export type Conversacion = z.infer<typeof Conversacion>;
export const ConversacionDetalle = Conversacion.extend({
  pedido: z.string().max(4000), respuesta: z.string().max(4000), pasos: z.array(z.string().max(200)).max(20),
  historia: z.array(z.object({ estado: EstadoConversacion, cuando: z.string().max(40).nullable() })).max(50),
});
export type ConversacionDetalle = z.infer<typeof ConversacionDetalle>;

/** Lo que Nexo sabe del equipo: un renglón de la bitácora del vigía (GET /v1/maquina) y los ajustes. */
export const TEMAS_MAQUINA = ["apps", "instalaciones", "errores", "red", "usb", "descargas", "equipo"] as const;
export const EventoMaquina = z.object({
  id: z.string().max(40), t: z.number().int(), cuando: z.string().max(40), dia: z.string().max(10), tipo: z.string().max(20),
  tema: z.enum(TEMAS_MAQUINA), que: z.string().max(300), grav: z.enum(["info", "novedad", "aviso"]),
  n: z.number().int().min(2).optional(), hasta: z.number().int().optional(), resuelto: z.string().max(120).optional(),
});
export type EventoMaquina = z.infer<typeof EventoMaquina>;
export const AjustesMaquina = z.object({
  activo: z.boolean(), ocupa_mb: z.number().min(0), dias: z.number().int().min(0), en_nexos: z.boolean(),
  /** M1: si al motor de la nube le llegan los nombres de los archivos, y lo que el panel dice que le llega */
  nombres_archivos: z.boolean().optional(),
  al_motor: z.object({ motor: z.string().max(30), nube: z.boolean(), nombres_archivos: z.boolean(), texto: z.string().max(1200) }).nullable().optional(),
  pendientes: z.array(z.object({ clave: z.string().max(120), tipo: z.string().max(20), que: z.string().max(300), grav: z.enum(["info", "novedad", "aviso"]),
    primera: z.number().nullable().optional(), ultima: z.number().nullable().optional(), veces: z.number().int() })).max(200),
});
export type AjustesMaquina = z.infer<typeof AjustesMaquina>;

export const RECURSOS = ["aprobaciones", "tareas", "notas", "actividad", "agentes", "permisos", "personas", "entidades", "papelera-notas", "conexiones", "capacidades", "capacidades-agente", "agentes-capacidad", "programas", "conversaciones", "maquina"] as const;
export type Recurso = (typeof RECURSOS)[number];
export const ESQUEMA_DE = {
  aprobaciones: Aprobacion, tareas: Tarea, notas: Nota, actividad: Actividad, agentes: AgenteEquipo, permisos: PermisoExtra, personas: PersonaCanal,
  entidades: Entidad, "papelera-notas": NotaPapelera, conexiones: Cuenta, capacidades: Capacidad,
  "capacidades-agente": CapacidadAgente, "agentes-capacidad": AgenteDeCapacidad, programas: ProgramaCapacidad, conversaciones: Conversacion, maquina: EventoMaquina,
} as const;
export interface TipoDe { aprobaciones: Aprobacion; tareas: Tarea; notas: Nota; actividad: Actividad; agentes: AgenteEquipo; permisos: PermisoExtra; personas: PersonaCanal; entidades: Entidad; "papelera-notas": NotaPapelera; conexiones: Cuenta; capacidades: Capacidad; "capacidades-agente": CapacidadAgente; "agentes-capacidad": AgenteDeCapacidad; programas: ProgramaCapacidad; conversaciones: Conversacion; maquina: EventoMaquina }

// ---------- Fase 5: asistente de instalación ----------
/** Agente del asistente, antes de existir: nombre interno, nombre visible y qué hace. */
export const AgenteAsistente = z.object({ nombre: NombreAgente, nombre_visible: z.string().max(40), que_hace: z.string().max(80), clave: NombreAgente.optional() });
/** Bot de un agente: solo la huella de la llave (el valor nunca vuelve) y el dueño confirmado por su identificador numérico. */
export const BotAsistente = z.object({
  agente: NombreAgente, usuario: z.string().max(64).nullable(), huella: z.string().regex(/^[a-f0-9]{8}$/),
  dueno: z.object({ id: z.number().int().positive(), nombre: z.string().max(120) }).nullable(),
});
export const EstadoAsistente = z.object({
  paso: z.number().int().min(1).max(9),
  quien: z.enum(["yo", "equipo"]),
  motor: z.enum(["claude", "codex"]),
  plantilla: z.enum(["uno", "chico", "vacio"]),
  agentes: z.array(AgenteAsistente).max(50),
  bots: z.array(BotAsistente).max(50),
  aviso_visto: z.boolean(),
  hecho: z.boolean(),
  raiz: z.string().max(500),
  despiertos_max: z.number().int().min(1).max(20).nullable().optional(),
  memoria_gb: z.number().int().min(0).max(4096).nullable().optional(),
  recomendado: z.number().int().min(1).max(20).optional(),
  // fase 11b: valores por defecto que no rompen lo guardado antes
  rubro: z.string().max(30).default(""),
  respuestas: z.record(z.string().max(25), z.string().max(200)).default({}),
  tareas: z.array(NombreAgente).max(5).default([]),
  momento_6: z.enum(["elegir", "preguntas", "equipo"]).default("elegir"),
  recorrido_visto: z.boolean().default(false),
  quien_contestado: z.boolean().default(false),
});
export type EstadoAsistente = z.infer<typeof EstadoAsistente>;
/** Lo que la ventana manda al guardar un paso (nunca `bots`, `hecho` ni `raiz`: los pone el núcleo). */
export const CambioAsistente = EstadoAsistente.pick({ paso: true, quien: true, motor: true, plantilla: true, agentes: true, aviso_visto: true })
  .extend({ despiertos_max: z.number().int().min(1).max(20), rubro: z.string().max(30), respuestas: z.record(z.string().max(25), z.string().max(200)),
    tareas: z.array(NombreAgente).max(5), momento_6: z.enum(["elegir", "preguntas", "equipo"]), recorrido_visto: z.boolean(), quien_contestado: z.boolean() }).partial();

/** Fase 11b: plantillas por rubro (GET /v1/plantillas y /v1/plantillas/{id}). */
export const PlantillaResumen = z.object({ id: z.string().regex(/^[a-z][a-z0-9-]{1,30}$/), nombre: z.string().max(40), resumen: z.string().max(60) });
export type PlantillaResumen = z.infer<typeof PlantillaResumen>;
const TextoLinea = (n: number) => z.string().max(n).regex(/^[^\n\r]*$/);
export const Plantilla = PlantillaResumen.extend({
  version: z.literal(1),
  agentes: z.array(z.object({ clave: NombreAgente, rol: z.enum(["coordinador", "area", "auditor"]), nombre_visible: TextoLinea(40), funcion: TextoLinea(80),
    nivel: z.enum(["pide", "lee"]), herramientas: z.array(z.string().max(40)).max(20), sugeridas: z.array(z.string().max(40)).max(20), reglas: z.array(TextoLinea(160)).max(6) })).min(2).max(4),
  tareas: z.array(z.object({ clave: NombreAgente, agente: NombreAgente, cron: z.string().max(60), titulo: TextoLinea(60), texto: TextoLinea(600), encendida: z.boolean() })).min(3).max(5),
  preguntas: z.array(z.object({ clave: NombreAgente, texto: TextoLinea(80), tipo: z.enum(["texto", "opciones"]), max: z.number().int().min(1).max(80).optional(),
    obligatoria: z.boolean().optional(), opciones: z.array(TextoLinea(40)).min(2).max(5).optional() })).min(3).max(5),
});
export type Plantilla = z.infer<typeof Plantilla>;

export const Instalacion = z.object({
  /** NexOS, motores a pedido: la solicitud que espera el sí de la isla (la app sigue mirando el avance) */
  en_la_isla: z.string().optional(),
  etapa: z.enum(["quieto", "descargando", "firma", "instalando", "listo", "error"]),
  error: z.enum(["sin-internet", "firma", "instalacion"]).nullable(),
  version: z.string().max(40).nullable(),
});
export type Instalacion = z.infer<typeof Instalacion>;

export const SesionMotor = z.object({
  sesion: z.enum(["sin-sesion", "suscripcion", "clave"]),
  esperando: z.boolean(),
  error: z.boolean(),
  /** NexOS (login sin terminal): el enlace oficial que abre la persona; el panel corre el login en segundo plano */
  url: z.string().regex(/^https:\/\/(claude\.ai|console\.anthropic\.com|platform\.claude\.com|auth\.openai\.com)\/[A-Za-z0-9/._?=&%~:+-]{0,400}$/).nullable().optional(),
  codigo: z.string().regex(/^[A-Z0-9]{4}-[A-Z0-9]{4,6}$/).nullable().optional(),
});
export type SesionMotor = z.infer<typeof SesionMotor>;
/** NexOS, login sin terminal de una cuenta del panel: el estado que da el panel (nunca el token). */
export const SesionConexion = z.object({
  conexion: z.string().max(40), estado: z.enum(["esperando_navegador", "esperando_codigo", "lista", "fallo", "cancelada"]), pide_codigo: z.boolean(),
  enlace: z.string().regex(/^https:\/\/[A-Za-z0-9.-]{1,80}(\/[A-Za-z0-9/._?=&%~:+-]{0,400})?$/).optional(),
  codigo_usuario: z.string().regex(/^[A-Z0-9]{4}-[A-Z0-9]{4,6}$/).optional(), error: z.string().max(160).optional(),
});
export type SesionConexion = z.infer<typeof SesionConexion>;

/** NexOS 10g: Codex por código de dispositivo. La url se abre en el navegador: solo la oficial de OpenAI. */
export const SesionCodex = SesionMotor.extend({
  url: z.string().regex(/^https:\/\/auth\.openai\.com\/[A-Za-z0-9/._?=&-]{0,150}$/).nullable(),
  codigo: z.string().regex(/^[A-Z0-9]{4}-[A-Z0-9]{4,6}$/).nullable(),
});
export type SesionCodex = z.infer<typeof SesionCodex>;

export const BotValidado = z.object({ agente: NombreAgente, usuario: z.string().max(64), huella: z.string().regex(/^[a-f0-9]{8}$/) });
export const Detectado = z.object({ encontrado: z.object({ id: z.number().int().positive(), nombre: z.string().max(120) }).nullable() });
export const PruebaInstalacion = z.object({ ok: z.boolean(), fallas: z.array(z.string().max(300)).max(50) });
