# Dirección y coordinación

Las dos capas que están por encima de los departamentos.

## Dirección
| Campo | Valor |
|---|---|
| Quién lo ocupa | una persona |
| Responde a | ¿Qué se hace, con qué prioridad y con cuánto presupuesto? |
| Decide | Estrategia · prioridades · presupuesto · aprobaciones · gobierno |
| No se delega | Lo listado en [FUNCIONAMIENTO.md §7](../FUNCIONAMIENTO.md) |

## Coordinación
| Campo | Valor |
|---|---|
| Quién lo ocupa | vacío (será un agente) |
| Responde a | ¿Qué departamentos hacen falta aquí y en qué orden? |
| Recibe | El brief aprobado |
| Hace | Enciende departamentos según su ficha, encarga el trabajo, recoge resultados y coordina su verificación e integración. Ver el [procedimiento común](COORDINACION.md). |
| Check canónico | Sigue el [procedimiento de validación local](../departamentos/10-gobierno/PROCEDIMIENTO-KANBAN.md#validar-el-check-local) antes de publicar un cambio en el check o solicitar un plan de sincronización. |
| Entrega | `entregas/00-plan.md`: qué departamentos se encienden, en qué orden y por qué |
| No puede | Aprobar, fusionar ni levantar un bloqueo. Propone; Dirección decide |
| Prueba | Cada departamento encendido está justificado por la ficha · ninguno encendido «por si acaso» |

El procedimiento común de CCC es la referencia de este puesto. El orquestador `jefe-loop` es una pieza separada para los proyectos que lo declaren.
