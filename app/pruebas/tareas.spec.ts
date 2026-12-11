/** Tareas (fase 7): R2 con 1.000 filas; crear (ahora, repetir, una vez), parar, reanudar y reasignar. */
import { probarR2 } from "./r2";
import { expect, test } from "./vigilada";

test.use({ viewport: { width: 1280, height: 800 } });

test("Tareas cumple los 10 puntos de la regla de listados con 1.000 filas", async ({ vigilada: p }) => {
  test.setTimeout(90_000);
  await probarR2(p, { nombre: "Tareas", ruta: "#/tareas", tildes: ["revisión semanal", "REVISION SEMANAL"], chip: /^En curso/, columna: /Tarea/, lote: "Parar seleccionadas" });
});

test("crear una tarea, un recordatorio de una vez, parar, reanudar y reasignar", async ({ vigilada: p }) => {
  await p.goto("/#/tareas");
  await p.locator(".barra-pantalla").getByRole("button", { name: "Tarea" }).click();
  const caj = p.getByRole("dialog", { name: "Tarea" });
  await caj.getByLabel("Qué hay que hacer").fill("Llamar a Comercial Ejemplo por la factura");
  await caj.getByRole("button", { name: "Crear tarea" }).click();
  await expect(p.locator(".franja")).toContainText("Listo.");
  await p.getByRole("searchbox").fill("Comercial Ejemplo por la factura");
  const fila = p.locator("section.listado tbody tr").first();
  await expect(fila).toContainText("Comercial Ejemplo por la factura"); // ya llegó el resultado de la búsqueda
  await expect(fila).toContainText("En curso");
  console.log("  creada: " + (await fila.locator(".titulo-fila").innerText()) + " · En curso");
  await fila.getByRole("button", { name: /Más acciones/ }).click();
  await p.getByRole("menuitem", { name: "Parar" }).click();
  await expect(fila).toContainText("Parada");
  await fila.getByRole("button", { name: /Más acciones/ }).click();
  await p.getByRole("menuitem", { name: "Reanudar" }).click();
  await expect(fila).toContainText("En curso");
  const antes = await fila.locator("td").nth(2).innerText();
  await fila.getByRole("button", { name: /Más acciones/ }).click();
  await p.getByRole("menuitem", { name: "Reasignar" }).click();
  await expect(fila.locator("td").nth(2)).not.toHaveText(antes);
  console.log(`  Parar -> Parada; Reanudar -> En curso; Reasignar: ${antes} -> ${await fila.locator("td").nth(2).innerText()}`);
  // recordatorio de una vez
  await p.locator(".barra-pantalla").getByRole("button", { name: "Tarea" }).click();
  await caj.getByLabel("Qué hay que hacer").fill("Recordar pagar el alquiler");
  await caj.getByRole("radio", { name: "Una vez" }).click();
  await caj.getByRole("button", { name: "Crear tarea" }).click();
  await p.getByRole("searchbox").fill("pagar el alquiler");
  await expect(p.locator("section.listado tbody tr").first()).toContainText("pagar el alquiler");
  await expect(p.locator("section.listado tbody tr").first()).toContainText("Una vez");
  console.log("  recordatorio: " + (await p.locator("section.listado tbody tr").first().locator(".sub").innerText()));
});
