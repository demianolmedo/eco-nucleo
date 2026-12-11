/**
 * Actividad (DISENO 4.7): registro de mensajes entre agentes, acciones y avisos. Es el único listado en vivo: arriba aparece
 * "{n} nuevas" y se cargan al tocar; nunca se mueve solo. Lo que escribió un agente se muestra como texto, nunca como HTML (E8).
 */
import { useCallback, useEffect, useMemo, useState } from "react";
import type { Cliente } from "../api/cliente";
import { AGENTES, nombreVisible } from "../api/doble";
import type { Actividad as TActividad, ParamsListado } from "../api/esquemas";
import { Boton } from "../componentes/Boton";
import { TablaPaginada, type Columna } from "../componentes/TablaPaginada";
import { es, miles, t } from "../textos/es";

const hora = new Intl.DateTimeFormat("es", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
const TIPO: Record<TActividad["tipo"], string> = { mensaje: es.actividad.tipos.mensaje, accion: es.actividad.tipos.accion, aviso: es.actividad.tipos.aviso, "cambio-cuenta": es.actividad.tipos.cambioCuenta };

export function Actividad({ cliente }: { cliente: Cliente }) {
  const [vuelta, setVuelta] = useState(0);
  const [nuevas, setNuevas] = useState(0);
  useEffect(() => cliente.eventos((e) => { if (e.tipo === "actividad.nueva" || e.tipo === "a2a.mensaje") setNuevas((n) => n + (e.tipo === "actividad.nueva" ? 1 : 0)); }), [cliente]);
  const cargar = useCallback((p: ParamsListado) => cliente.listar("actividad", p), [cliente]);
  const columnas: Columna<TActividad>[] = useMemo(() => [
    { id: "hora", titulo: es.actividad.columnas.hora, primero: "desc", celda: (a) => <span className="num">{hora.format(new Date(a.hora))}</span>, csv: (a) => a.hora },
    { id: "de", titulo: es.actividad.columnas.de, celda: (a) => nombreVisible(a.de), csv: (a) => nombreVisible(a.de) },
    { id: "para", titulo: es.actividad.columnas.para, ordena: false, celda: (a) => (a.para === "tu" ? es.extra.tu : nombreVisible(a.para)), csv: (a) => a.para },
    { id: "resumen", titulo: es.actividad.columnas.resumen, ordena: false, principal: true, celda: (a) => <><span className="marca-tipo">{TIPO[a.tipo]}</span> <span className="resumen-texto" data-resumen>{a.resumen}</span></>, csv: (a) => a.resumen },
  ], []);
  return (
    <div className="cascaron">
      {nuevas > 0 && (
        <div className="barra-pantalla">
          <Boton chico onClick={() => { setNuevas(0); setVuelta((v) => v + 1); }} data-nuevas>{t(es.actividad.nuevas, { n: miles(nuevas) })}</Boton>
        </div>
      )}
      <TablaPaginada<TActividad> titulo={es.marco.secciones.actividad} columnas={columnas} cargar={cargar} idDe={(a) => a.id} ordenInicial="hora:desc" vuelta={vuelta}
        filtros={[
          { id: "tipo", tipo: "chips", titulo: es.equipo.rol.tipo, contar: true, opciones: (["mensaje", "accion", "aviso", "cambio-cuenta"] as const).map((x) => ({ valor: x, texto: TIPO[x] })) },
          { id: "de", tipo: "select", titulo: es.actividad.columnas.de, opciones: AGENTES.map((a) => ({ valor: a.nombre, texto: a.visible })) },
          { id: "fecha", tipo: "select", titulo: es.extra.fecha, opciones: [{ valor: "hoy", texto: es.extra.fechas.hoy }, { valor: "7", texto: es.extra.fechas.siete }, { valor: "30", texto: es.extra.fechas.treinta }] },
        ]}
        exportar={{ archivo: "actividad.csv" }} vacio={{ titulo: es.extra.actividadVacia }} />
    </div>
  );
}
