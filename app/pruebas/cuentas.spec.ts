/**
 * Fase 8b: Cuentas y modelos (DISENO 4.10) con el núcleo de mentira, a 1280 y a 480 de ancho, en WebKit y Chromium.
 * Medidores (semana y ventana corta; "sin dato", nunca 0 %), avisos del 80 y del 90 %, franja sin cupo, error de lectura,
 * sesión vencida, vacío, "+ Cuenta" en 3 pasos (la clave no vuelve), aviso de condiciones, menú (Renombrar, Hacer
 * principal, Quitar), "Ver todos" a Actividad filtrada y, en la ficha, la pestaña Rol con el otro motor y el modelo local.
 */
import { expect, test } from "./vigilada";

const CLAVE = ["sk", "ant", "prueba", "falsa", "de", "la", "ventana", "000000"].join("-");

for (const ancho of [1280, 480]) {
  test.describe(`a ${ancho} de ancho`, () => {
    test.use({ viewport: { width: ancho, height: 900 } });

    test("tarjetas con medidores, avisos y últimos cambios", async ({ vigilada: p }) => {
      await p.goto("/#/cuentas");
      const plan = p.locator('[data-cuenta="mi-plan"]');
      await expect(plan.getByRole("meter", { name: "Ventana corta" })).toHaveAttribute("aria-valuenow", "68");
      await expect(plan.getByRole("meter", { name: "Semana" })).toContainText("41 %");
      await expect(plan.getByText(/se renueva/).first()).toBeVisible();
      const b = p.locator('[data-cuenta="plan-b"]');
      await expect(b.getByRole("meter", { name: "Semana" })).toHaveClass(/aviso/);
      await expect(b.getByRole("meter", { name: "Ventana corta" })).toHaveCount(0);   // esa cuenta no informa la ventana corta
      await expect(p.getByText("Plan B va en 84 %")).toBeVisible();
      await expect(p.locator('[data-cuenta="clave-api"]')).toContainText("USD 12 de 60 (estimado)");
      await expect(p.locator('[data-cuenta="mi-chatgpt"]')).toContainText("Sin medidor. Te avisamos si llega al límite.");
      await expect(p.locator('[data-cuenta="mi-chatgpt"]')).toContainText("La usan: Administración");
      await expect(p.locator(".cuenta.pronto").filter({ hasText: "Modelo local" })).toContainText("Pronto");   // NexOS 10g: también Antigravity
      // "Cambio automático": apagarlo es automatico: false (no umbral 100); el umbral queda inhabilitado
      const sw = p.getByRole("switch", { name: "Cambio automático" });
      await sw.click();
      await expect(sw).toHaveAttribute("aria-checked", "false");
      await expect(p.locator(".umbral select")).toBeDisabled();
      await sw.click();
      await expect(sw).toHaveAttribute("aria-checked", "true");
      await p.locator(".umbral select").selectOption("80");
      await expect(p.locator(".umbral select")).toHaveValue("80");
      await expect(p.locator(".renglones-cambio li")).toHaveCount(4);
      const filas = await p.locator(".renglones-cambio li").allInnerTexts();
      await p.getByRole("button", { name: "Ver todos" }).click();
      await expect(p).toHaveURL(/#\/actividad\?tipo=cambio-cuenta/);
      if (ancho === 480) await expect(p.locator("ul.tabla-tarjetas > li")).toHaveCount(4);   // ventana chica: tarjetas y filtros en la hoja
      else {
        await expect(p.getByRole("button", { name: /Cambio de cuenta/ })).toHaveAttribute("aria-pressed", "true");
        await expect(p.locator("[data-contador]")).toHaveText(/de 4$/);
      }
      console.log(`[${ancho}] cuentas: Mi plan 68 % (ventana corta) y 41 % (semana); Plan B 84 % en ámbar sin ventana corta; aviso "Plan B va en 84 %"; clave "USD 12 de 60 (estimado)"; ChatGPT "Sin medidor"; últimos cambios ${JSON.stringify(filas.map((f) => f.replace(/\s+/g, " ")))}; Ver todos -> Actividad "Cambio de cuenta" (4)`);
    });

    test("estados: sin cupo, error de lectura, sesión vencida y vacío", async ({ vigilada: p }) => {
      await p.goto("/?cuentas_limite#/cuentas");
      await expect(p.getByRole("alert").first()).toContainText(/Ninguna cuenta tiene cupo\. Tu equipo vuelve a las/);
      await expect(p.locator('[data-cuenta="mi-chatgpt"]')).toContainText("Límite alcanzado");
      await p.goto("/?cupo_error&sesion_vencida#/cuentas");
      await expect(p.locator('[data-cuenta="mi-plan"]').getByRole("alert")).toContainText("No pudimos leer el cupo");
      await expect(p.locator('[data-cuenta="mi-plan"]').getByRole("button", { name: "Reintentar" })).toBeVisible();
      await expect(p.locator('[data-cuenta="plan-b"]')).toContainText("Hay que iniciar sesión otra vez");
      await expect(p.locator('[data-cuenta="clave-api"]')).toContainText("USD 12 de 60");   // el resto sigue
      await p.goto("/?sin_cuentas#/cuentas");
      await expect(p.getByRole("heading", { name: "Todavía no hay cuentas" })).toBeVisible();
      await expect(p.getByRole("button", { name: "Agregar la primera" })).toBeVisible();
    });

    test("+ Cuenta en 3 pasos con clave al llavero, y el aviso de condiciones", async ({ vigilada: p }) => {
      await p.goto("/#/cuentas");
      await p.locator(".barra-pantalla").getByRole("button", { name: "Cuenta" }).click();
      const cajon = p.getByRole("dialog", { name: "Agregar cuenta" });
      await expect(cajon.getByRole("radio", { name: /Modelo local/ })).toBeDisabled();
      // segunda suscripción de Claude: aviso de condiciones una sola vez
      await cajon.getByRole("radio", { name: "Plan de Claude" }).click();
      await expect(cajon.getByText(/Usas tus propias cuentas, con las condiciones de cada proveedor/)).toBeVisible();
      await expect(cajon.getByRole("button", { name: "Continuar" })).toBeDisabled();
      await cajon.getByRole("button", { name: "Entendido" }).click();
      // con clave
      await cajon.getByRole("radio", { name: "Clave de Anthropic" }).click();
      await cajon.getByRole("button", { name: "Continuar" }).click();
      await expect(cajon.getByText("La guardamos en el llavero de tu equipo.")).toBeVisible();
      await cajon.getByLabel("Pega tu clave").fill(CLAVE);
      await expect(cajon.getByLabel("Pega tu clave")).toHaveAttribute("type", "password");
      await cajon.getByRole("button", { name: "Continuar" }).click();
      await cajon.getByLabel("Ponle un nombre").fill("Clave de respaldo");
      await cajon.getByRole("button", { name: "Agregar cuenta" }).click();
      await expect(p.locator('[data-cuenta="clave-de-respaldo"]')).toContainText("Clave de respaldo");
      const html = await p.content();
      expect(html.includes(CLAVE)).toBe(false);   // la clave no queda en ninguna parte de la ventana
      console.log(`[${ancho}] alta: tipo -> clave -> nombre; cuenta "Clave de respaldo" sumada; la clave en la página: ${html.includes(CLAVE)}`);
    });

    test("menú: Renombrar, Hacer principal y Quitar con confirmación", async ({ vigilada: p }) => {
      await p.goto("/#/cuentas");
      const abrir = async (id: string) => p.locator(`[data-cuenta="${id}"]`).getByRole("button", { name: /Más acciones/ }).click();
      await abrir("plan-b");
      await expect(p.getByRole("menuitem")).toHaveText(["Renombrar", "Hacer principal", "Iniciar sesión", "Quitar"]);
      await p.getByRole("menuitem", { name: "Hacer principal" }).click();
      await expect(p.locator('[data-cuenta="plan-b"]')).toContainText("Principal");
      await expect(p.locator('[data-cuenta="mi-plan"]')).toContainText("Respaldo");
      await abrir("mi-chatgpt");
      await p.getByRole("menuitem", { name: "Renombrar" }).click();
      await p.getByLabel("Ponle un nombre").fill("ChatGPT del local");
      await p.getByRole("button", { name: "Guardar" }).click();
      await expect(p.locator('[data-cuenta="mi-chatgpt"]')).toContainText("ChatGPT del local");
      await abrir("clave-api");
      await p.getByRole("menuitem", { name: "Quitar" }).click();
      await expect(p.getByText("¿Quitar Clave de la empresa? Los agentes que la usan pasan a su respaldo.")).toBeVisible();
      await p.getByRole("button", { name: "Quitar", exact: true }).last().click();
      await expect(p.locator('[data-cuenta="clave-api"]')).toHaveCount(0);
    });
  });
}

test("ficha, pestaña Rol: cuenta del plan A, respaldo con el otro motor, modelo local Pronto y en respaldo ahora", async ({ vigilada: p }) => {
  await p.setViewportSize({ width: 1280, height: 900 });
  await p.goto("/#/equipo");
  await p.locator('.rotulo[data-agente="administracion"] .enlace-rotulo').click();
  const ficha = p.getByRole("dialog", { name: "Administración" });
  await ficha.getByRole("tab", { name: "Rol" }).click();
  await expect(ficha.getByText("Cuenta y modelo")).toBeVisible();
  await expect(ficha.locator("[data-en-respaldo]")).toContainText(/Administración pasó a Mi ChatGPT\. Vuelve a las/);
  const orden = ficha.locator(".orden-respaldo li");
  await expect(orden.nth(1)).toContainText("Otro motor · Mi ChatGPT");
  await expect(orden.last()).toContainText("Modelo local");
  await expect(orden.last()).toContainText("Pronto");
  console.log(`ficha Rol: "${await ficha.locator("[data-en-respaldo]").innerText()}"; orden: ${JSON.stringify((await orden.allInnerTexts()).map((x) => x.replace(/\s+/g, " ")))}`);
});

test("NexOS 10g: + Cuenta de ChatGPT inicia sesión con el enlace y el código de Codex, sin terminal; Antigravity en proveedores", async ({ vigilada: p }) => {
  await p.goto("/#/cuentas");
  await expect(p.locator(".cuenta.pronto").filter({ hasText: "Antigravity" })).toContainText("Pronto");
  await p.locator(".barra-pantalla").getByRole("button", { name: "Cuenta" }).click();
  const cajon = p.getByRole("dialog", { name: "Agregar cuenta" });
  await cajon.getByRole("radio", { name: "ChatGPT para Codex" }).click();
  await cajon.getByRole("button", { name: "Entendido" }).click();          // ya hay una suscripción de ChatGPT
  await cajon.getByRole("button", { name: "Continuar" }).click();
  await expect(cajon.getByRole("button", { name: "Continuar" })).toBeDisabled();
  await cajon.getByRole("button", { name: "Abrir navegador" }).click();
  const enlace = cajon.getByRole("link", { name: "Abrir la página de OpenAI" });
  await expect(enlace).toHaveAttribute("href", "https://auth.openai.com/codex/device");
  await expect(cajon.locator(".codigo")).toHaveText("AB12-CD34E");
  await expect(cajon.getByText("El código vence a los 15 minutos. Si vence, pide otro.")).toBeVisible();
  await expect(cajon.getByText("Listo")).toBeVisible({ timeout: 8000 });   // la doble aprueba sola a los 3 s
  await cajon.getByRole("button", { name: "Continuar" }).click();
  await cajon.getByRole("button", { name: "Agregar cuenta" }).click();
  await expect(p.locator('[data-cuenta="chatgpt-para-codex"]')).toBeVisible();
  await p.goto("/#/proveedores");
  const tabla = p.getByRole("table");
  await expect(tabla.getByRole("columnheader", { name: "Antigravity" })).toBeVisible();
  const fila = tabla.getByRole("row", { name: /Mi equipo también/ });
  await expect(fila.getByRole("cell").nth(2)).toHaveText("Clave");
  await expect(p.getByRole("link", { name: "Google" })).toHaveAttribute("href", "https://antigravity.google/terms");
});

test("NexOS: Antigravity no se ofrece en Cuentas si el panel no lo trae", async ({ vigilada: p }) => {
  await p.goto("/?nexos#/cuentas");
  await expect(p.locator(".cuenta").first()).toBeVisible();
  await expect(p.locator(".cuenta.pronto").filter({ hasText: "Antigravity" })).toHaveCount(0);
});

test("NexOS: la tabla de proveedores no muestra Antigravity si el panel no lo trae; en el escritorio sí", async ({ vigilada: p }) => {
  await p.goto("/?nexos#/proveedores");
  await expect(p.getByRole("columnheader", { name: "Codex" })).toBeVisible();
  await expect(p.getByRole("columnheader", { name: "Antigravity" })).toHaveCount(0);
  await p.goto("/#/proveedores");
  await expect(p.getByRole("columnheader", { name: "Antigravity" })).toBeVisible();
});
