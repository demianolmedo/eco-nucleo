/**
 * Paso 6: plantilla y lista de agentes con nombre y qué hace. Es un formulario corto que la persona va escribiendo, no
 * un listado de datos: no pagina (R2, excepción escrita). No hay tope; desde el quinto agente, la línea de gasto.
 *
 * Fase 11b: el paso pasa por hasta tres momentos con el mismo punto de avance. "Elegir" (con la cuarta tarjeta "Por
 * rubro", que abre la grilla de rubros), "preguntas" (Paso6Preguntas) y "equipo" (la lista de agentes y sus tareas).
 */
import { Boton } from "../../componentes/Boton";
import type { Plantilla, PlantillaResumen } from "../../api/esquemas";
import { es, t } from "../../textos/es";
import { AVISO_GASTO_DESDE, PLANTILLAS } from "./maquina";
import { OpcionesGrandes } from "./OpcionesGrandes";
import { Paso6Preguntas } from "./Paso6Preguntas";
import { Paso6Rubro } from "./Paso6Rubro";
import { Paso6Tareas } from "./Paso6Tareas";
import type { PropsPaso } from "./tipos";

export const POR_RUBRO = "rubro";

export interface PropsRubro {
  plantillas: PlantillaResumen[] | null | "error";
  plantilla: Plantilla | null;
  porRubro: boolean;
  alPorRubro(si: boolean): void;
  alElegirRubro(id: string): void;
  alReintentar(): void;
  respuestas: Record<string, string>;
  setRespuestas(r: Record<string, string>): void;
  encendidas: string[];
  setEncendidas(c: string[]): void;
}

function ListaAgentes({ e, cambiar, agentes, setAgentes }: PropsPaso) {
  const T = es.asistente.paso6;
  const poner = (i: number, k: "nombre_visible" | "que_hace", v: string) => setAgentes(agentes.map((a, j) => (j === i ? { ...a, [k]: v } : a)));
  function agregar() {
    setAgentes([...agentes, { nombre_visible: "", que_hace: "" }]);
    requestAnimationFrame(() => { const ins = document.querySelectorAll<HTMLInputElement>("[data-campo-nombre]"); ins[ins.length - 1]?.focus(); });
  }
  const recomendado = e.recomendado ?? 2;
  const aLaVez = e.despiertos_max ?? recomendado;
  return (
    <>
      {e.memoria_gb ? <p className="nota" data-memoria><i className="punto azul" aria-hidden="true" />{t(es.extra.memoriaRecomienda, { n: e.memoria_gb, m: recomendado })}</p> : null}
      <div className="campo-chico">
        <label htmlFor="a-la-vez">{es.ajustes.despiertos.titulo}</label>
        <select id="a-la-vez" className="entrada" value={aLaVez} onChange={(ev) => cambiar({ despiertos_max: Number(ev.target.value) })}>
          {Array.from({ length: 12 }, (_, i) => i + 1).map((n) => <option key={n} value={n}>{n}</option>)}
        </select>
      </div>
      <div className="lista-equipo">
        {agentes.map((a, i) => (
          <div className="fila-agente" key={i}>
            <label className="solo-lector" htmlFor={"an" + i}>{T.nombre}</label>
            <input className="entrada" id={"an" + i} data-campo-nombre placeholder={T.nombre} maxLength={40} value={a.nombre_visible} onChange={(ev) => poner(i, "nombre_visible", ev.target.value)} />
            <label className="solo-lector" htmlFor={"aq" + i}>{T.queHace}</label>
            <input className="entrada" id={"aq" + i} placeholder={T.queHace} maxLength={80} value={a.que_hace} onChange={(ev) => poner(i, "que_hace", ev.target.value)} />
            <Boton variante="fantasma" soloIcono icono="cerrar" aria-label={es.equipo.menu.quitar + " " + (a.nombre_visible || T.nombre)} disabled={agentes.length < 2} onClick={() => setAgentes(agentes.filter((_, j) => j !== i))} />
          </div>
        ))}
      </div>
      <div><Boton icono="mas" onClick={agregar}>{T.agregar}</Boton></div>
      {agentes.length >= AVISO_GASTO_DESDE && <p className="nota" role="status"><i className="punto aviso" aria-hidden="true" />{T.gasto}</p>}
    </>
  );
}

export function Paso6Equipo(p: PropsPaso & PropsRubro) {
  const { e, cambiar, setAgentes } = p;
  const T = es.asistente.paso6;
  const sinPlantillas = p.plantillas === "error";
  const elegir = (v: string) => {
    if (v === POR_RUBRO) { if (!sinPlantillas) p.alPorRubro(true); return; }
    p.alPorRubro(false);
    const pl = v as keyof typeof PLANTILLAS;
    cambiar({ plantilla: pl, rubro: "" });
    setAgentes(PLANTILLAS[pl].map((a) => ({ ...a })));
  };

  if (e.momento_6 === "preguntas" && p.plantilla) {
    return <Paso6Preguntas plantilla={p.plantilla} respuestas={p.respuestas} alCambiar={p.setRespuestas} />;
  }
  if (e.momento_6 === "equipo" && p.plantilla) {
    return (
      <>
        <ListaAgentes {...p} />
        <Paso6Tareas plantilla={p.plantilla} agentes={p.agentes} encendidas={p.encendidas} alCambiar={p.setEncendidas} />
      </>
    );
  }
  return (
    <>
      <OpcionesGrandes nombre={es.asistente.pasos[5].titular} valor={p.porRubro ? POR_RUBRO : e.plantilla} alElegir={elegir} compactas={p.porRubro}
        opciones={[
          { valor: POR_RUBRO, titulo: es.asistente.rubro.porRubro, apagada: sinPlantillas, sub: sinPlantillas ? es.asistente.rubro.errorCarga : undefined },
          { valor: "uno", titulo: T.unAsistente }, { valor: "chico", titulo: T.equipoChico }, { valor: "vacio", titulo: T.deCero },
        ]} />
      {sinPlantillas && <div><Boton chico onClick={p.alReintentar}>{es.errores.reintentar}</Boton></div>}
      {p.porRubro && Array.isArray(p.plantillas) ? <Paso6Rubro plantillas={p.plantillas} valor={e.rubro} alElegir={p.alElegirRubro} /> : null}
      {!p.porRubro && <ListaAgentes {...p} />}
    </>
  );
}
