import { describe, expect, it } from "vitest";
import { crearCliente, transporteDoble } from "../api/cliente";
import { Cuenta, Equipo } from "../api/esquemas";
import { textoResumen, necesitaAlDueno } from "../pantallas/resumenEquipo";

const e = (...xs: string[]) => xs.map((estado) => ({ estado }) as never);

describe("ecosistema isla y app, fase 1: el encabezado a pedido", () => {
  it("cuenta estados, con lo que necesita al dueño primero", () => {
    expect(textoResumen(e("listo", "listo", "trabajando", "pide-permiso", "listo", "listo"))).toBe("6 agentes: 1 esperando tu OK, 1 trabajando, 4 listos");
    expect(textoResumen(e("listo"))).toBe("1 agente: 1 listo");
    expect(textoResumen(e("sin-conexion", "sin-conexion"))).toBe("2 agentes: 2 sin conexión");
    expect(textoResumen([])).toBe("0 agentes");
    expect(necesitaAlDueno(e("listo", "trabajando"))).toBe(false);
    expect(necesitaAlDueno(e("listo", "sin-conexion"))).toBe(true);
  });
  it("el esquema acepta listo, sin-conexion, modo y resumen", () => {
    const r = Equipo.safeParse({ agentes: [], despiertos_max: 4, modo: "apedido", resumen: { total: 0, listo: 0 } });
    expect(r.success).toBe(true);
  });
  it("con el doble a pedido nadie queda dormido", async () => {
    const c = crearCliente(transporteDoble({ apedido: true }));
    const eq = await c.equipo();
    expect(eq.modo).toBe("apedido");
    expect(eq.agentes.some((a) => a.estado === "dormido")).toBe(false);
  });
});

describe("ecosistema isla y app, fase 2: conexiones de este equipo", () => {
  it("una conexión del panel valida y no admite campos de más (ni claves)", () => {
    const base = { id: "incluida-local", tipo: "local", etiqueta: "Modelo local", motor: "local", origen: "incluida", estado: "lista", modelo: "qwen3:4b",
      papel: "respaldo", elegida: false, en_uso: false, agentes: [], suscripcion: false, solo_lectura: true };
    expect(Cuenta.safeParse(base).success).toBe(true);
    expect(Cuenta.safeParse({ ...base, clave: "x" }).success).toBe(false);
  });
  it("GET /v1/conexiones pagina, busca sin tildes y filtra por origen", async () => {
    const c = crearCliente(transporteDoble({ cuentas: { panel: true } }));
    const todo = await c.listar("conexiones", { pagina: 1, por_pagina: 25, buscar: "", filtros: {} });
    expect(todo.total).toBe(4);
    const eq = await c.listar("conexiones", { pagina: 1, por_pagina: 25, buscar: "", filtros: { origen: "equipo" } });
    expect(eq.items.map((x) => x.id)).toEqual(["equipo-claude", "equipo-codex"]);
    const b = await c.listar("conexiones", { pagina: 1, por_pagina: 25, buscar: "SERVIDOR", filtros: {} });
    expect(b.items.map((x) => x.id)).toEqual(["servidor-empresa"]);
  });
  it("la app de escritorio no cambia: sin panel no hay conexiones ni modo a pedido", async () => {
    const c = crearCliente(transporteDoble());
    expect((await c.listar("conexiones", { pagina: 1, por_pagina: 25, buscar: "", filtros: {} })).total).toBe(0);
    expect((await c.equipo()).modo).toBeUndefined();
    expect((await c.cuentas()).some((x) => x.solo_lectura)).toBe(false);
  });
});

describe("capacidades, fase C1 (28b)", () => {
  it("con la isla al día: las de fábrica más las de la isla, y el estado del archivo", async () => {
    const c = crearCliente(transporteDoble({ apedido: true, capacidades: "ok" }));
    const r = await c.listar("capacidades", { pagina: 1, por_pagina: 25, buscar: "", filtros: {} });
    expect(r.isla?.estado).toBe("ok");
    expect(r.items.some((x) => x.tipo === "fabrica")).toBe(true);
    expect(r.items.some((x) => x.tipo === "skill")).toBe(true);
    const s = await c.listar("capacidades", { pagina: 1, por_pagina: 25, buscar: "", filtros: { tipo: "fabrica" } });
    expect(s.items.every((x) => x.tipo === "fabrica" && x.fija && x.nivel === "nexos")).toBe(true);
    expect((await c.estado()).isla).toBe(true);
  });
  it("sin datos o con otra versión: solo las de fábrica", async () => {
    for (const estado of ["sin_datos", "version_distinta"] as const) {
      const c = crearCliente(transporteDoble({ apedido: true, capacidades: estado }));
      const r = await c.listar("capacidades", { pagina: 1, por_pagina: 25, buscar: "", filtros: {} });
      expect(r.isla?.estado).toBe(estado);
      expect(r.items.every((x) => x.tipo === "fabrica")).toBe(true);
    }
  });
  it("una capacidad con campos de más o un tipo desconocido no pasa el esquema", async () => {
    const { Capacidad } = await import("../api/esquemas");
    const ok = { id: "documentos", tipo: "skill", nombre: "Documentos", nivel: "nexos", puede: ["x"], estado: "prendida", fija: false, para: "todos" };
    expect(Capacidad.safeParse(ok).success).toBe(true);
    expect(Capacidad.safeParse({ ...ok, tipo: "plugin" }).success).toBe(false);
  });
  it("la app de escritorio no cambia: sin isla en el estado ni sección", async () => {
    const { seccionesVisibles } = await import("../rutas");
    const c = crearCliente(transporteDoble());
    expect((await c.estado()).isla).toBeUndefined();
    expect(seccionesVisibles(false).map((s) => s.ruta)).not.toContain("capacidades");
    expect(seccionesVisibles(true).map((s) => s.ruta)).toContain("capacidades");
  });
});

describe("capacidades C2 y C4: dar y quitar", () => {
  it("regla de fábrica: skills para todos, conector solo el coordinador, lo fijo para todos", async () => {
    const c = crearCliente(transporteDoble({ apedido: true, capacidades: "ok" }));
    const caps = (await c.listar("capacidades", { pagina: 1, por_pagina: 100, buscar: "", filtros: {} })).items;
    const por = Object.fromEntries(caps.map((x) => [x.id, x.para]));
    expect(por["documentos"]).toBe("todos");
    expect(por["computadora"]).toBe("todos");
    expect(por["correo-externo"]).toEqual(["coordinador"]);
  });
  it("dar un conector a un agente y quitárselo (con un plan que se aprueba)", async () => {
    const c = crearCliente(transporteDoble({ apedido: true, capacidades: "ok" }));
    const tiene = async (ag: string) => (await c.listar("capacidades-agente", { pagina: 1, por_pagina: 25, buscar: "", filtros: { agente: ag } })).items.find((x) => x.id === "documentos")?.tiene;
    expect(await tiene("ventas")).toBe("si");
    const p1 = await c.darCapacidad("documentos", { agente: "ventas", dar: false });
    expect(p1.antes).toBe("todos");
    await c.aprobar(p1.plan.huella);
    expect(await tiene("ventas")).toBe("no");
    expect(await tiene("administracion")).toBe("si");
    const p2 = await c.darCapacidad("documentos", { agente: "ventas", dar: true });
    await c.aprobar(p2.plan.huella);
    expect(await tiene("ventas")).toBe("si");
    const fija = c.darCapacidad("computadora", { agente: "ventas", dar: false });
    await expect(fija).rejects.toBeTruthy();
  });
  it("sin aprobar el plan no cambia nada", async () => {
    const c = crearCliente(transporteDoble({ apedido: true, capacidades: "ok" }));
    await c.darCapacidad("documentos", { agente: "ventas", dar: false });
    const r = await c.listar("agentes-capacidad", { pagina: 1, por_pagina: 25, buscar: "", filtros: { cap: "documentos" } });
    expect(r.items.every((x) => x.tiene === "si")).toBe(true);
  });
});
