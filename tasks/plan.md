# Plan de implementación: Previa.ai v1

Basado en [SPEC.md](../SPEC.md), aprobado el 27/09/2026. Las tareas con su detalle están en [todo.md](todo.md).

## Resumen

Se construye en cinco fases, cada una con un punto de control donde el equipo revisa antes de seguir. El orden no sigue solo las dependencias: **lo más riesgoso va primero.** El riesgo más grande del proyecto es que las personas sintéticas salgan todas iguales, así que eso se construye y se mide antes que la simulación. Si las personas no sirven, lo demás no importa.

## Decisiones de arquitectura

- **El grupo se genera en una sola llamada, no persona por persona.** Así el modelo ve a todo el grupo y puede hacerlas distintas a propósito. Además, el código verifica después que ninguna pareja repita valores y relación con la marca. Si falla, se regenera una vez y luego se avisa.
- **Cada persona se simula en una llamada aislada y en paralelo** (`concurrent.futures`, máximo 6 a la vez). Aisladas para que no se contagien entre ellas; en paralelo para cumplir los 2 minutos.
- **La pre-lectura de la pieza es una llamada aparte con el modelo principal.** Su resultado entra igual a todas las personas. Esto permite probar después un modelo barato para las personas sin perder conocimiento del mundo.
- **El modelo se pasa como argumento a cada función, nunca como global.** Así las pruebas unitarias usan un modelo falso, sin red y sin costo.
- **Costo desde la respuesta de OpenRouter.** OpenRouter devuelve el costo real de cada llamada si se le pide. Se verifica en la Tarea 2; si no funciona, se calcula con la tabla de precios.
- **Repo en GitHub, privado** (decidido 27/09/2026): `JuntanzaSMR28/previa-ai`.
- **Ramas:** el desarrollo va en `dev`; `main` solo recibe lo que cierra un punto de control. Si algún día hay GitHub Actions, se configuran para correr solo en `main` o en PR hacia `main`, nunca en cada push a `dev`, para no gastar minutos.

## Fases

| Fase | Tareas | Qué queda funcionando | Gasto estimado en modelo |
|---|---|---|---|
| 1. Base | 1-2 | Repo, configuración y conexión al modelo | < US$0,05 |
| 2. Personas | 3-5 | `previa grupo crear` y prueba de diversidad | ~US$0,80 |
| 3. Simulación | 6-9 | `previa simular` con detalle por persona, pruebas de atención y sensibilidad | ~US$2,50 |
| 4. Síntesis | 10-12 | Resumen de colega, `previa comparar` y casos reales | ~US$2,50 |
| 5. Ahorro | 13 | Prueba de un modelo barato para las personas (opcional) | ~US$1 |

**Total estimado: ~US$7 de ~US$8,4 disponibles.** Queda poco margen: cada corrida del banco de pruebas se anuncia con su costo antes de lanzarla, y las fases 4 y 5 pueden necesitar recarga.

## Puntos de control

1. **Después de la Tarea 2:** las pruebas pasan y una llamada real responde con su costo.
2. **Después de la Tarea 5 (el importante):** el equipo lee 3 grupos reales y la prueba de diversidad pasa en al menos 2 de 3 corridas. **Si las personas suenan iguales, se itera el prompt aquí y no se avanza.**
3. **Después de la Tarea 9:** una simulación completa de punta a punta, con atención y sensibilidad medidas.
4. **Después de la Tarea 12:** se cumplen los criterios de éxito 1 a 9 del spec, con el costo real medido.

## Riesgos y mitigaciones

| Riesgo | Impacto | Mitigación |
|---|---|---|
| Las personas salen iguales o estereotipadas | Alto | Se construye y mide primero (Fase 2), con verificación en el código además del revisor |
| El saldo no alcanza para el banco de pruebas | Medio | Pocos casos al inicio, costo anunciado antes de cada corrida, `--solo` para correr una parte |
| El modelo devuelve JSON mal formado | Medio | Validación estricta, un reintento y luego un error claro. Nunca se rellena |
| Los casos REAL-IG fueron pensados para un solo mensaje, no para un grupo | Medio | En la Tarea 12 se describe el público de cada caso a partir de sus comentarios reales, y se compara la reacción dominante, no persona por persona |
| El banco no es determinista | Medio | Toda conclusión sale de 3 corridas; un cambio de 1 o 2 casos es ruido |
| La salida se vuelve técnica y fría | Medio | Detector automático de jerga y porcentajes en la Tarea 10, y lectura de el equipo en cada punto de control |

## Preguntas que quedan

- **Conteos en la síntesis, tamaño del grupo (6) y público colombiano:** se toman por defecto como dice el spec, al aprobarlo. Se revisan en el punto de control 4 leyendo salidas reales.
- **Casos reales después de los 3 de Instagram:** no bloquea hasta la Tarea 12.
