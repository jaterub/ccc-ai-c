# Catálogo

Todo lo que la empresa sabe hacer, en un sitio. Antes de crear algo, se mira aquí.

## Dónde vive cada cosa
| Qué | Dónde | Por qué ahí |
|---|---|---|
| Piezas (agentes, skills, orquestadores, reglas, permisos) | `piezas/` + `piezas/inventario.json` | Es el almacén: cada pieza con dueño, origen y huella; los proyectos montan solo las que necesitan |
| Instalador (bajada y subida de piezas) | `taller/instalador/ccc_sync.py` | Compara huellas; nunca escribe sin `--apply` |
| Lo que monta cada proyecto | `.claude/piezas.json` en el repo del proyecto | El proyecto decide qué lleva |

## Reglas
- Una pieza es de toda la empresa. Su departamento **dueño** la mantiene; usarla puede cualquiera.
- La descripción dice **qué hace** y **cuándo usarla**. Es lo único que ven los demás.
- Las piezas no se renombran por departamento: el dueño va en la columna y en `inventario.json`.
- Pieza nueva = archivo en `piezas/` + entrada en `inventario.json` + una fila aquí. CI falla si falta algo.
- Bajada y subida, siempre por PR y con las pruebas en verde.

## Piezas en el almacén
| Pieza | Dueño | Qué hace |
|---|---|---|
| `orquestadores/jefe-loop` | Coordinación | Orquestador del loop: triaje, plan, construir, verificar, criticar, entregar |
| `agentes/planner` | 01 Producto | Descompone un encargo en plan con dependencias |
| `agentes/researcher` | Coordinación | Busca hechos y fuentes verificables |
| `agentes/builder` | 04 Ingeniería | Construye código, documentos o análisis |
| `agentes/critic` | 08 Calidad | Crítica adversarial contra los criterios de terminado |
| `agentes/verifier` | 08 Calidad | Verificación objetiva: ejecuta, recalcula, contrasta |
| `skills/ponytail-review` | 04 Ingeniería | Revisa los cambios actuales; solo propone |
| `skills/ponytail-audit` | 04 Ingeniería | Audita un repo entero; solo propone |
| `reglas/codigo-minimo` | 04 Ingeniería | Regla de código mínimo (ponytail, MIT) + su licencia |
| `reglas/flujo-git` | 10 Gobierno | Ramas, PR, revisión independiente, fusión con merge commit, borrar rama, nunca reescribir `main` |
| `permisos/settings-base` | 07 Seguridad | Permisos base de Claude Code |
| `check/ficha` | 10 Gobierno | Gramática del check canónico (fases, cajas opcionales, tareas) y estados derivados; la usa el validador del taller |
| `check/kanban` | 10 Gobierno | Opcional: check ↔ Issues y tablero de GitHub, configuración por cliente, plan previo, journal y guardas de cierre. Ver [procedimiento](departamentos/10-gobierno/PROCEDIMIENTO-KANBAN.md). |
| `infra/postgres` | 05 Plataforma | Arranca PostgreSQL local con Docker Compose cuando un proyecto necesita persistencia propia |
| `infra/arranque` | 05 Plataforma | Arranque común: hook de inicio que compara piezas con CCC y guarda `pre-push` con tests en uv. Ver su README. |
