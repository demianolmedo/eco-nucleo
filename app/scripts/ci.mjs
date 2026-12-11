// CI local (`npm run ci`): corre todas las compuertas de la fase 2 en orden y corta con código 1 a la primera que falla.
// Igual que .github/workflows/, pero en esta Mac: los minutos de GitHub Actions están al borde del cupo.
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const app = join(dirname(fileURLToPath(import.meta.url)), "..");
const raiz = join(app, "..");
const cargoHome = join(raiz, "herramientas", "cargo");
const env = { ...process.env, RUSTUP_HOME: join(raiz, "herramientas", "rustup"), CARGO_HOME: cargoHome, PATH: join(cargoHome, "bin") + ":" + process.env.PATH, PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD: "1" };

const pasos = [
  ["tipos", "npx", ["tsc", "--noEmit"], app],
  ["pruebas", "npx", ["vitest", "run"], app],
  ["textos sueltos", "node", ["scripts/revisar-textos.mjs"], app],
  ["contraste", "node", ["scripts/contraste.mjs", "--verificar"], app],
  ["gitleaks", "gitleaks", ["detect", "--source", raiz, "--no-banner", "--redact"], raiz],
  ["semgrep", "semgrep", ["scan", "--error", "--metrics=off", "--disable-version-check", "--quiet", "--config", ".semgrep.yml", "--config", "p/typescript", "--config", "p/react", "--config", "p/secrets", "--config", "p/rust", "app/"], raiz],
  ["npm audit", "npm", ["audit", "--audit-level=high"], app],
  ["cargo audit", "cargo", ["audit"], join(app, "src-tauri")],
  ["cargo test", "cargo", ["test", "--quiet"], join(app, "src-tauri")],
  ["playwright", "npx", ["playwright", "test", "--project=webkit", "--project=chromium"], app],
];
for (const [nombre, cmd, args, cwd] of pasos) {
  process.stdout.write(`\n=== ${nombre} ===\n`);
  const r = spawnSync(cmd, args, { cwd, env, stdio: "inherit" });
  if (r.status !== 0) { console.error(`\nCI: falló "${nombre}" (código ${r.status ?? r.error})`); process.exit(1); }
}
console.log("\nCI: todas las compuertas pasaron.");
