/**
 * Posiciones fijas de los puestos para 1 a 12 agentes (DISENO 5.4), en (u, v): u = x - y (izquierda-derecha), v = x + y (profundidad).
 * El cerebro va al centro, en (0, 24). El primero de la lista (el coordinador) va atrás; los demás, en arcos al frente.
 * De 1 a 5, las de la maqueta aprobada. De 6 a 12, sobre una elipse alrededor del cerebro, medida en píxeles de pantalla
 * (1 u = 22,5 px y 1 v = 13 px a escala 26) para que los rótulos tengan lugar.
 */
export type UV = [number, number];
export const CEREBRO: UV = [0, 24];
export const MAX_PUESTOS = 12;

const FIJAS: Record<number, UV[]> = {
  1: [[0, 10]],
  2: [[0, 10], [-12, 24]],
  3: [[0, 10], [-12, 24], [12, 24]],
  4: [[0, 8], [-13, 24], [13, 24], [0, 40]],
  5: [[0, 8], [-15, 22], [15, 22], [-6, 40], [6, 40]],
};

function elipse(n: number): UV[] {
  const rx = 380 + 18 * n, ry = 250 + 14 * n; // px de pantalla
  const res: UV[] = [];
  for (let i = 0; i < n; i++) {
    const ang = -Math.PI / 2 + (i * 2 * Math.PI) / n; // el primero arriba (atrás)
    const X = rx * Math.cos(ang), Y = ry * Math.sin(ang);
    res.push([Math.round((X / 22.5) * 2) / 2, Math.round((CEREBRO[1] + Y / 13) * 2) / 2]);
  }
  return res;
}

export function posiciones(n: number): UV[] {
  const k = Math.max(0, Math.min(MAX_PUESTOS, n));
  if (k === 0) return [];
  return FIJAS[k] ?? elipse(k);
}

/** Sitios libres de la maqueta, entre los puestos y el cerebro (para 0 a 5 agentes). */
const SITIOS: UV[] = [[-7, 14], [7, 14], [-7, 34], [7, 34]];
const lejos = (p: UV, de: UV[], d: number) => de.every((q) => Math.abs(p[0] - q[0]) + Math.abs(p[1] - q[1]) >= d);

/**
 * Sitios libres de la base (contorno punteado, donde llega un agente nuevo). Hasta 5 agentes: los de la maqueta que no pisan un puesto.
 * Con 6 a 11: un sitio, el punto de la elipse de n+1 más alejado de los puestos. Con 12: ninguno.
 */
export function sitiosLibres(n: number): UV[] {
  if (n >= MAX_PUESTOS) return [];
  const ocupadas = posiciones(n);
  if (n <= 5) return SITIOS.filter((s) => lejos(s, ocupadas, 8));
  const candidatos = posiciones(n + 1);
  let mejor = candidatos[0], dm = -1;
  for (const c of candidatos) { const d = Math.min(...ocupadas.map((q) => Math.hypot((c[0] - q[0]) * 22.5, (c[1] - q[1]) * 13))); if (d > dm) { dm = d; mejor = c; } }
  return [mejor];
}

export const xy = (uv: UV): [number, number] => [(uv[0] + uv[1]) / 2, (uv[1] - uv[0]) / 2];
