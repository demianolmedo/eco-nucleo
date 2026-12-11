import { es } from "../textos/es";
import { Chip } from "./Chip";

export interface OpcionFiltro { valor: string; texto: string }
export interface DefFiltro { id: string; tipo: "chips" | "select"; titulo: string; opciones: OpcionFiltro[]; contar?: boolean }

interface Props {
  filtros: DefFiltro[]; valores: Record<string, string>; conteos?: Record<string, Record<string, number>>;
  alCambiar: (id: string, valor: string | null) => void;
}

/** Filtros como chips visibles (con cantidad si sirve) y desplegables para campos con muchas opciones. */
export function Filtros({ filtros, valores, conteos, alCambiar }: Props) {
  return (
    <div className="filtros" role="group" aria-label={es.extra.filtros}>
      {filtros.map((f) => f.tipo === "chips"
        ? f.opciones.map((o) => (
            <Chip key={f.id + o.valor} texto={o.texto} activo={valores[f.id] === o.valor}
              cantidad={f.contar ? (conteos?.[f.id]?.[o.valor] ?? 0) : null}
              alTocar={() => alCambiar(f.id, valores[f.id] === o.valor ? null : o.valor)} />
          ))
        : (
          <label key={f.id} className="chip desplegable">
            <span className="solo-lector">{f.titulo}</span>
            <select value={valores[f.id] ?? ""} onChange={(e) => alCambiar(f.id, e.target.value || null)}>
              <option value="">{f.titulo}</option>
              {f.opciones.map((o) => <option key={o.valor} value={o.valor}>{o.texto}</option>)}
            </select>
          </label>
        ))}
    </div>
  );
}
