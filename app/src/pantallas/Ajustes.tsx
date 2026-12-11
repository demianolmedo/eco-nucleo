/** Ajustes: en la fase 6, la Papelera (agentes quitados en los últimos 30 días, con "Recuperar"). El resto de las secciones, fase 7. */
import { useCallback, useEffect, useMemo, useState } from "react";
import type { Cliente } from "../api/cliente";
import type { Actividad, Ajustes as TAjustes, NotaPapelera, ParamsListado, RespuestaListado } from "../api/esquemas";
import { Dialogo } from "../componentes/Dialogo";
import { Interruptor } from "../componentes/Interruptor";
import { Boton } from "../componentes/Boton";
import { useFranja } from "../componentes/Franja";
import { TablaPaginada, type Columna } from "../componentes/TablaPaginada";
import { es, t } from "../textos/es";
import { normalizar } from "../util/texto";

type Item = { nombre: string; nombre_visible: string; cuando: string };
const fecha = new Intl.DateTimeFormat("es", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });

export function Ajustes({ cliente }: { cliente: Cliente }) {
  const franja = useFranja();
  const [vuelta, setVuelta] = useState(0);
  // La papelera llega entera (vence a los 30 días): se pagina, busca y ordena aquí.
  const cargar = useCallback(async (p: ParamsListado): Promise<RespuestaListado<Item>> => {
    const todos = (await cliente.papelera()).filter((x) => !p.buscar || normalizar(x.nombre_visible).includes(normalizar(p.buscar)));
    const [campo, dir] = (p.orden ?? "cuando:desc").split(":");
    todos.sort((a, b) => (campo === "cuando" ? a.cuando.localeCompare(b.cuando) : a.nombre_visible.localeCompare(b.nombre_visible, "es")) * (dir === "asc" ? 1 : -1));
    const pp = p.por_pagina, pmax = Math.max(1, Math.ceil(todos.length / pp)), pg = Math.min(p.pagina, pmax);
    return { items: todos.slice((pg - 1) * pp, pg * pp), total: todos.length, pagina: pg, por_pagina: pp };
  }, [cliente, vuelta]); // eslint-disable-line react-hooks/exhaustive-deps
  const columnas: Columna<Item>[] = useMemo(() => [
    { id: "nombre_visible", titulo: es.equipo.identidad.nombre, principal: true, celda: (x) => x.nombre_visible },
    { id: "cuando", titulo: es.extra.fecha, der: true, primero: "desc", celda: (x) => fecha.format(new Date(x.cuando)) },
    { id: "recuperar", titulo: es.equipo.deshacer.recuperar, ordena: false, der: true, celda: (x) => (
      <Boton chico onClick={async () => {
        try { const plan = await cliente.accionAgente(x.nombre, "recuperar"); await cliente.aprobar(plan.plan.huella); setVuelta((v) => v + 1); franja({ texto: es.equipo.deshacer.listo }); }
        catch { franja({ texto: es.errores.guardar }); }
      }}>{es.equipo.deshacer.recuperar}</Boton>
    ) },
  ], [cliente, franja]);
  const [aj, setAj] = useState<TAjustes | null>(null);
  useEffect(() => { cliente.ajustes().then(setAj).catch(() => setAj(null)); }, [cliente]);
  const cargarNotas = useCallback((p: ParamsListado) => cliente.listar("papelera-notas", p), [cliente, vuelta]); // eslint-disable-line react-hooks/exhaustive-deps
  const colNotas: Columna<NotaPapelera>[] = useMemo(() => [
    { id: "titulo", titulo: es.extra.nota, principal: true, celda: (x) => x.titulo },
    { id: "cuando", titulo: es.extra.fecha, der: true, primero: "desc", celda: (x) => fecha.format(new Date(x.cuando)) },
    { id: "recuperar", titulo: es.equipo.deshacer.recuperar, ordena: false, der: true, tituloOculto: true, celda: (x) => (
      <Boton chico onClick={async () => { try { await cliente.recuperarNota(x.id); setVuelta((v) => v + 1); franja({ texto: es.equipo.deshacer.listo }); } catch { franja({ texto: es.errores.guardar }); } }}>{es.equipo.deshacer.recuperar}</Boton>
    ) },
  ], [cliente, franja]);
  // fase 11b: Historial de cambios (Actividad del tipo "accion", paginada en el núcleo) y "Deshacer" del último plan aplicado
  const cargarHist = useCallback((p: ParamsListado) => cliente.listar("actividad", { ...p, filtros: { ...p.filtros, tipo: "accion" } }), [cliente, vuelta]); // eslint-disable-line react-hooks/exhaustive-deps
  const colHist: Columna<Actividad>[] = useMemo(() => [
    { id: "resumen", titulo: es.extra.historialCambios, principal: true, ordena: false, celda: (x) => x.resumen },
    { id: "hora", titulo: es.extra.fecha, der: true, primero: "desc", celda: (x) => fecha.format(new Date(x.hora)) },
  ], []);
  const [cambios, setCambios] = useState<string[] | null>(null);
  const deshacer = async (forzar = false) => {
    try {
      const r = await cliente.deshacerTodo(forzar);
      if ("cambios" in r) { setCambios(r.cambios); return; }
      setVuelta((v) => v + 1); franja({ texto: es.equipo.deshacer.listo });
    } catch { franja({ texto: es.errores.guardar }); }
  };
  return (
    <div className="muestras">
    <section className="muestra" aria-labelledby="aj-general">
      <h2 id="aj-general">{es.ajustes.secciones.general}</h2>
      <div className="muestra-fila">
        <Interruptor activo={!!aj?.conversaciones_en_buscador} nombre={es.extra.conversacionesBuscador} deshabilitado={!aj}
          alCambiar={async (v) => { try { setAj(await cliente.guardarAjustes({ conversaciones_en_buscador: v })); } catch { franja({ texto: es.errores.guardar }); } }} />
        <span>{es.extra.conversacionesBuscador}</span>
      </div>
    </section>
    <section className="muestra" aria-labelledby="aj-papelera">
      <h2 id="aj-papelera">{es.ajustes.secciones.papelera}</h2>
      <p className="apoyo">{es.extra.papeleraApoyo}</p>
      <TablaPaginada<Item> key={vuelta} clave="pa" titulo={es.ajustes.secciones.papelera} columnas={columnas} cargar={cargar} idDe={(x) => x.nombre}
        ordenInicial="cuando:desc" vacio={{ titulo: es.extra.papeleraVacia }} />
      <h3 className="titulo-seccion" id="aj-papelera-notas">{es.extra.papeleraNotas}</h3>
      <TablaPaginada<NotaPapelera> key={"n" + vuelta} clave="pn" titulo={es.extra.papeleraNotas} columnas={colNotas} cargar={cargarNotas} idDe={(x) => x.id}
        ordenInicial="cuando:desc" vacio={{ titulo: es.extra.papeleraVacia }} />
    </section>
    <section className="muestra" aria-labelledby="aj-historial">
      <div className="muestra-fila"><h2 id="aj-historial">{es.extra.historialCambios}</h2><span className="separa" /><Boton onClick={() => void deshacer()}>{es.equipo.deshacer.deshacer}</Boton></div>
      <TablaPaginada<Actividad> key={"h" + vuelta} clave="hi" titulo={es.extra.historialCambios} columnas={colHist} cargar={cargarHist} idDe={(x) => x.id}
        ordenInicial="hora:desc" vacio={{ titulo: es.extra.historialVacio }} />
    </section>
    <Dialogo abierto={!!cambios} peligro texto={cambios ? t(es.extra.deshacerIgual, { cambios: cambios.join(", ") }) : ""} si={es.equipo.deshacer.deshacer} no={es.equipo.pausar.no}
      alCancelar={() => setCambios(null)} alAceptar={() => { setCambios(null); void deshacer(true); }} />
    </div>
  );
}
