/**
 * Paso 6, elegir el rubro (fase 11b). Grilla de 8 tarjetas chicas: los 7 rubros que trae el núcleo y "Otro rubro" (que elige
 * "Equipo chico"). Es una lista fija de 8: no pagina ni busca (R2, excepción escrita).
 */
import type { PlantillaResumen } from "../../api/esquemas";
import { es } from "../../textos/es";
import { OpcionesGrandes } from "./OpcionesGrandes";

export const OTRO = "otro";
export function Paso6Rubro({ plantillas, valor, alElegir }: { plantillas: PlantillaResumen[]; valor: string; alElegir(id: string): void }) {
  return (
    <div className="grilla-rubros">
      <OpcionesGrandes nombre={es.asistente.rubro.momentos.elegir.titular} valor={valor} alElegir={alElegir}
        opciones={[...plantillas.map((p) => ({ valor: p.id, titulo: p.nombre, sub: p.resumen })), { valor: OTRO, titulo: es.asistente.rubro.otroRubro, sub: es.asistente.paso6.equipoChico }]} />
    </div>
  );
}
