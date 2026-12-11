/**
 * Conversaciones (decisión del 10-dic: "Ver todo" de la isla abre el historial completo en la app). Con `?nexos`: la lista
 * con la regla de listados, los enlaces que usa la isla (#/conversaciones, ?cv_agente= y ?id=) y la conversación abierta
 * con su historia. Sin isla (la app de escritorio) la sección no está.
 */
import { expect, test } from "./vigilada";

for (const ancho of [1280, 480]) {
  test.describe(`a ${ancho} de ancho`, () => {
    test.use({ viewport: { width: ancho, height: 900 } });

    test("el historial completo, con buscador y filtros", async ({ vigilada: p }) => {
      await p.goto("/?nexos#/conversaciones");
      await expect(p.getByText(ancho < 600 ? /^1 de 4$/ : /^1-25 de 36$/).first()).toBeVisible();
      await expect(p.getByText("armá el informe semanal de ventas").first()).toBeVisible();
      await p.getByRole("searchbox").fill("PRESUPUESTO");
      await expect(p.getByText("mandá el presupuesto a Juan Pérez").first()).toBeVisible();
      await expect(p.getByText("abrí la calculadora")).toHaveCount(0);
      await expect(p).toHaveURL(/#\/conversaciones/);
    });

    test("los enlaces de la isla: por agente y una conversación abierta", async ({ vigilada: p }) => {
      await p.goto("/?nexos#/conversaciones?cv_agente=ventas");
      await expect(p.getByText("mandá el presupuesto a Juan Pérez").first()).toBeVisible();
      await expect(p.getByText("armá el informe semanal de ventas")).toHaveCount(0);
      await p.goto("/?nexos#/conversaciones?id=ventas-98");
      const cajon = p.getByRole("dialog", { name: "Conversación con Ventas" });
      await expect(cajon).toContainText("mandá el presupuesto a Juan Pérez");
      await expect(cajon).toContainText("Enviado por correo a Juan");
      await expect(cajon).toContainText("Cómo siguió");                         // pidió permiso y después se respondió
      await expect(cajon).toContainText("Pidió permiso");
      await p.keyboard.press("Escape");
      await expect(p).not.toHaveURL(/id=/);
    });

    test("#/conversaciones/<id> abre el detalle en el cajón, sobre la lista, y volver deja la lista con sus filtros", async ({ vigilada: p }) => {
      await p.goto("/?nexos#/conversaciones/ventas-98?cv_agente=ventas");
      const cajon = p.getByRole("dialog", { name: "Conversación con Ventas" });
      await expect(cajon).toContainText("mandá el presupuesto a Juan Pérez");
      await p.keyboard.press("Escape");
      await expect(cajon).toHaveCount(0);
      await expect(p).toHaveURL(/#\/conversaciones\?cv_agente=ventas$/);
      await expect(p.getByText("mandá el presupuesto a Juan Pérez").first()).toBeVisible();
      await expect(p.getByText("armá el informe semanal de ventas")).toHaveCount(0);
    });

    test("lo que falló o quedó esperando también está", async ({ vigilada: p }) => {
      test.skip(ancho < 600, "en angosto los filtros van en la hoja inferior");
      await p.goto("/?nexos#/conversaciones");
      await p.getByRole("button", { name: /^Falló \d+/ }).click();
      await expect(p).toHaveURL(/cv_estado=fallo/);
      await p.getByRole("button", { name: "abrí la calculadora" }).first().click();
      await expect(p.getByRole("dialog", { name: "Conversación con Coordinador" })).toContainText("La calculadora no está instalada.");
    });

    test("la app de escritorio no cambia: no hay sección Conversaciones", async ({ vigilada: p }) => {
      await p.goto("/#/equipo");
      await expect(p.getByRole("link", { name: "Equipo" })).toBeVisible();
      await expect(p.getByRole("link", { name: "Conversaciones" })).toHaveCount(0);
    });
  });
}

test.describe("el atajo de la isla a la ficha de Nexo", () => {
  test.use({ viewport: { width: 1280, height: 900 } });
  test("#/nexo/<pestaña> abre la ficha del coordinador, sea cual sea su nombre", async ({ vigilada: p }) => {
    await p.goto("/?nexos#/nexo/memoria");
    await expect(p).toHaveURL(/agente=coordinador/);
    await expect(p.getByRole("tab", { name: "Memoria", selected: true })).toBeVisible();
  });
});
