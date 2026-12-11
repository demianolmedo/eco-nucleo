# Cómo está armado el cerebro

El cerebro es la memoria común de la empresa: lo que saben todos los agentes. Se ordena como el de AgentesNexo
(PARA + grafo de personas y entidades + un tag de dominio por nota), se alimenta solo y se consulta solo.
Este archivo lo genera el kit: no se edita (se reemplaza en cada actualización).

## Carpetas
| Carpeta | Qué va | Quién escribe |
|---|---|---|
| `0-entrada/` | lo que llegó y todavía no se clasificó (la ingesta deja aquí lo dudoso, con el motivo) | coordinador |
| `1-proyectos/` | algo con objetivo y fin: una carpeta por proyecto | coordinador |
| `2-areas/<área>/` | lo continuo de cada área (procesos, criterios, cómo se trabaja) | el agente de esa área, y el coordinador |
| `3-recursos/` | referencia: repos, runbooks, documentos, modelo de datos | coordinador |
| `4-archivo/` | lo terminado o reemplazado (se mueve aquí; no se borra) | coordinador |
| `personas/` | fichas del equipo (las genera el kit desde la configuración) y de clientes o proveedores | kit; coordinador para las de afuera |
| `entidades/` | empresas: clientes, proveedores, socios | coordinador |
| `decisiones/` | `AAAA-MM-DD-tema.md`: qué se decidió, por qué y quién | coordinador |
| `mocs/` | mapas por dominio y `MOC - Inicio` | coordinador |
| `sistema/` | informes de síntesis, bitácora del cerebro (`sistema/bitacora.md`); `sistema/kit/` lo genera el kit | coordinador |
| `estado_vigente.md` | lo que hoy está en amarillo o en rojo | coordinador (`eco estado publicar`) |
| `biblioteca/` | (de versiones anteriores) se lee igual; lo nuevo va a `3-recursos/` | — |

## Cada nota
- Frontmatter con `title`, `date` (AAAA-MM-DD), `type`, `tags` y `summary`; `fuente:` cuando sale de un documento o
  de una conversación. Plantilla: `sistema/kit/plantilla-nota.md`.
- Al menos un tag de DOMINIO de la lista cerrada (`sistema/kit/taxonomia.md`), más los tags libres que quiera.
- Enlaza con `[[nombre de la nota]]` a las personas y entidades que menciona, y a 2 o 3 notas relacionadas.
- Lo reemplazado no se borra: se le agrega `superada_por: "[[nota nueva]]"` y `valida_hasta: AAAA-MM-DD`.
- Nunca un valor de clave, token o contraseña: solo dónde vive. Los datos de personas, sí.

## Cómo se alimenta
- **Ingesta** (skill `ingesta-cerebro`, la corre el coordinador con una tarea fija): `eco cerebro pendientes` dice qué hay
  nuevo o cambiado en las fuentes; cada fuente se resume en notas organizadas y se marca con `eco cerebro marcar`.
- **Síntesis semanal** (skill `sintesis-cerebro`): MOCs al día, huérfanas, tags faltantes, contradicciones y candidatas a
  archivo, con un informe en `sistema/`.

## Cómo se consulta
- Antes de cada mensaje, el sistema busca solo y deja hasta 4 punteros `[cerebro] fecha · ruta · pedazo`. Son punteros:
  abre la nota antes de afirmar.
- A pedido: `eco buscar "tema"` (palabras y, si la instalación lo tiene, significado). Busca en la memoria propia, el
  cerebro y la biblioteca (las fuentes de solo lectura).

## Cómo se verifica
`eco cerebro revisar`: 0 errores (frontmatter, tag de dominio, enlaces rotos, textos con forma de credencial). Los avisos
(huérfanas, falta summary, entrada vieja) se resuelven en la síntesis.
