/**
 * Paso 6, las primeras tareas (fase 11b): cada una con su interruptor, su título, quién la hace y cuándo corre, en palabras.
 * Son las de la plantilla (de 3 a 5): una lista fija, no pagina. Si se quita un agente, sus tareas no se muestran.
 */
import { Interruptor } from "../../componentes/Interruptor";
import type { Plantilla } from "../../api/esquemas";
import { es, t } from "../../textos/es";
import { cuandoEnPalabras, tareasVisibles, type AgenteBorrador } from "./maquina";

export function Paso6Tareas({ plantilla, agentes, encendidas, alCambiar }: { plantilla: Plantilla; agentes: AgenteBorrador[]; encendidas: string[]; alCambiar(claves: string[]): void }) {
  const visibles = tareasVisibles(plantilla, agentes);
  const nombre = (clave: string) => agentes.find((a) => a.clave === clave)?.nombre_visible || clave;
  if (!visibles.length) return null;
  return (
    <section className="tareas-rubro" aria-labelledby="titulo-tareas">
      <h2 id="titulo-tareas" className="titulo-seccion">{es.asistente.rubro.tareasTitulo}</h2>
      <ul>
        {visibles.map((x) => (
          <li key={x.clave} data-tarea={x.clave}>
            <Interruptor nombre={x.titulo} activo={encendidas.includes(x.clave)}
              alCambiar={(v: boolean) => alCambiar(v ? [...encendidas, x.clave] : encendidas.filter((c) => c !== x.clave))} />
            <span className="texto-tarea"><b>{x.titulo}</b><span className="apoyo">{t(es.asistente.rubro.meta, { agente: nombre(x.agente), cuando: cuandoEnPalabras(x.cron) })}</span></span>
          </li>
        ))}
      </ul>
    </section>
  );
}
