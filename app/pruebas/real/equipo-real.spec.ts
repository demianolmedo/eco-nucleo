/** La ventana contra el núcleo real (claude-falso): mapa con el equipo real, cambiar el tono desde la ficha y un mensaje a2a que enciende el conector. */
import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";

const P = process.env.ECO_PUERTO, R = process.env.ECO_RAIZ!, K = process.env.ECO_LLAVE_PRUEBA ?? "";
const api = (ruta: string, cuerpo?: unknown) => fetch(`http://127.0.0.1:${P}${ruta}`, { method: cuerpo ? "POST" : "GET", headers: { Authorization: `Bearer ${K}`, "Content-Type": "application/json" }, body: cuerpo ? JSON.stringify(cuerpo) : undefined }).then((r) => r.json());

test.describe.configure({ mode: "serial" });

test("mapa con el equipo real, tono desde la ficha y a2a que enciende el conector", async ({ page: p }, info) => {
  test.setTimeout(150_000);
  const errores: string[] = [];
  p.on("console", (m) => { if (m.type() === "error") errores.push(m.text()); });
  p.on("pageerror", (e) => errores.push(String(e)));
  await p.goto("/#/equipo");
  const eq = await api("/v1/equipo") as { agentes: { nombre: string; nombre_visible: string; estado: string }[] };
  await expect(p.locator(".rotulo[data-agente]")).toHaveCount(eq.agentes.length);
  console.log(`  [${info.project.name}] mapa con el equipo real: ${eq.agentes.map((a) => a.nombre_visible + "=" + a.estado).join(", ")}`);
  // tono
  await p.locator('.rotulo[data-agente="ventas"] .enlace-rotulo').click();
  const ficha = p.getByRole("dialog", { name: "Ventas" });
  await expect(ficha).toHaveAttribute("aria-hidden", "false");
  const actual = await ficha.locator('[data-tono][aria-checked="true"]').getAttribute("data-tono");
  const nuevo = actual === "directo" ? "cercano" : "directo";
  await ficha.locator(`[data-tono="${nuevo}"]`).click();
  await ficha.getByRole("button", { name: "Guardar" }).click();
  const hoja = p.getByRole("dialog", { name: "Esto va a cambiar" });
  await expect(hoja).toHaveAttribute("aria-hidden", "false");
  const t1 = Date.now();
  await hoja.getByRole("button", { name: "Aplicar cambios" }).click();
  await expect(p.locator(".franja")).toContainText("Cambios aplicados", { timeout: 90_000 });
  console.log(`  [${info.project.name}] el núcleo aprobó y aplicó el plan en ${Date.now() - t1} ms`);
  const linea = readFileSync(`${R}/agentes/ventas/identidad.md`, "utf8").split("\n").find((l) => l.includes("Tono"));
  console.log(`  [${info.project.name}] tono desde la ventana: ${actual} -> ${nuevo}; identidad.md dice: ${linea}`);
  expect(linea).toContain(nuevo);
  // Herramientas con el catálogo real: Correo, Calendario y Planillas con su estado
  await ficha.getByRole("tab", { name: "Herramientas" }).click();
  for (const n of ["Google Calendar", "Google Sheets", "Gmail", "Outlook", "Excel"]) {
    const fila = ficha.locator(".herramienta").filter({ hasText: n });
    const sw = fila.getByRole("switch", { name: n });
    await expect(sw).toBeVisible();
    const bloq = (await sw.getAttribute("aria-disabled")) === "true";
    console.log(`  [${info.project.name}] pestaña Herramientas (núcleo real): ${n}: ${bloq ? "No disponible todavía · " + (await fila.locator(".motivo").innerText()) : "se puede encender"}`);
    expect(bloq).toBe(!n.startsWith("Google"));
  }
  await p.keyboard.press("Escape");
  // a2a: un mensaje del coordinador a un agente con el que no habló hoy: la línea aparece y el paquete naranja la recorre
  const eq2 = await api("/v1/equipo") as { agentes: { nombre: string; enlaces: { a: string }[] }[] };
  const yaHablo = new Set(eq2.agentes.flatMap((a) => a.enlaces.map((e) => [a.nombre, e.a].sort().join("-"))));
  // solo los agentes iniciales del servicio de prueba tienen llave falsa; un agente creado por otra prueba no abre sesión
  const iniciales = eq2.agentes.map((a) => a.nombre).filter((n) => n !== "coordinador" && !n.startsWith("prueba-"));
  const destino = iniciales.find((n) => !yaHablo.has(["coordinador", n].sort().join("-"))) ?? iniciales[iniciales.length - 1];
  const par = ["coordinador", destino].sort().join("-");
  const habia = await p.locator(`[data-pieza="linea-${par}"]`).count();
  const t0 = Date.now();
  const envio = api("/v1/prueba/decir", { de: "coordinador", para: destino, texto: "Prueba desde la ventana" }).then(() => Date.now() - t0); // no se espera: se mide desde que sale
  await p.waitForFunction((sel) => { const el = document.querySelector(sel); return !!el && Number(getComputedStyle(el).opacity) > 0.5; }, `[data-pieza="paquete-${par}"]`, { timeout: 3000, polling: "raf" });
  const ms = Date.now() - t0;
  console.log(`  [${info.project.name}] a2a coordinador -> ${destino}: ${habia ? "la línea ya estaba" : "la línea no estaba: apareció"} y el paquete naranja empezó a viajar a los ${ms} ms (tope 3000); el POST de prueba/decir volvió a los ${await envio} ms`);
  expect(ms).toBeLessThan(3000);
  console.log(`  [${info.project.name}] errores de consola: ${errores.length}${errores.length ? " · " + errores.join(" | ") : ""}`);
  expect(errores).toEqual([]);
});
