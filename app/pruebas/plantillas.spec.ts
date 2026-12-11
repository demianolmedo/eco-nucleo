/**
 * Fase 11b: el paso 6 por rubro, con el núcleo de mentira (las 7 plantillas del núcleo), a 1280 y a 480 de ancho.
 * Teclado en la grilla, "Atrás" dentro del paso, cerrar en las preguntas y retomar ahí, "Saltar preguntas", borrar un
 * agente y ver que se van sus tareas, y el renglón de tareas del paso 8.
 */
import { expect, test } from "./vigilada";
import type { Page } from "@playwright/test";

const h1 = (p: Page) => p.locator("h1#titulo-pantalla");
const principal = (p: Page) => p.locator("[data-principal]");
async function alPaso6(p: Page) {
  await p.goto("/?asistente&motor_instalado#/asistente");
  await p.evaluate(() => localStorage.setItem("doble-asistente", JSON.stringify({ paso: 6, quien_contestado: true })));
  await p.reload();
  await expect(p.locator(".asistente")).toHaveAttribute("data-paso", "6");
}

for (const ancho of [1280, 480]) {
  test.describe(`a ${ancho} de ancho`, () => {
    test.use({ viewport: { width: ancho, height: 800 } });

    test("paso 6 por rubro con teclado, atrás, retomar en las preguntas, saltar y tareas", async ({ vigilada: p, context }) => {
      const pasos: string[] = [];
      await alPaso6(p);
      // elegir con teclado: "Por rubro" y, en la grilla, Inmobiliaria
      const porRubro = p.getByRole("radio", { name: "Por rubro" });
      await porRubro.focus();
      await p.keyboard.press("Space");
      await expect(h1(p)).toHaveText("Elige el rubro de tu negocio");
      const grilla = p.getByRole("radiogroup", { name: "Elige el rubro de tu negocio" });
      await expect(grilla.getByRole("radio")).toHaveCount(8);
      await grilla.getByRole("radio", { name: /Inmobiliaria/ }).focus();
      await p.keyboard.press("Space");
      await expect(grilla.getByRole("radio", { name: /Inmobiliaria/ })).toHaveAttribute("aria-checked", "true");
      pasos.push(`elegir: "${await h1(p).innerText()}", 8 rubros, Inmobiliaria con teclado`);
      await principal(p).click();
      await expect(h1(p)).toHaveText("Cuéntanos lo básico de tu negocio");
      await expect(principal(p)).toBeDisabled();   // solo el nombre es obligatorio
      // Atrás dentro del paso: vuelve a elegir, no al paso 5
      await p.getByRole("button", { name: "Atrás" }).click();
      await expect(p.locator(".asistente")).toHaveAttribute("data-paso", "6");
      await expect(h1(p)).toHaveText("Elige el rubro de tu negocio");
      await expect(grilla.getByRole("radio", { name: /Inmobiliaria/ })).toHaveAttribute("aria-checked", "true");
      pasos.push(`Atrás desde las preguntas: sigue en el paso 6, "${await h1(p).innerText()}"`);
      await principal(p).click();
      await p.getByLabel("¿Cómo se llama tu negocio?").fill("Inmobiliaria de muestra");
      await p.getByRole("radiogroup", { name: "¿Venta, alquiler o las dos?" }).getByRole("radio", { name: "Alquiler" }).click();
      await expect(principal(p)).toBeEnabled();
      await p.waitForTimeout(600);   // las respuestas se guardan con espera
      // cerrar la app en las preguntas y reabrir: retoma ahí, con lo escrito
      await p.close();
      const q = await context.newPage();
      await q.goto("/?asistente#/equipo");
      await expect(q.locator(".asistente")).toHaveAttribute("data-paso", "6");
      await expect(h1(q)).toHaveText("Cuéntanos lo básico de tu negocio");
      await expect(q.getByLabel("¿Cómo se llama tu negocio?")).toHaveValue("Inmobiliaria de muestra");
      await expect(q.getByText("Seguimos donde quedaste.")).toBeVisible();
      pasos.push(`cerrar en las preguntas y reabrir: "${await h1(q).innerText()}", nombre "${await q.getByLabel("¿Cómo se llama tu negocio?").inputValue()}"`);
      // Saltar preguntas
      await q.getByRole("button", { name: "Saltar preguntas" }).click();
      await expect(h1(q)).toHaveText("Tu equipo y sus primeras tareas");
      const tareas = q.locator("[data-tarea]");
      await expect(tareas).toHaveCount(4);
      await expect(q.locator('[data-tarea="resumen-manana"]')).toContainText("Coordinador · Lunes a viernes, 08:30");
      await expect(q.locator('[data-tarea="vencimientos-mes"]')).toContainText("El día 1 de cada mes, 09:00");
      pasos.push(`Saltar preguntas: "${await h1(q).innerText()}", 4 tareas`);
      // borrar un agente: se van sus tareas
      await q.getByRole("button", { name: "Quitar Propiedades" }).click();
      await expect(tareas).toHaveCount(3);
      await expect(q.locator('[data-tarea="fichas-incompletas"]')).toHaveCount(0);
      await q.getByRole("switch", { name: "Consultas de la semana" }).click();   // apagar una
      await expect(q.getByRole("switch", { name: "Consultas de la semana" })).toHaveAttribute("aria-checked", "false");
      pasos.push("quitar Propiedades: quedan 3 tareas; apagada \"Consultas de la semana\"");
      await principal(q).click();
      await expect(q.locator(".asistente")).toHaveAttribute("data-paso", "7");
      await q.getByRole("button", { name: "Ahora no" }).click();
      await expect(q.locator(".asistente")).toHaveAttribute("data-paso", "8");
      await expect(q.locator(".resumen-plan [data-tareas]")).toHaveText("2 tareas programadas");
      await expect(q.locator(".resumen-plan")).toContainText("3 agentes");
      pasos.push(`paso 8: "${await q.locator(".resumen-plan [data-tareas]").innerText()}", 3 agentes`);
      console.log(`[${ancho}] paso 6 por rubro: ${pasos.join(" | ")}`);
      await q.close();
    });

    test("si las plantillas no cargan, Por rubro queda apagada y las otras siguen", async ({ vigilada: p }) => {
      await p.goto("/?asistente&motor_instalado&plantillas_falla#/asistente");
      await p.evaluate(() => localStorage.setItem("doble-asistente", JSON.stringify({ paso: 6 })));
      await p.reload();
      await expect(p.getByRole("radio", { name: /Por rubro/ })).toBeDisabled();
      await expect(p.getByText("No pudimos cargar las plantillas")).toBeVisible();
      await expect(p.getByRole("button", { name: "Reintentar" })).toBeVisible();
      await p.getByRole("radio", { name: "Un asistente" }).click();
      await expect(p.locator("[data-campo-nombre]")).toHaveCount(1);
      await expect(principal(p)).toBeEnabled();
    });
  });
}
