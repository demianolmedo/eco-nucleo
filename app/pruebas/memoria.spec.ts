/** Memoria (fase 7): R2 con 1.000 filas; nota (editar, deshacer, olvidar y recuperar); buscar por significado caído; conversaciones al final. */
import { probarR2 } from "./r2";
import { expect, test } from "./vigilada";

test.use({ viewport: { width: 1280, height: 800 } });

test("Memoria cumple los 10 puntos de la regla de listados con 1.000 filas", async ({ vigilada: p }) => {
  test.setTimeout(90_000);
  await probarR2(p, { nombre: "Memoria", ruta: "#/memoria", tildes: ["reunión", "REUNION"], select: ["Carpeta", "proyectos"], columna: /Nota/, sinLote: "las notas se olvidan de a una, con confirmación (DISENO 4.6)" }).catch(async (e) => { throw e; });
});

test("una nota olvidada no aparece en la búsqueda y se recupera desde la papelera", async ({ vigilada: p }) => {
  await p.goto("/#/memoria");
  const tabla = p.locator("section.listado").first();
  const titulo = await tabla.locator("tbody tr").first().locator(".titulo-fila").innerText();
  await tabla.locator("tbody tr").first().locator(".titulo-fila").click();
  const caj = p.getByRole("dialog", { name: titulo });
  await expect(caj.locator(".nota-texto")).toBeVisible();
  // editar y deshacer un cambio
  await caj.getByRole("button", { name: "Editar" }).click();
  await caj.getByLabel("Texto").fill("Texto cambiado en la prueba");
  await caj.getByRole("button", { name: "Guardar" }).click();
  await expect(caj.locator(".nota-texto")).toHaveText("Texto cambiado en la prueba");
  await caj.getByRole("button", { name: "Deshacer un cambio" }).click();
  await expect(caj.locator(".nota-texto")).not.toHaveText("Texto cambiado en la prueba");
  console.log(`  "${titulo}": Editar y Deshacer un cambio funcionan`);
  await caj.getByRole("button", { name: "Olvidar" }).click();
  await p.getByRole("alertdialog").getByRole("button", { name: "Olvidar" }).click();
  await tabla.getByRole("searchbox").fill(titulo);
  await expect(tabla.getByText("No hay resultados con este filtro.")).toBeVisible();
  console.log(`  olvidada: buscar "${titulo}" -> "No hay resultados con este filtro."`);
  await p.getByRole("link", { name: "Ajustes" }).click();
  const pap = p.locator("section.listado").filter({ has: p.locator("caption", { hasText: "Notas olvidadas" }) });
  await pap.getByRole("row", { name: new RegExp(titulo) }).getByRole("button", { name: "Recuperar" }).click();
  await p.getByRole("link", { name: "Memoria" }).click();
  await p.locator("section.listado").first().getByRole("searchbox").fill(titulo);
  await expect(p.locator("section.listado").first().locator("tbody tr").first()).toContainText(titulo);
  console.log(`  recuperada desde Ajustes > Papelera > Notas olvidadas: buscar "${titulo}" la muestra otra vez`);
});

test("buscar por significado con el buscador caído responde por palabras y lo dice", async ({ vigilada: p }) => {
  await p.goto("/?ollama_caido#/memoria");
  await p.getByRole("button", { name: "Activar" }).click();
  await expect(p.getByRole("alertdialog")).toContainText("Instala un buscador local en tu equipo. Ocupa 621 MB.");
  await p.getByRole("alertdialog").getByRole("button", { name: "Instalar" }).click();
  await p.locator("section.listado").first().getByRole("searchbox").fill("precios");
  await expect(p.getByText("Ahora buscamos solo por palabras")).toBeVisible();
  const n = await p.locator("section.listado").first().locator("[data-contador]").innerText();
  console.log(`  con el buscador por significado caído: aviso "Ahora buscamos solo por palabras" y resultados por palabras: "${n}"`);
  expect(n).not.toBe("0-0 de 0");
});

test("una conversación sale marcada y después de las notas; con el interruptor apagado no aparece", async ({ vigilada: p }) => {
  await p.goto("/#/memoria?e_buscar=precios&e_por_pagina=100");
  const tabla = p.locator("section.listado").first();
  await expect(tabla.locator("[data-contador]")).toBeVisible();
  await tabla.getByRole("button", { name: "Última" }).click().catch(() => {});
  const filas = tabla.locator("tbody tr");
  await expect(filas.last()).toContainText("Conversación");
  const marcas = await filas.evaluateAll((fs) => fs.map((f) => !!f.querySelector("[data-conversacion]")));
  const primera = marcas.indexOf(true);
  expect(marcas.slice(primera).every(Boolean)).toBe(true);
  console.log(`  buscar "precios" (última página): ${marcas.filter(Boolean).length} conversaciones marcadas "Conversación", todas después de las ${primera} notas de esa página`);
  await p.getByRole("link", { name: "Ajustes" }).click();
  await p.getByRole("switch", { name: "Conversaciones en el buscador" }).click();
  await expect(p.getByRole("switch", { name: "Conversaciones en el buscador" })).toHaveAttribute("aria-checked", "false");
  await p.getByRole("link", { name: "Memoria" }).click();
  await p.locator("section.listado").first().getByRole("searchbox").fill("Conversación con");
  await expect(p.locator("section.listado").first().getByText("No hay resultados con este filtro.")).toBeVisible();
  console.log("  con el interruptor apagado: buscar \"Conversación con\" -> \"No hay resultados con este filtro.\"");
});
