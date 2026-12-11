/**
 * Qué permite cada proveedor (DISENO 4.9). Tabla fija de 3 usos por 3 motores: no pagina ni busca porque nunca crece
 * (R2, excepción escrita). El contenido sale de la propuesta 3.3 y se revisa con cada versión. Sin consejos legales propios:
 * cada celda remite a las condiciones oficiales.
 */
import { useEffect, useState } from "react";
import type { Cliente } from "../api/cliente";
import { es } from "../textos/es";

const P = es.extra.proveedores;
/** [Claude Code, Codex, Antigravity] por fila, en el orden de P.filas.
 * Antigravity (NexOS 10g, condiciones leídas el 8-dic-2026 en antigravity.google/terms y docs/faq): con tu cuenta personal
 * se permite usar agy sin modificar, también sin pantalla (headless) y desde otra interfaz; NO compartir una cuenta entre
 * varias personas. Por eso "Mi equipo también" va con clave (o una cuenta por persona). */
const CELDAS: [string, string, string][] = [[P.tuPlan, P.tuPlan, P.tuPlan], [P.clave, P.clave, P.clave], [P.consulta, P.clave, P.tuPlan]];
const CONDICIONES = {
  claude: "https://code.claude.com/docs/en/legal-and-compliance",
  codex: "https://openai.com/policies/terms-of-use/",
  antigravity: "https://antigravity.google/terms",
} as const;

/** `conAntigravity`: en NexOS, solo si el núcleo lo ofrece (el panel trae su conexión); en la app de escritorio, siempre. */
export function TablaProveedores({ conAntigravity = true }: { conAntigravity?: boolean }) {
  const cols = conAntigravity ? 3 : 2;
  return (
    <div className="tarjeta tabla-proveedores">
      <table className="tabla">
        <caption className="solo-lector">{es.asistente.paso3.enlace}</caption>
        <thead><tr><th scope="col"><span className="solo-lector">{P.uso}</span></th><th scope="col">{es.extra.motores.claude.nombre}</th><th scope="col">{es.extra.motores.codex.nombre}</th>{cols === 3 && <th scope="col">{es.extra.motores.antigravity.nombre}</th>}</tr></thead>
        <tbody>{P.filas.map((f, i) => <tr key={f}><th scope="row">{f}</th>{CELDAS[i].slice(0, cols).map((c, j) => <td key={j}>{c}</td>)}</tr>)}</tbody>
      </table>
      <p className="apoyo">{es.extra.condiciones}: <a className="enlace" href={CONDICIONES.claude} target="_blank" rel="noopener noreferrer">{es.extra.motores.claude.de.replace(/^de /, "")}</a> · <a className="enlace" href={CONDICIONES.codex} target="_blank" rel="noopener noreferrer">{es.extra.motores.codex.de.replace(/^de /, "")}</a>{cols === 3 && <> · <a className="enlace" href={CONDICIONES.antigravity} target="_blank" rel="noopener noreferrer">{es.extra.motores.antigravity.de.replace(/^de /, "")}</a></>}</p>
    </div>
  );
}

/** La misma tabla como pantalla propia (se abre desde Cuentas y desde el paso 3). */
export function Proveedores({ cliente }: { cliente: Cliente }) {
  // NexOS: Antigravity solo si el núcleo lo ofrece (GET /v1/motores?todos=1); en la app de escritorio, siempre
  const [conAg, setConAg] = useState<boolean | null>(null);
  useEffect(() => {
    let vivo = true;
    cliente.estado().then((e) => (e.isla ? cliente.motoresTodos().then((ms) => ms.some((m) => m.id === "antigravity")) : true))
      .then((v) => { if (vivo) setConAg(v); }).catch(() => { if (vivo) setConAg(true); });
    return () => { vivo = false; };
  }, [cliente]);
  return (
    <div className="cascaron">
      {conAg !== null && <TablaProveedores conAntigravity={conAg} />}
    </div>
  );
}
