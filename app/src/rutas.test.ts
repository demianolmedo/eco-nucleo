import { describe, expect, it } from "vitest";
import { armarHash, leerHash } from "./rutas";

describe("rutas", () => {
  it("lee ruta y parámetros del hash", () => {
    const u = leerHash("#/aprobaciones?pagina=2&buscar=correo");
    expect(u.ruta).toBe("aprobaciones");
    expect(u.params.get("pagina")).toBe("2");
    expect(u.params.get("buscar")).toBe("correo");
  });
  it("una ruta desconocida va a Equipo", () => {
    expect(leerHash("#/javascript:alert(1)").ruta).toBe("equipo");
    expect(leerHash("").ruta).toBe("equipo");
  });
  it("arma el hash de vuelta", () => {
    expect(armarHash("tareas", new URLSearchParams({ pagina: "3" }))).toBe("#/tareas?pagina=3");
    expect(armarHash("memoria")).toBe("#/memoria");
  });
});

describe("direcciones directas (NexOS, pedido 8)", () => {
  it("#/equipo/<agente> abre su ficha y #/equipo/<agente>/borrador, el borrador de un agente", () => {
    expect(leerHash("#/equipo/ventas")).toMatchObject({ ruta: "equipo" });
    expect(leerHash("#/equipo/ventas").params.get("agente")).toBe("ventas");
    const b = leerHash("#/equipo/precios/borrador");
    expect([b.ruta, b.params.get("borrador"), b.params.get("agente")]).toEqual(["equipo", "de-precios", null]);
    expect(leerHash("#/equipo/../x").ruta).toBe("equipo");          // lo que no es un nombre válido cae en Equipo, sin ficha
    expect(leerHash("#/equipo/../x").params.get("agente")).toBeNull();
  });
});
