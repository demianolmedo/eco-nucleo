import { useCallback, useMemo } from "react";
import type { ParamsListado, PermisoExtra } from "../../api/esquemas";
import { Boton } from "../../componentes/Boton";
import { TablaPaginada, type Columna } from "../../componentes/TablaPaginada";
import { es } from "../../textos/es";
import type { PropsPestana } from "./comun";

const NIVELES = [["solo-lee", es.equipo.permisos.soloLee], ["lee-pide", es.equipo.permisos.leePide], ["libre-carpeta", es.equipo.permisos.libre]] as const;
const fecha = new Intl.DateTimeFormat("es", { day: "2-digit", month: "short", year: "numeric" });

/** Permisos: tres niveles simples sobre los perfiles del kit (no existe un modo de acceso total, E4) y la tabla de permisos extra. */
export function Permisos({ ficha, cambiar, nombre, cliente }: PropsPestana) {
  const cargar = useCallback((p: ParamsListado) => cliente.listar("permisos", { ...p, filtros: { ...p.filtros, agente: nombre! } }), [cliente, nombre]);
  const columnas: Columna<PermisoExtra>[] = useMemo(() => [
    { id: "permiso", titulo: es.extra.permiso, principal: true, celda: (x) => <span className="celda-corta" title={x.permiso}>{x.permiso}</span> },
    { id: "quien", titulo: es.extra.quien, ordena: false, celda: (x) => x.quien },
    { id: "desde", titulo: es.extra.desde, der: true, primero: "desc", celda: (x) => fecha.format(new Date(x.desde)) },
    { id: "quitar", titulo: es.equipo.permisos.quitar, ordena: false, tituloOculto: true, der: true, celda: (x) => <Boton chico variante="fantasma" onClick={() => cambiar((b) => { b.permisos_extra = [...b.permisos_extra.filter((y) => y !== x.id), "-" + x.id]; return b; })}>{es.equipo.permisos.quitar}</Boton> },
  ], [cambiar]);
  return (
    <div className="grupo-campos">
      <div className="campo">
        <span className="etiqueta" id="et-nivel">{es.equipo.permisos.nivel}</span>
        <div className="radio-lista" role="radiogroup" aria-labelledby="et-nivel">
          {NIVELES.map(([v, txt]) => <button key={v} type="button" className="opcion" role="radio" aria-checked={ficha.nivel === v} onClick={() => cambiar((b) => { b.nivel = v; return b; })}>{txt}</button>)}
        </div>
      </div>
      <div className="sub-seccion">
        <span className="titulo-seccion">{es.equipo.permisos.extra}</span>
        {nombre
          ? <TablaPaginada<PermisoExtra> clave="p" titulo={es.equipo.permisos.extra} columnas={columnas} cargar={cargar} idDe={(x) => x.id} ordenInicial="desde:desc" vacio={{ titulo: es.equipo.permisos.sinExtra }} />
          : <div className="vacio"><h2>{es.equipo.permisos.sinExtra}</h2></div>}
      </div>
    </div>
  );
}
