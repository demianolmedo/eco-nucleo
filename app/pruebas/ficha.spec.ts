/** Ficha del agente (fase 6): 6 pestañas con teclado, guardar un cambio y aplicarlo; Memoria; Herramientas; accesibilidad. */
import { expect, test } from "./vigilada";

test.use({ viewport: { width: 1280, height: 800 } });

test("ficha: 6 pestañas con teclado, cambiar el tono, guardar, ver el plan y aplicar", async ({ vigilada: p }) => {
  await p.goto("/#/equipo");
  await p.locator('.rotulo[data-agente="ventas"] .enlace-rotulo').click();
  const ficha = p.getByRole("dialog", { name: "Ventas" });
  await expect(ficha).toHaveAttribute("aria-hidden", "false");
  const tabs = ficha.getByRole("tablist");
  await tabs.getByRole("tab", { name: "Identidad" }).focus();
  const recorrido: string[] = [];
  for (const nombre of ["Rol", "Memoria", "Herramientas", "Permisos", "Canal"]) {
    await p.keyboard.press("ArrowRight");
    await expect(tabs.getByRole("tab", { name: nombre })).toHaveAttribute("aria-selected", "true");
    await expect(tabs.getByRole("tab", { name: nombre })).toBeFocused();
    recorrido.push(nombre);
  }
  await p.keyboard.press("Home");
  await expect(tabs.getByRole("tab", { name: "Identidad" })).toHaveAttribute("aria-selected", "true");
  console.log("  pestañas con teclado (flecha derecha): Identidad -> " + recorrido.join(" -> ") + " -> Inicio: Identidad");
  await expect(p).toHaveURL(/agente=ventas/);
  // cambiar el tono
  await ficha.getByRole("radio", { name: "Directo" }).click();
  await expect(ficha.getByText("1 cambio sin guardar")).toBeVisible();
  await ficha.getByRole("button", { name: "Guardar" }).click();
  const hoja = p.getByRole("dialog", { name: "Esto va a cambiar" });
  await expect(hoja).toHaveAttribute("aria-hidden", "false");
  const plan = await hoja.locator(".plan-texto").innerText();
  console.log("  plan: " + plan.replace(/\n/g, " | "));
  expect(plan).toContain("Tono");
  await hoja.getByRole("button", { name: "Aplicar cambios" }).click();
  await expect(p.locator(".franja")).toContainText("Cambios aplicados");
  await expect(ficha.getByText("Sin cambios")).toBeVisible();
  await expect(ficha.getByRole("radio", { name: "Directo" })).toHaveAttribute("aria-checked", "true");
  console.log("  aplicado: la franja dice \"Cambios aplicados\" y el tono quedó en Directo (antes, Formal)");
  // Esc cierra
  await p.keyboard.press("Escape");
  await expect(p).not.toHaveURL(/agente=/);
});

test("Memoria: las cinco fuentes con su cantidad y, en una nota, de dónde vino", async ({ vigilada: p }) => {
  await p.goto("/#/equipo?agente=ventas&pestana=memoria");
  const ficha = p.getByRole("dialog", { name: "Ventas" });
  const filas = ficha.locator(".fila-fuente");
  await expect(filas).toHaveCount(5);
  await expect(filas.nth(4).locator(".cant")).not.toBeEmpty();
  for (const t of await filas.allInnerTexts()) console.log("  fuente: " + t.replace(/\s*\n\s*/g, " · "));
  await ficha.locator("tbody .titulo-fila").first().click();
  const vino = ficha.locator("[data-vino]");
  await expect(vino).toBeVisible();
  console.log(`  nota "${await ficha.locator(".nota-elegida h3").innerText()}": De dónde vino = ${await vino.innerText()}`);
  await ficha.locator('.fila-fuente[data-fuente="consulto"] .ver').click();
  await expect(p).toHaveURL(/m_fuente=consulto/);
});

test("Herramientas: Calendar y Sheets se encienden; Gmail, Outlook y Excel no disponibles con su motivo", async ({ vigilada: p }) => {
  await p.goto("/#/equipo?agente=ventas&pestana=herramientas");
  const ficha = p.getByRole("dialog", { name: "Ventas" });
  for (const n of ["Google Calendar", "Google Sheets", "Gmail", "Outlook", "Excel"]) {
    const fila = ficha.locator(".herramienta").filter({ hasText: n });
    const sw = fila.getByRole("switch", { name: n });
    const bloqueada = (await sw.getAttribute("aria-disabled")) === "true";
    console.log(`  ${n}: ${bloqueada ? "No disponible todavía · " + (await fila.locator(".motivo").innerText()) : "disponible, interruptor " + ((await sw.getAttribute("aria-checked")) === "true" ? "encendido" : "apagado")}`);
    if (n.startsWith("Google")) {
      expect(bloqueada).toBe(false);
      const antes = await sw.getAttribute("aria-checked");
      await sw.click();
      await expect(sw).not.toHaveAttribute("aria-checked", antes!);
    } else {
      expect(bloqueada).toBe(true);
      await expect(fila).toContainText("No disponible todavía");
      await sw.click({ force: true });
      await expect(sw).toHaveAttribute("aria-checked", "false");
    }
  }
  await expect(ficha.locator(".herramienta").filter({ hasText: "Google Calendar" })).toContainText("Va a poder leer: tus eventos");
});

test("accesibilidad: cada agente con nombre y estado; tablist; interruptores con nombre", async ({ vigilada: p }) => {
  await p.goto("/#/equipo");
  await expect(p.locator(".rotulo[data-agente]")).toHaveCount(4);
  const arbol = await p.locator(".lienzo").ariaSnapshot();
  console.log("  árbol de accesibilidad del mapa:\n" + arbol.split("\n").map((l) => "    " + l).join("\n"));
  for (const n of ["Coordinador, Trabajando", "Ventas, Esperando", "Administración, Pide permiso", "Revisor, Dormido"]) await expect(p.getByRole("group", { name: n })).toBeVisible();
  await p.goto("/#/equipo?agente=ventas&pestana=herramientas");
  await expect(p.getByRole("tablist")).toHaveCount(1);
  await expect(p.getByRole("switch", { name: "Google Sheets" })).toBeVisible();
});
