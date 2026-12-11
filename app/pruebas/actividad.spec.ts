/** Actividad (fase 7): R2 con 1.000 filas; "{n} nuevas" sin moverse solo; un <script> se ve como texto. */
import { probarR2 } from "./r2";
import { expect, test } from "./vigilada";

test.use({ viewport: { width: 1280, height: 800 } });

test("Actividad cumple los 10 puntos de la regla de listados con 1.000 filas", async ({ vigilada: p }) => {
  test.setTimeout(90_000);
  await probarR2(p, { nombre: "Actividad", ruta: "#/actividad", tildes: ["administración", "ADMINISTRACION"], chip: /^Mensaje/, columna: /Hora/, sinLote: "es un registro: no se cambia ni se borra desde la app" });
});

test("un <script> en Actividad se ve como texto y las nuevas no mueven la lista sola", async ({ vigilada: p }) => {
  let dialogos = 0; p.on("dialog", (d) => { dialogos++; void d.dismiss(); });
  await p.goto("/#/actividad");
  const tabla = p.locator("section.listado").first();
  await expect(tabla.locator("[data-resumen]").first()).toBeVisible();      // la lista ya cargó (si no, "primera" sale vacía)
  const primera = await tabla.locator("tbody tr").first().innerText();
  const malicioso = '<script>alert("hola")</script><img src=x onerror=alert(1)>';
  await p.evaluate((m) => (window as unknown as { __nucleoDoble: { actividad(r: string): void } }).__nucleoDoble.actividad(m), malicioso);
  await expect(p.getByRole("button", { name: "1 nuevas" })).toBeVisible();
  expect(await tabla.locator("tbody tr").first().innerText()).toBe(primera);
  console.log("  llegó 1 nueva: aparece \"1 nuevas\" y la lista no se movió");
  await p.getByRole("button", { name: "1 nuevas" }).click();
  const celda = tabla.locator("[data-resumen]").first();
  await expect(celda).toHaveText(malicioso);
  expect(await celda.locator("script, img").count()).toBe(0);
  expect(dialogos).toBe(0);
  console.log(`  la fila muestra el texto tal cual: ${await celda.innerText()} · elementos <script>/<img> creados: 0 · ventanas de alert: ${dialogos}`);
});
