/** Aprobaciones (fase 7): R2 con 1.000 filas; Una vez, Siempre (con confirmación) y No; lo irreversible sin "Siempre"; misma decisión por Telegram y por la app; propuestas. */
import { probarR2 } from "./r2";
import { expect, test } from "./vigilada";

test.use({ viewport: { width: 1280, height: 800 } });

test("Aprobaciones cumple los 10 puntos de la regla de listados con 1.000 filas", async ({ vigilada: p }) => {
  test.setTimeout(90_000);
  await probarR2(p, { nombre: "Aprobaciones", ruta: "#/aprobaciones", tildes: ["administración", "ADMINISTRACION"], chip: /^Pendientes/, columna: /Pedido/, lote: "Rechazar seleccionados" });
});

test("Una vez, Siempre con confirmación, No; lo irreversible no ofrece Siempre", async ({ vigilada: p }) => {
  await p.goto("/#/aprobaciones?estado=pendiente");
  const filas = p.locator("section.listado tbody tr");
  await expect(filas.first()).toBeVisible();
  // un permiso que se puede deshacer y uno irreversible
  const irreversible = filas.filter({ hasText: "No se puede deshacer" }).first();
  await expect(irreversible.getByRole("button", { name: "Siempre" })).toHaveCount(0);
  console.log("  irreversible " + (await irreversible.locator(".mono").innerText()) + ": botones = " + (await irreversible.getByRole("button").allInnerTexts()).filter((x) => x !== "Ver detalle").join(" | "));
  const comun = filas.filter({ has: p.getByRole("button", { name: "Siempre" }) }).first();
  if (await comun.count()) {
    const id = await comun.locator(".mono").innerText();
    await comun.getByRole("button", { name: "Siempre" }).click();
    await expect(p.getByRole("alertdialog")).toContainText("podrá hacerlo sin preguntar");
    await p.getByRole("alertdialog").getByRole("button", { name: "Permitir siempre" }).click();
    await expect(p.locator(".franja")).toContainText("podrá hacerlo sin preguntar");
    console.log(`  ${id}: Siempre pidió confirmar y quedó aprobado`);
  }
  const uno = await filas.filter({ has: p.getByRole("button", { name: "Una vez" }) }).first().locator(".mono").innerText();
  await filas.filter({ hasText: uno }).getByRole("button", { name: "Una vez" }).click();
  await expect(p.locator(".franja")).toContainText("Listo.");
  await expect(filas.filter({ hasText: uno })).toHaveCount(0); // el filtro "Pendientes" ya no lo muestra
  const otro = await filas.filter({ has: p.getByRole("button", { name: "Una vez" }) }).first().locator(".mono").innerText();
  await filas.filter({ hasText: otro }).getByRole("button", { name: "No", exact: true }).click();
  await p.goto("/#/aprobaciones?estado=rechazada&buscar=" + otro);
  await expect(p.locator("section.listado tbody tr").first()).toContainText("Rechazada");
  console.log(`  ${uno}: Una vez -> aprobado; ${otro}: No -> Rechazada`);
});

test("la misma decisión por Telegram y por la app se aplica una sola vez", async ({ vigilada: p }) => {
  await p.goto("/#/aprobaciones?estado=pendiente");
  const fila = p.locator("section.listado tbody tr").filter({ has: p.getByRole("button", { name: "Una vez" }) }).first();
  const id = await fila.locator(".mono").innerText();
  const r = await p.evaluate((id) => (window as unknown as { __nucleoDoble: { telegram(i: string, d: string): Promise<unknown> } }).__nucleoDoble.telegram(id, "una-vez"), id);
  console.log(`  ${id} por Telegram: ${JSON.stringify(r)}`);
  await fila.getByRole("button", { name: "Una vez" }).click();
  await expect(p.locator(".franja")).toContainText("Ya estaba resuelto por Telegram.");
  console.log(`  ${id} por la app después: "${await p.locator(".franja").innerText()}" (no se aplica dos veces)`);
});

test("propuesta de agente: Revisar abre la ficha en borrador y Crear agente lo crea; propuesta de habilidad muestra su texto", async ({ vigilada: p }) => {
  await p.goto("/#/equipo");
  await expect(p.locator(".rotulo[data-agente]")).toHaveCount(4);
  await expect(p.locator('.rotulo[data-agente="cobranza"]')).toHaveCount(0);
  console.log("  antes de aprobar: Cobranza no existe en el mapa");
  await p.getByRole("link", { name: "Aprobaciones" }).click();
  await p.locator("section.listado tbody tr").filter({ hasText: "P-999" }).getByRole("button", { name: "Revisar" }).click();
  const det = p.getByRole("dialog", { name: /P-999/ });
  await expect(det.locator("pre").first()).toContainText("name: armar-propuesta");
  console.log("  propuesta de habilidad P-999: se lee su texto completo antes de aprobar (\"name: armar-propuesta ...\")");
  await det.getByRole("button", { name: "Aprobar" }).click();
  await expect(p.locator(".franja")).toContainText("Cambios aplicados");
  await p.locator("section.listado tbody tr").filter({ hasText: "P-1000" }).getByRole("button", { name: "Revisar" }).click();
  await expect(p).toHaveURL(/borrador=propuesta-P-1000/);
  const ficha = p.getByRole("dialog", { name: "Cobranza" });
  await expect(ficha.getByLabel("Nombre", { exact: true })).toHaveValue("Cobranza");
  await ficha.getByRole("button", { name: "Crear agente" }).click();
  await p.getByRole("dialog", { name: "Esto va a cambiar" }).getByRole("button", { name: "Aplicar cambios" }).click();
  await expect(p.getByRole("group", { name: /^Cobranza,/ })).toBeVisible();
  console.log("  propuesta de agente P-1000: Revisar -> ficha en borrador con todo completo -> Crear agente -> Cobranza aparece en el mapa");
});
