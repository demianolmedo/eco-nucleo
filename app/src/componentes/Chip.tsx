import { miles } from "../textos/es";

interface Props { texto: string; activo: boolean; alTocar: () => void; cantidad?: number | null }

/** Chip de filtro: aria-pressed y, si sirve, la cantidad con números tabulares. */
export function Chip({ texto, activo, alTocar, cantidad }: Props) {
  return (
    <button type="button" className="chip" aria-pressed={activo} onClick={alTocar}>
      {texto}
      {cantidad != null && <span className="cant">{miles(cantidad)}</span>}
    </button>
  );
}
