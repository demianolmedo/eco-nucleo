/**
 * Lo que Nexo sabe del equipo, en el doble: la bitácora del vigía (GET /v1/maquina), los ajustes y los problemas abiertos
 * (GET /v1/maquina/ajustes). Prender, apagar y borrar pasan por la isla (verificación por retorno), como en NexOS.
 * `?maquina_vacia`: sin nada anotado (el estado vacío de la pestaña).
 */
import type { AjustesMaquina, EventoMaquina } from "./esquemas";

const RENGLONES: [EventoMaquina["tipo"], EventoMaquina["tema"], string, EventoMaquina["grav"]][] = [
  ["app", "apps", "Abriste Firefox", "info"],
  ["uso", "apps", "Usaste LibreOffice Calc 40 minutos", "info"],
  ["instalacion", "instalaciones", "Se instaló GIMP 3.0", "novedad"],
  ["error", "errores", "GIMP se cerró solo", "aviso"],
  ["red", "red", "Te conectaste a la red Oficina", "info"],
  ["usb", "usb", "Conectaste un pendrive (Kingston, 32 GB)", "novedad"],
  ["archivo", "descargas", "Bajaste presupuesto-marzo.pdf a Descargas", "info"],
  ["bateria", "equipo", "La batería quedó en 15 %", "aviso"],
  ["sistema", "instalaciones", "Se actualizó el sistema (system-103)", "novedad"],
  ["servicio", "errores", "La impresora dejó de responder", "aviso"],
];
const BASE = Date.UTC(2026, 11, 10, 18, 0, 0) / 1000;

function armar(): EventoMaquina[] {
  return Array.from({ length: 62 }, (_, i) => {
    const [tipo, tema, que, grav] = RENGLONES[i % RENGLONES.length];
    const t = Math.round(BASE - i * 53 * 60);
    const cuando = new Date(t * 1000).toISOString().replace(".000Z", "+00:00");
    return { id: `${cuando.slice(0, 10)}-${i}`, t, cuando, dia: cuando.slice(0, 10), tipo, tema, que, grav,
      ...(tipo === "error" && i % 3 === 0 ? { n: 3, hasta: t + 600 } : {}) };
  });
}

export function crearDobleMaquina(op: { vacia?: boolean }) {
  let eventos = op.vacia ? [] : armar();
  let activo = true;
  let nombres = true;
  return {
    eventos: () => eventos,
    ajustes: (): AjustesMaquina => ({
      activo, en_nexos: true, nombres_archivos: nombres,
      al_motor: { motor: "claude", nube: true, nombres_archivos: nombres, texto: nombres
        ? "A Claude (en la nube) le llega, en cada turno de Nexo: lo que sigue pasando, lo que se instaló, los aparatos y los nombres de los archivos que bajaste."
        : "A Claude (en la nube) le llega, en cada turno de Nexo: lo que sigue pasando, lo que se instaló y los aparatos. De los archivos, solo cuántos llegaron." }, ocupa_mb: Math.round(eventos.length * 0.4) / 10, dias: new Set(eventos.map((e) => e.dia)).size,
      pendientes: eventos.length ? [{ clave: "gimp-cierra", tipo: "error", que: "GIMP se cierra solo", grav: "aviso", primera: BASE - 7200, ultima: BASE - 600, veces: 3 }] : [],
    }),
    poner: (v: boolean) => { activo = v; return { activo }; },
    ponerNombres: (v: boolean) => { nombres = v; return { nombres_archivos: v }; },
    borrar: (que: string) => { eventos = que === "todo" ? [] : eventos.filter((e) => e.dia !== que); return { borrar: que, pedido: new Date().toISOString() }; },
  };
}
