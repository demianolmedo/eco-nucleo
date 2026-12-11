/// <reference types="vitest/config" />
import { readFileSync } from "node:fs";
import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";

// El nombre de la app sale de src/marca.ts (un solo lugar); aquí solo se lee para el <title>.
const NOMBRE = /NOMBRE_APP\s*=\s*"([^"]+)"/.exec(readFileSync(new URL("./src/marca.ts", import.meta.url), "utf8"))![1];

// CSP de la vista web. Igual a la de tauri.conf.json; en la compilación también va como <meta>
// para que `vite preview` (donde corren las pruebas de Playwright) aplique la misma regla.
export const CSP =
  "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; " +
  "connect-src 'self' ipc: http://ipc.localhost http://127.0.0.1:*; object-src 'none'; base-uri 'none'; form-action 'none'";
// frame-ancestors no vale en <meta> (el navegador lo ignora y avisa); en Tauri va en tauri.conf.json.

function marcaYCsp(): Plugin {
  return {
    name: "marca-y-csp",
    transformIndexHtml: {
      order: "pre",
      handler(html, ctx) {
        let h = html.replace("%NOMBRE_APP%", NOMBRE);
        if (!ctx.server) h = h.replace("<!--csp-->", `<meta http-equiv="Content-Security-Policy" content="${CSP}">`);
        return h;
      },
    },
  };
}

export default defineConfig({
  plugins: [react(), marcaYCsp()],
  clearScreen: false,
  server: { port: 1420, strictPort: true, host: "127.0.0.1" },
  preview: { port: 4173, strictPort: true, host: "127.0.0.1" },
  build: {
    target: "safari16",
    assetsInlineLimit: 0, // nada de base64: fuentes e imágenes como archivos (R6)
    sourcemap: false,
  },
  test: {
    environment: "jsdom",
    globals: true,
    include: ["src/**/*.test.ts", "src/**/*.test.tsx"],
    setupFiles: ["src/pruebas-setup.ts"],
  },
});
