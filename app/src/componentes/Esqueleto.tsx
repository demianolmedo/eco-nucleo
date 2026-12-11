/** Barras de carga. El ancho sale de una clase (w0 a w4), nunca de un estilo en línea, por la CSP. */
export function Barra({ i = 0 }: { i?: number }) {
  return <span className={"esq w" + (i % 5)} aria-hidden="true" />;
}

/** Filas de esqueleto del mismo alto que las reales (40 px). */
export function FilasEsqueleto({ filas, columnas }: { filas: number; columnas: number }) {
  return (
    <>
      {Array.from({ length: filas }, (_, i) => (
        <tr key={i} aria-hidden="true" className="fila-esqueleto">
          {Array.from({ length: columnas }, (_, j) => <td key={j}><Barra i={i + j} /></td>)}
        </tr>
      ))}
    </>
  );
}

export function TarjetasEsqueleto({ filas }: { filas: number }) {
  return (
    <ul className="tabla-tarjetas esqueleto" aria-hidden="true">
      {Array.from({ length: filas }, (_, i) => <li key={i}><Barra i={i} /><Barra i={i + 2} /></li>)}
    </ul>
  );
}
