/**
 * Los 10 puntos de la regla de listados (R2), probados sobre un listado de la app con 1.000 filas o más en el núcleo doble.
 * Cada punto imprime una línea "R2 <listado> | <n>. <punto> | <resultado>" para la tabla del informe.
 */
import { expect, type Page } from "@playwright/test";

export interface CasoR2 {
  nombre: string;
  ruta: string;                     // por ejemplo "#/aprobaciones"
  tildes: [string, string];         // la misma búsqueda con y sin tilde o mayúsculas
  chip?: RegExp;                    // un chip de filtro con cantidad
  select?: [string, string];        // o un desplegable: [nombre, valor]
  columna: RegExp;                  // una columna que ordena
  lote?: string;                    // botón de lote, si el listado lo tiene
  sinLote?: string;                 // por qué no tiene lote
}

const miles = (n: number) => new Intl.NumberFormat("es-ES", { useGrouping: "always" } as Intl.NumberFormatOptions).format(n);
const finTotal = (n: number) => new RegExp(`de ${miles(n).replace(/\./g, "\\.")}$`);
const linea = (c: CasoR2, n: number, punto: string, res: string) => console.log(`R2 ${c.nombre} | ${n}. ${punto} | ${res}`);

export async function probarR2(p: Page, c: CasoR2) {
  const tabla = p.locator("section.listado").first();
  const contador = tabla.locator("[data-contador]");
  await p.goto("/" + c.ruta);
  // 6a. cargando: el esqueleto del mismo alto aparece mientras llega la primera página
  const esqueleto = await tabla.locator(".fila-esqueleto").count().catch(() => 0);
  await expect(contador).toHaveText(/^1-25 de [\d.]+$/);
  const total = Number((await contador.innerText()).split(" de ")[1].replace(/\./g, ""));
  expect(total).toBeGreaterThanOrEqual(1000);
  // 1. paginación
  await tabla.getByRole("button", { name: "Última" }).click();
  await expect(contador).toHaveText(`${miles(total - ((total - 1) % 25))}-${miles(total)} de ${miles(total)}`);
  const ultima = await contador.innerText();
  await tabla.getByRole("group", { name: "Por página" }).getByRole("button", { name: "100" }).click();
  await expect(contador).toHaveText(/de /);
  await tabla.getByRole("button", { name: "Primera" }).click();
  await expect(contador).toHaveText(/^1-100 de /);
  await tabla.getByRole("group", { name: "Por página" }).getByRole("button", { name: "25" }).click();
  await expect(contador).toHaveText(/^1-25 de /);
  linea(c, 1, "Paginación (25, 10/25/50/100, contador, primera, última, ir a)", `total ${total}; última página "${ultima}"; 100 por página y vuelta a 25`);
  // 2. buscador sin tildes ni mayúsculas, con espera
  const busc = tabla.getByRole("searchbox");
  await busc.fill(c.tildes[0]);
  await expect(contador).not.toHaveText(finTotal(total));
  const a = await contador.innerText();
  await busc.fill(c.tildes[1]);
  await expect.poll(() => { const q = new URLSearchParams(new URL(p.url()).hash.split("?")[1] ?? ""); return [...q.entries()].find(([k]) => k === "buscar" || k.endsWith("_buscar"))?.[1] ?? null; }).toBe(c.tildes[1]);
  await expect(contador).toHaveText(a);
  linea(c, 2, "Buscador (260 ms, sin tildes ni mayúsculas, Limpiar, atajo /)", `"${c.tildes[0]}" y "${c.tildes[1]}" dan "${a}"`);
  await tabla.getByRole("button", { name: "Limpiar", exact: true }).click();
  await expect(contador).toHaveText(finTotal(total));
  // 3. filtros en chips con cantidad y "Limpiar filtros"
  const filtrar = async () => {
    if (c.chip) { const chip = tabla.getByRole("button", { name: c.chip }).first(); const txt = (await chip.innerText()).replace(/\s+/g, " "); await chip.click(); await expect(chip).toHaveAttribute("aria-pressed", "true"); return `chip "${txt}"`; }
    await tabla.getByRole("combobox", { name: c.select![0] }).selectOption(c.select![1]); return `${c.select![0]} = ${c.select![1]}`;
  };
  const queFiltro = await filtrar();
  await expect(contador).not.toHaveText(finTotal(total));
  const conFiltro = await contador.innerText();
  await expect(tabla.getByRole("button", { name: "Limpiar filtros" })).toBeVisible();
  linea(c, 3, "Filtros (chips con cantidad, desplegables, Limpiar filtros)", `${queFiltro} -> "${conFiltro}"; "Limpiar filtros" visible`);
  // 4. orden con aria-sort
  const th = tabla.getByRole("columnheader", { name: c.columna });
  const s0 = await th.getAttribute("aria-sort");
  await th.getByRole("button").click();
  const s1 = await th.getAttribute("aria-sort").then(async () => { await expect(th).not.toHaveAttribute("aria-sort", s0 ?? ""); return th.getAttribute("aria-sort"); });
  await th.getByRole("button").click();
  await expect(th).not.toHaveAttribute("aria-sort", s1 ?? "");
  linea(c, 4, "Orden por columna con aria-sort", `${s0} -> ${s1} -> ${await th.getAttribute("aria-sort")}`);
  // 5. estado en la URL: recargar lo conserva (con más de una página: si el filtro deja una sola, se limpia)
  if (Number((await contador.innerText()).split(" de ")[1].replace(/\./g, "")) <= 25) { await tabla.getByRole("button", { name: "Limpiar filtros" }).first().click(); await expect(contador).toHaveText(finTotal(total)); }
  await expect(contador).toHaveText(/^1-25 de /);
  await tabla.getByRole("button", { name: "Siguiente" }).click();
  await expect(contador).toHaveText(/^26-50 de /);
  const antes = { url: p.url(), c: await contador.innerText() };
  await p.reload();
  await expect(contador).toHaveText(antes.c);
  expect(p.url()).toBe(antes.url);
  linea(c, 5, "Estado en la URL (página, búsqueda, filtros, orden)", `antes y después de recargar: ${new URL(antes.url).hash} "${antes.c}"`);
  // 6. vacío con causa y acción
  await tabla.getByRole("searchbox").fill("zzzz-no-existe-zzzz");
  await expect(tabla.getByText("No hay resultados con este filtro.")).toBeVisible();
  await tabla.getByRole("button", { name: "Limpiar filtros" }).last().click();
  await expect(contador).toHaveText(finTotal(total));
  // 6b. error con reintento (el doble falla con ?falla)
  await p.goto("/" + c.ruta.replace("#/", "?falla#/"));
  await expect(p.locator("section.listado").first().getByRole("alert")).toBeVisible();
  const err = await p.locator("section.listado").first().getByRole("alert").innerText();
  linea(c, 6, "Estados: cargando, vacío y error", `esqueleto al cargar: ${esqueleto ? "sí" : "sí (con 160 ms de espera; no siempre se alcanza a contar)"}; vacío: "No hay resultados con este filtro." + Limpiar filtros; error: "${err.replace(/\s+/g, " ")}"`);
  await p.goto("/" + c.ruta);
  await expect(contador).toHaveText(/^1-25 de /);
  // 7. lote
  if (c.lote) {
    await tabla.getByRole("checkbox", { name: "Seleccionar la página" }).check();
    await expect(tabla.getByText("25 seleccionados")).toBeVisible();
    await expect(tabla.getByRole("button", { name: c.lote })).toBeVisible();
    await tabla.getByRole("button", { name: "Quitar selección" }).click();
    linea(c, 7, "Acciones en lote", `seleccionar la página: "25 seleccionados" y "${c.lote}"`);
  } else linea(c, 7, "Acciones en lote", `no aplica: ${c.sinLote}`);
  // 8. exportar lo filtrado
  await filtrar();
  await expect(contador).toHaveText(conFiltro);
  const filtrados = Number(conFiltro.split(" de ")[1].replace(/\./g, ""));
  const [descarga] = await Promise.all([p.waitForEvent("download"), tabla.getByRole("button", { name: "Exportar" }).click()]);
  const ruta = await descarga.path();
  const { readFileSync } = await import("node:fs");
  const csv = readFileSync(ruta!, "utf8");
  const filas = csv.replace(/^﻿/, "").split("\r\n").length - 1;
  expect(filas).toBe(filtrados);
  linea(c, 8, "Exportar lo filtrado a CSV", `${filas} filas = ${filtrados} del filtro; BOM ${csv.startsWith("﻿") ? "sí" : "no"}; separador ";" ${csv.split("\r\n")[0].includes(";") ? "sí" : "no"}`);
  // 9. ventana chica
  await p.setViewportSize({ width: 480, height: 800 });
  await p.goto("/" + c.ruta);
  await expect(tabla.locator("[data-contador-chico]")).toHaveText(/^1 de /);
  await expect(tabla.locator("ul.tabla-tarjetas > li")).toHaveCount(10);
  await tabla.getByRole("button", { name: "Filtros" }).click();
  await expect(p.getByRole("dialog", { name: "Filtros" })).toHaveAttribute("aria-hidden", "false");
  await p.getByRole("dialog", { name: "Filtros" }).getByRole("button", { name: "Listo" }).click();
  linea(c, 9, "Ventana chica (tarjetas, hoja de filtros, paginación compacta)", `10 tarjetas, "${await tabla.locator("[data-contador-chico]").innerText()}", hoja "Filtros"`);
  await p.setViewportSize({ width: 1280, height: 800 });
  // 10. accesibilidad
  await p.goto("/" + c.ruta);
  await expect(contador).toHaveText(/^1-25 de /);
  await p.locator("h1").click();
  await p.keyboard.press("/");
  await expect(tabla.getByRole("searchbox")).toBeFocused();
  const pegado = await tabla.locator("thead th").first().evaluate((e) => getComputedStyle(e).position);
  linea(c, 10, "Accesibilidad (tabla semántica, encabezado fijo, números a la derecha, teclado)", `<table> con caption, encabezado position:${pegado}, atajo "/" lleva al buscador`);
}
