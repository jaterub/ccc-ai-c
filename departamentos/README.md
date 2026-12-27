# Departamentos

Todos tienen la misma forma: `FICHA.md` (qué es), `LIMITES.md` (qué puede tocar) y `PRUEBA.md` (cómo se comprueba su trabajo).

| Departamento | Responde a | Se activa | Estado |
|---|---|---|---|
| [01 · Producto y descubrimiento](01-producto/FICHA.md) | ¿Qué problema hay que resolver y por qué? | Siempre. Todo proyecto empieza aquí. | apagado |
| [02 · Arquitectura y diseño](02-arquitectura/FICHA.md) | ¿Cómo debe encajar la solución? | Cuando hay más de un componente, una integración con otro sistema o una decisión difícil de deshacer. | apagado |
| [03 · Impacto, cambio y riesgos](03-impacto/FICHA.md) | ¿Qué puede romperse? | Cuando el proyecto cambia algo que ya funciona o incluye algo que no se puede deshacer. | apagado |
| [04 · Ingeniería y construcción](04-ingenieria/FICHA.md) | ¿Cómo se construye la solución? | Cuando hay que construir software. | apagado |
| [05 · Plataforma y entrega](05-plataforma/FICHA.md) | ¿Dónde corre y cómo se entrega? | Cuando algo debe ejecutarse fuera del equipo de Dirección (servidor, nube, tarea programada) o necesita un entorno reproducible. | apagado |
| [06 · Datos, modelos y agentes](06-datos-ia/FICHA.md) | ¿Qué parte es inteligente y cómo sabemos que acierta? | Cuando el proyecto usa datos, modelos, RAG o agentes. | apagado |
| [07 · Seguridad y privacidad](07-seguridad/FICHA.md) | ¿Cómo se protege el sistema? | Cuando hay datos personales, credenciales, acceso desde fuera o una acción irreversible. Siempre antes de hacer visible un repo. | apagado |
| [08 · Calidad y verificación](08-calidad/FICHA.md) | ¿Está demostrado que funciona? | Siempre que un entregable vaya a darse por terminado. | apagado |
| [09 · Operación y fiabilidad](09-operacion/FICHA.md) | ¿Sigue funcionando y cómo se recupera? | Cuando algo queda funcionando de forma continua: un servicio o una tarea programada. | apagado |
| [10 · Gobierno y mejora](10-gobierno/FICHA.md) | ¿Qué se decidió, cuánto costó y qué aprendimos? | Al cerrar cada proyecto. | apagado |

**Reservados** (sitio guardado, sin coste): [Ventas](reservados/ventas.md) · [Legal](reservados/legal.md) · [Finanzas](reservados/finanzas.md) · [Atención al cliente](reservados/atencion.md)

**Por encima de los departamentos:** [Dirección y coordinación](../direccion/FICHA.md)

Estados posibles: `encendido` (algún proyecto lo usa) · `apagado` (existe, nadie lo usa) · `reservado` (solo el sitio).
