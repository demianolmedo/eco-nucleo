// Capturas de la fase 6 (Equipo y ficha) para revisar a ojo y para la crítica de impeccable. Solo Chromium (ver capturas.mjs).
import { chromium } from "@playwright/test";
const salida = process.argv[2] ?? "salida/capturas-f6";
const b = await chromium.launch();
const tomas = [
  ["01-equipo-claro", 1280, "light", "#/equipo"], ["02-equipo-oscuro", 1280, "dark", "#/equipo"],
  ["03-ficha-identidad", 1280, "light", "#/equipo?agente=ventas"], ["04-ficha-rol", 1280, "light", "#/equipo?agente=ventas&pestana=rol"],
  ["05-ficha-memoria", 1280, "dark", "#/equipo?agente=ventas&pestana=memoria"], ["06-ficha-herramientas", 1280, "light", "#/equipo?agente=ventas&pestana=herramientas"],
  ["07-ficha-permisos", 1280, "dark", "#/equipo?agente=ventas&pestana=permisos"], ["08-ficha-canal", 1280, "light", "#/equipo?agente=coordinador&pestana=canal"],
  ["09-borrador", 1280, "dark", "#/equipo?borrador=nuevo"], ["10-lista", 1280, "light", "#/equipo?vista=lista"],
  ["11-equipo-480", 480, "dark", "#/equipo"], ["12-ficha-480", 480, "light", "#/equipo?agente=ventas&pestana=herramientas"],
  ["13-papelera", 1280, "light", "#/ajustes"], ["14-equipo-20", 1280, "dark", "#/equipo?agentes=20"],
];
for (const [n, w, modo, hash] of tomas) {
  const p = await b.newPage({ viewport: { width: w, height: 800 }, colorScheme: modo });
  await p.goto("http://127.0.0.1:4173/" + hash); await p.waitForTimeout(3300);
  await p.screenshot({ path: `${salida}/${n}.png` }); await p.close();
}
await b.close(); console.log("capturas en", salida);
