/**
 * Ecosistema isla y app (NexOS), fases 1 y 2, con el núcleo de mentira en modo `?nexos` (a pedido y con el archivo del
 * panel de la isla). Equipo cuenta estados ("4 agentes: 4 listos"), no despiertos; Cuentas muestra "Conexiones de este
 * equipo" en una lista paginada, sin menú de quitar ni de iniciar sesión y sin avisos de cupo. Sin `?nexos` (la app de
 * escritorio) nada de esto aparece.
 */
import { expect, test } from "./vigilada";

for (const ancho of [1280, 480]) {
  test.describe(`a ${ancho} de ancho`, () => {
    test.use({ viewport: { width: ancho, height: 900 } });

    test("Equipo a pedido: el encabezado dice el estado real", async ({ vigilada: p }) => {
      await p.goto("/?nexos#/equipo");
      const r = p.locator("[data-resumen]");
      await expect(r).toContainText(/^4 agentes: /);
      await expect(r).not.toContainText("despiertos");
      await expect(p.getByText(/de \d+ despiertos/)).toHaveCount(0);
      await expect(r).toContainText("listo");
    });

    test("Cuentas con el panel: conexiones de este equipo, solo lectura", async ({ vigilada: p }) => {
      await p.goto("/?nexos#/cuentas");
      const s = p.locator(".conexiones-equipo");
      await expect(s.getByRole("heading", { name: "Conexiones de este equipo" })).toBeVisible();
      await expect(s).toContainText("Incluida con NexOS");
      await expect(s).toContainText("De este equipo");
      await expect(s).toContainText("Predeterminada");
      await expect(s).toContainText("Sin costo");
      await expect(s).toContainText("1-4 de 4");
      await expect(p.getByText("Todavía no hay cuentas")).toHaveCount(0);
      await expect(s.getByRole("button", { name: /Más acciones/ })).toHaveCount(0);        // ni quitar ni iniciar sesión
      await expect(p.locator(".caja-aviso.atencion, .aviso-error")).toHaveCount(0);        // ningún aviso de cupo ni de sesión
      await expect(p.locator(".cuenta.pronto")).toHaveCount(0);                           // el local ya está: no sale "Pronto"
      // buscador sin tildes ni mayúsculas, filtro por origen y su "Limpiar filtros"
      await s.getByRole("searchbox").fill("MODELO LOCAL");
      await expect(s).toContainText("1-1 de 1");
      await s.getByRole("searchbox").fill("");
      await expect(s).toContainText("1-4 de 4");
    });

    test("el modelo local que se baja en el primer arranque dice cuánto falta, no Lista", async ({ vigilada: p }) => {
      await p.goto("/?nexos&local_preparando#/cuentas");
      const s = p.locator(".conexiones-equipo");
      await expect(s.getByText("Preparando el modelo local… 42 %")).toBeVisible();
      await expect(s.locator("tr, li").filter({ hasText: "Modelo local" }).first()).not.toContainText("Lista");
    });

    test("la app de escritorio no cambia", async ({ vigilada: p }) => {
      await p.goto("/#/equipo");
      await expect(p.getByText(/de \d+ despiertos/)).toBeVisible();
      await expect(p.locator("[data-resumen]")).toHaveCount(0);
      await p.goto("/#/cuentas");
      await expect(p.locator('[data-cuenta="mi-plan"]')).toBeVisible();
      await expect(p.locator(".conexiones-equipo")).toHaveCount(0);
      await expect(p.locator(".cuenta.pronto")).toHaveCount(2);
    });
  });
}
