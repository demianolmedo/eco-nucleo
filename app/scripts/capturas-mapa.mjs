// Capturas del mapa con 1 a 6, 12 y 20 agentes a 1280x800, más un control de encimado: cajas de cada puesto (piezas de su
// grupo) y de cada rótulo; dos cajas de agentes distintos que se cruzan más de 4 px cuentan como encimadas.
// Uso: node scripts/capturas-mapa.mjs [carpeta]   (antes: npm run captura, que deja el script en salida/captura/)
import { chromium } from "@playwright/test";
import { fileURLToPath } from "node:url";
const salida = process.argv[2] ?? "salida/capturas-mapa";
const pagina = new URL("../src/mapa/captura.html", import.meta.url).href;
const b = await chromium.launch();
let fallas = 0;
for (const n of [1, 2, 3, 4, 5, 6, 12, 13, 20]) {
  const p = await b.newPage({ viewport: { width: 1280, height: 800 } });
  await p.goto(`${pagina}?captura=1&app&agentes=${n}`);
  await p.waitForFunction(() => window.__piezas && window.__piezas.total > 0);
  await p.evaluate(() => { window.__piezas.seek(3.4); });
  await p.waitForTimeout(400);
  const r = await p.evaluate(() => {
    const cajas = [];
    const grupos = new Set([...document.querySelectorAll("[data-pieza]")].map((e) => e.getAttribute("data-grupo")));
    for (const g of grupos) {
      if (["base", "conectores", "cerebro", ""].includes(g)) continue;
      const rs = [...document.querySelectorAll(`[data-grupo="${g}"]`)].map((e) => e.getBoundingClientRect()).filter((x) => x.width);
      if (!rs.length) continue;
      cajas.push({ quien: g, tipo: "puesto", x0: Math.min(...rs.map((x) => x.left)), y0: Math.min(...rs.map((x) => x.top)), x1: Math.max(...rs.map((x) => x.right)), y1: Math.max(...rs.map((x) => x.bottom)) });
    }
    for (const el of document.querySelectorAll(".rotulo[data-agente]")) { const x = el.getBoundingClientRect(); cajas.push({ quien: el.getAttribute("data-agente"), tipo: "rótulo", x0: x.left, y0: x.top, x1: x.right, y1: x.bottom }); }
    const mas = document.querySelector(".mas-agentes"); if (mas) { const x = mas.getBoundingClientRect(); cajas.push({ quien: "mas", tipo: "rótulo", x0: x.left, y0: x.top, x1: x.right, y1: x.bottom }); }
    const cer = document.querySelector(".rotulo.cerebro"); if (cer) { const x = cer.getBoundingClientRect(); cajas.push({ quien: "cerebro", tipo: "rótulo", x0: x.left, y0: x.top, x1: x.right, y1: x.bottom }); }
    const enc = [];
    for (let i = 0; i < cajas.length; i++) for (let j = i + 1; j < cajas.length; j++) {
      const a = cajas[i], c = cajas[j]; if (a.quien === c.quien) continue;
      const w = Math.min(a.x1, c.x1) - Math.max(a.x0, c.x0), h = Math.min(a.y1, c.y1) - Math.max(a.y0, c.y0);
      if (w > 4 && h > 4) enc.push(`${a.tipo} ${a.quien} con ${c.tipo} ${c.quien} (${Math.round(w)}x${Math.round(h)} px)`);
    }
    const fuera = cajas.filter((c) => c.x0 < 0 || c.y0 < 0 || c.x1 > innerWidth || c.y1 > innerHeight).map((c) => `${c.tipo} ${c.quien}`);
    const masEl = document.querySelector(".mas-agentes");
    return { piezas: window.__piezas.total, puestos: document.querySelectorAll(".rotulo[data-agente]").length, enc, fuera, mas: masEl ? masEl.textContent + " (" + masEl.getAttribute("aria-label") + ")" : "sin rótulo de más", orden: [...document.querySelectorAll(".rotulo[data-agente]")].map((e) => e.getAttribute("aria-label")).join("; ") };
  });
  const ruta = `${salida}/mapa-${String(n).padStart(2, "0")}-agentes.png`;
  await p.screenshot({ path: ruta });
  const ok = !r.enc.length && !r.fuera.length;
  if (!ok) fallas++;
  console.log(`${n} agentes: ${r.puestos} puestos dibujados, ${r.piezas} piezas, encimados ${r.enc.length}, cortados ${r.fuera.length} -> ${fileURLToPath(new URL("../" + ruta, import.meta.url))}`);
  if (n > 12) { console.log("   rótulo: " + r.mas); console.log("   dibujados: " + r.orden); }
  for (const e of [...r.enc, ...r.fuera.map((f) => "cortado: " + f)]) console.log("   " + e);
  await p.close();
}
await b.close();
process.exit(fallas ? 1 : 0);
