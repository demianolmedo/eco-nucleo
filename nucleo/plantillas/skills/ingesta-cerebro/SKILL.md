---
name: ingesta-cerebro
description: Usar cuando llega la tarea fija de ingesta del cerebro, o cuando el dueño pide "procesa lo nuevo", "ingiere las fuentes" u "organiza el cerebro". Convierte lo nuevo o cambiado de las fuentes en notas organizadas (PARA, frontmatter, tag de dominio, personas y entidades enlazadas) y lo marca como procesado. Solo el coordinador.
---

# Ingesta del cerebro

Convierte lo crudo en conocimiento conectado: cada fuente nueva termina en una o más notas que se tejen con las que ya
hay. La guía de carpetas está en `cerebro/sistema/kit/LEEME.md` y la lista de dominios en `cerebro/sistema/kit/taxonomia.md`.

## Cuándo usarla
- Cuando llega la tarea fija de ingesta.
- Cuando el dueño pide procesar lo nuevo.

## Cuándo no
- Si no eres el coordinador: avísale al coordinador lo que encontraste.
- Para guardar un aprendizaje tuyo: eso es una memoria.

## Pasos
1. `eco cerebro pendientes --tope 40` (o el tope que diga la tarea), y mira también `cerebro/0-entrada/`: lo que alguien
   dejó ahí (un documento entregado, una nota sin clasificar) se procesa igual que una fuente. Si no hay pendientes y la
   entrada está vacía, termina: no hay nada.
2. Por cada archivo de la lista, en orden:
   1. Léelo. Si es código, configuración o un volcado sin texto útil, no hace falta una nota: márcalo igual (paso 6).
   2. Busca si ya hay una nota del mismo tema: `eco buscar "<tema>"`. Si la hay, **actualízala** (no dupliques).
   3. Si no, crea la nota en la carpeta que corresponde (proyectos, áreas, recursos, decisiones, personas o entidades),
      con la plantilla `cerebro/sistema/kit/plantilla-nota.md`: frontmatter completo, un tag de dominio de la lista y
      `fuente:` con la ruta del archivo.
   4. Personas y empresas que aparezcan: enlázalas con `[[...]]`. Si no tienen nota, créala solo con lo que dice la fuente
      (lo que no se sabe queda como "pendiente"). Nunca inventes datos.
   5. Si la fuente contradice algo ya escrito, pon `> [!warning] Contradicción: …` en las dos notas y avísale al dueño.
   6. Lo que no sepas clasificar va a `cerebro/0-entrada/` con una línea de por qué.
3. Marca lo procesado: `eco cerebro marcar <ruta> [<ruta> …]` (todas las rutas de las fuentes que terminaste). Lo de
   `0-entrada/` que ya pasó a notas se mueve a `4-archivo/entrada/` (no se borra).
4. Si un dominio juntó 3 o más notas nuevas, agrégalas a su `mocs/MOC - <dominio>.md`.
5. Verifica (abajo). Si todo da bien, deja una línea en tu handoff: cuántas fuentes, cuántas notas nuevas y cuántas actualizadas.

## Cómo se verifica
- `eco cerebro revisar` sin errores. Si marca errores en notas que escribiste, corrígelas y vuelve a correrlo.
- `eco cerebro pendientes` muestra menos que antes (lo marcado ya no aparece).
- Ningún valor de clave, token o contraseña en lo que escribiste: `eco cerebro revisar` también lo busca.

## Errores conocidos
- Copiar el documento entero: la nota resume y enlaza; el original queda en la fuente (`fuente:`).
- Crear una nota nueva por cada archivo aunque el tema ya exista: primero se busca.
- Marcar sin haber escrito la nota: lo marcado no vuelve a aparecer hasta que la fuente cambie.
