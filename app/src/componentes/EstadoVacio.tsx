import { Boton } from "./Boton";

/** Vacío con la causa y la acción (R2). */
export function EstadoVacio({ titulo, accion }: { titulo: string; accion?: { texto: string; alHacer: () => void; principal?: boolean } }) {
  return (
    <div className="vacio">
      <h2>{titulo}</h2>
      {accion && <Boton variante={accion.principal === false ? "normal" : "principal"} onClick={accion.alHacer}>{accion.texto}</Boton>}
    </div>
  );
}
