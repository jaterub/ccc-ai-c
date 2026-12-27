# Regla · flujo git y PR (pieza reglas/flujo-git · dueño 10 Gobierno)

Se aplica a todo cambio en un repo de la empresa: CCC o un proyecto.

1. **Una rama por entrega concreta** (`tipo/tema-corto`: `feat/`, `fix/`, `chore/`, `ccc-bajada-vN`, `subida/<proyecto>-<fecha>`). Nada se escribe directo en `main`.
2. **PR siempre, con descripción útil:** qué cambia, por qué, evidencia (salida real de pruebas y comprobaciones), riesgos y cómo revertir.
3. **Antes de pedir el ok:** CI en verde y revisión independiente (un agente distinto, sin el contexto del autor). Un fallo de CI que ya existía se documenta en el PR y se arregla en otro PR; nunca se ignora en silencio.
4. **Fusionar en `main` requiere el ok explícito de Dirección para ese PR.** Una pregunta o un "sigue" no es un ok de fusión.
5. **Fusionar con "Create a merge commit"**, nunca squash ni rebase: los commits citados como versión (`.claude/piezas.json`, sellos) deben seguir existiendo en `main`.
6. **PR apilado** (su base es la rama de otro PR): antes de fusionarlo, comprobar que su base ya es `main`.
7. **Borrar la rama al fusionar.** Sus commits quedan en `main` y la rama se puede restaurar desde el PR.
8. **Nunca reescribir la historia de `main`:** ni `push --force`, ni `rebase --root`, ni enmendar commits ya publicados.
9. **Bajada y subida de piezas:** solo con `taller/instalador/ccc_sync.py` y por PR. Si sale `tocado`, se para en ese archivo y se hace antes su subida.
10. **Si un paso falla o no se puede comprobar:** parar, no abrir el PR y decir qué falló y qué falta.
