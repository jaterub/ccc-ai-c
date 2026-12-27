# Proyectos

Cada proyecto vive en su propio repo. Aquí solo está el [registro](registro.md), con un enlace a cada uno.

## Dar de alta un proyecto
1. Crear su repo.
2. Copiar `moldes/proyecto.md` a ese repo como `PROYECTO.md` y rellenarlo.
3. Apuntar en `oferta.json` qué ofrece a los demás y regenerar el registro: `python taller/portfolio/registro.py --write`.
4. Leer del cerebro lo que comparta etiquetas.
5. Empezar por 01 Producto: el brief.

## Pedir algo a otro proyecto
1. Copiar `moldes/peticion.json` a `peticiones/<id>.json` y rellenarlo. Lo que no se sepa se escribe `por definir`.
2. `python taller/portfolio/peticion.py proyectos/peticiones/<id>.json --write` la valida, busca en [`oferta.json`](oferta.json) y guarda la respuesta propuesta: `TENGO`, `PARECIDO` o `NO TENGO`. Si cambia la oferta, se repite: la CI avisa de las respuestas que ya no coinciden.
3. Coordinación la confirma con el proyecto que lo tiene. Lo que falte lo busca quien lo pide, con el contexto que le prepara Coordinación.
4. El dato va directo de un proyecto a otro. Aquí solo quedan la petición y la respuesta.
