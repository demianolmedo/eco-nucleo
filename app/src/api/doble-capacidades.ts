/**
 * Núcleo de mentira de Capacidades (fase C1, solo lectura): las herramientas de fábrica del núcleo y lo que informa la isla
 * en panel/capacidades.json, con la forma de GET /v1/capacidades. Solo con `?nexos`:
 *   ?capacidades_sin_datos   el archivo falta o tiene más de 15 minutos: "Sin datos de la isla", solo las de fábrica
 *   ?capacidades_version     el archivo es de otra versión: la isla es más nueva, solo las de fábrica
 */
import type { Capacidad, Forma, IslaCapacidades, ProgramaCapacidad, Solicitud } from "./esquemas";

const fab = (id: string, nombre: string, puede: string): Capacidad =>
  ({ id: "fabrica." + id, tipo: "fabrica", nombre, nivel: "nexos", de: null, puede: [puede], estado: "prendida", fija: true, para: "todos", pide_ok: false, hay_actualizacion: false });

export const CAPACIDADES_FABRICA: Capacidad[] = [
  fab("carpeta", "Su carpeta", "Leer y escribir en su propia carpeta de trabajo"),
  fab("cerebro", "Cerebro de la empresa", "Buscar y anotar en la memoria compartida"),
  fab("mensajes", "Hablar con el equipo", "Mandar mensajes a otros agentes y al dueño"),
  fab("tareas", "Tareas", "Ver y anotar sus tareas fijas"),
];

const isla = (c: Partial<Capacidad> & Pick<Capacidad, "id" | "tipo" | "nombre" | "nivel" | "puede" | "estado">): Capacidad =>
  ({ de: null, fija: false, para: "todos", pide_ok: false, hay_actualizacion: !!c.version_nueva, ...c });

export const CAPACIDADES_ISLA: Capacidad[] = [
  isla({ id: "documentos", tipo: "skill", nombre: "Documentos", nivel: "nexos", de: "NexOS", puede: ["Crea y edita textos, planillas y presentaciones"], estado: "prendida", version: "1.2" }),
  isla({ id: "archivos", tipo: "skill", nombre: "Archivos", nivel: "nexos", de: "NexOS", puede: ["Busca, mueve y ordena tus archivos"], estado: "prendida", version: "1.0" }),
  isla({ id: "imagenes", tipo: "skill", nombre: "Imágenes", nivel: "nexos", de: "NexOS", puede: ["Achica, recorta y convierte imágenes"], estado: "prendida", version: "1.1", version_nueva: "1.2" }),
  isla({ id: "computadora", tipo: "conector", nombre: "Esta computadora", nivel: "nexos", de: "NexOS", puede: ["Abre apps y sitios, maneja ventanas y sonido"], estado: "prendida", version: "3.0", fija: true, rol: "control_apps" }),
  isla({ id: "memoria", tipo: "conector", nombre: "Memoria común", nivel: "nexos", de: "NexOS", puede: ["Lee y anota en la memoria del equipo"], estado: "prendida", version: "3.0", fija: true }),
  isla({ id: "calendario", tipo: "conector", nombre: "Calendario", nivel: "fabricante", de: "Proveedor de calendario", puede: ["Lee y crea eventos en tu calendario"], estado: "prendida", version: "2.1", instalada_por: "nexos", se_quita: true,
    herramientas: [{ nombre: "ver_eventos", que: "Lee los eventos de tu calendario", nivel: "importante" }, { nombre: "crear_evento", que: "Crea eventos nuevos", importante: true, nivel: "importante" }, { nombre: "borrar_evento", que: "Borra eventos", importante: true, nivel: "siempre" }] }),
  // Blender: la app, su skill y su conector, un solo programa
  isla({ id: "blender-app", tipo: "app", nombre: "Blender", nivel: "fabricante", de: "Fundación Blender", puede: ["Modelado y animación 3D"], estado: "prendida", version: "5.2", peso_mb: 1200, programa: "blender", control_pantalla: "comprobado" }),
  isla({ id: "blender", tipo: "skill", nombre: "Blender (skill)", nivel: "nexos", de: "NexOS", puede: ["Arma escenas y renders por detrás, sin abrir la ventana"], estado: "prendida", version: "1.0", programa: "blender" }),
  isla({ id: "blender-conector", tipo: "conector", nombre: "Blender (conector)", nivel: "fabricante", de: "Fundación Blender", puede: ["Ejecuta código dentro de Blender"], estado: "apagada", version: "1.0", programa: "blender", instalada_por: "nexos", se_quita: true }),
  // apps del sistema (las del menú): Firefox sin nada más, LibreOffice con un conector para instalar
  isla({ id: "firefox", tipo: "app", nombre: "Firefox", nivel: "sistema", puede: ["Navegador de internet"], estado: "prendida", version: "146" }),
  isla({ id: "libreoffice", tipo: "app", nombre: "LibreOffice", nivel: "sistema", puede: ["Textos, planillas y presentaciones"], estado: "prendida", version: "25.8", control_pantalla: "no_anda" }),
  isla({ id: "libreoffice-conector", tipo: "conector", nombre: "Conector de LibreOffice", nivel: "revisado", de: "Comunidad de LibreOffice", puede: ["Abre y edita documentos sin la ventana"], estado: "disponible", version: "0.9", programa: "libreoffice", pide_ok: true,
    descarga_mb: 12, disco_mb: 40, accede: { casa: "solo_lectura", red: "ninguna", escribe_en: ["Documentos"] }, herramientas: [{ nombre: "abrir", que: "abre un documento" }, { nombre: "guardar", que: "guarda los cambios" }] }),
  isla({ id: "terminal", tipo: "app", nombre: "Terminal", nivel: "sistema", puede: ["Consola de comandos"], estado: "prendida", control_pantalla: "comprobado" }),
  isla({ id: "fotos", tipo: "app", nombre: "Editor de fotos", nivel: "revisado", puede: ["Edita fotos"], estado: "prendida", version: "3.0", peso_mb: 350, instalada_por: "nexos", se_quita: true }),
  isla({ id: "ajedrez", tipo: "app", nombre: "Ajedrez", nivel: "revisado", puede: ["Juega al ajedrez contra la computadora"], estado: "disponible", version: "3.1", no_ofrecer: true }),
  isla({ id: "oficina", tipo: "app", nombre: "Suite de oficina", nivel: "revisado", puede: ["Abre y edita documentos"], estado: "disponible", version: "25.8", peso_mb: 1100, pide_ok: true }),
  // fase I1: lo agregado por fuera (una app y una skill puesta a mano, que pide tu OK)
  isla({ id: "inkscape", tipo: "app", nombre: "Inkscape", nivel: "sin_revisar", puede: ["Dibujo vectorial"], estado: "prendida", version: "1.4", instalada_por: "por_fuera" }),
  isla({ id: "mi-receta", tipo: "skill", nombre: "Receta de presupuestos", nivel: "persona", puede: ["Arma presupuestos con la plantilla de la carpeta Ventas"], estado: "prendida", instalada_por: "por_fuera", se_quita: true, huella: "a".repeat(64) }),
  isla({ id: "informes", tipo: "skill", nombre: "Informes semanales", nivel: "persona", puede: ["Arma el informe de los viernes con el formato de la empresa"], estado: "prendida", avisos: ["usa_comandos"] }),
  isla({ id: "correo-externo", tipo: "conector", nombre: "Correo (otro programa)", nivel: "otro_programa", puede: ["Configurado en el programa de un motor: solo se muestra"], estado: "con_problemas" }),
];

const ORDEN_TIPO = { app: 0, skill: 1, conector: 2, fabrica: 3 } as const;
/** Las formas (qué pueden hacer los agentes con un programa), como comun/capacidades.py `formas`. */
export function formasDe(partes: Capacidad[], control: Capacidad | undefined): Forma[] {
  const res: Forma[] = [];
  for (const c of partes) {
    if (c.tipo === "app") {
      if (c.estado === "disponible") res.push({ via: "pantalla", estado: "sin_instalar" });
      else if (c.estado === "apagada" || c.estado === "con_problemas") res.push({ via: "pantalla", estado: c.estado === "apagada" ? "app_apagada" : "app_con_problemas" });
      else res.push({ via: "pantalla", estado: c.control_pantalla ?? "sin_probar", control: !control ? "sin_dato" : control.estado === "prendida" ? "prendido" : "apagado" });
    } else res.push({ via: c.tipo, estado: c.estado });
  }
  if (partes.some((c) => c.tipo === "app") && !partes.some((c) => c.tipo === "skill" || c.tipo === "conector")) res.push({ via: "extra", estado: "nada_conocido" });
  return res;
}

/** Por programa en el doble (el núcleo además une por nombre lo que no trae "programa"; acá todo lo trae). */
export function programasDoble(items: Capacidad[]): ProgramaCapacidad[] {
  const control = items.find((c) => c.rol === "control_apps" && c.estado !== "disponible");
  const progs = new Map<string, Capacidad[]>();
  const sueltas: Capacidad[] = [];
  for (const c of items) {
    const k = c.programa ?? (c.tipo === "app" ? c.id : null);
    if (k) progs.set(k, [...(progs.get(k) ?? []), c]); else sueltas.push(c);
  }
  const fila = (id: string, nombre: string, partes: Capacidad[], programa: boolean): ProgramaCapacidad => {
    partes = [...partes].sort((a, b) => ORDEN_TIPO[a.tipo] - ORDEN_TIPO[b.tipo]);
    const tiene = partes.filter((c) => c.estado !== "disponible"), puede = partes.filter((c) => c.estado === "disponible");
    const est = partes.map((c) => c.estado);
    const app = partes.find((c) => c.tipo === "app");
    const tipos = (xs: Capacidad[]) => [...new Set(xs.map((c) => c.tipo))];
    return {
      id, nombre, grupo: !tiene.length ? "para_instalar" : programa ? "programa" : "general",
      origen: partes[0].tipo === "fabrica" ? "nucleo" : (app ?? partes[0]).instalada_por === "por_fuera" ? "por_fuera" : app?.nivel === "sistema" ? "sistema" : "catalogo",
      revisar: partes.some((c) => c.revisar) ? "si" : "no",
      estado: est.includes("con_problemas") ? "con_problemas" : est.includes("prendida") ? "prendida" : est.includes("apagada") ? "apagada" : "disponible",
      tipos: tipos(partes), tiene_tipos: tipos(tiene), extra: tiene.some((c) => c.tipo === "skill" || c.tipo === "conector") ? "si" : "no",
      puede_sumar: tiene.length && puede.length ? "si" : "no", de: (app ?? partes[0]).de ?? null, partes,
      tiene: tiene.map((c) => c.id), puede_tener: puede.map((c) => c.id), formas: formasDe(partes, control),
    };
  };
  return [
    ...[...progs].map(([k, ps]) => fila(k, ps.find((c) => c.tipo === "app")?.nombre ?? ps[0].nombre, ps, true)),
    ...sueltas.map((c) => fila(c.id, c.nombre, [c], false)),
  ];
}

export function capacidadesDoble(estado: IslaCapacidades["estado"]): { items: Capacidad[]; isla: IslaCapacidades } {
  const ok = estado === "ok";
  return {
    items: [...CAPACIDADES_FABRICA, ...(ok ? CAPACIDADES_ISLA : [])],
    isla: { estado, hay_isla: true, actualizado: ok ? "2026-11-27T13:58:00+00:00" : null, catalogo_fecha: ok ? "2026-11-27" : null, descartadas: ok ? 1 : 0 },
  };
}

/** C2/C4 en el doble: quién tiene cada capacidad de la isla, con la misma regla de fábrica que el núcleo (las skills y las
 * apps, para todos; un conector, solo para el coordinador; lo fijo, para todos) y dar o quitar con un plan. */
export function crearAsignacionesDoble(agentes: () => { nombre: string; nombre_visible: string; rol: "coordinador" | "area" | "revisor" }[]) {
  const elegidas = new Map<string, "todos" | string[]>();
  const aceptadas = new Set<string>();
  const revisar = (c: Capacidad) => (c.tipo === "skill" && c.instalada_por === "por_fuera" && c.estado !== "disponible" && !aceptadas.has(c.id) ? "nueva" as const : null);
  const planes = new Map<string, () => void>();
  let n = 0;
  const coordinador = () => agentes().find((a) => a.rol === "coordinador")?.nombre ?? agentes()[0]?.nombre ?? "coordinador";
  const instaladas = () => CAPACIDADES_ISLA.filter((c) => c.estado !== "disponible");
  function para(c: Capacidad): "todos" | string[] {
    if (c.fija) return "todos";
    if (revisar(c)) return [];
    const e = elegidas.get(c.id);
    if (e) return e === "todos" ? "todos" : agentes().map((a) => a.nombre).filter((x) => e.includes(x));
    return c.tipo === "conector" ? [coordinador()] : "todos";
  }
  const tiene = (c: Capacidad, ag: string) => { const p = para(c); return p === "todos" || p.includes(ag); };
  return {
    para, revisar,
    aceptar(cap: string) {
      const c = instaladas().find((x) => x.id === cap);
      if (!c) throw new Error("404 no está instalada");
      if (!revisar(c)) throw new Error("422 nada que aceptar");
      aceptadas.add(cap);
      return { id: cap, aceptada: "2026-11-27T14:00:00+00:00" };
    },
    deAgente: (ag: string) => instaladas().map((c) => ({ id: c.id, tipo: c.tipo as "skill" | "conector" | "app", nombre: c.nombre, nivel: c.nivel, de: c.de, puede: c.puede, estado: c.estado, fija: c.fija, tiene: tiene(c, ag) ? "si" as const : "no" as const, revisar: revisar(c) })),
    agentesDe: (cap: string) => { const c = instaladas().find((x) => x.id === cap); return c ? agentes().map((a) => ({ ...a, tiene: tiene(c, a.nombre) ? "si" as const : "no" as const })) : []; },
    esSuHuella: (h: string) => planes.has(h),
    dar(cap: string, cuerpo: { agente?: string; dar?: boolean; todos?: boolean }) {
      const c = instaladas().find((x) => x.id === cap);
      if (!c) throw new Error("404 no está instalada");
      if (c.fija || c.nivel === "otro_programa" || revisar(c)) throw new Error("422 no se cambia");
      const antes = para(c);
      let despues: "todos" | string[];
      if (cuerpo.todos) despues = "todos";
      else {
        if (cuerpo.dar && c.estado !== "prendida") throw new Error("422 solo lo prendido");
        const base = antes === "todos" ? agentes().map((a) => a.nombre) : [...antes];
        despues = cuerpo.dar ? [...new Set([...base, cuerpo.agente!])] : base.filter((x) => x !== cuerpo.agente);
      }
      const huella = (++n).toString(16).padStart(8, "0") + "c4";
      planes.set(huella, () => elegidas.set(cap, despues));
      return { propuesta: "pr-cap-" + n, plan: { huella, acciones: [], texto: [`${c.nombre}: ${despues === "todos" ? "todos" : despues.join(", ")}`] }, antes, despues };
    },
    aprobar(h: string) { planes.get(h)?.(); planes.delete(h); return { aprobado: true, huella: h }; },
    /** Fase C3: varios cambios juntos; valida todo antes (422) y devuelve los renglones de la tarjeta y cómo aplicarlos. */
    preparar(cambios: { capacidad: string; agente?: string; dar?: boolean; todos?: boolean }[]) {
      const final = new Map<string, "todos" | string[]>();
      const lineas: string[] = [];
      for (const x of cambios) {
        const c = instaladas().find((y) => y.id === x.capacidad);
        if (!c) throw new Error("404 no está instalada");
        if (c.fija || c.nivel === "otro_programa" || revisar(c)) throw new Error("422 no se cambia");
        const antes = final.get(c.id) ?? para(c);
        let despues: "todos" | string[];
        if (x.todos) despues = "todos";
        else {
          if (x.dar && c.estado !== "prendida") throw new Error("422 solo lo prendido");
          const base = antes === "todos" ? agentes().map((a) => a.nombre) : [...antes];
          despues = x.dar ? [...new Set([...base, x.agente!])] : base.filter((y) => y !== x.agente);
        }
        final.set(c.id, despues);
        const nom = agentes().find((a) => a.nombre === x.agente)?.nombre_visible ?? x.agente;
        lineas.push(x.todos ? `${c.nombre}: para todos` : `${x.dar ? "Dar" : "Quitar"} ${c.nombre} a ${nom}`);
      }
      return { lineas, aplicar: () => { for (const [k, v] of final) elegidas.set(k, v); } };
    },
    /** Fase C3 en el doble: instalar, quitar, prender o apagar; valida como el núcleo y devuelve la tarjeta y los pasos. */
    prepararC3(c: { accion: "instalar" | "quitar" | "prender" | "apagar" | "permiso"; capacidades: string[]; programa?: string; para?: "todos" | string[]; herramienta?: string; nivel?: "importante" | "siempre" | "apagada" }) {
      const caps = c.capacidades.map((i) => CAPACIDADES_ISLA.find((x) => x.id === i));
      if (caps.some((x) => !x)) throw new Error("404 no está");
      if (c.accion === "permiso") {
        const con = caps[0] as Capacidad;
        const h = con.herramientas?.find((x) => x.nombre === c.herramienta);
        if (!h || con.tipo !== "conector" || con.estado === "disponible") throw new Error("422 sin esa herramienta");
        if ((h.nivel ?? "importante") === c.nivel) throw new Error("422 ya está así");
        const textoNivel = { importante: "pregunta lo importante", siempre: "pregunta siempre", apagada: "apagada" }[c.nivel!];
        const lineas = c.nivel === "apagada" ? [`Ningún agente va a poder usarla: ${h.que.charAt(0).toLowerCase() + h.que.slice(1)}`, "La podés volver a prender cuando quieras"]
          : c.nivel === "siempre" ? ["Cada vez que un agente la quiera usar, te pregunta antes"] : ["Pregunta antes solo si es algo importante, como viene de fábrica"];
        return { titulo: `${con.nombre}: «${h.nombre}» ${textoNivel}`, lineas, aplicar: () => { h.nivel = c.nivel; }, pasos: [] as Solicitud["ejecucion"][] };
      }
      for (const x of caps as Capacidad[]) {
        if (c.accion === "instalar" && x.estado !== "disponible") throw new Error("422 ya está instalada");
        if (c.accion !== "instalar" && x.estado === "disponible") throw new Error("422 no está instalada");
        const propia = x.tipo === "skill" && x.instalada_por === "por_fuera";
        if (c.accion === "quitar" && (x.fija || (x.instalada_por !== "nexos" && !propia) || x.se_quita !== true)) throw new Error("422 se quita desde donde la instalaste");
      }
      const lista = caps as Capacidad[];
      const app = lista.find((x) => x.tipo === "app");
      const nombre = c.programa && app ? app.nombre : lista.length === 1 ? lista[0].nombre : `${lista[0].nombre} y ${lista.length - 1} más`;
      const titulo = `${{ instalar: "Instalar", quitar: "Quitar", prender: "Prender", apagar: "Apagar" }[c.accion]} ${nombre}`;
      const lineas = lista.map((x) => `${x.nombre} (${x.tipo})`);
      if (c.accion === "quitar" && lista.some((x) => x.tipo === "skill" && x.instalada_por === "por_fuera")) lineas.push("Queda guardada por si la querés de vuelta");
      if (c.accion === "instalar") lineas.push(`Lo van a usar: ${c.para === "todos" ? "todos los agentes" : c.para?.length ? c.para.join(", ") : "como viene de fábrica"}`);
      const aplicar = () => {
        for (const x of lista) {
          x.estado = c.accion === "quitar" ? "disponible" : c.accion === "apagar" ? "apagada" : "prendida";
          if (c.accion === "instalar") { x.instalada_por = "nexos"; x.se_quita = true; if (c.para) elegidas.set(x.id, c.para); }
          if (c.accion === "quitar") elegidas.delete(x.id);
        }
      };
      const pasos: Solicitud["ejecucion"][] = c.accion === "instalar" || c.accion === "quitar"
        ? [{ estado: "en_cola" }, { estado: c.accion === "instalar" ? "instalando" : "quitando", etapa: "bajando", avance: 40 }, { estado: c.accion === "instalar" ? "instalando" : "quitando", etapa: "aplicando" }]
        : [];
      return { titulo, lineas, aplicar, pasos };
    },
    /** Deshace "No ofrecer más" (POST /v1/capacidades/{id}/ofrecer). */
    ofrecer(cap: string) {
      const c = CAPACIDADES_ISLA.find((x) => x.id === cap && x.no_ofrecer);
      if (!c) throw new Error("404 no estaba");
      c.no_ofrecer = false;
      return { id: cap, no_ofrecer: false };
    },
    puedeAceptar(cap: string) {
      const c = instaladas().find((x) => x.id === cap);
      if (!c) throw new Error("404 no está instalada");
      if (!revisar(c)) throw new Error("422 nada que aceptar");
      return c;
    },
  };
}
