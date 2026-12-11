// Pedido 5 (NexOS): la interfaz servida por el propio servicio del núcleo, sin Tauri y sin llave en la página.
// Compila la interfaz normal (dist-web, ignorada en git) y levanta el servicio de prueba (claude-falso) con --interfaz.
// La prueba pide un pase con `eco servicio pase`, como lo hará el lanzador de NexOS, y abre la ventana con él.
import { defineConfig, devices } from "@playwright/test";
import { randomBytes } from "node:crypto";
// un puerto al azar por corrida: el servicio no reusa direcciones (E1), y uno fijo choca con las conexiones en espera de la anterior
const PUERTO = Number(process.env.ECO_WEB_PUERTO ??= String(20000 + Math.floor(Math.random() * 20000)));
// la configuración se vuelve a evaluar en cada proceso de Playwright: el primero fija estos valores y los demás los heredan
const INFO = (process.env.ECO_WEB_INFO ??= `/tmp/claude-501/eco-web-info-${process.pid}.json`);
// la llave del dueño de PRUEBA: la página no la ve; solo la usa la prueba para leer la API
const llave = (process.env.ECO_LLAVE_PRUEBA ??= randomBytes(24).toString("hex"));
export default defineConfig({
  testDir: "pruebas/web",
  globalTeardown: "./pruebas/web/al-terminar.ts",
  workers: 1,
  reporter: [["list"]],
  use: { baseURL: `http://127.0.0.1:${PUERTO}`, trace: "off" },
  webServer: {
    command: `npx vite build --outDir dist-web && mkdir -p /tmp/claude-501 && exec python3 ../nucleo/pruebas/servicio_de_prueba.py --interfaz dist-web --puerto ${PUERTO}`,
    url: `http://127.0.0.1:${PUERTO}/`, reuseExistingServer: false, timeout: 120_000,
    env: { ECO_LLAVE_PRUEBA: llave, ECO_PRUEBA_INFO: INFO },
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"], viewport: { width: 1280, height: 800 } } }, { name: "webkit", use: { ...devices["Desktop Safari"], viewport: { width: 1280, height: 800 } } }],
});
