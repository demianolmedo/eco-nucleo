// Al terminar las pruebas del modo web: Playwright corta el servicio de prueba de golpe y su cierre ordenado no corre.
// Aquí se apagan las sesiones de esa raíz (anfitrión y claude-falso) y se borra la carpeta temporal, para no dejar nada vivo
// que se cruce con la prueba de punta a punta.
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync, rmSync } from "node:fs";
import { dirname } from "node:path";

export default function alTerminar() {
  const archivo = process.env.ECO_WEB_INFO;
  if (!archivo || !existsSync(archivo)) return;
  const { raiz } = JSON.parse(readFileSync(archivo, "utf8")) as { raiz: string };
  try {
    execFileSync("python3", ["-c", "import sys; sys.path.insert(0, '../nucleo')\nfrom eco_kit.comun import config, sesiones\nsesiones.apagar(config.cargar(sys.argv[1]))", raiz],
      { env: { ...process.env, ECO_RAIZ: raiz }, stdio: "ignore", timeout: 30_000 });
  } catch { /* si ya estaba apagado, nada que hacer */ }
  if (/eco-servicio-prueba-[^/]+\/raiz$/.test(raiz)) rmSync(dirname(raiz), { recursive: true, force: true });
  rmSync(archivo, { force: true });
}
