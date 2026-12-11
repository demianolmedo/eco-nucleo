import { useCallback, useEffect, useMemo, useState } from "react";
import type { FuenteNota, Nota, ParamsListado } from "../../api/esquemas";
import { nombreVisible } from "../../api/doble";
import { Boton } from "../../componentes/Boton";
import { Dialogo } from "../../componentes/Dialogo";
import { useFranja } from "../../componentes/Franja";
import { TablaPaginada, type Columna } from "../../componentes/TablaPaginada";
import { cambiarParams, useUbicacion } from "../../rutas";
import { es, miles, t } from "../../textos/es";
import type { PropsPestana } from "./comun";

const FUENTES: FuenteNota[] = ["indice", "memorias", "cerebro", "handoff", "consulto"];
const fecha = new Intl.DateTimeFormat("es", { day: "2-digit", month: "short" });

/** Memoria: "Qué sabe y de dónde lo saca" (DISENO 4.3): las cinco fuentes con su cantidad y el listado filtrable por fuente. */
export function Memoria({ nombre, cliente }: PropsPestana) {
  const [cuentas, setCuentas] = useState<Partial<Record<FuenteNota, number>>>({});
  const [elegida, setElegida] = useState<Nota | null>(null);
  const [olvidar, setOlvidar] = useState(false);
  const [vuelta, setVuelta] = useState(0);
  const franja = useFranja();
  const { params } = useUbicacion();
  useEffect(() => {
    if (!nombre) return;
    Promise.all(FUENTES.map((f) => cliente.listar("notas", { pagina: 1, por_pagina: 10, filtros: { agente: nombre, fuente: f } }).then((r) => [f, r.total] as const)))
      .then((xs) => setCuentas(Object.fromEntries(xs))).catch(() => setCuentas({}));
  }, [cliente, nombre, vuelta]);
  const cargar = useCallback((p: ParamsListado) => cliente.listar("notas", { ...p, filtros: { ...p.filtros, agente: nombre! } }), [cliente, nombre]);
  const columnas: Columna<Nota>[] = useMemo(() => [
    { id: "titulo", titulo: es.extra.nota, principal: true, celda: (n) => <button type="button" className="enlace titulo-fila" onClick={() => setElegida(n)}>{n.titulo}{n.reemplazada && <span className="marca-tipo">{es.equipo.memoria.reemplazada}</span>}</button> },
    { id: "fuente", titulo: es.equipo.memoria.fuente, ordena: false, celda: (n) => (n.fuente ? es.extra.fuentes[n.fuente] : "") },
    { id: "fecha", titulo: es.extra.fecha, der: true, primero: "desc", celda: (n) => fecha.format(new Date(n.fecha)) },
  ], []);
  if (!nombre) return <div className="vacio"><h2>{es.equipo.memoria.vacia}</h2></div>;
  const filtroFuente = params.get("m_fuente");
  return (
    <div className="grupo-campos">
      <div className="sub-seccion">
        <span className="titulo-seccion" id="et-fuentes">{es.equipo.memoria.queSabe}</span>
        <div className="fuentes" role="list" aria-labelledby="et-fuentes">
          {FUENTES.map((f) => (
            <div key={f} role="listitem" className={"fila-fuente" + (filtroFuente === f ? " activa" : "")} data-fuente={f}>
              <span>{es.extra.fuentes[f]}</span>
              <span className="cant">{cuentas[f] == null ? "" : t(es.extra.cantidadFuente[f], { n: miles(cuentas[f]!) })}</span>
              <button type="button" className="ver" aria-label={`${es.equipo.memoria.ver}: ${es.extra.fuentes[f]}`}
                onClick={() => cambiarParams({ m_fuente: filtroFuente === f ? null : f, m_pagina: null })}>{es.equipo.memoria.ver}</button>
            </div>
          ))}
        </div>
      </div>
      <TablaPaginada<Nota> key={vuelta} clave="m" titulo={es.equipo.memoria.queSabe} columnas={columnas} cargar={cargar} idDe={(n) => n.id} ordenInicial="fecha:desc"
        filtros={[
          { id: "fuente", tipo: "select", titulo: es.equipo.memoria.fuente, opciones: FUENTES.map((f) => ({ valor: f, texto: es.extra.fuentes[f] })) },
          { id: "tipo", tipo: "select", titulo: es.equipo.rol.tipo, opciones: (["persona", "proyecto", "forma", "referencia"] as const).map((x) => ({ valor: x, texto: es.extra.tipoNota[x] })) },
          { id: "fecha", tipo: "select", titulo: es.extra.fecha, opciones: [{ valor: "hoy", texto: es.extra.fechas.hoy }, { valor: "7", texto: es.extra.fechas.siete }, { valor: "30", texto: es.extra.fechas.treinta }] },
        ]}
        vacio={{ titulo: es.equipo.memoria.vacia }} />
      {elegida && (
        <section className="tarjeta nota-elegida" aria-label={elegida.titulo} aria-live="polite">
          <h3>{elegida.titulo}</h3>
          <dl className="datos">
            <dt>{es.equipo.memoria.fuente}</dt><dd>{elegida.fuente ? es.extra.fuentes[elegida.fuente] : ""}</dd>
            {elegida.vino && <><dt>{es.memoria.columnas.origen}</dt><dd data-vino>{t(es.equipo.origen.anoto, { agente: elegida.vino.quien || nombreVisible(elegida.quien), fecha: fecha.format(new Date(elegida.fecha)) })} · {elegida.vino.desde === "conversacion" ? es.equipo.origen.conversacion : es.equipo.origen.archivo} · {elegida.vino.ref}</dd></>}
          </dl>
          <div className="botonera">
            <Boton chico>{es.equipo.memoria.editar}</Boton>
            <Boton chico variante="peligro" onClick={() => setOlvidar(true)}>{es.equipo.memoria.olvidar}</Boton>
            <Boton chico variante="fantasma">{es.equipo.memoria.deshacerCambio}</Boton>
          </div>
        </section>
      )}
      <Dialogo abierto={olvidar} texto={es.equipo.olvidar.pregunta} si={es.equipo.olvidar.si} no={es.equipo.olvidar.no} peligro
        alCancelar={() => setOlvidar(false)}
        alAceptar={() => { const n = elegida!; setOlvidar(false); cliente.olvidarNota(n.id).then(() => { setElegida(null); setVuelta((v) => v + 1); franja({ texto: es.equipo.deshacer.listo }); }).catch(() => franja({ texto: es.errores.guardar })); }} />
    </div>
  );
}
