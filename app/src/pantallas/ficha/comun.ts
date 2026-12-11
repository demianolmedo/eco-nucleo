import type { Cliente } from "../../api/cliente";
import type { Ficha } from "../../api/esquemas";

/** Lo que recibe cada pestaña de la ficha. */
export interface PropsPestana {
  ficha: Ficha;
  cambiar(f: (b: Ficha) => Ficha): void;
  nombre: string | null;          // null en un borrador nuevo
  cliente: Cliente;
  hayOtroCoordinador: boolean;
}
