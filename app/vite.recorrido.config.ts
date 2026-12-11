// Compila la página de captura del recorrido (fase 11b) a un script clásico (IIFE), para abrirla como archivo sin servidor.
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  define: { "process.env.NODE_ENV": '"production"' },
  build: {
    outDir: "salida/captura-recorrido", emptyOutDir: true, target: "safari16", minify: true, sourcemap: false, copyPublicDir: false,
    lib: { entry: "src/recorrido/captura-entrada.tsx", formats: ["iife"], name: "CapturaRecorrido", fileName: () => "recorrido.js" },
  },
});
