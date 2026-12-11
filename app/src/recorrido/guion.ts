/**
 * Guion del recorrido de prueba (fase 11b, DISENO 4.1 "Recorrido de prueba"). Todo inventado y genérico: "Comercio de
 * muestra", un cliente de muestra y una cotización. Sin núcleo, sin motor, sin modelo y sin red: la línea de tiempo mueve
 * piezas de la figura que dibuja el mismo Mapa de la fase 6 (no lo duplica ni lo reescribe).
 *
 * Escenas (segundos):
 *   1  0-15    el equipo llega y se arma (la llegada del mapa)
 *   2  15-35   la antena del Coordinador emite: entra un pedido
 *   3  35-55   un paquete naranja viaja del Coordinador a Ventas
 *   4  55-80   Ventas abre su fichero, un paquete azul va y vuelve del cerebro; después, uno naranja a Administración y la vuelta
 *   5  80-100  la compuerta de Ventas se cierra en ámbar; aparece la tarjeta de aprobación de muestra (sigue sola a los 8 s)
 *   6  100-120 la compuerta se abre, el paquete vuelve al Coordinador y su antena emite la respuesta
 * La línea de tiempo se puede recorrer (seek) y no depende del cuadro anterior: sirve para la pantalla, la captura y el video.
 */
import type { AgenteEquipo } from "../api/esquemas";
import type { Figura } from "../mapa/figura";
import { gsap } from "../mapa/motor/cargar";

export const DUR = 120;
export interface Escena { n: number; desde: number; hasta: number; quieto: number }
/** `quieto`: el segundo que se muestra como cuadro fijo con movimiento reducido. */
export const ESCENAS: Escena[] = [
  { n: 1, desde: 0, hasta: 15, quieto: 10 }, { n: 2, desde: 15, hasta: 35, quieto: 16.4 }, { n: 3, desde: 35, hasta: 55, quieto: 38.2 },
  { n: 4, desde: 55, hasta: 80, quieto: 58.8 }, { n: 5, desde: 80, hasta: 100, quieto: 88 }, { n: 6, desde: 100, hasta: 120, quieto: 103 },
];
export const TARJETA = { desde: 83, sola: 91, hasta: 94 };   // aparece, se aprueba sola a los 8 s y se va
export const escenaEn = (t: number) => ESCENAS.find((e) => t < e.hasta) ?? ESCENAS[ESCENAS.length - 1];

const muestra = (nombre: string, visible: string, funcion: string, rol: AgenteEquipo["rol"], estado: AgenteEquipo["estado"], enlaces: string[], canal = false): AgenteEquipo => ({
  nombre, nombre_visible: visible, rol, funcion, motor: "claude", estado, siempre_despierto: rol === "coordinador",
  canal: canal ? { tipo: "telegram", via: "oficial" } : { tipo: "ninguno", via: null }, herramientas: ["carpeta", "memoria-empresa", "a2a"],
  enlaces: enlaces.map((a) => ({ a, mensajes_hoy: 3, ultimo: null })), cerebro: { busco_hoy: 2, anoto_hoy: 1 },
});
/** El equipo de muestra: Coordinador, Ventas y Administración, más el cerebro. Los estados no cambian (la figura no se redibuja). */
export const EQUIPO: AgenteEquipo[] = [
  muestra("coordinador", "Coordinador", "Reparte el trabajo", "coordinador", "esperando", ["ventas", "administracion"], true),
  muestra("ventas", "Ventas", "Propuestas y seguimiento", "area", "esperando", ["coordinador", "administracion"]),
  muestra("administracion", "Administración", "Facturas y pagos", "area", "esperando", ["coordinador", "ventas"]),
];

/* eslint-disable @typescript-eslint/no-explicit-any */
/** Arma la línea de tiempo del guion sobre la figura dibujada. Pausada: la maneja Recorrido (o la captura). */
export function armarGuion(F: Figura): any {
  const tl = gsap.timeline({ paused: true });
  const D = F.E.D, est = F.est as Record<string, any>, cer = F.cer;
  const linea = (a: string, b: string) => F.lineas.find((l: any) => (l.charla.a === a && l.charla.b === b) || (l.charla.a === b && l.charla.b === a));
  const viaje = (l: any, t: number, dur: number, ida: boolean) => {
    const u = { u: 0 }, pk = l.paquete;
    tl.set(pk.pz, { opacity: 1 }, t)
      .fromTo(u, { u: 0 }, { u: 1, duration: dur, ease: "power1.inOut", immediateRender: false, onUpdate: () => { const q = l.en(ida ? u.u : 1 - u.u); gsap.set(pk.wk, { x: q.x, y: q.y }); } }, t)
      .set(pk.pz, { opacity: 0 }, t + dur);
  };
  const mensaje = (de: string, para: string, t: number, dur = 2.4) => { const l = linea(de, para); if (l) viaje(l, t, dur, l.charla.a === de); };
  const alCerebro = (id: string, t: number, ida: boolean, dur = 1.8) => { const l = F.alCerebro[id]; if (l) viaje(l, t, dur, ida); };
  const onda = (id: string, t: number) => {
    const p = est[id]?.p; if (!p?.onda) return;
    tl.fromTo(p.onda.forma, { opacity: 0, scale: 0.4, transformOrigin: "50% 50%" }, { opacity: 0.9, scale: 1.6, duration: 0.8, ease: "power1.out", immediateRender: false }, t)
      .to(p.onda.forma, { opacity: 0, duration: 0.4 }, t + 0.8);
  };
  const parpadeo = (id: string, t: number) => { const p = est[id]?.p; if (p) tl.to(p.visor.wk, { opacity: 0.2, duration: 0.12, yoyo: true, repeat: 1, ease: "none" }, t); };
  const fichero = (id: string, t: number, dura = 2.4) => {
    const p = est[id]?.p; if (!p) return;
    const sale = D([0.55, 0, 0]);
    tl.to(p.ficheroCajon.wk, { x: sale.x, y: sale.y, duration: 0.45, ease: "power2.out" }, t).to(p.ficheroCajon.wk, { x: 0, y: 0, duration: 0.45, ease: "power2.inOut" }, t + dura);
  };
  const lupa = (t: number) => { const y1 = D([0, -1.5, 0.9]); tl.to(cer.lupa.wk, { x: y1.x, y: y1.y, duration: 0.45, ease: "power2.inOut" }, t).to(cer.lupa.wk, { x: 0, y: 0, duration: 0.45, ease: "power2.inOut" }, t + 1.3); };
  const carpeta = (t: number) => { const s2 = D([0.7, 0, 0.15]); tl.to(cer.carpetas[1].wk, { x: s2.x, y: s2.y, duration: 0.4, ease: "power2.out" }, t).to(cer.carpetas[1].wk, { x: 0, y: 0, duration: 0.4, ease: "power2.inOut" }, t + 1.0); };

  // 1. el equipo llega y se arma: la llegada del mapa, estirada (la línea del mapa va de 0 al armado)
  tl.add(F.tl.tweenFromTo(0, F.armado, { duration: 7, ease: "none" }), 0.4);
  [9, 12].forEach((t) => parpadeo("coordinador", t));
  // 2. entra un pedido: la antena del Coordinador emite
  [16, 18.4, 20.8, 26, 28.4].forEach((t) => onda("coordinador", t));
  parpadeo("coordinador", 31);
  // 3. el Coordinador le pasa el trabajo a Ventas
  mensaje("coordinador", "ventas", 37, 2.6);
  parpadeo("ventas", 40); mensaje("coordinador", "ventas", 43.8, 2.6); parpadeo("ventas", 47);
  // 4. Ventas abre su fichero y consulta el cerebro (va y vuelve); después pregunta a Administración y vuelve la respuesta
  fichero("ventas", 56, 3);
  alCerebro("ventas", 57.6, true); lupa(59.4); alCerebro("ventas", 61.6, false);
  mensaje("ventas", "administracion", 68.8, 2.4); fichero("administracion", 71.2, 2.4); parpadeo("administracion", 72);
  mensaje("administracion", "ventas", 74.4, 2.4);
  alCerebro("ventas", 77, true, 1.2); carpeta(78.2);
  // 5. lo importante lo aprueba el dueño: la compuerta de Ventas se cierra en ámbar (la tarjeta la muestra Recorrido)
  const comp = est.ventas?.p.compuerta;
  if (comp) {
    tl.set(comp.pz, { attr: { "data-ambar": "1" } }, 81).to(comp.wk, { y: D([0, 0, 0.22]).y, duration: 0.5, ease: "power2.out" }, 81);
    // 6. la compuerta se abre, el paquete vuelve al Coordinador y su antena emite la respuesta
    tl.to(comp.wk, { y: 0, duration: 0.5, ease: "power2.inOut" }, 100.6).set(comp.pz, { attr: { "data-ambar": "0" } }, 101);
  }
  mensaje("ventas", "coordinador", 102, 2.6);
  [105.4, 107.6, 109.7].forEach((t) => onda("coordinador", t));
  parpadeo("coordinador", 114);
  tl.set({}, {}, DUR);   // el final del guion: dura exactamente DUR
  return tl;
}

/** Estado que muestran los rótulos en cada momento (el texto y el punto; la figura no se redibuja). */
const TRAMOS: [number, number, string, AgenteEquipo["estado"]][] = [
  [15, 40, "coordinador", "trabajando"], [39, 80, "ventas", "trabajando"], [64, 77, "administracion", "trabajando"],
  [80.8, 100.6, "ventas", "pide-permiso"], [100.6, 105, "ventas", "trabajando"], [103, 114, "coordinador", "trabajando"],
];
export function estadosEn(t: number): Record<string, AgenteEquipo["estado"]> {
  const r: Record<string, AgenteEquipo["estado"]> = { coordinador: "esperando", ventas: "esperando", administracion: "esperando" };
  for (const [desde, hasta, agente, estado] of TRAMOS) if (t >= desde && t < hasta) r[agente] = estado;
  return r;
}
