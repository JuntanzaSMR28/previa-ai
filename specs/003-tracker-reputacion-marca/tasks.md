# Implementation Tasks: Tracker de Reputación y Pulso en Redes Sociales (Living Brand Memory)

**Feature Branch**: `feature/003-tracker-reputacion-marca`  
**Status**: Ready  

---

## Fase 1: Motor Python de Reputación y Memoria Viva

- [x] **Tarea 1.1**: Crear `previa/reputacion.py`  
  - Dataclasses: `MencionRedSocial`, `ExpedienteMarca`.  
  - Funciones de slugificación, serialización (`a_dict`, `de_dict`) y almacenamiento en `conocimiento/marcas/{slug}.json` con TTL de 7 días.  
  *Verificación*: Pruebas de serialización y lectura de caché válidas y vencidas.

- [x] **Tarea 1.2**: Implementar Sondeo con Grounding y Fixture Mock  
  - Búsqueda teledirigida a redes sociales (`site:tiktok.com`, `site:twitter.com`, `site:reddit.com`, Google Reviews).  
  - Manejo de Cold Start para marcas nuevas (`origen="sin_huella"`).  
  - Fixture de demostración `conocimiento/marcas/brasa-aburra.json`.  
  *Verificación*: Consulta a marca conocida devuelve dolores y menciones; marca inventada devuelve fallback sin huella.

- [x] **Tarea 1.3**: Conectar con `previa/estratega.py` y `previa/puente.py`  
  - `proponer_panel` incluye `expediente_marca` en la propuesta.  
  - `puente.py` propaga el expediente en la respuesta del estratega.  
  *Verificación*: `pytest tests/test_estratega.py tests/test_puente.py` pasando en verde.

- [x] **Tarea 1.4**: Inyectar dolores reales en `previa/personas.py`  
  - Los arquetipos con relación de queja abierta o escepticismo adoptan los dolores reales detectados en redes.  
  *Verificación*: Las personas generadas reflejan quejas reales en su atributo `persona.marca.detalle`.

- [x] **Tarea 1.5**: Pruebas unitarias de backend  
  - Crear `tests/test_reputacion.py` con cobertura completa.  
  *Verificación*: Suite pytest 100% pasando.

---

## Fase 2: Contratos TypeScript y Tipos en Frontend

- [x] **Tarea 2.1**: Extender `web/src/lib/previa/tipos.ts`  
  - Tipos: `TemperaturaMarca`, `ReconocimientoMarca`, `MencionRedSocial`, `ExpedienteMarca`.  
  - Añadir `reputacion?: ExpedienteMarca` a `Propuesta`.  
  *Verificación*: Tipado estricto sin `any`.

- [x] **Tarea 2.2**: Actualizar `web/src/lib/previa/briefing.ts`  
  - Añadir `reputacion: ExpedienteMarca | null` a la interfaz `Briefing`.  
  *Verificación*: Funciones de briefing y peticiones tipadas correctamente.

- [x] **Tarea 2.3**: Sincronizar Mocks de Frontend  
  - Actualizar `propuesta-medellin.json` y `simulacion-medellin.json` con la clave `reputacion`.  
  *Verificación*: `npm test` en `web/` pasando en verde con 0 regresiones.

---

## Fase 3: Componentes UI de Reputación en el Estudio (Paso 1)

- [x] **Tarea 3.1**: Crear `TarjetaReputacion` (`tarjeta-reputacion.tsx`)  
  - Componente Neo-brutalista con badges de temperatura (`[🟢 Favorable]`, `[🟡 Fricción]`, `[🔴 Crisis]`, `[⚪ Sin Huella]`).  
  - Píldoras de dolores recurrentes en redes y virtudes.  
  - Desglose de citas clave de TikTok / X / Reddit.  
  *Verificación*: Renderizado interactivo y accesible.

- [x] **Tarea 3.2**: Integrar en `agente-estratega.tsx` y `etapa-briefing.tsx`  
  - Mostrar la tarjeta de reputación en redes dentro del panel del estratega.  
  - Permitir activar/desactivar dolores específicos para auditar en la simulación.  
  *Verificación*: La tarjeta se actualiza al cambiar o analizar la marca.

---

## Fase 4: Visualización en el Dossier (Paso 3) y Reporte PDF

- [x] **Tarea 4.1**: Incorporar métricas de reputación en `etapa-dossier.tsx`  
  - Widget en el dashboard analítico: contexto de reputación previa vs. resultado del panel.  
  *Verificación*: Visualización coherente con el estilo Neo-brutalista.

- [x] **Tarea 4.2**: Incorporar bloque de reputación en `reporte.tsx` (Página 1 del PDF)  
  - Ficha de reputación pública en redes dentro de la primera página del reporte ejecutivo.  
  *Verificación*: El reporte sigue paginándose estrictamente en 2 páginas.

---

## Fase 5: Verificación Integral y Pruebas Funcionales

- [x] **Tarea 5.1**: Verificación de compilación y pruebas automatizadas  
  - `.venv\Scripts\pytest` y `npm test` en verde.  
  - `npx tsc --noEmit` y `npm run build` sin errores.  
  *Verificación*: 0 errores de tipado o compilación.

- [x] **Tarea 5.2**: Prueba en vivo en navegador  
  - Levantar servidor de desarrollo y validar flujo completo con marca conocida y marca nueva.  
