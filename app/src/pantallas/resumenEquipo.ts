/** Ecosistema isla y app, fase 1: el encabezado de Equipo a pedido (NexOS). Nadie queda prendido, así que contar
 * "despiertos" da cero y asusta: se cuenta cada estado. Lo que necesita al dueño (esperando su OK, sin conexión) va primero.
 * Se calcula con los estados que llegan en vivo, así sigue a los eventos sin volver a pedir el equipo. */
import type { AgenteEquipo } from "../api/esquemas";
import { es, t } from "../textos/es";

const R = es.equipo.resumen;
const ORDEN: [AgenteEquipo["estado"], (n: number) => string][] = [
  ["pide-permiso", (n) => t(R.pidePermiso, { n })],
  ["sin-conexion", (n) => t(R.sinConexion, { n })],
  ["trabajando", (n) => t(R.trabajando, { n })],
  ["esperando", (n) => t(R.esperando, { n })],
  ["listo", (n) => (n === 1 ? R.listo : t(R.listos, { n }))],
  ["pausa", (n) => t(R.pausa, { n })],
];

export function textoResumen(agentes: Pick<AgenteEquipo, "estado">[]): string {
  const total = agentes.length;
  const cabeza = total === 1 ? R.agente : t(R.agentes, { n: total });
  const partes = ORDEN.map(([e, f]) => [agentes.filter((a) => a.estado === e).length, f] as const).filter(([n]) => n > 0).map(([n, f]) => f(n));
  return partes.length ? `${cabeza}: ${partes.join(", ")}` : cabeza;
}

/** Hay algo que necesita al dueño: el encabezado lo marca con el punto de aviso. */
export const necesitaAlDueno = (agentes: Pick<AgenteEquipo, "estado">[]) => agentes.some((a) => a.estado === "pide-permiso" || a.estado === "sin-conexion");
