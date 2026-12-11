/** De los enlaces a2a del equipo a las líneas del mapa: pares que se hablaron hoy, con 3 grosores según cuánto (DISENO 5.1). */
export interface Charla { a: string; b: string; hoy: number; asunto: string; nivel: 1 | 2 | 3 }
export interface EnlaceAgente { nombre: string; enlaces: { a: string; mensajes_hoy: number; ultimo: string | null }[] }

export const MAX_CHARLAS = 30;
export function nivel(hoy: number): 1 | 2 | 3 { return hoy >= 15 ? 3 : hoy >= 5 ? 2 : 1; }

export function charlasDe(agentes: EnlaceAgente[], visibles: Set<string>): Charla[] {
  const pares = new Map<string, Charla>();
  for (const ag of agentes) for (const e of ag.enlaces) {
    if (!visibles.has(ag.nombre) || !visibles.has(e.a) || ag.nombre === e.a || e.mensajes_hoy <= 0) continue;
    const [a, b] = [ag.nombre, e.a].sort();
    const k = a + "|" + b, prev = pares.get(k);
    const hoy = (prev?.hoy ?? 0) + e.mensajes_hoy;
    pares.set(k, { a, b, hoy, asunto: e.ultimo ?? prev?.asunto ?? "", nivel: nivel(hoy) });
  }
  return [...pares.values()].sort((x, y) => y.hoy - x.hoy).slice(0, MAX_CHARLAS); // solo los pares que más se hablaron
}
