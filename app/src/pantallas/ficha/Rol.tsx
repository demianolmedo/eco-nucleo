import { useEffect, useState } from "react";
import type { Cuenta, CuentaAgente } from "../../api/esquemas";
import { Boton } from "../../componentes/Boton";
import { Campo } from "../../componentes/Campo";
import { es, t } from "../../textos/es";
import type { PropsPestana } from "./comun";

const TIPOS = ["coordinador", "area", "revisor"] as const;
const MODELOS = [["alta", es.equipo.rol.alta], ["media", es.equipo.rol.media], ["rapida", es.equipo.rol.rapida]] as const;

/** Rol: tipo (un solo coordinador), qué hace, cuenta y modelo (plan A), orden de respaldo y sus reglas. Se guardan en `respaldo[]`. */
export function Rol({ ficha, cambiar, cliente, hayOtroCoordinador }: PropsPestana) {
  const [cuentas, setCuentas] = useState<Cuenta[]>([]);
  const [regla, setRegla] = useState("");
  const [ahora, setAhora] = useState<CuentaAgente | null>(null);
  useEffect(() => { cliente.cuentas().then(setCuentas).catch(() => setCuentas([])); }, [cliente]);
  // fase 8b: con qué cuenta (y motor) corre ahora; si no es la del plan A, se dice hasta cuándo
  useEffect(() => { if (ficha.nombre) cliente.cuentaAgente(ficha.nombre).then(setAhora).catch(() => setAhora(null)); }, [cliente, ficha.nombre]);
  const r = ficha.rol, planA = r.respaldo[0] ?? { cuenta: "", modelo: "media" }, resto = r.respaldo.slice(1);
  const nombreCuenta = (id: string) => cuentas.find((c) => c.id === id)?.etiqueta ?? id;
  const motorDe = (id: string) => cuentas.find((c) => c.id === id)?.motor;
  const horaVuelve = (iso?: string | null) => (iso ? new Intl.DateTimeFormat("es", { hour: "2-digit", minute: "2-digit" }).format(new Date(iso)) : "");
  const mover = (i: number, d: number) => cambiar((b) => { const l = b.rol.respaldo.slice(1); const j = i + d; if (j < 0 || j >= l.length) return b; [l[i], l[j]] = [l[j], l[i]]; b.rol.respaldo = [b.rol.respaldo[0], ...l]; return b; });
  const [arrastrado, setArrastrado] = useState<number | null>(null);
  return (
    <div className="grupo-campos">
      <div className="campo">
        <span className="etiqueta" id="et-tipo">{es.equipo.rol.tipo}</span>
        <div className="opciones" role="radiogroup" aria-labelledby="et-tipo">
          {TIPOS.map((tp) => {
            const bloqueado = tp === "coordinador" && hayOtroCoordinador && r.tipo !== "coordinador";
            return <button key={tp} type="button" className="opcion" role="radio" aria-checked={r.tipo === tp} disabled={bloqueado} aria-disabled={bloqueado || undefined}
              onClick={() => cambiar((b) => { b.rol.tipo = tp; return b; })}>{es.equipo.rol[tp]}</button>;
          })}
        </div>
      </div>
      <Campo etiqueta={es.equipo.rol.queHace} maxLength={120} value={r.funcion} onChange={(e) => { const v = e.target.value; cambiar((b) => { b.rol.funcion = v; return b; }); }} />
      <div className="sub-seccion">
        <span className="titulo-seccion">{es.cuentas.ficha.cuentaModelo}</span>
        {ahora && !ahora.principal && ahora.cuenta && (
          <p className="nota" role="status" data-en-respaldo><i className="punto aviso" aria-hidden="true" />{t(es.cuentas.avisos.paso, { agente: ficha.identidad.nombre_visible, cuenta: nombreCuenta(ahora.cuenta), hora: horaVuelve(ahora.vuelve) })}</p>
        )}
        <div className="fila-2">
          <div className="campo">
            <label htmlFor="rol-cuenta">{es.extra.cuenta}</label>
            <select id="rol-cuenta" className="entrada" value={planA.cuenta} onChange={(e) => { const v = e.target.value; cambiar((b) => { b.rol.respaldo[0] = { ...planA, cuenta: v }; return b; }); }}>
              {cuentas.map((c) => <option key={c.id} value={c.id}>{c.etiqueta}</option>)}
            </select>
          </div>
          <div className="campo">
            <span className="etiqueta" id="et-cap">{es.equipo.rol.capacidad}</span>
            <div className="opciones" role="radiogroup" aria-labelledby="et-cap">
              {MODELOS.map(([v, txt]) => <button key={v} type="button" className="opcion" role="radio" aria-checked={planA.modelo === v}
                onClick={() => cambiar((b) => { b.rol.respaldo[0] = { ...planA, modelo: v }; return b; })}>{txt}</button>)}
            </div>
          </div>
        </div>
      </div>
      <div className="sub-seccion">
        <span className="titulo-seccion" id="et-cupo">{es.cuentas.ficha.siSeAcaba}</span>
        <span className="apoyo">{es.cuentas.ficha.arrastra}</span>
        {/* Lista fija y corta (hasta 7 respaldos): no pagina. Se ordena arrastrando o con Subir y Bajar. */}
        <ol className="reglas orden-respaldo" aria-labelledby="et-cupo">
          {resto.map((x, i) => (
            <li key={x.cuenta + i} draggable onDragStart={() => setArrastrado(i)} onDragOver={(e) => e.preventDefault()}
              onDrop={() => { if (arrastrado !== null && arrastrado !== i) mover(arrastrado, i - arrastrado); setArrastrado(null); }}>
              <span className="asa" aria-hidden="true">{i + 1}</span>
              <span>{motorDe(x.cuenta) && motorDe(x.cuenta) !== motorDe(planA.cuenta) ? es.cuentas.ficha.otroMotor : es.cuentas.ficha.planB} · {nombreCuenta(x.cuenta)} · {MODELOS.find((m) => m[0] === x.modelo)?.[1] ?? x.modelo}</span>
              <Boton chico variante="fantasma" disabled={i === 0} onClick={() => mover(i, -1)}>{es.extra.subir}</Boton>
              <Boton chico variante="fantasma" disabled={i === resto.length - 1} onClick={() => mover(i, 1)}>{es.extra.bajar}</Boton>
            </li>
          ))}
          <li className="pronto"><span className="asa" aria-hidden="true">{resto.length + 1}</span><span>{es.cuentas.ficha.local}</span><span className="marca-tipo">{es.cuentas.tarjeta.pronto}</span></li>
        </ol>
      </div>
      <div className="sub-seccion">
        <span className="titulo-seccion" id="et-reglas">{es.equipo.rol.reglas}</span>
        {/* Lista corta escrita por el dueño (hasta 50): no pagina. */}
        <ul className="reglas" aria-labelledby="et-reglas">
          {r.reglas.map((rg, i) => (
            <li key={i}><span>{rg}</span><Boton chico variante="fantasma" soloIcono icono="cerrar" aria-label={es.extra.quitarRegla + ": " + rg}
              onClick={() => cambiar((b) => { b.rol.reglas.splice(i, 1); return b; })} /></li>
          ))}
        </ul>
        <div className="agregar-fila">
          <label className="solo-lector" htmlFor="nueva-regla">{es.extra.nuevaRegla}</label>
          <input id="nueva-regla" className="entrada" maxLength={200} value={regla} onChange={(e) => setRegla(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter" && regla.trim()) { const v = regla.trim(); cambiar((b) => { b.rol.reglas.push(v); return b; }); setRegla(""); } }} />
          <Boton disabled={!regla.trim()} onClick={() => { const v = regla.trim(); cambiar((b) => { b.rol.reglas.push(v); return b; }); setRegla(""); }}>{es.equipo.rol.agregarRegla}</Boton>
        </div>
      </div>
    </div>
  );
}
