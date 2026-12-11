import type { ReactNode } from "react";

/** Tarjeta: se separa con borde, nunca con sombra ni franja de color (DISENO 2.1). */
export function Tarjeta({ titulo, children }: { titulo?: string; children?: ReactNode }) {
  return <article className="tarjeta">{titulo && <h3>{titulo}</h3>}{children}</article>;
}
