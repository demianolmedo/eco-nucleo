/** Equipo (fase 6): crear, duplicar, pausar, quitar, deshacer y recuperar sin el asistente; dormido que despierta; más de 12. */
import { expect, test } from "./vigilada";

test.use({ viewport: { width: 1280, height: 800 } });

async function menuDe(p: import("@playwright/test").Page, visible: string, item: string) {
  await p.getByRole("button", { name: "Más acciones: " + visible }).click();
  await p.getByRole("menuitem", { name: item }).click();
}

test("crear un agente desde el mapa, duplicarlo, pausarlo, quitarlo, deshacer y recuperarlo", async ({ vigilada: p }) => {
  await p.goto("/#/equipo");
  await expect(p.locator(".rotulo[data-agente]")).toHaveCount(4);
  // crear
  await p.getByRole("button", { name: "Agente" }).click();
  const ficha = p.getByRole("dialog", { name: "Agente nuevo" });
  await expect(ficha).toHaveAttribute("aria-hidden", "false");
  await expect(p.locator(".rotulo.sitio")).toBeVisible();
  await ficha.getByLabel("Nombre", { exact: true }).fill("Cobranza");
  await p.getByRole("dialog", { name: "Cobranza" }).getByRole("button", { name: "Crear agente" }).click();
  const hoja = p.getByRole("dialog", { name: "Esto va a cambiar" });
  console.log("  crear, plan: " + (await hoja.locator(".plan-texto").innerText()).replace(/\n/g, " | "));
  await hoja.getByRole("button", { name: "Aplicar cambios" }).click();
  await expect(p.getByRole("group", { name: "Cobranza, Esperando" })).toBeVisible();
  console.log("  creado: Cobranza aparece en el mapa (Esperando)");
  // duplicar
  await menuDe(p, "Cobranza", "Duplicar");
  await expect(p.getByRole("group", { name: /^Copia de Cobranza/ })).toBeVisible();
  console.log("  duplicado: aparece \"Copia de Cobranza\"");
  // pausar (pide confirmar)
  await menuDe(p, "Cobranza", "Pausar");
  await expect(p.getByRole("alertdialog")).toContainText("¿Pausar a Cobranza?");
  await p.getByRole("alertdialog").getByRole("button", { name: "Pausar" }).click();
  await expect(p.getByRole("group", { name: "Cobranza, En pausa" })).toBeVisible();
  console.log("  pausado: Cobranza en pausa");
  // quitar y deshacer
  await menuDe(p, "Cobranza", "Quitar");
  await p.getByRole("alertdialog").getByRole("button", { name: "Quitar" }).click();
  await expect(p.getByRole("group", { name: /^Cobranza,/ })).toHaveCount(0);
  console.log("  quitado: Cobranza ya no está");
  await p.locator(".franja").getByRole("button", { name: "Deshacer" }).click();
  await expect(p.getByRole("group", { name: "Cobranza, En pausa" })).toBeVisible();
  console.log("  deshacer: Cobranza volvió");
  // quitar otra vez y recuperar desde Ajustes > Papelera
  await menuDe(p, "Cobranza", "Quitar");
  await p.getByRole("alertdialog").getByRole("button", { name: "Quitar" }).click();
  await expect(p.getByRole("group", { name: /^Cobranza,/ })).toHaveCount(0);
  await p.getByRole("link", { name: "Ajustes" }).click();
  const papelera = p.getByRole("region", { name: "Papelera" }).last();
  await expect(papelera.getByRole("row", { name: /Cobranza/ })).toBeVisible();
  await papelera.getByRole("row", { name: /Cobranza/ }).getByRole("button", { name: "Recuperar" }).click();
  await expect(papelera.getByRole("row", { name: /Cobranza/ })).toHaveCount(0);
  await p.getByRole("link", { name: "Equipo" }).click();
  await expect(p.getByRole("group", { name: /^Cobranza,/ })).toBeVisible();
  console.log("  recuperado desde Ajustes > Papelera: Cobranza vuelve al mapa. Sin abrir el asistente: " + (await p.evaluate(() => !location.hash.includes("asistente"))));
});

test("un agente dormido despierta al recibir un mensaje y el conector se enciende en menos de 3 s", async ({ vigilada: p }) => {
  await p.goto("/#/equipo");
  await expect(p.getByRole("group", { name: "Revisor, Dormido" })).toBeVisible();
  await expect(p.locator('[data-pieza="linea-coordinador-revisor"]')).toHaveCount(0);
  const t0 = Date.now();
  await p.evaluate(() => (window as unknown as { __nucleoDoble: { decir(a: string, b: string, t: string): unknown } }).__nucleoDoble.decir("coordinador", "revisor", "Revisar propuesta"));
  await expect(p.getByRole("group", { name: "Revisor, Trabajando" })).toBeVisible({ timeout: 3000 });
  await expect(p.locator('[data-pieza="linea-coordinador-revisor"]')).toHaveCount(1, { timeout: 3000 });
  const ms = Date.now() - t0;
  console.log(`  mensaje a2a coordinador -> revisor: Revisor pasó de Dormido a Trabajando y apareció la línea en ${ms} ms`);
  expect(ms).toBeLessThan(3000);
});

test("con 20 agentes el mapa dibuja 12 y \"8 más\" lleva a la Lista paginada", async ({ vigilada: p }) => {
  await p.goto("/#/equipo?agentes=20");
  await expect(p.locator(".rotulo[data-agente]")).toHaveCount(12);
  const mas = p.getByRole("button", { name: "Ver 8 agentes más en la lista" });
  await mas.focus(); await expect(mas).toBeFocused();
  await p.keyboard.press("Enter");
  await expect(p).toHaveURL(/vista=lista/);
  await expect(p.locator("[data-contador]")).toHaveText("1-20 de 20");
  console.log("  20 agentes: 12 puestos, \"8 más\" con teclado lleva a la Lista: " + (await p.locator("[data-contador]").innerText()));
});

test("E4 en la ventana: un agente nuevo nace en \"Lee y pide permiso para cambiar\" y no hay modo de acceso total", async ({ vigilada: p }) => {
  await p.goto("/#/equipo?borrador=nuevo&pestana=permisos");
  const ficha = p.getByRole("dialog", { name: "Agente nuevo" });
  await expect(ficha.getByRole("radio", { name: "Lee y pide permiso para cambiar" })).toHaveAttribute("aria-checked", "true");
  const niveles = await ficha.getByRole("radiogroup", { name: "Nivel" }).getByRole("radio").allInnerTexts();
  console.log("  niveles que ofrece la ficha: " + niveles.join(" | "));
  expect(niveles).toHaveLength(3);
});
