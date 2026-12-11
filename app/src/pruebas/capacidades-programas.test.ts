/** Capacidades por programa: el agrupado del doble y qué pueden hacer los agentes, solo con lo comprobado. */
import { describe, expect, it } from "vitest";
import { CAPACIDADES_FABRICA, CAPACIDADES_ISLA, programasDoble } from "../api/doble-capacidades";
import { textoForma, textoFormasCorto } from "../pantallas/Capacidades";

const filas = programasDoble([...CAPACIDADES_FABRICA, ...CAPACIDADES_ISLA]);
const por = Object.fromEntries(filas.map((f) => [f.id, f]));

describe("por programa", () => {
  it("Blender: la app, la skill y el conector en un renglón", () => {
    expect(por.blender.partes.map((c) => c.id)).toEqual(["blender-app", "blender", "blender-conector"]);
    expect(por.blender.grupo).toBe("programa");
    expect(filas.filter((f) => f.nombre.startsWith("Blender"))).toHaveLength(1);
  });
  it("una app del sistema sin nada más: nada conocido y la pantalla sin probar", () => {
    expect(por.firefox.origen).toBe("sistema");
    const textos = por.firefox.formas.map(textoForma);
    expect(textos).toContain("Se puede abrir; manejarlo por la pantalla, sin probar.");
    expect(textos.join(" ")).not.toMatch(/Comprobado/);
    expect(textoFormasCorto(por.firefox.formas)).toBe("Abrirlo; la pantalla, sin probar · Nada conocido");
  });
  it("tiene y puede tener; generales y para instalar aparte", () => {
    expect([por.libreoffice.tiene, por.libreoffice.puede_tener, por.libreoffice.puede_sumar]).toEqual([["libreoffice"], ["libreoffice-conector"], "si"]);
    expect(por.documentos.grupo).toBe("general");
    expect(por["fabrica.tareas"].grupo).toBe("general");
    expect(por.oficina.grupo).toBe("para_instalar");
  });
  it("el control de apps apagado se dice", () => {
    expect(textoForma({ via: "pantalla", estado: "comprobado", control: "apagado" })).toMatch(/El control de apps está apagado\.$/);
  });
});
