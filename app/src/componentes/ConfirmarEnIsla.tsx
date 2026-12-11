/**
 * Fase C3: mientras una solicitud espera el sí de la persona en la isla, la app lo dice ("Confírmalo en la isla"), con
 * qué se va a hacer y la opción de cancelar. La isla es la que aprueba: la app no tiene ningún botón que apruebe.
 * Escucha el evento "eco:isla" que emite el cliente al esperar una solicitud.
 */
import { useEffect, useState } from "react";
import type { Cliente } from "../api/cliente";
import type { Solicitud } from "../api/esquemas";
import { es } from "../textos/es";
import { Boton } from "./Boton";

const I = es.isla;

export function ConfirmarEnIsla({ cliente }: { cliente: Cliente }) {
  const [sol, setSol] = useState<Solicitud | null>(null);
  const [cancelando, setCancelando] = useState(false);
  useEffect(() => {
    const f = (e: Event) => {
      const d = (e as CustomEvent<{ activo: boolean; solicitud: Solicitud }>).detail;
      setSol((s) => (d.activo ? d.solicitud : s?.id === d.solicitud.id ? null : s));
      if (!d.activo) setCancelando(false);
    };
    window.addEventListener("eco:isla", f);
    return () => window.removeEventListener("eco:isla", f);
  }, []);
  const detalle = (sol?.detalle ?? []).slice(0, 4);
  const ej = sol?.estado === "en_curso" ? sol.ejecucion : null;
  // fase C3: después del sí lo hace el panel; se muestra la etapa y el porcentaje solo si es real (bajando, por bytes)
  const avance = ej ? (ej.estado === "en_cola" ? es.capacidades.instalar.avance.en_cola
    : `${es.capacidades.instalar.avance[ej.etapa ?? "aplicando"]}${ej.avance != null ? ` ${ej.avance} %` : ""}`) : null;
  return (
    <div className={"confirmar-isla" + (sol ? " abierta" : "")} role="status" aria-live="polite" aria-hidden={!sol}>
      {sol && (
        <>
          <i className="punto aviso" aria-hidden="true" />
          <div className="texto">
            <b>{avance ? I.enCurso : I.titulo}</b>
            <span>{sol.titulo}</span>
            {avance && <span className="cifra" data-avance>{avance}</span>}
            {!avance && detalle.length > 0 && <ul>{detalle.map((d, i) => <li key={i}>{d}</li>)}</ul>}
            {!avance && (sol.detalle?.length ?? 0) > 4 && <span className="apoyo">{I.mas.replace("{n}", String((sol.detalle?.length ?? 0) - 4))}</span>}
          </div>
          {!avance && <Boton chico disabled={cancelando} onClick={() => { setCancelando(true); void cliente.descartarSolicitud(sol.id).catch(() => setCancelando(false)); }}>{I.cancelar}</Boton>}
          {/* M4: un cambio trabado (en cola, instalando o quitando) se cancela también con el sí de la isla */}
          {avance && ej && ["en_cola", "instalando", "quitando"].includes(ej.estado) && (
            <Boton chico disabled={cancelando} data-cancelar-cambio onClick={() => { setCancelando(true); void cliente.cancelarCambio(sol.id).catch(() => {}).finally(() => setCancelando(false)); }}>{I.cancelar}</Boton>
          )}
        </>
      )}
    </div>
  );
}
