/** Pedido 5 (NexOS, criterio 41): la app en un navegador común contra el servicio, sin Tauri. Se abre con un pase de un solo
 * uso; la llave nunca está en la URL ni en un pedido de la página; el mapa sale del equipo real, se recorren las secciones
 * y un cambio de la ficha se aprueba y aplica con la sesión web. El mismo pase, usado de nuevo, no entra. */
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";

const info = () => JSON.parse(readFileSync(process.env.ECO_WEB_INFO!, "utf8")) as { puerto: number; raiz: string };
const K = process.env.ECO_LLAVE_PRUEBA ?? "";
const pase = (ruta?: string) => execFileSync("../nucleo/eco", ["servicio", "pase", ...(ruta ? ["--ruta", ruta] : [])],
  { env: { ...process.env, ECO_RAIZ: info().raiz, ECO_AGENTE: "" }, encoding: "utf8" }).trim();
const api = (ruta: string) => fetch(`http://127.0.0.1:${info().puerto}${ruta}`, { headers: { Authorization: `Bearer ${K}` } }).then((r) => r.json());

test.describe.configure({ mode: "serial" });

test("modo web: pase, mapa real, secciones y un cambio aplicado con la sesión", async ({ page: p, context }, info2) => {
  test.setTimeout(150_000);
  const n = info2.project.name;
  const errores: string[] = [];
  const conLlave: string[] = [];
  p.on("console", (m) => { if (m.type() === "error") errores.push(m.text()); });
  p.on("pageerror", (e) => errores.push(String(e)));
  p.on("request", (r) => { if (r.headers()["authorization"] || r.url().includes(K)) conLlave.push(r.url()); });
  const url = pase();
  console.log(`  [${n}] eco servicio pase -> ${url.replace(/pase=.*/, "pase=<pase de un solo uso>")}`);
  await p.goto(url);
  await expect(p).toHaveURL(/\/#\/equipo$/);
  expect(p.url()).not.toContain("pase=");
  const cookies = await context.cookies();
  const c = cookies.find((x) => x.name === "eco_sesion");
  console.log(`  [${n}] cookie: ${c?.name} httpOnly=${c?.httpOnly} sameSite=${c?.sameSite}; dirección después de abrir: ${p.url()}`);
  expect(c?.httpOnly).toBe(true);
  const eq = await api("/v1/equipo") as { agentes: { nombre: string; nombre_visible: string; estado: string }[] };
  await expect(p.locator(".rotulo[data-agente]")).toHaveCount(eq.agentes.length);
  console.log(`  [${n}] mapa con el equipo real: ${eq.agentes.map((a) => a.nombre_visible + "=" + a.estado).join(", ")}`);
  const vistas: string[] = [];
  for (const ruta of ["cuentas", "aprobaciones", "tareas", "memoria", "actividad", "equipo"]) {
    await p.locator(`nav a[href="#/${ruta}"]`).click();
    await expect(p).toHaveURL(new RegExp(`#/${ruta}`));
    const h = p.locator("main h1").first();
    await expect(h).toBeVisible();
    vistas.push(`${ruta} («${(await h.innerText()).trim()}»)`);
  }
  console.log(`  [${n}] secciones recorridas: ${vistas.join(", ")}`);
  await p.locator('.rotulo[data-agente="ventas"] .enlace-rotulo').click();
  const ficha = p.getByRole("dialog", { name: "Ventas" });
  await expect(ficha).toHaveAttribute("aria-hidden", "false");
  const actual = await ficha.locator('[data-tono][aria-checked="true"]').getAttribute("data-tono");
  const nuevo = actual === "directo" ? "cercano" : "directo";
  await ficha.locator(`[data-tono="${nuevo}"]`).click();
  await ficha.getByRole("button", { name: "Guardar" }).click();
  const hoja = p.getByRole("dialog", { name: "Esto va a cambiar" });
  await expect(hoja).toHaveAttribute("aria-hidden", "false");
  await hoja.getByRole("button", { name: "Aplicar cambios" }).click();
  await expect(p.locator(".franja")).toContainText("Cambios aplicados", { timeout: 90_000 });
  const linea = readFileSync(`${info().raiz}/agentes/ventas/identidad.md`, "utf8").split("\n").find((l) => l.includes("Tono"));
  const via = JSON.parse(readFileSync(`${info().raiz}/plan.aprobado`, "utf8")).via;
  console.log(`  [${n}] tono ${actual} -> ${nuevo} aplicado; identidad.md: ${linea}; plan.aprobado vía: ${via}`);
  expect(linea).toContain(nuevo);
  expect(via).toBe("sesión web del dueño (app)");
  // el mismo pase otra vez, en una ventana nueva sin la cookie: no entra
  const otra = await context.browser()!.newPage();
  const r = await otra.goto(url);
  console.log(`  [${n}] el mismo pase otra vez -> ${r?.status()}: ${(await otra.locator("body").innerText()).slice(0, 70)}`);
  expect(r?.status()).toBe(401);
  await otra.close();
  console.log(`  [${n}] pedidos de la página con la llave o con Authorization: ${conLlave.length}; errores de consola: ${errores.length}${errores.length ? " · " + errores.join(" | ") : ""}`);
  expect(conLlave).toEqual([]);
  expect(errores).toEqual([]);
});

test("pedido 8: abrir directo en una ficha o en un borrador, y un agente nuevo aparece sin recargar", async ({ page: p }, info2) => {
  test.setTimeout(150_000);
  const n = info2.project.name;
  const errores: string[] = [];
  p.on("pageerror", (e) => errores.push(String(e)));
  // 1) /equipo/ventas: la ficha de Ventas
  await p.goto(pase("/equipo/ventas"));
  await expect(p.getByRole("dialog", { name: "Ventas" })).toHaveAttribute("aria-hidden", "false");
  console.log(`  [${n}] /equipo/ventas -> ${p.url().replace(/^http:\/\/[^/]+/, "")}: ficha de Ventas abierta`);
  // 2) un agente deja un borrador para Ventas (como lo hace el MCP sin un pedido del dueño) y el dueño lo abre para ajustarlo
  const funcion = `Ventas y cobranza ${n}`;
  execFileSync("python3", ["-c", `import sys; sys.path.insert(0, "../nucleo")
from eco_kit.comun import config
from eco_kit.mcp import equipo
cfg = config.cargar(sys.argv[1])
print(equipo.cambiar(cfg, cfg.coordinador, "ficha", "ventas", {"rol": {"funcion": sys.argv[2]}})["estado"])`, info().raiz, funcion],
  { env: { ...process.env, ECO_RAIZ: info().raiz, ECO_SIN_NOTIFICACIONES: "1", ECO_PRUEBAS_SIN_AVISOS: "1" }, encoding: "utf8" });
  await p.goto(pase("/equipo/ventas/borrador"));
  const ficha = p.getByRole("dialog", { name: "Ventas" });
  await expect(ficha).toHaveAttribute("aria-hidden", "false");
  await expect(ficha.locator(".estado-pie")).toContainText("1 cambio sin guardar");
  await ficha.getByRole("tab", { name: "Rol" }).click();
  await expect(ficha.getByRole("textbox").first()).toHaveValue(funcion);
  console.log(`  [${n}] /equipo/ventas/borrador -> la ficha de Ventas con el borrador cargado: pie «${(await ficha.locator(".estado-pie").innerText()).split("\n")[0]}», función «${funcion}»`);
  await p.keyboard.press("Escape");
  const pregunta = p.getByRole("alertdialog");
  if (await pregunta.count()) await pregunta.getByRole("button").last().click();
  // 3) un agente creado por otro lado (la isla) aparece en el mapa sin recargar la página
  const antes = await p.locator(".rotulo[data-agente]").count();
  const nombre = `nuevo-${n}`;
  const api2 = (metodo: string, ruta: string, cuerpo: unknown) => fetch(`http://127.0.0.1:${info().puerto}${ruta}`, { method: metodo, headers: { Authorization: `Bearer ${K}`, "Content-Type": "application/json" }, body: JSON.stringify(cuerpo) }).then((r) => r.json());
  const plan = await api2("POST", "/v1/agentes", { nombre, rol: { tipo: "area", funcion: "Creado desde afuera", reglas: [], respaldo: [] } }) as { plan: { huella: string } };
  await api2("POST", "/v1/plan/aprobar", { huella: plan.plan.huella });
  const t0 = Date.now();
  await api2("POST", "/v1/plan/aplicar", {});
  await expect(p.locator(`.rotulo[data-agente="${nombre}"]`)).toHaveCount(1, { timeout: 15_000 });
  console.log(`  [${n}] agente creado por la API con la ventana abierta: el mapa pasó de ${antes} a ${await p.locator(".rotulo[data-agente]").count()} sin recargar (${Date.now() - t0} ms desde aplicar)`);
  expect(errores).toEqual([]);
});
