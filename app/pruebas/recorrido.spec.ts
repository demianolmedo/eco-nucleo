/**
 * Fase 11b: recorrido de prueba. 0 pedidos de red (ni a internet ni a 127.0.0.1) desde que se abre hasta el cierre, la
 * duración, a qué paso llevan "Saltar" y "Armar el mío" (2 si el paso 2 no estaba contestado, 3 si lo estaba), Esc, la
 * tarjeta de aprobación, movimiento reducido con 6 cuadros y las leyendas en el árbol de accesibilidad. 1280 y 480 de ancho.
 */
import { expect, test } from "./vigilada";
import type { Page } from "@playwright/test";

async function abrirDesdeElPaso1(p: Page, contestado: boolean) {
  await p.goto("/?asistente#/asistente");
  await p.evaluate((c) => localStorage.setItem("doble-asistente", JSON.stringify({ paso: 1, quien_contestado: c })), contestado);
  await p.reload();
  await expect(p.locator(".asistente")).toHaveAttribute("data-paso", "1");
  await expect(p.getByText("Dos minutos. Sin cuenta y sin gastar nada.")).toBeVisible();
}
const contarPedidos = (p: Page) => { const r: string[] = []; p.on("request", (q) => r.push(q.url())); return r; };

for (const ancho of [1280, 480]) {
  test.describe(`a ${ancho} de ancho`, () => {
    test.use({ viewport: { width: ancho, height: 800 } });

    test("0 pedidos de red de punta a punta, duración y Armar el mío al paso 2", async ({ vigilada: p }) => {
      await abrirDesdeElPaso1(p, false);
      const pedidos = contarPedidos(p);
      await p.getByRole("button", { name: "Ver demostración" }).click();
      await expect(p.locator(".recorrido")).toBeVisible();
      await p.waitForFunction(() => !!window.__recorrido);
      const dur = await p.evaluate(() => window.__recorrido!.dur);
      await expect(p.getByText("Demostración con datos inventados")).toBeVisible();
      await expect(p.getByRole("button", { name: "Saltar" })).toBeVisible();
      // la tarjeta de la escena 5: "Aprobar" sigue enseguida
      await p.evaluate(() => window.__recorrido!.seek(84));
      await expect(p.getByRole("group", { name: "Enviar la cotización al cliente" })).toBeVisible();
      await p.getByRole("button", { name: "Aprobar" }).click();
      await expect(p.getByRole("button", { name: "Aprobar" })).toBeDisabled();
      // hasta el cierre
      await p.evaluate(() => window.__recorrido!.seek(118.5));
      await expect(p.getByRole("heading", { name: "Así trabaja un equipo de agentes" })).toBeVisible({ timeout: 6000 });
      await expect(p.getByText("El tuyo lo armas con tu negocio y tus reglas.")).toBeVisible();
      const hastaElCierre = [...pedidos];
      await p.getByRole("button", { name: "Armar el mío" }).click();
      await expect(p.locator(".asistente")).toHaveAttribute("data-paso", "2");
      console.log(`[${ancho}] recorrido: __recorrido.dur = ${dur}; pedidos de red desde que se abre hasta el cierre: ${hastaElCierre.length} ${JSON.stringify(hastaElCierre)}; "Armar el mío" sin el paso 2 contestado -> paso ${await p.locator(".asistente").getAttribute("data-paso")}`);
      expect(hastaElCierre).toEqual([]);
      expect(dur).toBeGreaterThanOrEqual(110);
      expect(dur).toBeLessThanOrEqual(125);
    });

    test("Saltar al paso 3 con el paso 2 contestado, al 2 sin contestar, y Esc al paso 1", async ({ vigilada: p }) => {
      const r: string[] = [];
      for (const contestado of [true, false]) {
        await abrirDesdeElPaso1(p, contestado);
        await p.getByRole("button", { name: "Ver demostración" }).click();
        await p.evaluate(() => window.__recorrido?.seek(40));
        await p.getByRole("button", { name: "Saltar" }).click();
        const paso = contestado ? "3" : "2";
        await expect(p.locator(".asistente")).toHaveAttribute("data-paso", paso);
        r.push(`Saltar con el paso 2 ${contestado ? "contestado" : "sin contestar"} -> paso ${paso}`);
      }
      await abrirDesdeElPaso1(p, true);
      await p.getByRole("button", { name: "Ver demostración" }).click();
      await expect(p.locator(".recorrido")).toBeVisible();
      await p.keyboard.press("Escape");
      await expect(p.locator(".asistente")).toHaveAttribute("data-paso", "1");
      r.push("Esc -> paso 1");
      // Armar el mío con el paso 2 contestado
      await p.getByRole("button", { name: "Ver demostración" }).click();
      await p.waitForFunction(() => !!window.__recorrido);
      await p.evaluate(() => window.__recorrido!.seek(119));
      await p.getByRole("button", { name: "Armar el mío" }).click();
      await expect(p.locator(".asistente")).toHaveAttribute("data-paso", "3");
      r.push("Armar el mío con el paso 2 contestado -> paso 3");
      console.log(`[${ancho}] ${r.join(" | ")}`);
    });

    test("pausa con la barra espaciadora", async ({ vigilada: p }) => {
      await p.goto("/#/recorrido");
      await p.waitForFunction(() => !!window.__recorrido);
      await p.locator(".recorrido-leyenda").click();
      await p.keyboard.press(" ");
      await expect(p.getByRole("button", { name: "Seguir" })).toBeVisible();
      await p.keyboard.press(" ");
      await expect(p.getByRole("button", { name: "Pausa" })).toBeVisible();
    });
  });
}

test("los rótulos muestran el estado de cada momento sin redibujar la figura", async ({ vigilada: p }) => {
  await p.setViewportSize({ width: 1280, height: 800 });
  await p.goto("/#/recorrido");
  await p.waitForFunction(() => !!window.__recorrido);
  await p.evaluate(() => window.__recorrido!.pausa());
  const svg = await p.locator(".recorrido svg.figura").elementHandle();
  const estado = (n: string) => p.locator(`.rotulo[data-agente="${n}"] .estado`);
  const vistos: string[] = [];
  for (const [t, esperado] of [[8, { coordinador: "Esperando", ventas: "Esperando", administracion: "Esperando" }], [20, { coordinador: "Trabajando", ventas: "Esperando" }],
    [60, { ventas: "Trabajando" }], [70, { administracion: "Trabajando" }], [88, { ventas: "Pide permiso" }], [108, { coordinador: "Trabajando", ventas: "Esperando" }]] as const) {
    await p.evaluate((s) => window.__recorrido!.seek(s), t);
    for (const [n, txt] of Object.entries(esperado)) await expect(estado(n)).toHaveText(txt);
    vistos.push(`${t} s: ` + (await Promise.all(["coordinador", "ventas", "administracion"].map(async (n) => `${n} ${await estado(n).innerText()}`))).join(", "));
  }
  const mismo = await p.evaluate((e) => e === document.querySelector(".recorrido svg.figura"), svg);
  console.log(`rótulos del recorrido: ${vistos.join(" | ")}; la figura es la misma (sin redibujar): ${mismo}`);
  expect(mismo).toBe(true);
});

test.describe("movimiento reducido", () => {
  test.use({ reducedMotion: "reduce", viewport: { width: 1280, height: 800 } });
  test("6 cuadros quietos con Siguiente y las leyendas en el árbol de accesibilidad", async ({ vigilada: p }) => {
    await p.goto("/#/recorrido");
    await p.waitForFunction(() => !!window.__recorrido);
    const vistas: string[] = [];
    for (let n = 1; n <= 6; n++) {
      await expect(p.locator(".recorrido")).toHaveAttribute("data-escena", String(n));
      const ley = p.locator(".recorrido-leyenda");
      await expect(ley).toHaveAttribute("aria-live", "polite");
      const arbol = await p.locator(".recorrido").ariaSnapshot();
      const texto = await ley.innerText();
      expect(arbol).toContain(texto);
      expect(arbol).toContain(`Escena ${n} de 6`);
      vistas.push(`${n}: "${texto}"`);
      await p.getByRole("button", { name: "Siguiente" }).click();
    }
    await expect(p.getByRole("heading", { name: "Así trabaja un equipo de agentes" })).toBeVisible();
    console.log(`movimiento reducido: 6 cuadros con "Siguiente"; leyendas en el árbol de accesibilidad: ${vistas.join(" | ")}`);
    console.log("árbol de accesibilidad del cierre:\n" + (await p.locator(".recorrido").ariaSnapshot()));
  });
});
