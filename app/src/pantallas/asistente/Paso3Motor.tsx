/** Paso 3: el motor. Codex se ve pero queda apagado con "Pronto" hasta la fase 8 (CODEX_ACTIVO). */
import { useState } from "react";
import { es } from "../../textos/es";
import { TablaProveedores } from "../Proveedores";
import { CODEX_ACTIVO } from "./maquina";
import { OpcionesGrandes } from "./OpcionesGrandes";
import type { PropsPaso } from "./tipos";

export function Paso3Motor({ e, cambiar, motor }: PropsPaso) {
  const [tabla, setTabla] = useState(false);
  const T = es.asistente.paso3, M = es.extra.motores;
  const estadoClaude = motor?.instalado ? (motor.firma_ok ? T.instalado : T.antigua) : T.sinInstalar;
  return (
    <>
      <OpcionesGrandes nombre={es.asistente.pasos[2].titular} valor={e.motor} alElegir={(v) => cambiar({ motor: v as "claude" | "codex" })}
        opciones={[
          { valor: "claude", titulo: M.claude.nombre, sub: M.claude.de, estado: <><i className={"punto " + (motor?.instalado ? "ok" : "apagado")} aria-hidden="true" />{estadoClaude}</> },
          { valor: "codex", titulo: M.codex.nombre, sub: M.codex.de, apagada: !CODEX_ACTIVO, estado: <><i className="punto apagado" aria-hidden="true" />{CODEX_ACTIVO ? T.sinInstalar : es.extra.pronto}</> },
        ]} />
      <div><button type="button" className="enlace" aria-expanded={tabla} aria-controls="tabla-proveedores" onClick={() => setTabla(!tabla)}>{T.enlace}</button></div>
      <div id="tabla-proveedores" hidden={!tabla}><TablaProveedores /></div>
    </>
  );
}
