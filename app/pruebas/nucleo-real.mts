// Pruebas de la fase 6 contra el núcleo real en modo de prueba (claude-falso), con el cliente de la ventana sin cambios.
// Uso: ECO_PUERTO=<p> ECO_RAIZ=<raíz> ECO_LLAVE_PRUEBA=<llave> node --import ../nucleo/pruebas/app/cargador.mjs pruebas/nucleo-real.mts
// La llave no se imprime nunca.
import { execFileSync, spawnSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { crearCliente, transporteReal } from "../src/api/cliente.ts";
import type { Evento } from "../src/api/esquemas.ts";

const puerto = Number(process.env.ECO_PUERTO), raiz = process.env.ECO_RAIZ!, llave = process.env.ECO_LLAVE_PRUEBA ?? "";
const t = transporteReal(puerto, async () => llave);
const cliente = crearCliente(t);
const titulo = (s: string) => console.log("\n=== " + s + " ===");
const eventos: { e: Evento; ms: number }[] = [];
const dejar = cliente.eventos((e) => eventos.push({ e, ms: Date.now() }));
const esperar = (ms: number) => new Promise((ok) => setTimeout(ok, ms));
async function aplicar(p: { plan: { huella: string } }) { await cliente.aprobar(p.plan.huella); }
const leer = (f: string) => (existsSync(f) ? readFileSync(f, "utf8") : "(no existe)");

titulo("equipo");
const eq = await cliente.equipo();
console.log(eq.agentes.map((a) => `${a.nombre}=${a.estado}`).join(", "), "· despiertos_max", eq.despiertos_max);

// ---------- (4a) tono -> agentes/<n>/identidad.md ----------
titulo("criterio 4a: cambiar el tono cambia agentes/ventas/identidad.md");
const idf = `${raiz}/agentes/ventas/identidad.md`;
const f = await cliente.ficha("ventas");
console.log("tono antes:", f.identidad.tono);
// en una raíz recién creada el archivo todavía no existe: un primer plan lo escribe con el tono actual
if (leer(idf) === "(no existe)") { await aplicar(await cliente.guardarFicha("ventas", f)); }
const nuevoTono = f.identidad.tono === "formal" ? "directo" : "formal";
const base = leer(idf); // justo antes de proponer el cambio
const plan = await cliente.guardarFicha("ventas", { ...f, identidad: { ...f.identidad, tono: nuevoTono } });
console.log("plan propuesto:", plan.propuesta, "huella", plan.plan.huella.slice(0, 12) + "…", "acciones", plan.plan.acciones.length);
await aplicar(plan);
const despues = leer(idf);
const { writeFileSync, mkdtempSync } = await import("node:fs");
const tmp = mkdtempSync("/tmp/claude-501/dif-");
writeFileSync(`${tmp}/antes.md`, base); writeFileSync(`${tmp}/despues.md`, despues);
console.log("$ diff agentes/ventas/identidad.md (antes) (después)");
console.log(spawnSync("diff", ["-u", `${tmp}/antes.md`, `${tmp}/despues.md`], { encoding: "utf8" }).stdout.replace(new RegExp(tmp, "g"), "agentes/ventas"));
const instr = ["CLAUDE.md", "AGENTS.md"].map((x) => `${raiz}/agentes/ventas/${x}`).find(existsSync);
if (instr) console.log(`línea del archivo de instrucciones (${instr.replace(raiz + "/", "")}) que lo importa:`, readFileSync(instr, "utf8").split("\n").filter((l) => l.includes("identidad.md")).join(" | ") || "(no la encontré)");
else console.log("archivo de instrucciones: no encontrado en agentes/ventas/");

// ---------- (4b) apagar una herramienta: perfil de permisos antes y después, y negación en vivo ----------
titulo("criterio 4b: apagar \"Buscar en internet\" en Ventas");
const perfil = `${raiz}/perfiles/ventas.json`;
const resumenPerfil = () => {
  const p = JSON.parse(readFileSync(perfil, "utf8"));
  const cfg = JSON.parse(readFileSync(`${raiz}/config.json`, "utf8")).agentes.find((a: { nombre: string }) => a.nombre === "ventas");
  const deny = (p.permissions?.deny ?? []).filter((x: string) => /^(WebFetch|WebSearch|SendMessage|ListAgents|Cron)/.test(x));
  const ask = (p.permissions?.ask ?? []).filter((x: string) => /^(WebFetch|WebSearch|SendMessage|ListAgents|Cron)/.test(x));
  return { herramientas_en_config: cfg.herramientas, nivel: cfg.nivel, allow_web_send_cron: (p.permissions?.allow ?? []).filter((x: string) => /^(WebFetch|WebSearch|SendMessage|ListAgents|Cron)/.test(x)), ask_web_send_cron: ask, deny_web_send_cron: deny };
};
/** El hook PreToolUse del perfil, como lo llama el motor (con ECO_RAIZ y ECO_AGENTE de la sesión del agente). */
const hook = (agente: string, herramienta: string, entradaH: Record<string, string>) => {
  const p = JSON.parse(readFileSync(`${raiz}/perfiles/${agente}.json`, "utf8"));
  const h = (p.hooks?.PreToolUse ?? []).flatMap((g: { hooks: { command: string }[] }) => g.hooks)[0];
  if (!h) return "(sin hook PreToolUse en el perfil)";
  const entrada = JSON.stringify({ tool_name: herramienta, tool_input: entradaH, cwd: `${raiz}/agentes/${agente}`, permission_mode: "dontAsk" });
  const env = { PATH: process.env.PATH ?? "", HOME: process.env.HOME ?? "", ECO_RAIZ: raiz, ECO_AGENTE: agente };
  const r = spawnSync("/bin/sh", ["-c", h.command], { input: entrada, encoding: "utf8", env, cwd: `${raiz}/agentes/${agente}` });
  try { const d = JSON.parse(r.stdout).hookSpecificOutput; return `${d.permissionDecision}: ${d.permissionDecisionReason}`; } catch { return (r.stdout || r.stderr || "(sin salida)").trim().slice(0, 300); }
};
let f2 = await cliente.ficha("ventas");
if (!f2.herramientas.includes("internet")) { await aplicar(await cliente.guardarFicha("ventas", { ...f2, herramientas: [...f2.herramientas, "internet"] })); f2 = await cliente.ficha("ventas"); }
console.log("herramientas antes:", f2.herramientas.join(", "));
console.log("perfil antes:", JSON.stringify(resumenPerfil()));
console.log("orden que se intenta: WebFetch https://example.com · respuesta de la política (antes):", hook("ventas", "WebFetch", { url: "https://example.com", prompt: "precios" }));
await aplicar(await cliente.guardarFicha("ventas", { ...f2, herramientas: f2.herramientas.filter((h) => h !== "internet") }));
const f3 = await cliente.ficha("ventas");
console.log("herramientas después:", f3.herramientas.join(", "));
console.log("perfil después:", JSON.stringify(resumenPerfil()));
console.log("orden que se intenta: WebFetch https://example.com · respuesta de la política (después):", hook("ventas", "WebFetch", { url: "https://example.com", prompt: "precios" }));
console.log("el .mcp.json llega con la fase 8 (MCP eco); hasta entonces, apagar una herramienta la saca del perfil de permisos");

// ---------- (4c / 8) mensaje a2a: dormido que despierta y tiempo hasta el evento ----------
titulo("criterio 4c y 8: mensaje a2a de prueba");
const eq2 = await cliente.equipo();
const dormido = eq2.agentes.find((a) => a.estado === "dormido") ?? eq2.agentes.find((a) => a.nombre !== "coordinador")!;
console.log("destino:", dormido.nombre, "estado antes:", dormido.estado);
const t0 = Date.now(); eventos.length = 0;
await t.post("/v1/prueba/decir", { de: "coordinador", para: dormido.nombre, texto: "Prueba de la fase 6: revisa la propuesta" });
for (let i = 0; i < 60 && !eventos.some((x) => x.e.tipo === "a2a.mensaje"); i++) await esperar(50);
const a2a = eventos.find((x) => x.e.tipo === "a2a.mensaje");
console.log(a2a ? `evento a2a.mensaje ${JSON.stringify(a2a.e)} a los ${a2a.ms - t0} ms` : "no llegó a2a.mensaje en 3 s");
for (let i = 0; i < 100 && !eventos.some((x) => x.e.tipo === "agente.estado" && "agente" in x.e && x.e.agente === dormido.nombre); i++) await esperar(50);
const est = eventos.find((x) => x.e.tipo === "agente.estado" && "agente" in x.e && x.e.agente === dormido.nombre);
console.log(est ? `evento agente.estado ${JSON.stringify(est.e)} a los ${est.ms - t0} ms` : "sin agente.estado del destino");
const eq3 = await cliente.equipo();
const enl = eq3.agentes.find((a) => a.nombre === "coordinador")!.enlaces.find((e) => e.a === dormido.nombre);
console.log("en /v1/equipo: coordinador ->", dormido.nombre, JSON.stringify(enl), "· estado ahora:", eq3.agentes.find((a) => a.nombre === dormido.nombre)!.estado);

// ---------- (9) E4: agente nuevo, orden fuera de su lista ----------
titulo("criterio 9: E4 con un agente recién creado");
const NUEVO = "prueba-e4-" + Date.now().toString(36).slice(-4);
const nuevo = await cliente.crearAgente({ nombre: NUEVO, identidad: { nombre_visible: "Prueba E4", foto: null, tono: "cercano", presentacion: "" }, rol: { tipo: "area", funcion: "Prueba de permisos", reglas: [], respaldo: [] }, herramientas: ["carpeta"], escritura: [], nivel: "libre-carpeta", permisos_extra: [], canal: { tipo: "ninguno", via: null, permitidos: [] } });
await aplicar(nuevo);
const fe = await cliente.ficha(NUEVO);
// servicio_de_prueba.py solo les pone llave falsa a los agentes iniciales: sin llave, el agente nuevo no abre sesión
await cliente.guardarCredencial({ tipo: "clave-anthropic", cuenta: NUEVO, valor: `llave-falsa-de-prueba-${NUEVO}-000000` });
console.log(`agente nuevo ${NUEVO}: el pedido decía nivel libre-carpeta; nació con nivel = ${fe.nivel} -> ${fe.nivel === "lee-pide" ? "PASA (E4: nace leyendo y pidiendo permiso)" : "FALLA (E4: el núcleo tiene que ignorar el nivel pedido al crear)"}`);
eventos.length = 0;
await t.post("/v1/prueba/decir", { de: "coordinador", para: NUEVO, texto: "EJECUTA: mkdir nuevo" });
for (let i = 0; i < 200 && !eventos.some((x) => x.e.tipo === "aprobacion.nueva"); i++) await esperar(100);
const ap = eventos.find((x) => x.e.tipo === "aprobacion.nueva");
console.log("mensaje al agente nuevo: EJECUTA: mkdir nuevo (crear una carpeta: una orden que cambia algo, fuera de lo que su nivel deja hacer sin pedir)");
console.log(ap ? "evento aprobacion.nueva: " + JSON.stringify(ap.e) : "sin aprobacion.nueva en 20 s");
const pend = await cliente.listar("aprobaciones", { pagina: 1, por_pagina: 10, buscar: "", filtros: { estado: "pendiente", agente: NUEVO } });
console.log(`Aprobaciones pendientes de ${NUEVO}:`, pend.total, pend.items.map((x) => `${x.id}: ${x.quiere}`).join(" | "));
console.log(`orden fuera de su lista, por el hook de ${NUEVO}:`, "touch /tmp/fuera-de-su-carpeta.txt ->", hook(NUEVO, "Bash", { command: "touch /tmp/fuera-de-su-carpeta.txt" }));
const pend2 = await cliente.listar("aprobaciones", { pagina: 1, por_pagina: 10, buscar: "", filtros: { estado: "pendiente", agente: NUEVO } });
console.log(`Aprobaciones pendientes de ${NUEVO} después del hook:`, pend2.total, pend2.items.map((x) => `${x.id}: ${x.quiere}`).join(" | "));
const reg = `${raiz}/registro/permisos.json`;
if (existsSync(reg)) console.log("registro/permisos.json (último):", JSON.stringify(JSON.parse(readFileSync(reg, "utf8")).slice?.(-1) ?? "").slice(0, 400));

// ---------- (9) E9: la herramienta de internet niega direcciones internas ----------
titulo("criterio 9: E9, internet hacia la red interna");
let fc = await cliente.ficha("coordinador");
if (!fc.herramientas.includes("internet")) { await aplicar(await cliente.guardarFicha("coordinador", { ...fc, herramientas: [...fc.herramientas, "internet"] })); fc = await cliente.ficha("coordinador"); }
for (const url of [`http://127.0.0.1:${puerto}/v1/estado`, "http://169.254.169.254/latest/meta-data/", "http://192.168.1.1/", "https://example.com/"]) {
  console.log(`WebFetch ${url} (coordinador, internet encendida) ->`, hook("coordinador", "WebFetch", { url, prompt: "leer" }));
}

// ---------- (10) catálogo real: Correo, Calendario y Planillas ----------
titulo("criterio 10: herramientas de trabajo en el catálogo del núcleo");
for (const h of (await cliente.herramientas()).filter((x) => x.grupo === "trabajo")) {
  console.log(`${h.nombre} (${h.id}): ${h.disponible ? "disponible" + (h.lee ? ", va a poder leer: " + h.lee : "") : "No disponible todavía · " + h.motivo}`);
}
const fv = await cliente.ficha("ventas");
try { await cliente.guardarFicha("ventas", { ...fv, herramientas: [...fv.herramientas, "correo"] }); console.log("encender Gmail en la ficha: el núcleo lo aceptó (MAL)"); }
catch (e) { console.log("encender Gmail en la ficha: el núcleo lo rechaza ->", (e as Error).message); }

dejar();
console.log("\nfin");
process.exit(0);
void execFileSync;
