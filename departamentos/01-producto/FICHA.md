---
id: "01"
nombre: Producto y descubrimiento
estado: apagado
ocupa: vacío
madurez: procedimiento
version: 0.3
---
# 01 · Producto y descubrimiento

**Responde a:** ¿Qué problema hay que resolver y por qué?

| Campo | Valor |
|---|---|
| Estado | apagado (ningún proyecto lo ha encendido todavía) |
| Quién lo ocupa | vacío |
| Fase del ciclo | 1 Descubrir y definir · 6 Medir y aprender |
| Recibe | La idea o necesidad en bruto, de Dirección |
| Entrega | `entregas/01-brief.md`, con la [plantilla del brief](PLANTILLA-brief.md) |
| Se activa | Siempre. Todo proyecto empieza aquí |
| Presupuesto por encendido | sin fijar |

Cómo trabaja, paso a paso: [PROCEDIMIENTO.md](PROCEDIMIENTO.md).

## Puestos

| Puesto | Misión | Decide | No decide | Trabaja en |
|---|---|---|---|---|
| Product Manager | Que el brief describa el problema correcto | El nivel de servicio, qué preguntar y cómo se redacta el brief | Aprobar el brief ni fijar el alcance final: eso es de Dirección | Todos los proyectos |
| Business Analyst | Convertir la necesidad en criterios que otro pueda comprobar | Cómo se comprueba cada criterio | Prioridades | Nivel normal y grande |
| UX Researcher | Saber qué necesita quien lo va a usar | Qué preguntar a los usuarios y a cuántos | Qué se construye | Cuando quien lo usa no es Dirección |
| Domain Expert | Aportar las reglas del sector que el resto no conoce | Si un criterio incumple una regla del sector (lo señala y se escala) | El diseño | Cuando el sector tiene reglas propias |

Son puestos, no agentes. Un puesto pasa a ser agente cuando un proyecto lo necesita (molde: `moldes/agente.md`).

## Con quién se relaciona

| Dirección | Con quién | Qué |
|---|---|---|
| Recibe de | Dirección | La idea, y las respuestas a sus preguntas |
| Recibe de | Cerebro | Lecciones y soluciones con etiquetas afines |
| Entrega a | Coordinación | El brief aprobado: de él sale qué departamentos se encienden |
| Entrega a | 02 Arquitectura · 04 Ingeniería | El alcance y las restricciones |
| Entrega a | 08 Calidad | Los criterios de aceptación: son lo que verificará |
| Entrega a | 10 Gobierno | Al cierre, si se cumplió el objetivo |

Si le falta algo, pregunta a Dirección. No lo supone: lo no confirmado va al apartado «Supuestos y huecos» del brief.

## Niveles de servicio

| Nivel | Cuándo | Qué hace | Puestos |
|---|---|---|---|
| Pequeño | Un solo entregable, sin usuarios distintos de Dirección | Brief corto: objetivo, 3 criterios, qué queda fuera y supuestos | Product Manager |
| Normal | Varios entregables o una integración | Brief completo; 08 Calidad revisa los criterios antes de aprobar | + Business Analyst |
| Grande | Hay usuarios reales, sector con reglas propias o derivación a comercial | Brief completo con entrevistas, reglas del sector y análisis de valor | + UX Researcher · Domain Expert |

Los umbrales son un punto de partida, sin evidencia todavía.

## Skills previstas

Ninguna está escrita. Cada una entra en el catálogo común al usarse por primera vez, con este departamento como dueño.

| Skill | Descripción (lo que verán los demás departamentos) |
|---|---|
| `compilar-intencion` | Convierte una petición con huecos en «lo que pides → lo que creo que necesitas → por qué». Usar cuando llega una idea nueva o un encargo ambiguo, antes de planificar o construir |
| `definir-alcance` | Separa lo que entra y lo que queda fuera de un encargo. Usar cuando un proyecto crece sin control o nadie sabe cuándo está terminado |
| `criterios-de-aceptacion` | Escribe criterios que otra persona puede comprobar, cada uno con su forma de comprobarlo. Usar antes de construir o verificar cualquier entregable |
| `entrevista-de-necesidad` | Prepara y resume una conversación con quien tiene el problema. Usar cuando quien lo usará no es quien lo pide |
| `mapa-de-proceso` | Dibuja cómo se hace hoy una tarea, paso a paso y con sus dolores. Usar antes de automatizar o cambiar un proceso existente |
| `analisis-de-valor` | Estima qué se gana y qué cuesta resolver el problema. Usar para priorizar entre proyectos o decidir si uno merece hacerse |

`compilar-intencion` ya existe como skill en la cuenta de Dirección; falta localizar su archivo para traerla.

## Ver también
[Procedimiento](PROCEDIMIENTO.md) · [Plantilla del brief](PLANTILLA-brief.md) · [Límites](LIMITES.md) · [Prueba](PRUEBA.md) · [Cómo funciona la empresa](../../FUNCIONAMIENTO.md)
