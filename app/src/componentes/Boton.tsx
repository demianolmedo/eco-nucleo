import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Icono, type NombreIcono } from "./Icono";

type Variante = "normal" | "principal" | "fantasma" | "peligro";
interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  variante?: Variante; chico?: boolean; icono?: NombreIcono; soloIcono?: boolean; ocupado?: boolean; children?: ReactNode;
}

/** Botón de 1 a 3 palabras (R5). Con `soloIcono`, el texto va en aria-label. `ocupado` bloquea y muestra un indicador. */
export function Boton({ variante = "normal", chico, icono, soloIcono, ocupado, className, children, type = "button", disabled, ...resto }: Props) {
  const clases = ["boton", variante !== "normal" && variante, chico && "chico", soloIcono && "icono", className].filter(Boolean).join(" ");
  return (
    <button type={type} className={clases} disabled={disabled || ocupado} aria-busy={ocupado || undefined} {...resto}>
      {ocupado ? <span className="ocupado" aria-hidden="true" /> : icono ? <Icono nombre={icono} /> : null}
      {!soloIcono && children}
    </button>
  );
}
