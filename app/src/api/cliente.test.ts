import { describe, expect, it } from "vitest";
import { crearCliente, ErrorNucleo, transporteDoble, transporteReal, type Transporte } from "./cliente";
import { AgenteEquipo, NombreAgente } from "./esquemas";

const cliente = crearCliente(transporteDoble());

describe("núcleo doble a través del cliente", () => {
  it("cada listado tiene 1.000 filas o más y responde {items, total, pagina, por_pagina}", async () => {
    for (const r of ["aprobaciones", "tareas", "notas", "actividad"] as const) {
      const res = await cliente.listar(r, { pagina: 1, por_pagina: 25 });
      expect(res.total).toBeGreaterThanOrEqual(1000);
      expect(res.items).toHaveLength(25);
      expect(res.por_pagina).toBe(25);
    }
  });
  it("la última página trae el resto y una página de más se recorta", async () => {
    const r = await cliente.listar("tareas", { pagina: 40, por_pagina: 25 });
    expect(r.items).toHaveLength(25);
    const s = await cliente.listar("tareas", { pagina: 999, por_pagina: 100 });
    expect(s.pagina).toBe(10);
  });
  it("busca sin distinguir tildes ni mayúsculas", async () => {
    const a = await cliente.listar("aprobaciones", { pagina: 1, por_pagina: 10, buscar: "ADMINISTRACION" });
    const b = await cliente.listar("aprobaciones", { pagina: 1, por_pagina: 10, buscar: "administración" });
    expect(a.total).toBeGreaterThan(0);
    expect(a.total).toBe(b.total);
  });
  it("filtra y cuenta por chip", async () => {
    const r = await cliente.listar("aprobaciones", { pagina: 1, por_pagina: 10, filtros: { estado: "pendiente" } });
    expect(r.total).toBe(15);
    expect(r.conteos?.estado?.pendiente).toBe(15);
    const sum = Object.values(r.conteos!.estado).reduce((x, y) => x + y, 0);
    expect(sum).toBe(1000); // el conteo de un filtro no se recorta por ese mismo filtro
  });
  it("ordena en las dos direcciones", async () => {
    const asc = await cliente.listar("aprobaciones", { pagina: 1, por_pagina: 10, orden: "n:asc" });
    const desc = await cliente.listar("aprobaciones", { pagina: 1, por_pagina: 10, orden: "n:desc" });
    expect(asc.items[0].n).toBe(1);
    expect(desc.items[0].n).toBe(1000);
  });
});

describe("validación de lo que entra y sale", () => {
  it("rechaza parámetros fuera de la lista (por_pagina 1000, orden raro)", async () => {
    await expect(cliente.listar("tareas", { pagina: 1, por_pagina: 1000 as 25 })).rejects.toBeInstanceOf(ErrorNucleo);
    await expect(cliente.listar("tareas", { pagina: 1, por_pagina: 25, orden: "x; drop:asc" })).rejects.toBeInstanceOf(ErrorNucleo);
  });
  it("rechaza una respuesta que no cumple el esquema", async () => {
    const malo: Transporte = { get: async () => ({ items: [{ id: "<script>" }], total: 1, pagina: 1, por_pagina: 25 }), post: async () => ({}) };
    await expect(crearCliente(malo).listar("tareas", { pagina: 1, por_pagina: 25 })).rejects.toThrow(/esquema/);
  });
  it("una cuenta con un campo de más (por ejemplo, la llave) se rechaza", async () => {
    const malo: Transporte = { get: async () => [{ id: "a", tipo: "plan-claude", etiqueta: "x", motor: "claude", papel: "principal", en_uso: true, llave: "sk-xx" }], post: async () => ({}) };
    await expect(crearCliente(malo).cuentas()).rejects.toThrow(/esquema/);
  });
  it("el error de una credencial inválida no repite el valor", async () => {
    const valor = "corta";
    await expect(cliente.guardarCredencial({ tipo: "clave-anthropic", cuenta: "mi-plan", valor })).rejects.toThrow(/formato/);
    try { await cliente.guardarCredencial({ tipo: "clave-anthropic", cuenta: "mi-plan", valor }); } catch (e) { expect(String(e)).not.toContain(valor); }
  });
  it("nombres de agente con símbolos se rechazan (E13)", () => {
    expect(NombreAgente.safeParse("a; rm -rf x").success).toBe(false);
    expect(NombreAgente.safeParse("ventas").success).toBe(true);
    expect(AgenteEquipo.shape.nombre.safeParse("../etc").success).toBe(false);
  });
  it("el transporte real solo acepta puertos válidos en 127.0.0.1", () => {
    expect(() => transporteReal(80, async () => "x")).toThrow();
    expect(() => transporteReal(54321, async () => "x")).not.toThrow();
  });
  it("las rutas que no existen se rechazan", async () => {
    await expect(transporteDoble().get("/v1/../../etc")).rejects.toBeInstanceOf(ErrorNucleo);
  });
});
