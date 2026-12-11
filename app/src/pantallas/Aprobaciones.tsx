/**
 * Aprobaciones (DISENO 4.4): pedidos de permiso y propuestas de agente o de habilidad. Paginación, búsqueda, filtros y orden
 * los resuelve el núcleo. "Una vez", "Siempre" (pide confirmar; nunca en lo irreversible, E15) y "No". Lote: solo
 * "Rechazar seleccionados" (no existe "Aprobar todo"). Si la decisión ya llegó por Telegram, no se aplica dos veces.
 * Todo lo que escribió un agente se muestra como texto.
 */
import { useCallback, useMemo, useState } from "react";
import type { Cliente } from "../api/cliente";
import { nombreVisible, AGENTES } from "../api/doble";
import type { Aprobacion, ParamsListado } from "../api/esquemas";
import { Boton } from "../componentes/Boton";
import { Cajon } from "../componentes/Cajon";
import { Dialogo } from "../componentes/Dialogo";
import { useFranja } from "../componentes/Franja";
import { TablaPaginada, type Columna } from "../componentes/TablaPaginada";
import { irA } from "../rutas";
import { es, t } from "../textos/es";
import { guardarBorradorLocal } from "./ficha/borrador";

const fecha = new Intl.DateTimeFormat("es", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
const ESTADO = es.extra.estadoAprobacion;

export function Aprobaciones({ cliente }: { cliente: Cliente }) {
  const franja = useFranja();
  const [vuelta, setVuelta] = useState(0);
  const [detalle, setDetalle] = useState<Aprobacion | null>(null);
  const [siempre, setSiempre] = useState<Aprobacion | null>(null);
  const cargar = useCallback((p: ParamsListado) => cliente.listar("aprobaciones", p), [cliente]);

  const decidir = useCallback(async (a: Aprobacion, d: "una-vez" | "siempre" | "no") => {
    try {
      const r = await cliente.decidir(a.id, d);
      if ("ya_resuelta" in r && r.ya_resuelta) franja({ texto: t(es.extra.yaResuelto, { por: r.por === "telegram" ? es.extra.porTelegram : es.extra.porApp }) });
      else franja({ texto: d === "siempre" ? t(es.aprobaciones.siempre.texto, { agente: nombreVisible(a.agente) }) : es.equipo.deshacer.listo });
      setDetalle(null); setVuelta((v) => v + 1);
    } catch { franja({ texto: es.errores.guardar }); }
  }, [cliente, franja]);

  /** Propuesta de agente: "Revisar" abre la ficha de la fase 6 en borrador, con la ficha que armó el coordinador. */
  const revisar = (a: Aprobacion) => {
    if (a.tipo === "propuesta-agente" && a.ficha) { guardarBorradorLocal("propuesta-" + a.id, a.ficha); irA("equipo", new URLSearchParams({ borrador: "propuesta-" + a.id })); }
    else setDetalle(a);
  };
  const aprobarHabilidad = async (a: Aprobacion) => {
    try {
      const r = await cliente.decidir(a.id, "aprobar");
      if ("plan" in r) await cliente.aprobar(r.plan.huella);
      franja({ texto: es.equipo.confirmar.aplicados }); setDetalle(null); setVuelta((v) => v + 1);
    } catch { franja({ texto: es.errores.guardar }); }
  };

  const botones = (a: Aprobacion) => {
    if (a.estado !== "pendiente") return <span className="estado"><i className={"punto " + (a.estado === "aprobada" ? "ok" : "apagado")} aria-hidden="true" />{ESTADO[a.estado]}</span>;
    if (a.tipo !== "permiso") return <div className="botonera"><Boton chico onClick={() => revisar(a)}>{es.aprobaciones.propuestas.revisar}</Boton><Boton chico onClick={() => decidir(a, "no")}>{es.aprobaciones.botones.no}</Boton></div>;
    return (
      <div className="botonera">
        <Boton chico onClick={() => decidir(a, "una-vez")}>{es.aprobaciones.botones.unaVez}</Boton>
        {!a.irreversible && <Boton chico onClick={() => setSiempre(a)}>{es.aprobaciones.botones.siempre}</Boton>}
        <Boton chico onClick={() => decidir(a, "no")}>{es.aprobaciones.botones.no}</Boton>
      </div>
    );
  };
  const marca = (a: Aprobacion) => a.tipo === "propuesta-agente" ? <span className="marca-tipo propuesta">{es.aprobaciones.propuestas.agente}</span>
    : a.tipo === "propuesta-habilidad" ? <span className="marca-tipo propuesta">{es.aprobaciones.propuestas.habilidad}</span>
    : a.irreversible ? <span className="marca-tipo irreversible">{es.extra.irreversible}</span> : null;

  const columnas: Columna<Aprobacion>[] = useMemo(() => [
    { id: "n", titulo: es.aprobaciones.columnas.pedido, primero: "desc", principal: true, celda: (a) => <span className="titulo-fila mono">{a.id}</span>, csv: (a) => a.id },
    { id: "agente", titulo: es.aprobaciones.columnas.agente, celda: (a) => nombreVisible(a.agente), csv: (a) => nombreVisible(a.agente) },
    { id: "quiere", titulo: es.aprobaciones.columnas.quiere, ordena: false, celda: (a) => (
      <>
        <span className="titulo-fila">{a.quiere}</span>
        <span className="sub">{a.porque} · <button type="button" className="enlace" onClick={() => setDetalle(a)}>{es.aprobaciones.botones.verDetalle}</button></span>
        {marca(a)}
      </>
    ), csv: (a) => a.quiere },
    { id: "cuando", titulo: es.aprobaciones.columnas.cuando, der: true, primero: "desc", celda: (a) => fecha.format(new Date(a.cuando)), csv: (a) => a.cuando },
    { id: "decidir", titulo: es.extra.decidir, ordena: false, tituloOculto: true, celda: botones, csv: (a) => ESTADO[a.estado] },
  ], [decidir]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="cascaron">
      <TablaPaginada<Aprobacion> titulo={es.marco.secciones.aprobaciones} columnas={columnas} cargar={cargar} idDe={(a) => a.id} ordenInicial="cuando:desc" vuelta={vuelta}
        filtros={[
          { id: "estado", tipo: "chips", titulo: es.tareas.columnas.estado, contar: true, opciones: [{ valor: "pendiente", texto: es.aprobaciones.filtros.pendientes }, { valor: "aprobada", texto: es.aprobaciones.filtros.aprobadas }, { valor: "rechazada", texto: es.aprobaciones.filtros.rechazadas }] },
          { id: "tipo", tipo: "chips", titulo: es.aprobaciones.filtros.propuestas, opciones: [{ valor: "permiso", texto: es.aprobaciones.filtros.permisos }, { valor: "propuesta", texto: es.aprobaciones.filtros.propuestas }] },
          { id: "agente", tipo: "select", titulo: es.aprobaciones.filtros.agente, opciones: AGENTES.map((a) => ({ valor: a.nombre, texto: a.visible })) },
          { id: "fecha", tipo: "select", titulo: es.aprobaciones.filtros.fecha, opciones: [{ valor: "hoy", texto: es.extra.fechas.hoy }, { valor: "7", texto: es.extra.fechas.siete }, { valor: "30", texto: es.extra.fechas.treinta }] },
        ]}
        lote={[{ texto: es.aprobaciones.lote.rechazar, alHacer: async (ids) => { for (const id of ids) { try { await cliente.decidir(id, "no"); } catch { /* sigue con los demás */ } } franja({ texto: es.equipo.deshacer.listo }); setVuelta((v) => v + 1); } }]}
        exportar={{ archivo: "aprobaciones.csv" }} vacio={{ titulo: es.aprobaciones.vacio }} textoError={es.aprobaciones.error} />

      <Cajon abierto={!!detalle} alCerrar={() => setDetalle(null)} titulo={detalle ? `${detalle.id} · ${nombreVisible(detalle.agente)}` : ""}
        pie={detalle && detalle.estado === "pendiente" ? (
          detalle.tipo === "propuesta-habilidad"
            ? <><span className="estado-pie">{ESTADO[detalle.estado]}</span><Boton onClick={() => decidir(detalle, "no")}>{es.aprobaciones.botones.no}</Boton><Boton variante="principal" onClick={() => aprobarHabilidad(detalle)}>{es.aprobaciones.propuestas.aprobar}</Boton></>
            : detalle.tipo === "propuesta-agente"
              ? <><span className="estado-pie">{ESTADO[detalle.estado]}</span><Boton onClick={() => decidir(detalle, "no")}>{es.aprobaciones.botones.no}</Boton><Boton variante="principal" onClick={() => revisar(detalle)}>{es.aprobaciones.propuestas.revisar}</Boton></>
              : <><span className="estado-pie">{ESTADO[detalle.estado]}</span><Boton onClick={() => decidir(detalle, "no")}>{es.aprobaciones.botones.no}</Boton>{!detalle.irreversible && <Boton onClick={() => setSiempre(detalle)}>{es.aprobaciones.botones.siempre}</Boton>}<Boton variante="principal" onClick={() => decidir(detalle, "una-vez")}>{es.aprobaciones.botones.unaVez}</Boton></>
        ) : undefined}>
        {detalle && (
          <>
            <div className="sub-seccion"><span className="titulo-seccion">{es.aprobaciones.columnas.quiere}</span><p>{detalle.quiere}</p><p className="apoyo">{detalle.porque}</p>{marca(detalle)}</div>
            {detalle.habilidad && <div className="sub-seccion"><span className="titulo-seccion">{es.extra.textoHabilidad}</span><pre className="tarjeta mono texto-crudo">{detalle.habilidad.texto}</pre></div>}
            <div className="sub-seccion"><span className="titulo-seccion">{es.extra.accionExacta}</span><pre className="tarjeta mono texto-crudo" data-accion>{detalle.accion}</pre></div>
          </>
        )}
      </Cajon>
      <Dialogo abierto={!!siempre} texto={siempre ? t(es.aprobaciones.siempre.texto, { agente: nombreVisible(siempre.agente) }) : ""}
        si={es.aprobaciones.siempre.si} no={es.aprobaciones.siempre.no} alCancelar={() => setSiempre(null)}
        alAceptar={() => { const a = siempre!; setSiempre(null); void decidir(a, "siempre"); }} />
    </div>
  );
}
