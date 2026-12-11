import { Brain, CalendarClock, CalendarDays, Database, Folder, Globe, Mail, MessagesSquare, Sheet, Table, Wrench, type LucideIcon } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import type { Herramienta } from "../../api/esquemas";
import { Buscador } from "../../componentes/Buscador";
import { Boton } from "../../componentes/Boton";
import { EstadoError } from "../../componentes/EstadoError";
import { Interruptor } from "../../componentes/Interruptor";
import { es, t } from "../../textos/es";
import { normalizar } from "../../util/texto";
import type { PropsPestana } from "./comun";

const ICONO: Record<string, LucideIcon> = {
  carpeta: Folder, internet: Globe, "memoria-empresa": Brain, a2a: MessagesSquare, tareas: CalendarClock, "base-datos": Database,
  calendario: CalendarDays, planillas: Sheet, correo: Mail, outlook: Mail, excel: Table,
};
const GRUPOS = [["basicas", es.equipo.herramientas.basicas], ["trabajo", es.equipo.herramientas.trabajo], ["datos", es.equipo.herramientas.datos]] as const;

/**
 * Herramientas: un interruptor por herramienta, desde el catálogo, agrupadas y con buscador.
 * Las que no pasaron la revisión S12 (Gmail, Outlook, Excel) se ven apagadas y bloqueadas con su motivo.
 * El catálogo es corto (11 hoy): la búsqueda alcanza y no pagina.
 */
export function Herramientas({ ficha, cambiar, cliente }: PropsPestana) {
  const [cat, setCat] = useState<Herramienta[] | null>(null);
  const [error, setError] = useState(false);
  const [q, setQ] = useState("");
  const cargar = () => { setError(false); cliente.herramientas().then(setCat).catch(() => setError(true)); };
  useEffect(cargar, [cliente]); // eslint-disable-line react-hooks/exhaustive-deps
  const visibles = useMemo(() => (cat ?? []).filter((h) => !q || normalizar(h.nombre + " " + (h.que ?? "")).includes(normalizar(q))), [cat, q]);
  if (error) return <EstadoError texto={es.errores.carga} alReintentar={cargar} />;
  if (!cat) return <p className="apoyo" aria-busy="true"><span className="esq w1" /></p>;
  return (
    <div className="grupo-campos">
      <Buscador valor={q} alCambiar={setQ} placeholder={es.equipo.herramientas.buscar} />
      {visibles.length === 0 && <div className="vacio"><h2>{es.extra.sinHerramientas}</h2><Boton onClick={() => setQ("")}>{es.listados.limpiar}</Boton></div>}
      {GRUPOS.map(([g, titulo]) => {
        const hs = visibles.filter((h) => h.grupo === g); if (!hs.length) return null;
        return (
          <section key={g} className="sub-seccion" aria-label={titulo}>
            <span className="titulo-seccion">{titulo}{g === "datos" && <span className="marca-tipo">{es.equipo.herramientas.soloLectura}</span>}</span>
            <div className="herramientas">
              {hs.map((h) => {
                const on = ficha.herramientas.includes(h.id);
                return (
                  <div key={h.id} className={"herramienta" + (h.disponible ? "" : " bloqueada")} data-herramienta={h.id}>
                    {(() => { const I = ICONO[h.id] ?? Wrench; return <I className="ico g" size={20} strokeWidth={1.5} aria-hidden="true" />; })()}
                    <div>
                      <div className="nombre">{h.nombre}{!h.disponible && <span className="marca-tipo">{es.equipo.herramientas.noDisponible}</span>}</div>
                      {h.disponible ? <div className="que">{h.que}</div> : <div className="que motivo">{h.motivo}</div>}
                      {on && h.lee && (
                        <div className="conexion">
                          <span>{t(es.equipo.herramientas.leera, { que: h.lee })}</span>
                          <span>{es.equipo.herramientas.pidePermiso}</span>
                          {g === "trabajo" && <span><Boton chico>{es.equipo.herramientas.conectar}</Boton></span>}
                        </div>
                      )}
                    </div>
                    <Interruptor activo={on} nombre={h.nombre} deshabilitado={!h.disponible}
                      alCambiar={(v) => cambiar((b) => { b.herramientas = v ? [...b.herramientas, h.id] : b.herramientas.filter((x) => x !== h.id); if (!v) b.escritura = b.escritura.filter((x) => x !== h.id); return b; })} />
                  </div>
                );
              })}
            </div>
          </section>
        );
      })}
    </div>
  );
}
