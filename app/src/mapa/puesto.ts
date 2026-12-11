/* eslint-disable @typescript-eslint/no-explicit-any */
/**
 * Puesto de un agente (DISENO 5.1): recibe lo que dice su ficha y devuelve sus piezas, cada una atada a una pestaña.
 * Lista de piezas, con nombre, ANTES de dibujar (procedimiento de la skill elementos-complejos):
 *   plataforma (base) · figura-cuerpo, figura-cabeza, figura-visor (Identidad) · placa (Rol)
 *   fichero-base, fichero-cajon (Memoria) · estante, util-1 a util-3 (Herramientas: uno por herramienta, hasta 3)
 *   compuerta (Permisos) · antena (Canal: falta si no tiene canal)
 * = de 9 a 13 piezas por puesto (12 con canal y 3 herramientas).
 */
import { CEREBRO, type UV, xy } from "./posiciones";

export type EstadoAgente = "trabajando" | "esperando" | "pide-permiso" | "dormido" | "pausa" | "sin-cupo" | "detenido";
export interface AgenteMapa {
  id: string; nombre: string; estado: EstadoAgente; coordinador: boolean; conCanal: boolean; herramientas: number;
}
export const LADO = 4; // cada puesto ocupa 4 x 4 unidades
export type Pestana = "identidad" | "rol" | "memoria" | "herramientas" | "permisos" | "canal";

export interface Puesto {
  a: AgenteMapa; uv: UV; xy: [number, number];
  p: Record<string, any> & { utiles: any[] };
  todas: any[]; pestana: Record<Pestana, any[]>;
  lado: "derecha" | "izquierda" | "abajo"; ancla: number[]; cima: number[];
}

/** Dibuja el puesto con el motor `E`. `op` agrega el "desde" de la llegada a cada pieza. */
export function armarPuesto(E: any, a: AgenteMapa, uv: UV, op: (x?: any) => any, rotuloAbajo = false): Puesto {
  const pxy = xy(uv), cxy = xy(CEREBRO), g = a.id, id = a.id;
  const c = (n: string, p: number[], t: number[], x?: any) => E.caja(n, g, p, t, op(x));
  const cil = (n: string, b: number[], r: number, h: number, x?: any) => E.cil(n, g, b, r, h, op(x));
  const dorm = a.estado === "dormido", activo = a.estado === "trabajando";
  E.correr([pxy[0] - LADO / 2, pxy[1] - LADO / 2, 0]);
  const p: any = { utiles: [] };
  p.plataforma = c(id + "-plataforma", [0, 0, 0], [4, 4, 0.3], { tono: "acero" });
  if (a.conCanal) {
    p.antena = cil(id + "-antena", [0.6, 0.6, 0.3], 0.07, 1.95, { tono: "papel" });
    p.onda = E.anillo("", "", [0.6, 0.6, 2.25], 0.55, { en: p.antena, grosor: 1.6 }); // dentro de la antena: no cuenta como pieza
    p.onda.forma.setAttribute("opacity", "0");
  }
  p.estante = c(id + "-estante", [2.45, 0.35, 0.3], [1.25, 1.15, 0.85], { tono: "acero2" });
  const nu = Math.min(3, a.herramientas);
  if (nu > 0) p.utiles.push(cil(id + "-util-1", [2.8, 0.72, 1.15], 0.17, 0.55, { tono: "papel" }));
  if (nu > 1) p.utiles.push(c(id + "-util-2", [3.08, 0.48, 1.15], [0.32, 0.32, 0.42], { tono: "vidrio" }));
  if (nu > 2) p.utiles.push(cil(id + "-util-3", [3.38, 1.18, 1.15], 0.14, 0.7, { tono: "papel" }));
  p.ficheroBase = c(id + "-fichero-base", [0.35, 2.45, 0.3], [1.1, 1.2, 1.25], { tono: "acero" });
  p.ficheroCajon = c(id + "-fichero-cajon", [1.45, 2.7, 0.72], [0.12, 0.72, 0.42], { tono: "papel" });
  p.cuerpo = cil(id + "-figura-cuerpo", [2.1, 2.1, 0.3], 0.5, 1.05, { tono: "acero2" });
  p.cabeza = c(id + "-figura-cabeza", [1.68, 1.68, 1.35], [0.84, 0.84, 0.7], { tono: "acero2" });
  p.visor = c(id + "-figura-visor", [2.52, 1.82, 1.55], [0.05, 0.56, 0.26], { tono: activo ? "naranja" : dorm ? "noche" : "vidrio" });
  p.placa = c(id + "-placa", [3.4, 2.3, 0.3], [0.12, 1.0, a.coordinador ? 0.95 : 0.55], { tono: "papel" });
  p.compuerta = c(id + "-compuerta", [1.15, 3.7, 0.3], [1.75, 0.14, 0.32], { tono: "acero" });
  if (a.estado === "pide-permiso") p.compuerta.pz.classList.add("ambar");
  const todas: any[] = E.grupos[g].slice();
  // abanico propio del despiece: cada pieza sale hacia afuera de su puesto y sube por capas
  todas.forEach((k, i) => { k.exp = [(k.c[0] - pxy[0]) * 1.15, (k.c[1] - pxy[1]) * 1.15, 0.6 + i * 0.32]; });
  // el rótulo va debajo de la esquina del frente; el del puesto de atrás, al costado (si no, tapa al cerebro), salvo en la elipse
  // En la elipse (más de 5), el rótulo va hacia afuera: a la izquierda en el arco izquierdo, a la derecha en el derecho
  // y abajo solo en el centro; así no pisa al puesto vecino del arco.
  const lado: Puesto["lado"] = rotuloAbajo
    ? (Math.abs(uv[0]) < 4 ? "abajo" : uv[0] < 0 ? "izquierda" : "derecha")
    : uv[0] === 0 && uv[1] < CEREBRO[1] ? "derecha" : "abajo";
  // dirección de llegada: desde afuera del cerebro
  void cxy;
  return {
    a, uv, xy: pxy, p, todas, lado,
    pestana: {
      identidad: [p.cuerpo, p.cabeza, p.visor], rol: [p.placa], memoria: [p.ficheroBase, p.ficheroCajon],
      herramientas: [p.estante, ...p.utiles], permisos: [p.compuerta], canal: p.antena ? [p.antena] : [],
    },
    ancla: lado === "derecha" ? E.L(LADO, 0, 0.3) : lado === "izquierda" ? E.L(0, LADO, 0.3) : E.L(LADO, LADO, 0),
    cima: E.L(LADO / 2, LADO / 2, 2.2),
  };
}

/** De dónde llega el puesto: desde afuera, en la dirección contraria al cerebro. */
export function desdeDe(uv: UV): number[] {
  const pxy = xy(uv), cxy = xy(CEREBRO), d = [pxy[0] - cxy[0], pxy[1] - cxy[1]], len = Math.hypot(d[0], d[1]) || 1;
  return [(d[0] / len) * 7, (d[1] / len) * 7, 3.5];
}
