/**
 * Asistente de instalación (fase 5) con el núcleo de mentira, a 1280 y a 480 de ancho: los 9 pasos, la red caída con
 * reintento, la firma inválida rechazada, la llave del bot inválida y sin mensaje, retomar en el paso 6 y los textos de
 * cada paso contra la tabla de DISENO 4.1 (leída del vault, solo lectura).
 */
import { existsSync, readFileSync } from "node:fs";
import { expect, test } from "./vigilada";
import type { Page } from "@playwright/test";

// DISENO.md vive fuera del repo (el documento de diseño de la app): su ruta va en ECO_DISENO; sin ella, esta comparación se saltea.
const DISENO = process.env.ECO_DISENO ?? "";
// llave con forma de llave de bot, armada por partes para que no parezca un secreto (es falsa)
const LLAVE = ["7000", "00001"].join("") + ":" + ["AAprueba", "falsa", "del", "asistente", "0000000"].join("-");

const h1 = (p: Page) => p.locator("h1#titulo-pantalla");
const principal = (p: Page) => p.locator("[data-principal]");
const recorrido: string[] = [];

async function textos(p: Page) {
  const botones = await p.locator(".asistente-abajo .boton, .asistente-centro .opcion-grande b").allInnerTexts();
  return { titular: await h1(p).innerText(), apoyo: await p.locator(".asistente-centro header p").innerText(), botones: botones.map((b) => b.trim()).filter(Boolean) };
}

for (const ancho of [1280, 480]) {
  test.describe(`a ${ancho} de ancho`, () => {
    test.use({ viewport: { width: ancho, height: 800 } });

    test("recorre los 9 pasos de punta a punta", async ({ vigilada: p }) => {
      const pasos: string[] = [];
      const vi = async (n: number) => { await expect(p.locator(".asistente")).toHaveAttribute("data-paso", String(n)); pasos.push(`${n}. ${await h1(p).innerText()}`); };
      await p.goto("/?asistente#/asistente");
      await vi(1);
      if (ancho === 480) await expect(p.locator(".avance-texto")).toHaveText("Paso 1 de 9");
      await principal(p).click();
      await vi(2);
      await expect(p.getByRole("radio", { name: "Solo yo" })).toHaveAttribute("aria-checked", "true");
      await principal(p).click();
      await vi(3);
      await expect(p.getByRole("radio", { name: /Claude Code/ })).toContainText("Sin instalar");
      await expect(p.getByRole("radio", { name: /Codex/ })).toBeDisabled();
      await expect(p.getByRole("radio", { name: /Codex/ })).toContainText("Pronto");
      await p.getByRole("button", { name: "Qué permite cada proveedor" }).click();
      await expect(p.getByRole("table", { name: "Qué permite cada proveedor" })).toBeVisible();
      await principal(p).click();
      await vi(4);
      await expect(p.locator('[data-renglon="3"]')).toHaveClass(/hecho/);
      await vi(5);
      await expect(p.getByText("Un equipo que trabaja todo el día puede pasar el uso normal de tu plan. Tu proveedor decide.")).toBeVisible();
      await p.getByRole("button", { name: "Entendido" }).click();
      await expect(p.getByText("Un equipo que trabaja todo el día")).toHaveCount(0);
      await expect(p.getByLabel("Pega aquí el código")).toBeVisible(); // el cuadro del código va siempre (S5)
      await expect(p.getByRole("textbox", { name: /contraseña|usuario/i })).toHaveCount(0); // nunca un formulario propio
      await principal(p).click(); // Abrir navegador
      await expect(p.getByText("Te esperamos. Vuelve cuando termines.")).toBeVisible();
      await vi(6);
      await p.getByRole("radio", { name: "Equipo chico" }).click();
      await expect(p.locator("[data-campo-nombre]")).toHaveCount(3);
      await p.getByRole("button", { name: "Agregar agente" }).click();
      await p.locator("[data-campo-nombre]").last().fill("Soporte");
      await p.getByRole("button", { name: "Agregar agente" }).click();
      await p.locator("[data-campo-nombre]").last().fill("Compras");
      await expect(p.getByText("Más agentes trabajando gastan más de tu plan.")).toBeVisible();
      await p.getByRole("button", { name: "Quitar Compras" }).click();
      await p.getByRole("button", { name: "Quitar Soporte" }).click();
      await expect(p.getByText("Más agentes trabajando gastan más de tu plan.")).toHaveCount(0);
      await principal(p).click();
      await vi(7);
      await expect(principal(p)).toBeDisabled();
      const coord = p.locator('[data-bot="coordinador"]');
      await coord.getByLabel("Pega aquí la llave del bot").fill(LLAVE);
      await expect(coord.getByText("Te encontramos: Ana Prueba. ¿Eres tú?")).toBeVisible();
      await expect(coord.getByLabel("Pega aquí la llave del bot")).toHaveValue(""); // la llave no queda en la ventana
      await coord.getByRole("button", { name: "Sí, soy yo" }).click();
      await expect(coord.getByText("Conectado")).toBeVisible();
      await principal(p).click(); // Conectar
      await vi(8);
      await expect(p.locator(".resumen-plan")).toContainText("3 agentes");
      await expect(p.locator(".resumen-plan")).toContainText("1 bot de Telegram");
      await expect(p.locator(".resumen-plan")).toContainText("Se abre solo al encender");
      await p.getByRole("button", { name: "Ver detalle" }).click();
      await expect(p.locator("#plan-detalle")).toContainText("agentes/coordinador/");
      await expect(p.locator("#plan-detalle")).toContainText("solo el identificador 700000001");
      await principal(p).click(); // Instalar equipo
      await vi(9);
      await expect(p.getByText("Tu equipo trabaja mientras esta computadora esté encendida.")).toBeVisible();
      await principal(p).click(); // Ver mi equipo
      await expect(p).toHaveURL(/#\/equipo/);
      console.log(`[${ancho}] pasos recorridos: ${pasos.join(" | ")}`);
      recorrido.push(...pasos);
    });

    test("sin internet al instalar: error con Reintentar y después sigue", async ({ vigilada: p }) => {
      await p.goto("/?asistente&falla_red#/asistente");
      for (let i = 0; i < 3; i++) await principal(p).click();
      await expect(p.getByRole("alert")).toContainText("No hay conexión. Revisa tu red.");
      await expect(p.locator(".renglones li.hecho")).toHaveCount(0); // nada a medias
      await p.getByRole("button", { name: "Reintentar" }).click();
      await expect(p.locator(".asistente")).toHaveAttribute("data-paso", "5");
      console.log(`[${ancho}] red caída: "No hay conexión. Revisa tu red." + Reintentar -> instalado y paso 5`);
    });

    test("firma inválida: el binario se rechaza y el asistente no sigue", async ({ vigilada: p }) => {
      await p.goto("/?asistente&firma_mala#/asistente");
      for (let i = 0; i < 3; i++) await principal(p).click();
      await expect(p.getByRole("alert")).toContainText("El instalador no pasó la verificación. No lo usamos.");
      await p.waitForTimeout(1200);
      await expect(p.locator(".asistente")).toHaveAttribute("data-paso", "4");
      await expect(p.locator('[data-renglon="3"]')).not.toHaveClass(/hecho/);
      console.log(`[${ancho}] firma inválida: "El instalador no pasó la verificación. No lo usamos." y sigue en el paso 4`);
    });

    test("Telegram: llave inválida y todavía sin mensaje", async ({ vigilada: p }) => {
      await p.goto("/?asistente&motor_instalado&sin_mensaje#/asistente");
      await p.evaluate(() => localStorage.clear());
      for (let i = 0; i < 3; i++) await principal(p).click();
      await expect(p.locator(".asistente")).toHaveAttribute("data-paso", "4");
      await expect(p.locator(".asistente")).toHaveAttribute("data-paso", "5");
      await principal(p).click();
      await expect(p.locator(".asistente")).toHaveAttribute("data-paso", "6");
      await principal(p).click();
      const bot = p.locator(".bot-agente").first();
      await bot.getByLabel("Pega aquí la llave del bot").fill("esto-no-es-una-llave");
      await expect(bot.getByRole("alert")).toHaveText("La llave del bot no es válida. Cópiala otra vez.");
      await bot.getByLabel("Pega aquí la llave del bot").fill(LLAVE);
      await expect(bot.getByText("Todavía no nos llega tu mensaje.")).toBeVisible();
      await expect(bot.getByRole("button", { name: "Volver a buscar" })).toBeVisible();
      await expect(p.getByRole("button", { name: "Ahora no" })).toBeVisible();
      console.log(`[${ancho}] llave inválida: "La llave del bot no es válida. Cópiala otra vez."; sin mensaje: "Todavía no nos llega tu mensaje." + Volver a buscar`);
    });

    test("cerrar en el paso 6 y reabrir retoma en el paso 6", async ({ vigilada: p, context }) => {
      await p.goto("/?asistente&motor_instalado#/asistente");
      await principal(p).click();
      await p.getByRole("radio", { name: "También mi equipo" }).click();
      await expect(p.getByText("Para varias personas, cada proveedor pide clave o plan de empresa.")).toBeVisible();
      await principal(p).click();
      await principal(p).click();
      await expect(p.locator(".asistente")).toHaveAttribute("data-paso", "5");
      await expect(principal(p)).toHaveText("Usar una clave"); // con "También mi equipo", la clave primero
      await expect(p.getByText("Un equipo que trabaja todo el día")).toHaveCount(0); // el aviso de cuenta es solo en modo personal
      await principal(p).click();
      await p.getByLabel("Pega tu clave").fill("clave-de-prueba-falsa-123456");
      await p.getByRole("button", { name: "Guardar clave" }).click();
      await expect(p.locator(".asistente")).toHaveAttribute("data-paso", "6");
      const antes = await h1(p).innerText();
      await p.close();
      const otra = await context.newPage();
      await otra.goto("/?asistente#/equipo"); // reabrir la app: arranca en el equipo y el asistente sin terminar la lleva al paso guardado
      await expect(otra.locator(".asistente")).toHaveAttribute("data-paso", "6");
      await expect(otra.getByText("Seguimos donde quedaste.")).toBeVisible();
      console.log(`[${ancho}] cerrar en el paso 6 ("${antes}") y reabrir: paso ${await otra.locator(".asistente").getAttribute("data-paso")} "${await otra.locator("h1").innerText()}" + "Seguimos donde quedaste."`);
      await otra.close();
    });
  });
}

test("titulares, apoyos y botones de cada paso contra DISENO 4.1", async ({ vigilada: p }) => {
  test.skip(test.info().project.name !== "chromium", "la tabla se compara una vez");
  test.skip(!DISENO || !existsSync(DISENO), "sin ECO_DISENO: la tabla de DISENO 4.1 no está en este repo");
  const md = readFileSync(DISENO, "utf8");
  const filas = md.split("\n").filter((l) => /^\| [1-9] \|/.test(l)).slice(0, 9).map((l) => l.split("|").slice(1, -1).map((c) => c.trim()));
  expect(filas).toHaveLength(9);
  await p.setViewportSize({ width: 1280, height: 800 });
  await p.goto("/?asistente&motor_instalado#/asistente");
  const vistos: Awaited<ReturnType<typeof textos>>[] = [];
  const llegar = async (n: number) => { await expect(p.locator(".asistente")).toHaveAttribute("data-paso", String(n)); vistos.push(await textos(p)); };
  await llegar(1); await principal(p).click();
  await llegar(2); await principal(p).click();
  await llegar(3); await principal(p).click();
  await expect(p.locator(".asistente")).toHaveAttribute("data-paso", "4"); vistos.push(await textos(p));
  await llegar(5); await p.getByRole("button", { name: "Entendido" }).click(); await principal(p).click();
  await llegar(6); await principal(p).click();
  await llegar(7); await p.getByRole("button", { name: "Ahora no" }).click();
  await llegar(8); await expect(principal(p)).toBeEnabled(); await principal(p).click();
  await llegar(9);
  let diferencias = 0;
  for (let i = 0; i < 9; i++) {
    const [n, , titular, apoyo, accion] = filas[i];
    const v = vistos[i];
    const acciones = accion === "(avance)" ? [] : accion.split(" / ");
    const faltan = acciones.filter((a) => !v.botones.includes(a));
    const ok = v.titular === titular && v.apoyo === apoyo && faltan.length === 0;
    if (!ok) diferencias++;
    console.log(`DISENO 4.1 | ${n} | titular ${v.titular === titular ? "igual" : `DISTINTO ("${v.titular}")`} | apoyo ${v.apoyo === apoyo ? "igual" : `DISTINTO ("${v.apoyo}")`} | acción "${accion}" -> ${acciones.length ? (faltan.length ? `FALTA ${faltan.join(", ")}` : "presente") : "sin botón principal (avance)"} | botones vistos: ${v.botones.join(" · ") || "ninguno"}`);
  }
  console.log(`DISENO 4.1: ${diferencias} diferencias en 9 pasos`);
  expect(diferencias).toBe(0);
});

test("la memoria de la máquina recomienda cuántos agentes trabajan a la vez (8, 16 y 32 GB)", async ({ vigilada: p }) => {
  const vistos: string[] = [];
  for (const [gb, m] of [[8, 2], [16, 4], [32, 8]] as const) {
    await p.goto(`/?asistente&motor_instalado&memoria=${gb}#/asistente`);
    await p.evaluate(() => localStorage.setItem("doble-asistente", JSON.stringify({ paso: 6 })));
    await p.reload();
    await expect(p.locator(".asistente")).toHaveAttribute("data-paso", "6");
    const linea = p.locator("[data-memoria]");
    await expect(linea).toHaveText(`Tu computadora tiene ${gb} GB: recomendamos ${m} agentes trabajando a la vez. Los demás esperan su turno.`);
    await expect(p.getByLabel("Agentes trabajando a la vez")).toHaveValue(String(m));
    vistos.push(`${gb} GB -> "${await linea.innerText()}"`);
  }
  await p.getByLabel("Agentes trabajando a la vez").selectOption("3");
  await p.reload();
  await expect(p.getByLabel("Agentes trabajando a la vez")).toHaveValue("3");
  console.log(`memoria: ${vistos.join(" | ")}; el selector cambiado a 3 se conserva al recargar`);
});

test("la página Qué permite cada proveedor", async ({ vigilada: p }) => {
  await p.goto("/#/proveedores");
  const t = p.getByRole("table", { name: "Qué permite cada proveedor" });
  await expect(t.getByRole("row")).toHaveCount(4);
  await expect(t.getByRole("row", { name: /Trabajo automático todo el día/ })).toContainText("Consulta a tu proveedor");
  await expect(p.getByRole("link", { name: "Anthropic" })).toHaveAttribute("href", "https://code.claude.com/docs/en/legal-and-compliance");
});
