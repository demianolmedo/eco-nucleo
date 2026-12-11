/**
 * C2: la pestaña Capacidades de la ficha (con isla; reemplaza a Herramientas). Junta las de fábrica (el catálogo del
 * núcleo, que se guarda con el resto de la ficha) y las skills, conectores y apps instalados en la isla, con un
 * interruptor por agente que se aplica al momento (un plan aprobado con la llave del dueño; quitar pide confirmación y
 * vale desde el próximo turno). La lista de la isla sigue la regla de listados (GET /v1/agentes/{n}/capacidades).
 */
import { useCallback, useMemo, useState } from "react";
import type { CapacidadAgente, IslaCapacidades, ParamsListado } from "../../api/esquemas";
import { Interruptor } from "../../componentes/Interruptor";
import { TablaPaginada, type Columna } from "../../componentes/TablaPaginada";
import { es } from "../../textos/es";
import { useDarCapacidad } from "../capacidades/dar";
import type { PropsPestana } from "./comun";
import { Herramientas } from "./Herramientas";

const K = es.capacidades;

export function CapacidadesFicha(props: PropsPestana & { nombreVisible: string }) {
  const { cliente, nombre, nombreVisible } = props;
  const [vuelta, setVuelta] = useState(0);
  const [isla, setIsla] = useState<IslaCapacidades | null>(null);
  const listo = useCallback(() => setVuelta((v) => v + 1), []);
  const d = useDarCapacidad(cliente, listo);
  const cargar = useCallback((p: ParamsListado) => cliente.listar("capacidades-agente", { ...p, filtros: { ...p.filtros, agente: nombre ?? "" } }), [cliente, nombre]);
  const columnas: Columna<CapacidadAgente>[] = useMemo(() => [
    { id: "nombre", titulo: K.columnas.capacidad, principal: true,
      celda: (c) => (
        <div className="capacidad">
          <span className="linea"><span className="titulo-fila">{c.nombre}</span><span className="marca-tipo">{K.tipos[c.tipo]}</span></span>
          <span className="sub">{c.revisar ? K.revisar.ficha : c.fija ? K.marcas.fija : c.nivel === "otro_programa" ? K.marcas.soloSeMuestra : K.niveles[c.nivel]}{c.estado !== "prendida" ? " · " + K.estados[c.estado] : ""}</span>
        </div>
      ) },
    { id: "tiene", titulo: K.dar.columnas.tiene, der: true,
      celda: (c) => (
        <span className={"interruptor-cambio" + (nombre && d.esPendiente(c.id, nombre) ? " pendiente" : "")}>
          <Interruptor activo={d.valor(c.id, nombre ?? "", c.tiene === "si")} nombre={c.nombre}
            deshabilitado={c.fija || c.nivel === "otro_programa" || !!c.revisar || d.ocupado || (c.tiene === "no" && c.estado !== "prendida")}
            alCambiar={(v) => nombre && d.pedir({ cap: c.id, capNombre: c.nombre, agente: nombre, agenteNombre: nombreVisible, dar: v, actual: c.tiene === "si" })} />
        </span>
      ) },
  ], [d, nombre, nombreVisible]);
  return (
    <div className="grupo-campos capacidades-ficha">
      <section className="sub-seccion" aria-labelledby="et-cap-isla">
        <h3 className="titulo-seccion" id="et-cap-isla">{K.ficha.isla}</h3>
        {!nombre ? <p className="apoyo">{K.ficha.nuevo}</p> : (
          <>
            <p className="apoyo">{isla && isla.estado !== "ok" ? K.ficha.sinIsla : K.ficha.explica}</p>
            {d.barra}
            <TablaPaginada<CapacidadAgente> clave="cf" titulo={K.ficha.isla} columnas={columnas} cargar={cargar} idDe={(c) => c.id}
              ordenInicial="nombre:asc" placeholder={K.buscar} vuelta={vuelta} alCargar={(r) => setIsla(r.isla ?? null)}
              filtros={[
                { id: "tiene", tipo: "chips", contar: true, titulo: K.dar.columnas.tiene, opciones: [{ valor: "si", texto: K.dar.filtro.si }, { valor: "no", texto: K.dar.filtro.no }] },
                { id: "tipo", tipo: "chips", contar: true, titulo: K.columnas.tipo, opciones: [{ valor: "skill", texto: K.tipos.skill }, { valor: "conector", texto: K.tipos.conector }, { valor: "app", texto: K.tipos.app }] },
              ]}
              vacio={{ titulo: K.ficha.vacio }} />
          </>
        )}
      </section>
      <section className="sub-seccion" aria-labelledby="et-cap-fabrica">
        <h3 className="titulo-seccion" id="et-cap-fabrica">{K.ficha.fabrica}</h3>
        <Herramientas {...props} />
      </section>

    </div>
  );
}
