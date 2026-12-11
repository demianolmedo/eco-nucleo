# Contraste de los tokens

Generado por `npm run contraste` (scripts/contraste.mjs) desde `src/diseno/tokens.css`. Fórmula WCAG 2.x.
Mínimo: 4,5:1 para texto; 3:1 para bordes de controles, íconos, puntos y anillo de foco (WCAG 1.4.11).
`--borde` solo separa tarjetas y filas: es decorativo y WCAG 1.4.11 no le pide mínimo; el contorno de los controles usa `--borde-control`.

| Primer plano | Fondo | Uso | Claro | Oscuro | Mínimo | Resultado |
|---|---|---|---|---|---|---|
| `--texto` | `--fondo` | texto | 15,10:1 #18212F/#F6F7F9 | 16,83:1 #F7F3EC/#0B1320 | 4,5:1 | pasa |
| `--texto` | `--superficie` | texto | 16,19:1 #18212F/#FFFFFF | 15,44:1 #F7F3EC/#121C2D | 4,5:1 | pasa |
| `--texto` | `--superficie-2` | texto | 14,29:1 #18212F/#EEF1F5 | 11,54:1 #F7F3EC/#1E3350 | 4,5:1 | pasa |
| `--texto-2` | `--fondo` | texto | 5,42:1 #5B6677/#F6F7F9 | 8,87:1 #A9B4C4/#0B1320 | 4,5:1 | pasa |
| `--texto-2` | `--superficie` | texto | 5,81:1 #5B6677/#FFFFFF | 8,14:1 #A9B4C4/#121C2D | 4,5:1 | pasa |
| `--texto-2` | `--superficie-2` | texto | 5,13:1 #5B6677/#EEF1F5 | 6,09:1 #A9B4C4/#1E3350 | 4,5:1 | pasa |
| `--azul` | `--fondo` | texto | 6,39:1 #2F5D8C/#F6F7F9 | 8,20:1 #7FB0E6/#0B1320 | 4,5:1 | pasa |
| `--azul` | `--superficie` | texto | 6,85:1 #2F5D8C/#FFFFFF | 7,53:1 #7FB0E6/#121C2D | 4,5:1 | pasa |
| `--azul` | `--superficie-2` | texto | 6,05:1 #2F5D8C/#EEF1F5 | 5,63:1 #7FB0E6/#1E3350 | 4,5:1 | pasa |
| `--acento-texto` | `--superficie` | texto | 5,18:1 #C2410C/#FFFFFF | 10,13:1 #FDBA74/#121C2D | 4,5:1 | pasa |
| `--acento-texto` | `--fondo` | texto | 4,83:1 #C2410C/#F6F7F9 | 11,04:1 #FDBA74/#0B1320 | 4,5:1 | pasa |
| `--sobre-acento` | `--acento` | texto | 6,60:1 #1B1206/#F97316 | 6,60:1 #1B1206/#F97316 | 4,5:1 | pasa |
| `--error` | `--superficie` | texto | 5,44:1 #C0392B/#FFFFFF | 5,99:1 #F0736A/#121C2D | 4,5:1 | pasa |
| `--error` | `--fondo` | texto | 5,07:1 #C0392B/#F6F7F9 | 6,53:1 #F0736A/#0B1320 | 4,5:1 | pasa |
| `--ok` | `--superficie` | no-texto | 4,33:1 #1F8A5B/#FFFFFF | 7,71:1 #4CC38A/#121C2D | 3:1 | pasa |
| `--aviso` | `--superficie` | no-texto | 3,64:1 #B7791F/#FFFFFF | 8,77:1 #E3B341/#121C2D | 3:1 | pasa |
| `--acento-punto` | `--superficie` | no-texto | 3,56:1 #EA580C/#FFFFFF | 6,09:1 #F97316/#121C2D | 3:1 | pasa |
| `--acento-punto` | `--fondo` | no-texto | 3,32:1 #EA580C/#F6F7F9 | 6,64:1 #F97316/#0B1320 | 3:1 | pasa |
| `--foco` | `--fondo` | no-texto | 6,39:1 #2F5D8C/#F6F7F9 | 8,20:1 #7FB0E6/#0B1320 | 3:1 | pasa |
| `--foco` | `--superficie` | no-texto | 6,85:1 #2F5D8C/#FFFFFF | 7,53:1 #7FB0E6/#121C2D | 3:1 | pasa |
| `--borde-control` | `--superficie` | no-texto | 3,63:1 #7D8797/#FFFFFF | 4,19:1 #6A7FA0/#121C2D | 3:1 | pasa |
| `--borde-control` | `--fondo` | no-texto | 3,39:1 #7D8797/#F6F7F9 | 4,57:1 #6A7FA0/#0B1320 | 3:1 | pasa |
| `--borde-control` | `--superficie-2` | no-texto | 3,20:1 #7D8797/#EEF1F5 | 3,14:1 #6A7FA0/#1E3350 | 3:1 | pasa |
| `--borde` | `--superficie` | separador | 1,30:1 #DDE2EA/#FFFFFF | 1,51:1 #2A3B55/#121C2D | no aplica | decorativo |
| `--borde` | `--fondo` | separador | 1,21:1 #DDE2EA/#F6F7F9 | 1,64:1 #2A3B55/#0B1320 | no aplica | decorativo |

Todos los pares pasan.
