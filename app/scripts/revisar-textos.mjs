// Ningún texto suelto en componentes ni pantallas (criterio 6 del encargo) y el nombre de la app solo en src/marca.ts.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
const src = new URL("../src/", import.meta.url).pathname;
function archivos(d) { return readdirSync(d).flatMap((f) => { const p = join(d, f); return statSync(p).isDirectory() ? archivos(p) : [p]; }); }
const nombre = /NOMBRE_APP\s*=\s*"([^"]+)"/.exec(readFileSync(join(src, "marca.ts"), "utf8"))[1];
let fallas = 0;
for (const f of archivos(src)) {
  const t = readFileSync(f, "utf8");
  if (!f.endsWith("marca.ts") && t.includes(nombre)) { console.log(`nombre de la app escrito a mano: ${f}`); fallas++; }
  if (/\/(componentes|pantallas)\//.test(f)) t.split("\n").forEach((l, i) => { if (/>[A-Za-zÁÉÍÓÚáéíóúñ ]{4,}</.test(l)) { console.log(`texto suelto: ${f}:${i + 1}: ${l.trim()}`); fallas++; } });
}
console.log(fallas ? `${fallas} problemas` : "0 textos sueltos; el nombre de la app solo en src/marca.ts");
process.exit(fallas ? 1 : 0);
