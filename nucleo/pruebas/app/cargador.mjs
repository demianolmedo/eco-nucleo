// Cargador para la prueba del criterio 7: resuelve los import sin extensión del código de la app (./doble -> ./doble.ts)
// y transpila el TypeScript con el compilador que ya trae app/node_modules (no instala nada). Solo lee app/.
import { registerHooks, createRequire } from "node:module";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
const ts = createRequire(new URL("../../../app/package.json", import.meta.url))("typescript");
registerHooks({
  resolve(especificador, contexto, siguiente) {
    try { return siguiente(especificador, contexto); }
    catch (e) {
      if (especificador.startsWith(".") && !/\.[cm]?[tj]s$/.test(especificador)) return siguiente(especificador + ".ts", contexto);
      throw e;
    }
  },
  load(url, contexto, siguiente) {
    if (!/\.m?ts$/.test(url)) return siguiente(url, contexto);
    const fuente = readFileSync(fileURLToPath(url), "utf8");
    const js = ts.transpileModule(fuente, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
    return { format: "module", source: js, shortCircuit: true };
  },
});
