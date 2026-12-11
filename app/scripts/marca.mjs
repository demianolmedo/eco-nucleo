// Copia NOMBRE_APP de src/marca.ts a src-tauri/tauri.conf.json (productName: título de la ventana y nombre del instalador).
// Así el nombre vive en un solo lugar. Corre antes de cada `tauri dev` y `tauri build`.
import { readFileSync, writeFileSync } from "node:fs";
const nombre = /NOMBRE_APP\s*=\s*"([^"]+)"/.exec(readFileSync(new URL("../src/marca.ts", import.meta.url), "utf8"))?.[1];
if (!nombre || !/^[\p{L}\p{N} .-]{1,40}$/u.test(nombre)) { console.error("marca.ts: NOMBRE_APP inválido"); process.exit(1); }
const ruta = new URL("../src-tauri/tauri.conf.json", import.meta.url);
const conf = JSON.parse(readFileSync(ruta, "utf8"));
if (conf.productName !== nombre) {
  conf.productName = nombre;
  writeFileSync(ruta, JSON.stringify(conf, null, 2) + "\n");
  console.log("productName ->", nombre);
} else console.log("productName ya es", nombre);
