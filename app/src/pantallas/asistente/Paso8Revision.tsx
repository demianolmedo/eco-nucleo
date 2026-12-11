/** Paso 8: el plan del núcleo en palabras simples y "Ver detalle" con el plan completo. "Instalar equipo" aprueba y aplica. */
import { useEffect, useState } from "react";
import { Icono } from "../../componentes/Icono";
import type { PlanPropuesto } from "../../api/esquemas";
import { es, t } from "../../textos/es";
import type { PropsPaso } from "./tipos";

export function Paso8Revision({ e, cliente, error, alPlan }: PropsPaso & { alPlan(p: PlanPropuesto | null): void }) {
  const T = es.asistente.paso8;
  const [plan, setPlan] = useState<PlanPropuesto | null>(null);
  const [detalle, setDetalle] = useState(false);
  useEffect(() => {
    let vivo = true;
    cliente.planEquipo().then((p) => { if (vivo) { setPlan(p); alPlan(p); } }).catch(() => { if (vivo) { alPlan(null); error(es.errores.nucleo); } });
    return () => { vivo = false; };
  }, [cliente]); // eslint-disable-line react-hooks/exhaustive-deps
  const bots = e.bots.filter((b) => b.dueno).length;
  const texto = plan ? (Array.isArray(plan.plan.texto) ? plan.plan.texto.join("\n") : plan.plan.texto) : "";
  return (
    <>
      <ul className="resumen-plan">
        <li><Icono nombre="carpeta" /><span>{t(T.carpeta, { ruta: "" })}<span className="mono">{e.raiz}</span></span></li>
        <li><Icono nombre="equipo" />{e.agentes.length === 1 ? T.agente : t(T.agentes, { n: e.agentes.length })}</li>
        <li><Icono nombre="telegram" />{bots === 1 ? T.bot : t(T.bots, { n: bots })}</li>
        {e.rubro && e.tareas.length > 0 && <li data-tareas><Icono nombre="tareas" />{e.tareas.length === 1 ? es.asistente.rubro.tareaProgramada : t(es.asistente.rubro.tareasProgramadas, { n: e.tareas.length })}</li>}
        <li><Icono nombre="rayo" />{T.arranque}</li>
      </ul>
      <div><button type="button" className="enlace" aria-expanded={detalle} aria-controls="plan-detalle" disabled={!plan} onClick={() => setDetalle(!detalle)}>{T.verDetalle}</button></div>
      <pre id="plan-detalle" className="tarjeta mono texto-crudo" hidden={!detalle}>{texto}</pre>
    </>
  );
}
