// Capturas para revisar a ojo (solo Chromium: en WebKit, page.screenshot() inyecta un <style> que la CSP bloquea).
// Uso: node scripts/capturas.mjs <carpeta-salida>   (con `vite preview` corriendo en 127.0.0.1:4173)
import { chromium } from "@playwright/test";
const salida = process.argv[2] ?? "salida/capturas";
const b = await chromium.launch();
const tomas = [
  ["01-componentes-1280-claro", 1280, "light", "#/componentes", true],
  ["02-componentes-1280-oscuro", 1280, "dark", "#/componentes", true],
  ["03-componentes-480-claro", 480, "light", "#/componentes", false],
  ["04-tabla-filtrada-1280", 1280, "light", "#/componentes?estado=pendiente&buscar=administracion&orden=agente:asc", false],
  ["05-equipo-1280-oscuro", 1280, "dark", "#/equipo", false],
  ["06-aprobaciones-480-oscuro", 480, "dark", "#/aprobaciones", false],
  ["07-asistente-1280", 1280, "light", "#/asistente", false],
];
for (const [n, w, modo, hash, completa] of tomas) {
  const p = await b.newPage({ viewport: { width: w, height: 800 }, colorScheme: modo });
  await p.goto("http://127.0.0.1:4173/" + hash);
  await p.waitForTimeout(700);
  await p.screenshot({ path: `${salida}/${n}.png`, fullPage: completa });
  await p.close();
}
// Formulario en claro y en oscuro: campos, selector, casillas, interruptor apagado y cajón con un campo.
for (const modo of ["light", "dark"]) {
  const p = await b.newPage({ viewport: { width: 1280, height: 800 }, colorScheme: modo });
  await p.goto("http://127.0.0.1:4173/#/componentes");
  await p.waitForTimeout(500);
  await p.getByRole("switch").click(); // apagado
  await p.locator("section.listado").first().locator("tbody input[type=checkbox]").nth(1).check();
  await p.getByRole("button", { name: "Abrir cajón" }).click();
  await p.waitForTimeout(400);
  await p.screenshot({ path: `${salida}/${modo === "light" ? "09-formulario-claro" : "10-formulario-oscuro"}.png` });
  await p.keyboard.press("Escape");
  await p.waitForTimeout(300);
  await p.evaluate(() => window.scrollTo(0, 0));
  await p.waitForTimeout(200);
  await p.screenshot({ path: `${salida}/${modo === "light" ? "11-controles-claro" : "12-controles-oscuro"}.png`, clip: { x: 216, y: 56, width: 1064, height: 300 } });
  await p.evaluate(() => { const h = document.getElementById("m-campos"); window.scrollTo(0, h.getBoundingClientRect().top + window.scrollY - 72); });
  await p.locator("input.entrada").nth(2).focus(); await p.locator("input.entrada").nth(2).blur(); // muestra el error del campo vacío
  await p.waitForTimeout(200);
  await p.screenshot({ path: `${salida}/${modo === "light" ? "13-campos-claro" : "14-campos-oscuro"}.png`, clip: { x: 216, y: 56, width: 1064, height: 220 } });
  await p.close();
}
await b.close();
console.log("capturas en", salida);
