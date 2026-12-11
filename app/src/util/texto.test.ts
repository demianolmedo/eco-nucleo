import { describe, expect, it } from "vitest";
import { aCSV, celdaCSV, normalizar } from "./texto";

describe("normalizar", () => {
  it("ignora tildes y mayúsculas", () => {
    expect(normalizar("ADMINISTRACIÓN")).toBe(normalizar("administracion"));
    expect(normalizar("Cañón")).toBe("canon");
  });
});
describe("CSV", () => {
  it("neutraliza fórmulas y dobla comillas", () => {
    expect(celdaCSV("=HYPERLINK(1)")).toBe(`"'=HYPERLINK(1)"`);
    expect(celdaCSV("+1")).toBe(`"'+1"`);
    expect(celdaCSV('dijo "hola"')).toBe(`"dijo ""hola"""`);
    expect(aCSV(["a", "b"], [[1, "x"]])).toBe(`"a";"b"\r\n"1";"x"`);
  });
});
