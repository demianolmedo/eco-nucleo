---
name: sintesis-cerebro
description: Usar cuando llega la tarea fija de síntesis semanal del cerebro, o cuando el dueño pide "ordena el cerebro" o "resumen de la semana del cerebro". Pone al día los MOC, resuelve huérfanas y tags faltantes, marca contradicciones y candidatas a archivo, y deja un informe. Solo el coordinador.
---

# Síntesis semanal del cerebro

El "sueño" del cerebro: una vez por semana se ordena lo que entró. No se borra nada.

## Cuándo usarla
- Con la tarea fija semanal.
- Cuando el dueño pide ordenar el cerebro.

## Cuándo no
- Si no eres el coordinador.
- Para procesar fuentes nuevas: eso es `ingesta-cerebro`.

## Pasos
1. `eco cerebro revisar`. Anota los errores y avisos.
2. Corrige los errores (frontmatter, tag de dominio, enlaces rotos). Un texto con forma de credencial se quita y se avisa
   al dueño.
3. Huérfanas: enlaza cada una a su MOC y a 1 o 2 notas relacionadas; si no tiene lugar, va a `4-archivo/`.
4. MOCs: en cada `mocs/MOC - <dominio>.md`, la lista de notas de ese dominio (título y una línea), ordenada por tema.
5. Notas sin cambios hace más de 90 días y de proyectos terminados: muévelas a `4-archivo/` (se mueven, no se borran).
6. Contradicciones (`[!warning]`) sin resolver: lístalas para el dueño.
7. Escribe el informe `cerebro/sistema/sintesis-AAAA-MM-DD.md` (frontmatter con `type: informe`): qué entró esta semana,
   qué se ordenó, qué quedó pendiente y qué tiene que decidir el dueño. Corto.
8. Si cambió cómo funciona el cerebro (una carpeta nueva, un criterio), anótalo en `cerebro/sistema/bitacora.md`.

## Cómo se verifica
- `eco cerebro revisar` sin errores y con menos avisos que al empezar.
- El informe existe y lo enlaza `mocs/MOC - Inicio.md`.

## Errores conocidos
- Reescribir notas de las áreas: se enlazan y se ordenan, el contenido es de ellas.
- Borrar lo viejo: se archiva y se marca con `superada_por:` si otra nota lo reemplaza.
