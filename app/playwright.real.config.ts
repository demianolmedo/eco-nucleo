// Pruebas de la ventana contra el núcleo real en modo de prueba (servicio_de_prueba.py con claude-falso).
// Necesita ECO_PUERTO, ECO_RAIZ y ECO_LLAVE_PRUEBA. La compilación lleva la llave de PRUEBA adentro: va a dist-real/
// (ignorada en git) y se borra al terminar. Nunca se usa con una llave real.
import { defineConfig, devices } from "@playwright/test";
export default defineConfig({
  testDir: "pruebas/real",
  workers: 1,
  reporter: [["list"]],
  use: { baseURL: "http://127.0.0.1:4174", trace: "off" },
  webServer: {
    command: "npx vite build --outDir dist-real && npx vite preview --outDir dist-real --port 4174",
    url: "http://127.0.0.1:4174", reuseExistingServer: false, timeout: 120_000,
    env: { VITE_NUCLEO: "real", VITE_NUCLEO_PUERTO: process.env.ECO_PUERTO ?? "", VITE_NUCLEO_LLAVE: process.env.ECO_LLAVE_PRUEBA ?? "" },
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"], viewport: { width: 1280, height: 800 } } }, { name: "webkit", use: { ...devices["Desktop Safari"], viewport: { width: 1280, height: 800 } } }],
});
