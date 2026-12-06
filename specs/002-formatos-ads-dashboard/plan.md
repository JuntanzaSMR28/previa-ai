# Technical Implementation Plan: Formatos de Pauta, Media Planning, Español Latino y Dashboard Analítico

**Feature**: `specs/002-formatos-ads-dashboard`  
**Git Branch**: `feature/002-formatos-ads-dashboard`  
**Version**: 2.0.0  
**Status**: Plan Aprobado  

---

## 1. Arquitectura y Flujo de Datos

```
[UI Next.js: Stage 1 Briefing Deck]
  ├── SelectorDeCanal (Red Social + Formato + Toggle Pauta/Orgánico)
  ├── AgenteEstratega (Semillas: Ciudad y NSE opcionales)
  │     ├── Propuesta: idDelPublico + Chips interactivos de Zonas (NSE)
  │     └── Alerta de Media Planning: Compatibilidad Arte/Copy vs Formato
  └── Validación Localizada en Español Latino
         │
         ▼ (JSON stdin)
[Python CLI Bridge: previa.puente]
  ├── Acción: proponer_panel (evalúa formato + genera zonas + respeta semillas)
  └── Acción: simular (inyecta formato y contexto de pauta a cada persona)
         │
         ▼
[Motor Previa: previa/motor.py, previa/estratega.py, previa/simulacion.py]
  ├── Ingesta de canales.json (incluye TikTok y matriz de formatos pauta/orgánico)
  └── Generación de personas con zonas exactas validadas por el usuario
         │
         ▼ (JSON stdout)
[UI Next.js: Stage 3 Dossier Ejecutivo]
  ├── Dashboard Analítico Neo-Brutalista
  │     ├── Embudo de Atención (Hook Rate -> Lectura -> Intención)
  │     ├── Radar de Fricciones (Barras horizontales por motivo)
  │     └── Veredicto y Citas Cualitativas de Personas Sintéticas
  └── 100% Español Latino Nativo
```

---

## 2. Contratos Técnicos y Modificaciones de Esquema

### 2.1. Base de Conocimiento de Canales (`conocimiento/canales.json`)
Se actualiza para incluir `tiktok` y la matriz de formatos con criterios psicológicos de consumo publicitario:
- **Instagram**:
  - `reels_ad`: Consumo rápido (<3s gancho), vertical 9:16, audio activado, alta exigencia visual.
  - `stories_ad`: Efímero, navegación rápida con pulgar, swipe/sticker link directo.
  - `feed_ad`: Lectura de copy secundario hasta 125 caracteres visibles antes del "...más".
- **Facebook**:
  - `feed_ad`: Titular prominente, botón CTA de enlace, espacio para comentarios y debate social.
  - `stories_reels_ad`: Formato vertical dinámico, menor paciencia para textos largos.
  - `grupos_comunidad`: Percepción de recomendación orgánica vs intrusión de marca.
- **TikTok**:
  - `in_feed_ad`: Estética nativa ("Don't make ads, make TikToks"), retención crítica en segundos 1-2.
  - `spark_ad`: Apalancado en perfiles reales/creadores, genera mayor credibilidad inicial.
- **WhatsApp**:
  - `directo_outbound`: Máxima susceptibilidad al spam; mensaje de texto directo o plantilla.
  - `click_to_whatsapp`: Lead calificado que llega desde un anuncio previo buscando asesoría rápida.
  - `estado_canal`: Consumo pasivo semiprivado.
- **LinkedIn**:
  - `sponsored_content`: Feed corporativo, tono profesional, propuesta de valor B2B o carrera.
  - `inmail_patrocinado`: Mensaje directo en buzón; alta fricción si suena genérico o invasivo.

### 2.2. Contrato de Datos Python (`previa/`)
- **`previa/simulacion.py`**:
  - `Pieza`: Agregar `formato: str | None = None` y `es_pauta: bool = True`.
  - `texto_de_canal`: Incorporar el contexto del formato y la etiqueta de pauta en el prompt de la persona sintética.
- **`previa/estratega.py`**:
  - `Zona`: Conservar `zona`, `personas`, `perfil` e incorporar `nse: int` (estrato 1 a 6).
  - `Propuesta`: Agregar `evaluacion_formato: dict[str, Any]` (compatible, advertencia, sugerencia).
  - `proponer_panel`: Aceptar `formato`, `es_pauta` y `enfoque_nse` opcionales.
- **`previa/puente.py`**:
  - Actualizar lectura de argumentos en `peticion` para propagar `formato`, `es_pauta`, `ciudad`, `enfoque_nse` y `zonas` manuales.

### 2.3. Contrato TypeScript en Web (`web/src/lib/previa/`)
- **`tipos.ts`**:
  - `CANALES`: Extender a `["whatsapp", "instagram", "facebook", "tiktok", "linkedin", "email"] as const`.
  - Formatos tipados:
    ```typescript
    export type FormatoCanal = {
      id: string;
      nombre: string;
      descripcion: string;
      esPauta: boolean;
    };
    ```
  - `ZonaDelPanel`: Incorporar `nse?: number`.
  - `Propuesta`: Incorporar `evaluacion_formato?: { compatible: boolean; advertencia?: string }`.
- **`briefing.ts`**:
  - Modelo `Briefing` ampliado:
    ```typescript
    export interface Briefing {
      copy: string;
      canal: Canal;
      formato: string;
      esPauta: boolean;
      ciudadSemilla: string;
      enfoqueNse: string;
      tieneImagen: boolean;
      visual: string;
      marca: string;
      propuesta: Propuesta | null;
      publico: string;
      zonasEditadas: ZonaDelPanel[] | null;
      propuestaPara: { copy: string; canal: Canal; formato: string } | null;
    }
    ```
  - Traducción al 100% de todos los mensajes de validación y utilitarios (`faltaParaDesplegar`, `problemaDeLaImagen`).

---

## 3. Plan de Componentes Frontend (Next.js Neo-Brutalismo)

### 3.1. `selector-de-canal.tsx`
- Selector visual de redes sociales (Píldoras accesibles).
- Desplegable / Sub-píldoras de formato publicitario según la red elegida.
- Switch / Selector de modo: `[Anuncio Pago / Pauta]` vs `[Contenido Orgánico]`.
- 100% accesible (teclado `Tab`/flechas, lectores de pantalla).

### 3.2. `agente-estratega.tsx`
- **Filtros semilla opcionales**:
  - Selector de Ciudad: `[Medellín]`, `[Bogotá]`, `[Cali]`, `[Barranquilla]`, `[Nacional]`, `[Detectar automáticamente]`.
  - Enfoque NSE: `[Masivo NSE 2-3]`, `[Medio NSE 3-4]`, `[Premium NSE 5-6]`, `[Todos]`.
- **Alerta de Media Planning**:
  - Badge visual Neo-brutalista si el copy no encaja con el formato (ej. texto largo en TikTok Reels).
- **Control de Zonas Interactivas**:
  - Renderizado de zonas como Chips eliminables: `[El Poblado (Estrato 6) (2) ✕]`.
  - Modal o input inline sencillo para `[+ Agregar barrio/zona]`.

### 3.3. `etapa-dossier.tsx` (Dashboard Analítico)
- **Embudo de Atención del Panel**:
  - Barra visual de 3 etapas:
    1. *Detención / Hook Rate*: % y número absoluto que se detuvo a leer.
    2. *Retención*: % que leyó el copy completo.
    3. *Intención Positiva*: % con disposición favorable o de acción.
- **Radar de Fricciones**:
  - Barras horizontales por categoría de objeción (Precio, Credibilidad, Claridad del mensaje, Tono de marca).
- **Veredicto y Voces del Panel**:
  - Citas destacadas con tarjeta de persona (nombre, edad, barrio y estrato socioeconómico).

### 3.4. Localización Integral a Español Latino
- Limpieza completa de términos en inglés en:
  - `barra-de-etapas.tsx`
  - `etapa-briefing.tsx`
  - `etapa-en-vivo.tsx`
  - `etapa-dossier.tsx`
  - `zona-de-carga.tsx`
  - `aviso-de-falla.tsx`

---

## 4. Auditoría de Riesgos y Segunda Opinión (Zero Yes-Man)

| Riesgo Técnico / de Negocio | Impacto | Mitigación Arquitectónica |
| :--- | :--- | :--- |
| **Aumento de latencia/tokens al validar formato** | Medio | Mantener la evaluación de formato dentro de la llamada única de `proponer_panel`, sin disparar llamadas adicionales a la API. |
| **Incompatibilidad con simulaciones anteriores guardadas (`grupos/`)** | Alto | El motor debe mantener valores por defecto tolerantes: si `formato` no viene en un JSON antiguo, asume formato estándar del canal y `es_pauta=true`. |
| **Falsas promesas en el Dashboard (Violar Principio I)** | Crítico | Las etiquetas del Dashboard deben explicitar claramente: *"Resultados observados en el panel de simulación de 6 personas"*, prohibiendo proyectar ventas o tasas de conversión generales. |
| **Fricción visual en pantallas estrechas (Mobile/Laptop 13")** | Medio | Los selectores de formato y zonas deben utilizar flex-wrap y diseño responsivo sin desbordamiento horizontal. |

---

## 5. Criterios de Aceptación y Verificación

1. **Pruebas de Python**:
   - `tests/test_estratega.py`: Valida que el estratega genera y respeta formatos, semillas y evaluación de medios.
   - `tests/test_simulacion.py`: Valida que la simulación inyecta el formato publicitario.
   - `tests/test_puente.py`: Valida el CLI bridge con las nuevas cargas útiles JSON.
   - Todo el suite de pruebas en verde (`pytest`).
2. **Pruebas de Frontend (TypeScript & Lint)**:
   - Verificación de tipos TypeScript (`npm run build` o `tsc --noEmit`).
   - Inspección visual en navegador: selección de formato TikTok/Instagram/Facebook/WhatsApp, interactividad de chips de zonas y renderizado del Dashboard en modo mock y real.
