/**
 * Paso 9: corre la prueba de instalación del núcleo. Con fallas, las muestra en palabras simples y no dice "listo".
 * Con éxito, el aviso trae "Deshacer" durante unos minutos (fase 11b): deshace todo el plan y vuelve al asistente. Si la
 * configuración cambió después de aplicarlo, el núcleo responde con la lista de cambios y se pregunta "¿Deshacer igual?".
 */
import { useEffect, useState } from "react";
import { Boton } from "../../componentes/Boton";
import { Dialogo } from "../../componentes/Dialogo";
import { es, t } from "../../textos/es";
import type { PropsPaso } from "./tipos";

const VALE_MS = 5 * 60_000;   // "vale unos minutos"

export function Paso9Listo({ cliente, error, alProbar, alDeshecho }: PropsPaso & { alProbar(ok: boolean): void; alDeshecho(): void }) {
  const [r, setR] = useState<{ ok: boolean; fallas: string[] } | null>(null);
  const [vale, setVale] = useState(true);
  const [cambios, setCambios] = useState<string[] | null>(null);
  useEffect(() => {
    let vivo = true;
    cliente.probarInstalacion().then((x) => { if (vivo) { setR(x); alProbar(x.ok); } }).catch(() => { if (vivo) { alProbar(false); error(es.errores.nucleo); } });
    const reloj = setTimeout(() => setVale(false), VALE_MS);
    return () => { vivo = false; clearTimeout(reloj); };
  }, [cliente]); // eslint-disable-line react-hooks/exhaustive-deps
  async function deshacer(forzar = false) {
    try {
      const x = await cliente.deshacerTodo(forzar);
      if ("cambios" in x) setCambios(x.cambios); else alDeshecho();
    } catch { error(es.errores.guardar); }
  }
  if (!r) return <p className="nota" role="status" aria-busy="true"><span className="ocupado" aria-hidden="true" /><span className="solo-lector">{es.extra.muestras.cargando}</span></p>;
  if (!r.ok) return <ul className="renglones fallas" role="alert">{r.fallas.map((f) => <li key={f}><i className="punto error" aria-hidden="true" />{f}</li>)}</ul>;
  return (
    <>
      <div className="nota-con-accion" role="status">
        <p className="nota"><i className="punto ok" aria-hidden="true" />{es.asistente.paso9.nota}</p>
        {vale && <Boton chico onClick={() => void deshacer()}>{es.equipo.deshacer.deshacer}</Boton>}
      </div>
      <Dialogo abierto={!!cambios} peligro texto={cambios ? t(es.extra.deshacerIgual, { cambios: cambios.join(", ") }) : ""} si={es.equipo.deshacer.deshacer} no={es.equipo.pausar.no}
        alCancelar={() => setCambios(null)} alAceptar={() => { setCambios(null); void deshacer(true); }} />
    </>
  );
}
