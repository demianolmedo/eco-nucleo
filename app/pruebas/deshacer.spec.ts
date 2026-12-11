/**
 * Fase 11b: "Deshacer todo" en la ventana. En el aviso de éxito del paso 9 (vale unos minutos) y en Ajustes > Historial de
 * cambios. Si la configuración cambió después de aplicar el plan, el núcleo responde 409 con la lista y se pregunta.
 */
import { expect, test } from "./vigilada";

for (const ancho of [1280, 480]) {
  test.describe(`a ${ancho} de ancho`, () => {
    test.use({ viewport: { width: ancho, height: 800 } });

    test("paso 9: Deshacer vuelve al asistente; con cambios posteriores pregunta antes", async ({ vigilada: p }) => {
      for (const conflicto of [false, true]) {
        await p.goto(`/?asistente&motor_instalado${conflicto ? "&deshacer_conflicto" : ""}#/asistente`);
        await p.evaluate(() => localStorage.setItem("doble-asistente", JSON.stringify({ paso: 9, hecho: true })));
        await p.reload();
        await expect(p.getByText("Tu equipo trabaja mientras esta computadora esté encendida.")).toBeVisible();
        await p.getByRole("button", { name: "Deshacer" }).click();
        if (conflicto) {
          await expect(p.getByText("Se perderán estos cambios: agente ventas: cambió funcion. ¿Deshacer igual?")).toBeVisible();
          await p.getByRole("button", { name: "Deshacer" }).last().click();
        }
        await expect(p.locator(".asistente")).toHaveAttribute("data-paso", "8");
        console.log("[" + ancho + "] paso 9 -> Deshacer" + (conflicto ? " (con cambios: preguntó ¿Deshacer igual?)" : "") + " -> paso 8");
      }
    });
  });
}

test("Ajustes > Historial de cambios: listado paginado y Deshacer", async ({ vigilada: p }) => {
  await p.setViewportSize({ width: 1280, height: 900 });
  await p.goto("/?deshacer_conflicto#/ajustes");
  const sec = p.locator("section", { has: p.getByRole("heading", { name: "Historial de cambios" }) });
  await expect(sec.locator("[data-contador]")).toHaveText(/^1-25 de [\d.]+$/);
  await sec.getByRole("button", { name: "Deshacer" }).first().click();
  await expect(p.getByText(/Se perderán estos cambios: .*¿Deshacer igual\?/)).toBeVisible();
  await p.getByRole("button", { name: "Cancelar" }).click();
  console.log(`Ajustes: Historial de cambios "${await sec.locator("[data-contador]").innerText()}"; Deshacer con cambios -> pregunta; Cancelar no deshace`);
});
