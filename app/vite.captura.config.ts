// Compila la página de captura del mapa a un script clásico (IIFE), para abrirla como archivo sin servidor.
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  define: { "process.env.NODE_ENV": '"production"' },
  build: {
    outDir: "salida/captura", emptyOutDir: true, target: "safari16", minify: true, sourcemap: false, copyPublicDir: false,
    lib: { entry: "src/mapa/captura-entrada.tsx", formats: ["iife"], name: "CapturaMapa", fileName: () => "captura.js" },
  },
});
