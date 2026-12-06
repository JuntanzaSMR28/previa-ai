# Tasks: Formatos de Pauta, Media Planning, Español Latino y Dashboard Analítico

**Feature**: `specs/002-formatos-ads-dashboard`  
**Git Branch**: `feature/002-formatos-ads-dashboard`  
**Plan Reference**: [plan.md](./plan.md)  
**Status**: Ready for Implementation  

---

## Fase 1: Motor de Conocimiento y Modelos de Python (Backend)

- [x] **Tarea 1.1**: Actualizar `conocimiento/canales.json`  
  - Agregar `tiktok` con datos de penetración y criterios psicológicos de consumo.  
  - Incorporar matriz de formatos por canal (distinguiendo pauta publicitaria vs contenido orgánico).  
  *Verificación*: Archivo JSON sintácticamente válido y parseado correctamente por `previa.simulacion.cargar_canales()`.

- [x] **Tarea 1.2**: Extender `previa/simulacion.py`  
  - Agregar atributos `formato: str | None = None` y `es_pauta: bool = True` a la clase `Pieza`.  
  - Actualizar `texto_de_canal()` para que inyecte el formato específico y la condición de pauta en la simulación.  
  *Verificación*: Pruebas de `Pieza` y validación de canales pasando en `pytest`.

- [x] **Tarea 1.3**: Actualizar `previa/estratega.py` y `prompts/estratega.md`  
  - Incorporar campo de evaluación de compatibilidad de formato (`alerta_formato` / `evaluacion_formato`).  
  - Permitir semillas opcionales de `ciudad` y `enfoque_nse`.  
  - Incluir estrato socioeconómico (NSE) en las zonas propuestas.  
  *Verificación*: `tests/test_estratega.py` ejecutándose con las nuevas validaciones.

- [x] **Tarea 1.4**: Actualizar `previa/puente.py` (CLI Bridge)  
  - Propagar `formato`, `es_pauta`, `ciudad`, `enfoque_nse` y `zonas` en las acciones `proponer_panel` y `simular`.  
  *Verificación*: Llamada por CLI con mock JSON responde sin errores de schema.

- [x] **Tarea 1.5**: Correr suite de pruebas de Python  
  - Ejecutar `uv run pytest` o `py -m pytest tests/` y asegurar 100% pruebas en verde.  
  *Verificación*: 530 pruebas pasando limpiamente en verde (0 fallas).

---

## Fase 2: Contratos de Datos y Tipos en TypeScript (Frontend)

- [x] **Tarea 2.1**: Actualizar `web/src/lib/previa/tipos.ts`  
  - Añadir `tiktok` a `CANALES`.  
  - Declarar interfaces de formatos publicitarios (`FormatoCanal`).  
  - Extender `ZonaDelPanel` con `nse?: number`.  
  - Extender `Propuesta` con `alerta_formato?: string | null`.  
  *Verificación*: Tipos exportados y consistentes con el contrato de Python; 0 errores de compilación tsc.

- [x] **Tarea 2.2**: Localizar y actualizar `web/src/lib/previa/briefing.ts`  
  - Traducir al 100% las funciones de validación a español latino nativo (`faltaParaAnalizar`, `faltaParaDesplegar`, `problemaDeLaImagen`).  
  - Ampliar interfaz `Briefing` con campos de formato, pauta, ciudad semilla, enfoque NSE y zonas editadas.  
  *Verificación*: Cero textos en inglés en `briefing.ts`; suite Vitest pasando en verde.

- [x] **Tarea 2.3**: Actualizar `web/src/lib/previa/tablero.ts`, `estados.ts` y `sellos.ts`  
  - Traducir descripciones de sellos, categorías y estados a terminología publicitaria en español latino.  
  - Definir funciones auxiliares de cálculo para el embudo (Hook Rate, Retención, Intención) y conteo de fricciones.  
  *Verificación*: Cálculos del tablero probados con datos mock de simulación y Vitest 100% en verde.

---

## Fase 3: Componentes UI de Captura y Copiloto (Stage 1)

- [x] **Tarea 3.1**: Rediseñar `SelectorDeCanal` (`selector-de-canal.tsx`)  
  - Selector de red social con inclusión de TikTok.  
  - Desplegable / botones de formatos dinámicos según el canal seleccionado.  
  - Toggle / Selector de `Pauta Publicitaria (Ad)` vs `Contenido Orgánico`.  
  - Accesibilidad total con teclado y etiquetas en español.  
  *Verificación*: Cambiar de red social conmuta dinámicamente la lista de formatos disponibles.

- [x] **Tarea 3.2**: Mejorar `AgenteEstratega` (`agente-estratega.tsx`) con modelo híbrido  
  - Añadir selectores semilla opcionales (Ciudad / Mercado y Enfoque de Estrato NSE).  
  - Mostrar badge de alerta de compatibilidad de formato cuando aplique.  
  - Implementar visualización y edición de zonas mediante **Chips interactivos** con botón eliminar `[✕]` y opción `[+ Agregar zona]`.  
  *Verificación*: Las zonas se pueden eliminar y añadir interactivamente; la simulación toma las zonas modificadas.

- [x] **Tarea 3.3**: Localizar `EtapaBriefing` (`etapa-briefing.tsx`)  
  - Traducir títulos, descripciones, botones, estados y mensajes de ayuda a español latino profesional.  
  *Verificación*: Cero palabras en inglés en el Stage 1.

---

## Fase 4: Dashboard Analítico Neo-Brutalista (Stage 3)

- [x] **Tarea 4.1**: Diseñar y construir el Dashboard Visual en `etapa-dossier.tsx`  
  - **Embudo de Atención**: Tarjeta con barras porcentuales de Hook Rate (detención), Retención (lectura completa) e Intención favorable.  
  - **Radar de Fricciones**: Visualización de barras horizontales categorizadas (Precio, Credibilidad, Claridad, Tono de marca).  
  - KPI de Balance y Veredicto general del panel.  
  *Verificación*: Los gráficos se renderizan nítidos en estilo Neo-brutalista (bordes negros marcados, colores contrastantes, sombras duras).

- [x] **Tarea 4.2**: Renderizado de Citas y Testimonios Cualitativos  
  - Tarjetas de personas sintéticas destacando nombre, edad, barrio y estrato socioeconómico (NSE) junto a su testimonio textual.  
  *Verificación*: El dossier equilibra armónicamente la analítica cuantitativa con la profundidad cualitativa.

---

## Fase 5: Localización Integral, Verificación y Build

- [x] **Tarea 5.1**: Auditoría y traducción final de componentes restantes  
  - `barra-de-etapas.tsx`  
  - `zona-de-carga.tsx`  
  - `aviso-de-falla.tsx`  
  - `etapa-en-vivo.tsx`  
  - `estudio.tsx`  
  *Verificación*: Búsqueda global de cadenas residuales en inglés en `web/src/components/`.

- [x] **Tarea 5.2**: Verificación de compilación de TypeScript y Next.js  
  - Ejecutar verificación de tipos o `npm run build` en `web/`.  
  *Verificación*: Compilación limpia sin errores tipográficos.

- [x] **Tarea 5.3**: Prueba funcional integral en navegador  
  - Levantar servidor de desarrollo con `npm run dev`.  
  - Comprobar flujo completo: selección de red y formato, semillas del estratega, chips de zonas, simulación y visualización del nuevo dashboard.  
