// Mide el contraste WCAG 2.x de cada par de tokens de src/diseno/tokens.css, en claro y en oscuro,
// y escribe la tabla en src/diseno/CONTRASTE.md. Texto: mínimo 4,5:1. Bordes de controles, íconos y puntos: 3:1 (DISENO 2.1 y 6).
import { readFileSync, writeFileSync } from "node:fs";
const css = readFileSync(new URL("../src/diseno/tokens.css", import.meta.url), "utf8");
function bloque(re) { const m = re.exec(css); if (!m) throw new Error("bloque no encontrado"); return Object.fromEntries([...m[1].matchAll(/--([a-z0-9-]+):\s*(#[0-9A-Fa-f]{6})/g)].map((x) => [x[1], x[2]])); }
const claro = bloque(/:root\s*\{([\s\S]*?)\n\}/);
const oscuro = { ...claro, ...bloque(/:root\[data-modo="oscuro"\]\s*\{([\s\S]*?)\n\}/) };
const lin = (c) => { c /= 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
const lum = (h) => { const n = parseInt(h.slice(1), 16); return 0.2126 * lin(n >> 16) + 0.7152 * lin((n >> 8) & 255) + 0.0722 * lin(n & 255); };
const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
const PARES = [
  ["texto", "fondo", "texto"], ["texto", "superficie", "texto"], ["texto", "superficie-2", "texto"],
  ["texto-2", "fondo", "texto"], ["texto-2", "superficie", "texto"], ["texto-2", "superficie-2", "texto"],
  ["azul", "fondo", "texto"], ["azul", "superficie", "texto"], ["azul", "superficie-2", "texto"],
  ["acento-texto", "superficie", "texto"], ["acento-texto", "fondo", "texto"],
  ["sobre-acento", "acento", "texto"],
  ["error", "superficie", "texto"], ["error", "fondo", "texto"],
  ["ok", "superficie", "no-texto"], ["aviso", "superficie", "no-texto"], ["acento-punto", "superficie", "no-texto"], ["acento-punto", "fondo", "no-texto"],
  ["foco", "fondo", "no-texto"], ["foco", "superficie", "no-texto"],
  ["borde-control", "superficie", "no-texto"], ["borde-control", "fondo", "no-texto"], ["borde-control", "superficie-2", "no-texto"],
  ["borde", "superficie", "separador"], ["borde", "fondo", "separador"],
];
let md = "# Contraste de los tokens\n\nGenerado por `npm run contraste` (scripts/contraste.mjs) desde `src/diseno/tokens.css`. Fórmula WCAG 2.x.\n" +
  "Mínimo: 4,5:1 para texto; 3:1 para bordes de controles, íconos, puntos y anillo de foco (WCAG 1.4.11).\n" +
  "`--borde` solo separa tarjetas y filas: es decorativo y WCAG 1.4.11 no le pide mínimo; el contorno de los controles usa `--borde-control`.\n\n" +
  "| Primer plano | Fondo | Uso | Claro | Oscuro | Mínimo | Resultado |\n|---|---|---|---|---|---|---|\n";
const fallas = [];
for (const [a, b, uso] of PARES) {
  const rc = ratio(claro[a], claro[b]), ro = ratio(oscuro[a], oscuro[b]), min = uso === "texto" ? 4.5 : uso === "separador" ? 0 : 3;
  const ok = rc >= min && ro >= min;
  if (!ok) fallas.push(`${a} sobre ${b}: claro ${rc.toFixed(2)}, oscuro ${ro.toFixed(2)} (mínimo ${min})`);
  const f = (r) => r.toFixed(2).replace(".", ",") + ":1";
  md += `| \`--${a}\` | \`--${b}\` | ${uso} | ${f(rc)} ${claro[a]}/${claro[b]} | ${f(ro)} ${oscuro[a]}/${oscuro[b]} | ${min ? String(min).replace(".", ",") + ":1" : "no aplica"} | ${uso === "separador" ? "decorativo" : ok ? "pasa" : "NO PASA"} |\n`;
}
md += fallas.length ? "\n## Pares que no llegan\n\n" + fallas.map((x) => "- " + x).join("\n") + "\n\nNo se cambió ningún token: el ajuste se propone en el informe para que lo decida el dueño (DISENO 2.1: se ajusta el token, no la regla).\n" : "\nTodos los pares pasan.\n";
if (process.argv.includes("--verificar")) { console.log(fallas.length ? fallas.join("\n") : "contraste: todos los pares pasan"); process.exit(fallas.length ? 1 : 0); }
writeFileSync(new URL("../src/diseno/CONTRASTE.md", import.meta.url), md);
console.log(md);
