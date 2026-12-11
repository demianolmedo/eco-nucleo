/**
 * Lo que Nexo sabe del equipo (conciencia de la máquina): la pestaña "Este equipo" de la ficha del coordinador, solo con
 * la isla. #/nexo/equipo la abre. El interruptor y "Borrar lo anotado" se confirman en la isla; la bitácora sigue la regla
 * de listados. Otros agentes y la app de escritorio no la tienen.
 */
import { expect, test } from "./vigilada";

for (const ancho of [1280, 480]) {
  test.describe(`a ${ancho} de ancho`, () => {
    test.use({ viewport: { width: ancho, height: 900 } });

    test("#/nexo/equipo abre la bitácora con buscador, filtros y lo que sigue pasando", async ({ vigilada: p }) => {
      await p.goto("/?nexos#/nexo/equipo");
      await expect(p).toHaveURL(/agente=coordinador/);
      const m = p.locator("[data-maquina]");
      await expect(m.getByRole("switch", { name: "Nexo mira el equipo" })).toHaveAttribute("aria-checked", "true");
      await expect(m).toContainText("Lo que sigue pasando");
      await expect(m).toContainText("GIMP se cierra solo");
      await expect(m.getByText(ancho < 600 ? /^1 de 7$/ : /^1-25 de 62$/).first()).toBeVisible();
      await m.getByRole("searchbox").fill("PENDRIVE");
      await expect(m.getByText("Conectaste un pendrive (Kingston, 32 GB)").first()).toBeVisible();
      await expect(m.getByText("Abriste Firefox")).toHaveCount(0);
    });

    test("apagarlo se confirma en la isla", async ({ vigilada: p }) => {
      await p.goto("/?nexos#/nexo/equipo");
      const sw = p.locator("[data-maquina]").getByRole("switch", { name: "Nexo mira el equipo" });
      await expect(sw).toHaveAttribute("aria-checked", "true");
      await sw.click();
      await expect(p.getByText("Nexo deja de mirar el equipo").first()).toBeVisible();     // la tarjeta "Confírmalo en la isla"
      await expect(p.getByText("Nexo dejó de mirar el equipo")).toBeVisible();
      await expect(sw).toHaveAttribute("aria-checked", "false");
      await expect(p.locator("[data-maquina]")).toContainText("Apagado: no anota nada nuevo");
    });
  });
}

test.describe("a 1280", () => {
  test.use({ viewport: { width: 1280, height: 900 } });

  test("filtrar por tema", async ({ vigilada: p }) => {
    await p.goto("/?nexos#/nexo/equipo");
    const m = p.locator("[data-maquina]");
    await m.getByRole("button", { name: /^USB \d+/ }).click();
    await expect(p).toHaveURL(/mq_tema=usb/);
    await expect(m.getByText("Abriste Firefox")).toHaveCount(0);
    await expect(m.getByText("Conectaste un pendrive (Kingston, 32 GB)").first()).toBeVisible();
  });

  test("borrar todo pide confirmar y después el sí de la isla", async ({ vigilada: p }) => {
    await p.goto("/?nexos#/nexo/equipo");
    const m = p.locator("[data-maquina]");
    await m.getByRole("button", { name: "Borrar lo anotado" }).click();
    await p.getByRole("button", { name: "Borrar todo" }).click();
    await expect(p.getByText("Listo: se borró lo anotado")).toBeVisible();
    await expect(m).toContainText("Todavía no anotó nada en este equipo");
    await expect(m.getByRole("button", { name: "Borrar lo anotado" })).toHaveCount(0);
  });

  test("nombres de archivos: se confirma en la isla y cambia lo que le llega al motor", async ({ vigilada: p }) => {
    await p.goto("/?nexos#/nexo/equipo");
    const m = p.locator("[data-maquina]");
    await expect(m.locator("[data-al-motor]")).toContainText("los nombres de los archivos");
    await m.getByRole("switch", { name: "Nombres de archivos" }).click();
    await expect(p.getByText("Nexo deja de ver los nombres de tus archivos").first()).toBeVisible();
    await expect(p.getByText("Listo: cambió lo que le llega al motor")).toBeVisible();
    await expect(m.locator("[data-al-motor]")).toContainText("solo cuántos llegaron");
  });

  test("cancelar en la isla no cambia nada", async ({ vigilada: p }) => {
    await p.goto("/?nexos&isla_espera#/nexo/equipo");
    const sw = p.locator("[data-maquina]").getByRole("switch", { name: "Nexo mira el equipo" });
    await sw.click();
    await p.getByRole("button", { name: "Cancelar" }).click();
    await expect(p.getByText("Se canceló en la isla")).toBeVisible();
    await expect(sw).toHaveAttribute("aria-checked", "true");
  });

  test("solo el coordinador la tiene, y solo con la isla", async ({ vigilada: p }) => {
    await p.goto("/?nexos#/equipo?agente=ventas");
    await expect(p.getByRole("tab", { name: "Identidad" })).toBeVisible();
    await expect(p.getByRole("tab", { name: "Este equipo" })).toHaveCount(0);
    await p.goto("/#/equipo?agente=coordinador&pestana=equipo");                       // la app de escritorio sigue igual
    await expect(p.getByRole("tab", { name: "Identidad", selected: true })).toBeVisible();
    await expect(p.getByRole("tab", { name: "Este equipo" })).toHaveCount(0);
  });

  test("sin nada anotado", async ({ vigilada: p }) => {
    await p.goto("/?nexos&maquina_vacia#/nexo/equipo");
    const m = p.locator("[data-maquina]");
    await expect(m).toContainText("Todavía no anotó nada");
    await expect(m).not.toContainText("Lo que sigue pasando");
  });
});
