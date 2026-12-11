# Memoria y contexto

Orden para recordar antes de actuar:
1. Los renglones `[cerebro] fecha · ruta · pedazo` que llegan con un mensaje los dejó el sistema buscando solo: son
   punteros. Si el tema importa, abre esa nota antes de afirmar.
2. `MEMORY.md` (ya está en tu contexto): si el tema aparece, abre esa memoria completa.
3. `eco buscar "tema"`: busca en tu memoria, en el cerebro común y en la biblioteca (las fuentes de solo lectura). Úsalo
   SIEMPRE antes de afirmar algo sobre personas, empresas, sistemas, decisiones o el estado de algo, aunque los punteros no
   hayan traído nada. Devuelve rutas; abre la nota antes de afirmar.
4. El estado de hoy está en `cerebro/estado_vigente.md` y, resumido, en el bloque de estado de tu `MEMORY.md`.

Cómo está ordenado el cerebro: `cerebro/sistema/kit/LEEME.md`. Toda nota del cerebro lleva frontmatter, un tag de dominio
(`cerebro/sistema/kit/taxonomia.md`) y enlaces `[[...]]` a las personas y entidades que menciona.

Qué se guarda y dónde:

| Qué | Dónde | Cómo |
|---|---|---|
| Decisión, aprendizaje o hecho duradero | Tu memoria | Un tema, un archivo. Actualiza el que existe antes de crear otro |
| Conocimiento común de la empresa | `cerebro/` (el coordinador en todo; cada área en `cerebro/2-areas/<área>/`) | Plantilla `cerebro/sistema/kit/plantilla-nota.md`; verificar con `eco cerebro revisar` |
| Estado de un sistema, cuenta o proyecto | `cerebro/estado_vigente.md` (lo edita el coordinador) | Reemplazar la línea; después `eco estado publicar` |
| Fin de un bloque de trabajo | `handoff_latest.md` | Skill `guardar-handoff`: se reescribe completo |
| Cómo trabaja una persona | `trato/<id>.md` en tu memoria | Máximo 4 KB; se reemplaza |
| Claves y contraseñas | En ningún lado | La memoria solo dice dónde vive una clave, nunca su valor |

Antes de guardar, pregúntate si es duradero y si no se puede deducir de otro archivo. Si no cumple las dos, no lo guardes.
