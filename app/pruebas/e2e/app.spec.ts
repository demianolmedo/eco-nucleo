/**
 * Pruebas de punta a punta en Chromium y WebKit, a 1280x800 y a 480x800 (R6).
 * Cada prueba falla si hay UN error de consola, un error de página o un pedido a otro origen (nada sale a la red).
 * Sin capturas acá: en WebKit, page.screenshot() inyecta un <style> que la CSP bloquea y lo cuenta como error.
 */
import { test as base, expect, type Page } from "@playwright/test";

const test = base.extend<{ vigilada: Page }>({
  vigilada: async ({ page }, usar, info) => {
    const errores: string[] = [];
    const externos: string[] = [];
    page.on("console", (m) => { if (m.type() === "error") errores.push(m.text()); });
    page.on("pageerror", (e) => errores.push(String(e)));
    page.on("request", (r) => { const u = new URL(r.url()); if (!["127.0.0.1:4173"].includes(u.host) && u.protocol !== "blob:" && u.protocol !== "data:") externos.push(r.url()); });
    await usar(page);
    console.log(`[${info.project.name} ${page.viewportSize()?.width}x${page.viewportSize()?.height}] ${info.title}: errores de consola ${errores.length}, pedidos externos ${externos.length}`);
    expect(errores, "errores de consola").toEqual([]);
    expect(externos, "pedidos a otro origen").toEqual([]);
  },
});

const TAMANOS = [{ width: 1280, height: 800 }, { width: 480, height: 800 }];
const PANTALLAS: [string, string][] = [
  ["equipo", "Equipo"], ["cuentas", "Cuentas y modelos"], ["aprobaciones", "Aprobaciones"], ["tareas", "Tareas"],
  ["memoria", "Memoria"], ["actividad", "Actividad"], ["ajustes", "Ajustes"], ["componentes", "Componentes de la interfaz"],
];

for (const tam of TAMANOS) {
  test.describe(`${tam.width}x${tam.height}`, () => {
    test.use({ viewport: tam });

    test("todas las pantallas abren con el marco y su título", async ({ vigilada: p }) => {
      for (const [ruta, titulo] of PANTALLAS) {
        await p.goto("/#/" + ruta);
        await expect(p.getByRole("heading", { level: 1 })).toHaveText(titulo);
        await expect(p.locator("aside.lateral")).toBeVisible();
      }
      await p.goto("/#/asistente");
      await expect(p.getByRole("heading", { level: 1 })).toHaveText("Tu equipo de agentes, en tu computadora");
      await expect(p.locator("aside.lateral")).toHaveCount(0);
      await expect(p).toHaveTitle("AgentesNexo");
    });

    test("TablaPaginada con 1.000 filas: contador, búsqueda sin tildes, aria-sort y recarga", async ({ vigilada: p }) => {
      const chica = tam.width < 760;
      await p.goto("/#/componentes");
      const tabla = p.locator("section.listado").first();
      const contador = tabla.locator("[data-contador]");
      await expect(contador).toHaveText(chica ? "1-10 de 1.000" : "1-25 de 1.000");
      if (chica) await expect(tabla.locator("[data-contador-chico]")).toHaveText("1 de 100");
      console.log(`  contador inicial: "${await contador.textContent()}"`);

      // última página
      if (!chica) {
        await tabla.getByRole("button", { name: "Última" }).click();
        await expect(contador).toHaveText("976-1.000 de 1.000");
        console.log(`  última página: "${await contador.textContent()}"  URL ${new URL(p.url()).hash}`);
        await tabla.getByRole("button", { name: "Primera" }).click();
      } else {
        await tabla.getByRole("button", { name: "Siguiente" }).click();
        await expect(tabla.locator("[data-contador-chico]")).toHaveText("2 de 100");
        await tabla.getByRole("button", { name: "Anterior" }).click();
      }

      // búsqueda sin tildes ni mayúsculas: "ADMINISTRACION" y "administración" dan lo mismo
      const buscador = tabla.getByRole("searchbox");
      await buscador.fill("administración");
      await expect(p).toHaveURL(/buscar=administraci%C3%B3n/);
      await expect(contador).not.toHaveText(/de 1\.000$/); // esperar la respuesta del núcleo
      const conTilde = await contador.textContent();
      await buscador.fill("ADMINISTRACION");
      await expect(p).toHaveURL(/buscar=ADMINISTRACION/);
      await expect(contador).toHaveText(conTilde!);
      expect(conTilde).not.toBe("1-25 de 1.000");
      console.log(`  "administración" -> "${conTilde}"; "ADMINISTRACION" -> "${await contador.textContent()}"`);

      // orden con aria-sort (en ventana chica el orden va en la hoja de filtros; la tabla de escritorio no se ve)
      if (!chica) {
        const th = tabla.getByRole("columnheader", { name: /Pedido/ });
        await expect(th).toHaveAttribute("aria-sort", "none");
        await th.getByRole("button").click();
        await expect(th).toHaveAttribute("aria-sort", "descending");
        await th.getByRole("button").click();
        await expect(th).toHaveAttribute("aria-sort", "ascending");
        console.log(`  aria-sort de "Pedido": none -> descending -> ascending`);
        const previo = await contador.textContent();
        await tabla.getByRole("button", { name: /Pendientes/ }).click();
        await expect(tabla.getByRole("button", { name: /Pendientes/ })).toHaveAttribute("aria-pressed", "true");
        await expect(contador).not.toHaveText(previo!);
      } else {
        await tabla.getByRole("button", { name: "Filtros" }).click();
        const hoja = p.getByRole("dialog", { name: "Filtros" });
        const previo = await contador.textContent();
        await hoja.getByRole("button", { name: /Pendientes/ }).click();
        await expect(contador).not.toHaveText(previo!);
        await hoja.locator("select").last().selectOption("n:asc");
        await hoja.getByRole("button", { name: "Listo" }).click();
      }

      // con "Pendientes", "ADMINISTRACION" y orden por pedido ascendente, la primera fila es P-988 (datos con semilla fija)
      await expect(p).toHaveURL(/orden=n%3Aasc/);
      await expect(tabla.locator("tbody tr, ul.tabla-tarjetas > li").first()).toContainText("P-988");
      // recargar conserva todo
      const antes = { url: p.url(), contador: await contador.textContent(), primera: await tabla.locator("tbody tr, ul.tabla-tarjetas > li").first().textContent() };
      await p.reload();
      await expect(contador).toHaveText(antes.contador!);
      expect(p.url()).toBe(antes.url);
      expect(await tabla.locator("tbody tr, ul.tabla-tarjetas > li").first().textContent()).toBe(antes.primera);
      await expect(tabla.getByRole("searchbox")).toHaveValue("ADMINISTRACION");
      console.log(`  antes de recargar: ${new URL(antes.url).hash}  "${antes.contador}"`);
      console.log(`  después de recargar: ${new URL(p.url()).hash}  "${await contador.textContent()}"`);
    });

    test("teclado: / busca, 1 a 6 cambian de sección y Esc cierra el cajón", async ({ vigilada: p }) => {
      await p.goto("/#/componentes");
      await expect(p.locator("section.listado").first().locator("[data-contador]")).toBeVisible();
      await p.locator("body").click({ position: { x: 5, y: 5 } });
      await p.keyboard.press("/");
      await expect(p.locator("section.listado").first().getByRole("searchbox")).toBeFocused();
      await p.keyboard.press("Escape");
      await p.locator("h1").click();
      await p.getByRole("button", { name: "Abrir cajón" }).click();
      const cajon = p.getByRole("dialog", { name: "Ventas" });
      await expect(cajon).toHaveAttribute("aria-hidden", "false");
      await p.keyboard.press("Escape");
      await expect(p.locator(".cajon")).toHaveAttribute("aria-hidden", "true");
      await expect(p.getByRole("button", { name: "Abrir cajón" })).toBeFocused();
      await p.locator("h1").click();
      await p.keyboard.press("4");
      await expect(p.getByRole("heading", { level: 1 })).toHaveText("Tareas");
      await p.goBack();
      await expect(p.getByRole("heading", { level: 1 })).toHaveText("Componentes de la interfaz");
    });

    test("modo oscuro y estados de la muestra (cargando, vacío, error con reintento)", async ({ vigilada: p }) => {
      await p.goto("/#/componentes");
      await p.getByRole("radio", { name: "Oscuro" }).click();
      await expect(p.locator("html")).toHaveAttribute("data-modo", "oscuro");
      const fondo = await p.evaluate(() => getComputedStyle(document.body).backgroundColor);
      expect(fondo).toBe("rgb(11, 19, 32)");
      await expect(p.getByText("Nada espera tu aprobación")).toBeVisible();
      await expect(p.getByText("No pudimos cargar los pedidos.")).toBeVisible();
      await p.reload();
      await expect(p.locator("html")).toHaveAttribute("data-modo", "oscuro");
      await p.getByRole("radio", { name: "Como el sistema" }).click();
      await expect(p.locator("html")).not.toHaveAttribute("data-modo", /.+/);
    });
  });
}
