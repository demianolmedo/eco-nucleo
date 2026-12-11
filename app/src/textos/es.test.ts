import { describe, expect, it } from "vitest";
import { NOMBRE_APP } from "../marca";
import { es, miles, t } from "./es";

function hojas(o: unknown, camino = ""): [string, string][] {
  if (typeof o === "string") return [[camino, o]];
  if (Array.isArray(o)) return o.flatMap((x, i) => hojas(x, `${camino}[${i}]`));
  if (o && typeof o === "object") return Object.entries(o).flatMap(([k, v]) => hojas(v, camino ? `${camino}.${k}` : k));
  return [];
}
const todos = hojas(es);

describe("textos", () => {
  it("son muchos y ninguno lleva emojis ni signos de exclamación", () => {
    expect(todos.length).toBeGreaterThan(300);
    for (const [c, v] of todos) {
      expect(v, c).not.toMatch(/\p{Extended_Pictographic}/u);
      expect(v, c).not.toMatch(/[!¡]/);
    }
  });
  it("ninguno escribe el nombre de la app a mano: usan {app}", () => {
    for (const [c, v] of todos) expect(v, c).not.toContain(NOMBRE_APP);
    expect(t(es.ajustes.acciones.quitarApp)).toBe("Quitar " + NOMBRE_APP);
  });
  it("t() reemplaza valores y deja intactas las claves que faltan", () => {
    expect(t(es.listados.contador, { desde: 1, hasta: 25, total: "1.000" })).toBe("1-25 de 1.000");
    expect(t("{agente} pide permiso")).toBe("{agente} pide permiso");
  });
  it("los botones tienen de 1 a 3 palabras y los titulares del asistente de 6 a 8 como máximo", () => {
    const botones = [
      es.marco.diagnostico, ...es.asistente.pasos.map((p) => p.accion).filter(Boolean), es.asistente.usarClave, es.asistente.paso5.guardarClave,
      es.asistente.paso6.agregar, es.asistente.paso7.abrirTelegram, es.asistente.paso7.siSoyYo, es.asistente.paso7.noSoyYo, es.asistente.paso7.ahoraNo,
      ...Object.values(es.equipo.menu), es.equipo.crear.crear, es.equipo.pie.descartar, es.equipo.pie.guardar, es.equipo.confirmar.aplicar,
      ...Object.values(es.aprobaciones.botones), es.aprobaciones.siempre.si, es.aprobaciones.lote.rechazar, ...Object.values(es.tareas.menu),
      es.tareas.nueva.crear, es.tareas.vacio.accion, es.memoria.vacio.accion, es.memoria.obsidian, ...Object.values(es.cuentas.menu),
      es.cuentas.alta.agregar, es.cuentas.estados.agregarPrimera, es.listados.limpiarFiltros, es.listados.exportar, es.errores.reintentar,
      es.errores.abrirDeNuevo, es.errores.volverABuscar, ...Object.values(es.ajustes.acciones).map((x) => t(x)),
    ];
    for (const b of botones) expect(b.split(/\s+/).length, b).toBeLessThanOrEqual(3);
    for (const p of es.asistente.pasos) expect(p.titular.split(/\s+/).length, p.titular).toBeLessThanOrEqual(8);
  });
  it("miles usa punto de miles", () => {
    expect(miles(1000)).toBe("1.000");
    expect(miles(1234567)).toBe("1.234.567");
  });
});
