/** Tareas (DISENO 4.5): con dueño. Menú por fila: Ver, Parar, Reanudar, Reasignar. "+ Tarea" abre el cajón. El núcleo pagina, busca, filtra y ordena. */
import { useCallback, useMemo, useState } from "react";
import type { Cliente } from "../api/cliente";
import { AGENTES, nombreVisible } from "../api/doble";
import type { ParamsListado, Tarea } from "../api/esquemas";
import { Boton } from "../componentes/Boton";
import { Dialogo } from "../componentes/Dialogo";
import { useFranja } from "../componentes/Franja";
import { Menu, type ItemMenu } from "../componentes/Menu";
import { TablaPaginada, type Columna } from "../componentes/TablaPaginada";
import { es } from "../textos/es";
import { NuevaTarea } from "./NuevaTarea";

const ESTADO: Record<Tarea["estado"], [string, string]> = {
  "en-curso": [es.tareas.filtros.enCurso, "acento"], "en-espera": [es.tareas.filtros.enEspera, "aviso"], hecha: [es.extra.estadoTarea.hecha, "ok"],
  fija: [es.extra.estadoTarea.fija, "azul"], parada: [es.extra.estadoTarea.parada, "apagado"],
};
const fecha = new Intl.DateTimeFormat("es", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });

export function Tareas({ cliente }: { cliente: Cliente }) {
  const franja = useFranja();
  const [vuelta, setVuelta] = useState(0);
  const [nueva, setNueva] = useState(false);
  const [menu, setMenu] = useState<{ t: Tarea; ancla: HTMLElement } | null>(null);
  const [ver, setVer] = useState<Tarea | null>(null);
  const cargar = useCallback((p: ParamsListado) => cliente.listar("tareas", p), [cliente]);
  const accion = useCallback(async (t: Tarea, a: "parar" | "reanudar" | "reasignar", agente?: string) => {
    try {
      const antes = t;
      await cliente.accionTarea(t.id, a, agente);
      setVuelta((v) => v + 1);
      franja({ texto: es.equipo.deshacer.listo, deshacer: a === "reasignar" ? () => { void cliente.accionTarea(antes.id, "reasignar", antes.agente).then(() => setVuelta((v) => v + 1)); } : undefined });
    } catch { franja({ texto: es.errores.guardar }); }
  }, [cliente, franja]);
  const items = (t: Tarea): ItemMenu[] => {
    const sig = AGENTES[(AGENTES.findIndex((a) => a.nombre === t.agente) + 1) % AGENTES.length];
    return [
      { texto: es.tareas.menu.ver, alElegir: () => setVer(t) },
      { texto: es.tareas.menu.parar, alElegir: () => void accion(t, "parar") },
      { texto: es.tareas.menu.reanudar, alElegir: () => void accion(t, "reanudar") },
      { texto: es.tareas.menu.reasignar, alElegir: () => void accion(t, "reasignar", sig.nombre) },
    ];
  };
  const columnas: Columna<Tarea>[] = useMemo(() => [
    { id: "titulo", titulo: es.tareas.columnas.tarea, principal: true, celda: (t) => <><span className="titulo-fila">{t.titulo}</span><span className="sub mono">{t.id}{t.repetir ? " · " + t.repetir : ""}</span></>, csv: (t) => t.titulo },
    { id: "agente", titulo: es.tareas.columnas.agente, celda: (t) => nombreVisible(t.agente), csv: (t) => nombreVisible(t.agente) },
    { id: "estado", titulo: es.tareas.columnas.estado, celda: (t) => <span className="estado"><i className={"punto " + ESTADO[t.estado][1]} aria-hidden="true" />{ESTADO[t.estado][0]}</span>, csv: (t) => ESTADO[t.estado][0] },
    { id: "desde", titulo: es.tareas.columnas.desde, der: true, primero: "desc", celda: (t) => fecha.format(new Date(t.desde)), csv: (t) => t.desde },
    { id: "menu", titulo: es.extra.masAcciones, ordena: false, tituloOculto: true, der: true, arriba: true, celda: (t) => <Boton variante="fantasma" soloIcono icono="puntos" aria-haspopup="menu" aria-label={es.extra.masAcciones + ": " + t.titulo} onClick={(e) => setMenu({ t, ancla: e.currentTarget })} /> },
  ], []);
  return (
    <div className="cascaron">
      <div className="barra-pantalla"><span className="separa" /><Boton variante="principal" icono="mas" onClick={() => setNueva(true)}>{es.tareas.nueva.boton}</Boton></div>
      <TablaPaginada<Tarea> titulo={es.marco.secciones.tareas} columnas={columnas} cargar={cargar} idDe={(t) => t.id} ordenInicial="desde:desc" vuelta={vuelta}
        filtros={[
          { id: "estado", tipo: "chips", titulo: es.tareas.columnas.estado, contar: true, opciones: [{ valor: "en-curso", texto: es.tareas.filtros.enCurso }, { valor: "en-espera", texto: es.tareas.filtros.enEspera }, { valor: "hecha", texto: es.tareas.filtros.hechas }, { valor: "fija", texto: es.tareas.filtros.fijas }] },
          { id: "agente", tipo: "select", titulo: es.tareas.columnas.agente, opciones: AGENTES.map((a) => ({ valor: a.nombre, texto: a.visible })) },
          { id: "fecha", tipo: "select", titulo: es.extra.fecha, opciones: [{ valor: "hoy", texto: es.extra.fechas.hoy }, { valor: "7", texto: es.extra.fechas.siete }, { valor: "30", texto: es.extra.fechas.treinta }] },
        ]}
        lote={[{ texto: es.extra.pararSeleccionadas, alHacer: async (ids) => { for (const id of ids) { try { await cliente.accionTarea(id, "parar"); } catch { /* sigue */ } } franja({ texto: es.equipo.deshacer.listo }); setVuelta((v) => v + 1); } }]}
        exportar={{ archivo: "tareas.csv" }} vacio={{ titulo: es.tareas.vacio.titulo, accion: { texto: es.tareas.vacio.accion, alHacer: () => setNueva(true) } }} />
      <NuevaTarea abierta={nueva} alCerrar={() => setNueva(false)} alCreada={() => setVuelta((v) => v + 1)} cliente={cliente} />
      {menu && <Menu ancla={menu.ancla} nombre={es.extra.masAcciones} items={items(menu.t)} alCerrar={() => setMenu(null)} />}
      <Dialogo abierto={!!ver} texto={ver ? `${ver.titulo} · ${nombreVisible(ver.agente)} · ${ESTADO[ver.estado][0]}${ver.repetir ? " · " + ver.repetir : ""}` : ""}
        si={es.extra.cerrar} no={es.extra.cerrar} alAceptar={() => setVer(null)} alCancelar={() => setVer(null)} />
    </div>
  );
}
