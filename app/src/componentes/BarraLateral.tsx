import { NOMBRE_APP } from "../marca";
import { armarHash, seccionesVisibles, type Ruta } from "../rutas";
import { es, t } from "../textos/es";
import { Icono, type NombreIcono } from "./Icono";

interface Props { actual: Ruta; pendientes: number; salud: "ok" | "detenido" | "sin-motor" | "actualizando"; detenidos: number; isla?: boolean }

/** Barra lateral: Equipo, Cuentas, Aprobaciones (con contador), Tareas, Memoria, Actividad y, abajo, Ajustes; pie con la salud. */
export function BarraLateral({ actual, pendientes, salud, detenidos, isla = false }: Props) {
  const SECCIONES = seccionesVisibles(isla);
  const enlace = (s: (typeof SECCIONES)[number]) => (
    <a key={s.ruta} href={armarHash(s.ruta)} aria-current={s.ruta === actual ? "page" : undefined}
      className={[s.soloAncha && "solo-ancha", s.abajo && "nav-ajustes"].filter(Boolean).join(" ") || undefined}>
      <Icono nombre={s.icono as NombreIcono} grande />
      <span>{s.texto}</span>
      {s.ruta === "aprobaciones" && pendientes > 0 && <b className="contador">{pendientes}</b>}
    </a>
  );
  const textoSalud = salud === "ok" ? es.marco.salud.ok : salud === "detenido" ? t(es.marco.salud.detenido, { n: detenidos }) : salud === "sin-motor" ? es.marco.salud.sinMotor : es.marco.salud.actualizando;
  const punto = salud === "ok" ? "ok" : salud === "actualizando" ? "azul" : salud === "detenido" ? "aviso" : "error";
  return (
    <aside className="lateral">
      <a className="marca" href={armarHash("equipo")}>
        <svg className="marca-signo" viewBox="0 0 24 24" aria-hidden="true"><rect x="2" y="2" width="20" height="20" rx="6" /><path d="M8 16V8l8 8V8" /></svg>
        <span>{NOMBRE_APP}</span>
      </a>
      <nav className="nav" aria-label={es.extra.navegacion}>{SECCIONES.filter((s) => !s.abajo).map(enlace)}</nav>
      <div className="separa" />
      <nav className="nav nav-abajo" aria-label={es.marco.secciones.ajustes}>{SECCIONES.filter((s) => s.abajo).map(enlace)}</nav>
      <div className="salud" role="status"><i className={"punto " + punto} aria-hidden="true" /><span>{textoSalud}</span></div>
    </aside>
  );
}
