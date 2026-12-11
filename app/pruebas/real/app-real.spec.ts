/**
 * La ventana del .app contra el núcleo REAL que arrancó el propio .app (empaquetado/mac/abrir-prueba.sh, raíz y llavero
 * de prueba). La página se hace pasar por Tauri: __TAURI_INTERNALS__.invoke responde nucleo_conexion y nucleo_llave
 * igual que Rust, así corre el mismo camino de cliente.ts que dentro del .app (transporteTauri). Como el núcleo del .app
 * solo acepta el origen de Tauri, los pedidos a 127.0.0.1 salen desde Playwright sin Origin (como Rust) y vuelven con el
 * permiso de origen.
 *
 * Los pasos 4 y 5 (instalar Claude Code e iniciar sesión) NO se recorren: bajarían el binario oficial y abrirían una
 * cuenta real. El asistente se lleva al paso 6 por la API (un equipo sin motor).
 *
 * Necesita APP_PUERTO, APP_RAIZ y APP_LLAVE (la llave de PRUEBA del llavero de prueba; nunca se imprime).
 * Correr: npx playwright test -c playwright.real.config.ts app-real --project=webkit
 */
import { readFileSync, existsSync } from "node:fs";
import { expect, test, type Page } from "@playwright/test";

const P = Number(process.env.APP_PUERTO), R = process.env.APP_RAIZ ?? "", K = process.env.APP_LLAVE ?? "";
const SALIDA = "salida/capturas-app-real";
const api = (ruta: string, metodo = "GET", cuerpo?: unknown) => fetch(`http://127.0.0.1:${P}${ruta}`, { method: metodo, headers: { Authorization: `Bearer ${K}`, "Content-Type": "application/json" }, body: cuerpo ? JSON.stringify(cuerpo) : undefined }).then(async (r) => ({ estado: r.status, cuerpo: await r.json().catch(() => null) }));

async function comoElApp(p: Page) {
  await p.addInitScript(([puerto, llave]) => {
    (window as unknown as { __TAURI_INTERNALS__: unknown }).__TAURI_INTERNALS__ = {
      invoke: async (cmd: string) => {
        if (cmd === "nucleo_conexion") return { puerto, arrancando: false, error: null };
        if (cmd === "nucleo_llave") return llave;
        throw new Error("comando sin simular: " + cmd);
      },
      transformCallback: () => 0,
    };
  }, [P, K] as const);
  await p.route(`http://127.0.0.1:${P}/**`, async (ruta) => {
    const q = ruta.request();
    if (q.url().endsWith("/v1/eventos")) return ruta.abort();   // el flujo de eventos no es parte de este recorrido
    const cab = { ...q.headers() };
    delete cab.origin; delete cab.referer;
    const r = await ruta.fetch({ headers: cab });
    await ruta.fulfill({ response: r, headers: { ...r.headers(), "access-control-allow-origin": "*" } });
  });
}
const h1 = (p: Page) => p.locator("h1#titulo-pantalla");
const principal = (p: Page) => p.locator("[data-principal]");
const foto = (p: Page, n: string) => p.screenshot({ path: `${SALIDA}/${n}.png` });

test.describe.configure({ mode: "serial" });
test.use({ viewport: { width: 1280, height: 800 } });

test("asistente desde cero, plantilla Inmobiliaria, equipo en el mapa, ficha y Cuentas, contra el núcleo real del .app", async ({ page: p }) => {
  test.setTimeout(240_000);
  test.skip(!P || !K || !R, "faltan APP_PUERTO, APP_LLAVE o APP_RAIZ");
  const errores: string[] = [];
  p.on("pageerror", (e) => errores.push(String(e)));
  const log: string[] = [];
  await comoElApp(p);
  expect(existsSync(`${R}/config.json`), "la raíz de prueba empieza sin equipo").toBe(false);

  expect((await api("/v1/asistente", "PUT", { paso: 1 })).estado).toBe(200);   // por si una corrida anterior dejó otro paso
  await p.goto("/");
  await expect(p.locator(".asistente")).toHaveAttribute("data-paso", "1", { timeout: 20_000 });
  await foto(p, "01-paso1-bienvenida");
  log.push(`paso 1: "${await h1(p).innerText()}"`);
  await principal(p).click();
  await expect(p.locator(".asistente")).toHaveAttribute("data-paso", "2");
  await foto(p, "02-paso2-quien");
  log.push(`paso 2: "${await h1(p).innerText()}"`);
  await p.locator(".opciones-grandes [role=radio]").first().click();
  await principal(p).click();
  await expect(p.locator(".asistente")).toHaveAttribute("data-paso", "3");
  await foto(p, "03-paso3-motor");
  log.push(`paso 3: "${await h1(p).innerText()}" (no se instala nada: pasos 4 y 5 fuera de esta prueba)`);

  // al paso 6 por la API, sin motor
  const put = await api("/v1/asistente", "PUT", { paso: 6 });
  log.push(`PUT /v1/asistente {paso: 6} -> ${put.estado}`);
  expect(put.estado, JSON.stringify(put.cuerpo)).toBe(200);
  await p.reload();
  await expect(p.locator(".asistente")).toHaveAttribute("data-paso", "6", { timeout: 20_000 });
  await p.getByRole("radio", { name: "Por rubro" }).click();
  const grilla = p.getByRole("radiogroup", { name: "Elige el rubro de tu negocio" });
  await grilla.getByRole("radio", { name: /Inmobiliaria/ }).click();
  await foto(p, "04-paso6-rubro-inmobiliaria");
  log.push(`paso 6: "${await h1(p).innerText()}", rubros del núcleo real: ${await grilla.getByRole("radio").count()}`);
  await principal(p).click();
  await expect(h1(p)).toHaveText("Cuéntanos lo básico de tu negocio");
  await p.getByLabel("¿Cómo se llama tu negocio?").fill("Inmobiliaria de muestra");
  await foto(p, "05-paso6-preguntas");
  await principal(p).click();
  await expect(h1(p)).toHaveText("Tu equipo y sus primeras tareas");
  const tareas = await p.locator("[data-tarea]").count();
  await foto(p, "06-paso6-equipo-y-tareas");
  log.push(`paso 6, equipo: ${await p.locator(".fila-agente").count()} agentes y ${tareas} tareas`);
  await principal(p).click();
  await expect(p.locator(".asistente")).toHaveAttribute("data-paso", "7");
  await foto(p, "07-paso7-telegram");
  await p.getByRole("button", { name: "Ahora no" }).click();
  await expect(p.locator(".asistente")).toHaveAttribute("data-paso", "8");
  await foto(p, "08-paso8-revision");
  log.push(`paso 8: ${(await p.locator(".resumen-plan").innerText()).replace(/\s+/g, " ").slice(0, 200)}`);
  await principal(p).click();
  await expect(p.locator(".asistente")).toHaveAttribute("data-paso", "9", { timeout: 120_000 });
  await foto(p, "09-paso9-listo");
  log.push(`paso 9: "${await h1(p).innerText()}"; config.json en la raíz de prueba: ${existsSync(`${R}/config.json`)}`);

  // equipo en el mapa (núcleo real)
  await p.goto("/#/equipo");
  const eq = (await api("/v1/equipo")).cuerpo as { agentes: { nombre: string; nombre_visible: string; estado: string }[] };
  await expect(p.locator(".rotulo[data-agente]")).toHaveCount(eq.agentes.length, { timeout: 20_000 });
  await p.waitForTimeout(1500);
  await foto(p, "10-mapa-equipo");
  log.push(`mapa: ${eq.agentes.map((a) => `${a.nombre_visible} (${a.estado})`).join(", ")}`);
  const cfg = JSON.parse(readFileSync(`${R}/config.json`, "utf8")) as { agentes: Record<string, { nivel?: string; motor?: string }> | { nombre: string; nivel?: string }[] };
  log.push(`config.json: ${JSON.stringify(cfg.agentes).slice(0, 300)}`);

  // ficha
  const primero = eq.agentes[0];
  await p.locator(`.rotulo[data-agente="${primero.nombre}"] .enlace-rotulo`).click();
  const ficha = p.getByRole("dialog", { name: primero.nombre_visible });
  await expect(ficha).toHaveAttribute("aria-hidden", "false");
  await p.waitForTimeout(500);
  await foto(p, "11-ficha");
  for (const pest of ["Rol", "Permisos", "Memoria"]) {
    await ficha.getByRole("tab", { name: pest }).click();
    await p.waitForTimeout(400);
    await foto(p, `12-ficha-${pest.toLowerCase()}`);
  }
  log.push(`ficha de ${primero.nombre_visible}: Identidad, Rol, Permisos y Memoria`);
  await p.keyboard.press("Escape");

  // Cuentas
  await p.goto("/#/cuentas");
  await expect(p.locator("h1#titulo-pantalla")).toBeVisible();
  await p.waitForTimeout(1000);
  await foto(p, "13-cuentas");
  log.push(`Cuentas: "${(await p.locator("main").innerText()).replace(/\s+/g, " ").slice(0, 160)}"`);

  await p.unrouteAll({ behavior: "ignoreErrors" });   // sin pedidos en vuelo al cerrar (y sin registros con la cabecera)
  console.log("recorrido contra el núcleo real del .app:\n  " + log.join("\n  ") + `\n  errores de página: ${errores.length} ${JSON.stringify(errores)}`);
  expect(errores).toEqual([]);
});
