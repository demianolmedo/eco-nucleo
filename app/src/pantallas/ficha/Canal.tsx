import { useCallback, useMemo } from "react";
import type { ParamsListado, PersonaCanal } from "../../api/esquemas";
import { Boton } from "../../componentes/Boton";
import { useFranja } from "../../componentes/Franja";
import { TablaPaginada, type Columna } from "../../componentes/TablaPaginada";
import { es } from "../../textos/es";
import type { PropsPestana } from "./comun";

/** Canal: estado del bot, por dónde va, quién puede escribirle (lista de permitidos por id numérico, E10) y "Probar". */
export function Canal({ ficha, nombre, cliente }: PropsPestana) {
  const franja = useFranja();
  const cargar = useCallback((p: ParamsListado) => cliente.listar("personas", { ...p, filtros: { ...p.filtros, agente: nombre! } }), [cliente, nombre]);
  const columnas: Columna<PersonaCanal>[] = useMemo(() => [
    { id: "nombre", titulo: es.extra.persona, principal: true, celda: (x) => x.nombre },
    { id: "id", titulo: es.extra.idTelegram, ordena: false, der: true, celda: (x) => <span className="mono">{x.id}</span> },
  ], []);
  if (ficha.canal.tipo !== "telegram") {
    return <div className="vacio"><h2>{es.equipo.canal.sinCanal}</h2><Boton variante="principal">{es.equipo.canal.conectar}</Boton></div>;
  }
  return (
    <div className="grupo-campos">
      <dl className="datos">
        <dt>{es.equipo.canal.telegram}</dt><dd><span className="estado"><i className="punto ok" aria-hidden="true" />{es.equipo.canal.conectado}</span></dd>
        <dt>{es.extra.porDonde}</dt><dd>{ficha.canal.via === "puente" ? es.equipo.canal.puente : es.equipo.canal.oficial}</dd>
      </dl>
      <div className="sub-seccion">
        <span className="titulo-seccion">{es.equipo.canal.quien}</span>
        {nombre && <TablaPaginada<PersonaCanal> clave="c" titulo={es.equipo.canal.quien} columnas={columnas} cargar={cargar} idDe={(x) => String(x.id)} ordenInicial="nombre:asc" vacio={{ titulo: es.equipo.canal.sinConectar }} />}
        <div className="botonera"><Boton>{es.equipo.canal.agregar}</Boton><Boton onClick={() => franja({ texto: es.equipo.deshacer.listo })}>{es.equipo.canal.probar}</Boton></div>
      </div>
    </div>
  );
}
