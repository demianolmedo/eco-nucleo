/**
 * Enrutador con el estado en la URL: rutas tipo `#/aprobaciones?pagina=2&buscar=correo`.
 * Recargar y volver atrás conservan página, búsqueda, filtros y orden. Cambiar de pantalla agrega una entrada al
 * historial; los cambios dentro de una pantalla (escribir en el buscador, cambiar de página) la reemplazan.
 */
import { useSyncExternalStore, type ComponentType } from "react";
import { es } from "./textos/es";

export const RUTAS = ["equipo", "cuentas", "capacidades", "conversaciones", "aprobaciones", "tareas", "memoria", "actividad", "ajustes", "asistente", "componentes", "proveedores", "recorrido"] as const;
export type Ruta = (typeof RUTAS)[number];
export const RUTA_INICIAL: Ruta = "equipo";

/** Secciones de la barra lateral, en el orden de DISENO 7.1. `atajo` es la tecla 1 a 6. */
export const SECCIONES: { ruta: Ruta; texto: string; icono: string; abajo?: boolean; soloAncha?: boolean; soloIsla?: boolean }[] = [
  { ruta: "equipo", texto: es.marco.secciones.equipo, icono: "equipo" },
  { ruta: "cuentas", texto: es.marco.secciones.cuentas, icono: "cuentas" },
  { ruta: "aprobaciones", texto: es.marco.secciones.aprobaciones, icono: "aprobaciones" },
  { ruta: "tareas", texto: es.marco.secciones.tareas, icono: "tareas" },
  { ruta: "memoria", texto: es.marco.secciones.memoria, icono: "memoria" },
  { ruta: "actividad", texto: es.marco.secciones.actividad, icono: "actividad", soloAncha: true },
  // NexOS (fase C1 de Capacidades): solo con la isla. Va al final para no mover los atajos 1 a 6 de la app de escritorio.
  { ruta: "capacidades", texto: es.marco.secciones.capacidades, icono: "capacidades", soloIsla: true },
  // el historial completo ("Ver todo" de la isla); solo con isla, como Capacidades (la app de escritorio sigue igual)
  { ruta: "conversaciones", texto: es.marco.secciones.conversaciones, icono: "conversaciones", soloIsla: true },
  { ruta: "ajustes", texto: es.marco.secciones.ajustes, icono: "ajustes", abajo: true },
];

/** Las secciones que se ven: las de la isla solo cuando hay isla (NexOS). */
export const seccionesVisibles = (isla: boolean) => SECCIONES.filter((s) => !s.soloIsla || isla);

export interface Ubicacion { ruta: Ruta; params: URLSearchParams }

/** NexOS, pedido 8: direcciones directas a una ficha. `#/equipo/<agente>` abre su ficha; `#/equipo/<agente>/borrador`, el borrador
 * que dejó un agente para ese nombre (para "Ajustar"). Se traducen a los parámetros de siempre de Equipo. */
const DIRECTA = /^equipo\/([a-z0-9][a-z0-9-]{0,39})(\/borrador)?$/;
/** Atajo fijo a la ficha del coordinador, sea cual sea su nombre: `#/nexo` o `#/nexo/<pestaña>` (por ejemplo, el "Ver" de
 * los avisos de la isla). Equipo lo traduce al nombre real cuando tiene la lista de agentes. */
const NEXO = /^nexo(?:\/([a-z]{1,20}))?$/;
export const COORDINADOR = "@coordinador";
/** Una conversación puntual: `#/conversaciones/<agente>-<n>` (el "Ver" de la isla; lo mismo que `?id=`). Sin "?", así la
 * misma forma sirve para el pase del modo web y para el "Ver" con la app abierta. */
const CONVERSACION = /^conversaciones\/([a-z0-9][a-z0-9-]{0,24}-\d{1,9})$/;

export function leerHash(hash: string): Ubicacion {
  const limpio = hash.replace(/^#\/?/, "");
  const [camino, consulta = ""] = limpio.split("?");
  const d = DIRECTA.exec(camino);
  if (d) {
    const params = new URLSearchParams(consulta);
    if (d[2]) params.set("borrador", "de-" + d[1]); else params.set("agente", d[1]);
    return { ruta: "equipo", params };
  }
  const cv = CONVERSACION.exec(camino);
  if (cv) {
    const params = new URLSearchParams(consulta);
    params.set("id", cv[1]);
    return { ruta: "conversaciones", params };
  }
  const nx = NEXO.exec(camino);
  if (nx) {
    const params = new URLSearchParams(consulta);
    params.set("vista", "lista");
    params.set("agente", COORDINADOR);
    if (nx[1]) params.set("pestana", nx[1]);
    return { ruta: "equipo", params };
  }
  const ruta = (RUTAS as readonly string[]).includes(camino) ? (camino as Ruta) : RUTA_INICIAL;
  return { ruta, params: new URLSearchParams(consulta) };
}

export function armarHash(ruta: Ruta, params?: URLSearchParams): string {
  const q = params?.toString();
  return "#/" + ruta + (q ? "?" + q : "");
}

const oyentes = new Set<() => void>();
function avisar() { oyentes.forEach((f) => f()); }
if (typeof window !== "undefined") {
  // la dirección sin hash (/equipo/<agente>, la que sirve el núcleo en el modo web) pasa al hash, donde vive el estado
  if (/^\/(equipo(\/[a-z0-9-]+(\/borrador)?)?|conversaciones(\/[a-z0-9][a-z0-9-]{0,24}-\d{1,9})?|nexo(\/[a-z]{1,20})?|capacidades)$/.test(window.location.pathname) && !window.location.hash) window.history.replaceState(null, "", "/#" + window.location.pathname);
  window.addEventListener("hashchange", avisar);
  window.addEventListener("popstate", avisar);
}
function suscribir(f: () => void) { oyentes.add(f); return () => { oyentes.delete(f); }; }
function foto() { return window.location.hash; }

export function irA(ruta: Ruta, params?: URLSearchParams): void {
  window.history.pushState(null, "", armarHash(ruta, params));
  avisar();
}

/** Cambia parámetros de la ruta actual. `null` o "" borra el parámetro. */
export function cambiarParams(cambios: Record<string, string | number | null | undefined>): void {
  const { ruta, params } = leerHash(window.location.hash);
  for (const [k, v] of Object.entries(cambios)) {
    if (v === null || v === undefined || v === "") params.delete(k);
    else params.set(k, String(v));
  }
  window.history.replaceState(null, "", armarHash(ruta, params));
  avisar();
}

export function useUbicacion(): Ubicacion {
  const hash = useSyncExternalStore(suscribir, foto, () => "");
  return leerHash(hash);
}

export type Pantallas = Record<Ruta, ComponentType>;
