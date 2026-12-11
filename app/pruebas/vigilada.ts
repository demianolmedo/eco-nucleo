/** Página vigilada: la prueba falla si hay un error de consola, un error de página o un pedido a otro origen. */
import { test as base, expect, type Page } from "@playwright/test";
export const test = base.extend<{ vigilada: Page }>({
  vigilada: async ({ page }, usar, info) => {
    const errores: string[] = [], externos: string[] = [];
    page.on("console", (m) => { if (m.type() === "error") errores.push(m.text()); });
    page.on("pageerror", (e) => errores.push(String(e)));
    page.on("request", (r) => { const u = new URL(r.url()); if (u.host !== "127.0.0.1:4173" && !["blob:", "data:"].includes(u.protocol)) externos.push(r.url()); });
    await usar(page);
    console.log(`[${info.project.name} ${page.viewportSize()?.width}x${page.viewportSize()?.height}] ${info.title}: errores de consola ${errores.length}, pedidos externos ${externos.length}`);
    expect(errores, "errores de consola").toEqual([]);
    expect(externos, "pedidos a otro origen").toEqual([]);
  },
});
export { expect };
