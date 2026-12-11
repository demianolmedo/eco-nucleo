import type { ReactNode } from "react";

type Tipo = "info" | "ok" | "atencion" | "error";
/** Aviso en franja discreta: borde neutro y un punto de color con la palabra al lado. Nunca fondo de color ni franja a la izquierda. */
export function Aviso({ tipo = "info", children, accion }: { tipo?: Tipo; children: ReactNode; accion?: ReactNode }) {
  return (
    <div className={"caja-aviso " + tipo} role={tipo === "error" ? "alert" : "status"}>
      <i className="punto" aria-hidden="true" />
      <p>{children}</p>
      {accion}
    </div>
  );
}
