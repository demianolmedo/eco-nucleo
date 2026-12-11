import { defineConfig, devices } from "@playwright/test";

// Navegadores ya descargados en ~/Library/Caches/ms-playwright (chromium-1254 y webkit-2388, de Playwright 1.65.0). No se baja ninguno.
export default defineConfig({
  testDir: "pruebas",
  testIgnore: ["real/**", "web/**"], // pruebas/real/ y pruebas/web/ corren aparte, contra el núcleo real (playwright.real.config.ts y playwright.web.config.ts)
  fullyParallel: true,
  retries: 0,
  reporter: [["list"]],
  use: { baseURL: "http://127.0.0.1:4173", trace: "off" },
  webServer: { command: "npx vite build && npx vite preview", url: "http://127.0.0.1:4173", reuseExistingServer: false, timeout: 120_000 },
  projects: [
    { name: "chromium", use: { ...devices["Desktop Chrome"] } },
    { name: "webkit", use: { ...devices["Desktop Safari"] } },
  ],
});
