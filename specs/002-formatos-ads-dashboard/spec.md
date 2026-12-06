# Feature Specification: Formatos de Pauta, Media Planning, Español Latino y Dashboard Analítico

**Feature Branch**: `feature/002-formatos-ads-dashboard`  
**Created**: 2026-10-12  
**Status**: Draft  
**Version**: 2.0.0  

## Contexto y Visión de Negocio

Previa.ai simula el impacto de campañas antes de encender presupuesto real. Para que los resultados sean certeros y accionables para agencias y marcas, la herramienta debe simular la realidad del consumo publicitario:
1. Las audiencias no consumen canales genéricos; consumen **formatos específicos** y reaccionan de manera distinta a un **anuncio patrocinado pago (Ad)** que a un post orgánico.
2. La interfaz debe hablar **español latino profesional** nativo, eliminando mezclas en inglés.
3. El Agente Estratega debe asesorar no solo sobre el público, sino sobre la compatibilidad entre el arte/copy y el formato publicitario (**Media Planning**).
4. El reporte final debe evolucionar a un **Dashboard Analítico (Cuantitativo + Cualitativo)** con métricas claras del panel (embudo de atención, radar de fricciones) además de las citas narrativas.

---

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Selección de Red Social y Formato Publicitario Específico (Priority: P1)

Como estratega de marketing, quiero seleccionar la red social y el formato exacto en el que correrá la pieza (distinguiendo entre pauta paga y contenido orgánico), para que la simulación refleje el contexto psicológico real de la audiencia.

**Why this priority**: Es la base del consumo de medios. Un copy en WhatsApp Directo tiene dinámicas de lectura opuestas a un Story Ad de 15 segundos en Instagram o a un In-Feed Ad en TikTok.

**Independent Test**: Se prueba seleccionando cada par de Red Social y Formato en el Stage 1, verificando que la interfaz actualiza las opciones secundarias y que el payload viaja estructurado (`canal` y `formato`) al backend y al motor de Python.

**Acceptance Scenarios**:

1. **Given** el usuario está en el Stage 1 (Brief de Campaña), **When** visualiza el selector de canal, **Then** ve las redes disponibles: `Instagram`, `Facebook`, `TikTok`, `WhatsApp`, `LinkedIn`.
2. **Given** el usuario selecciona `Instagram`, **When** se despliegan los formatos, **Then** puede elegir entre: `Reels Ad (Video)`, `Stories Ad (Vertical)` y `Feed Ad / Post (Imagen/Carrusel)`.
3. **Given** el usuario selecciona `Facebook`, **When** se despliegan los formatos, **Then** puede elegir entre: `Feed Ad (Imagen/Video con enlace)`, `Stories/Reels Ad` y `Anuncio en Grupos / Comunidades`.
4. **Given** el usuario selecciona `TikTok`, **When** se despliegan los formatos, **Then** puede elegir entre: `In-Feed Video Ad (Subasta estándar)` y `Spark Ad (Impulsado desde creador)`.
5. **Given** el usuario selecciona `WhatsApp`, **When** se despliegan los formatos, **Then** puede elegir entre: `Mensaje Directo Saliente (Outbound)`, `Respuesta a Anuncio (Click-to-WhatsApp)` y `Estado / Canal`.
6. **Given** el usuario selecciona `LinkedIn`, **When** se despliegan los formatos, **Then** puede elegir entre: `Contenido Patrocinado (Feed)` y `Mensaje Directo (InMail Patrocinado)`.
7. **Given** la simulación se ejecuta, **When** el motor de Python recibe la petición, **Then** el prompt de simulación de cada persona inyecta el contexto de formato y la etiqueta de si es pauta publicitaria.

---

### User Story 2 - El Agente Estratega como Planificador de Medios (Priority: P1)

Como director de campaña, quiero que el Agente Estratega evalúe la compatibilidad entre el arte/copy subido y el formato seleccionado, alertando sobre fricciones evidentes de formato antes de lanzar la simulación.

**Why this priority**: Evita que el usuario gaste presupuesto simulando piezas que por diseño van a fracasar debido al formato (ej: un texto de 4 párrafos en un Reel o una imagen vertical en un post horizontal).

**Independent Test**: Se prueba ingresando un copy largo y seleccionando formatos dinámicos cortos (ej: Stories/Reels). Se verifica que el estratega emite una `alerta_formato` constructiva en su tarjeta de propuesta.

**Acceptance Scenarios**:

1. **Given** un usuario sube un texto extenso y selecciona un formato de video corto o efímero (Reels o Stories), **When** presiona "Analizar con Agente Estratega", **Then** el Estratega incluye una advertencia técnica clara (ej: *"El formato exige consumo en <3s; este copy excede la capacidad de lectura del formato"*).
2. **Given** la pieza es compatible con el formato, **When** el Estratega responde, **Then** valida la adecuación del formato y procede a recomendar el público objetivo y la distribución de zonas habitual.
3. **Given** el usuario ajusta el formato o el copy tras la recomendación, **Then** la propuesta se actualiza de inmediato sin bloquear la ejecución si el usuario decide ignorar la advertencia.

---

### User Story 3 - Dashboard Ejecutivo Analítico (Cuantitativo + Cualitativo) (Priority: P1)

Como cliente o tomador de decisiones, quiero ver un Dashboard visual con métricas cuantitativas del panel y gráficos de barras claros, complementados con las citas cualitativas, para entender de un vistazo la efectividad de la campaña.

**Why this priority**: Transforma la salida del producto de un texto denso a un reporte ejecutivo visual de alto impacto que justifica el valor de la herramienta.

**Independent Test**: Se prueba cargando una simulación completa (en modo mock o real). Se verifica que el Stage 3 renderiza las métricas numéricas agregadas del panel y los gráficos de barras sin arrojar errores de renderizado.

**Acceptance Scenarios**:

1. **Given** una simulación finalizada, **When** se muestra el Stage 3 (Dossier Ejecutivo), **Then** la pantalla presenta:
   - **Embudo de Atención del Panel (Gráfico visual):** 
     * Tasa de Detención / Hook Rate (personas que se detuvieron a leer vs. pasaron de largo).
     * Retención de Lectura (personas que leyeron la oferta completa).
     * Intención Positiva declarada (personas dispuestas a dar el siguiente paso).
   - **Radar de Fricciones Principales (Barras horizontales):** Cuantificación de objeciones detectadas clasificadas por motivo (Precio, Credibilidad, Claridad, Tono).
   - **Veredicto Cualitativo:** Citas textuales destacadas de las personas con su arquetipo y zona geográfica.
2. **Given** los principios de la Constitución, **When** se presentan los gráficos, **Then** ninguna métrica promete predicciones de ventas o conversiones exactas en el mercado real (Principio I: Simula, no predice).
3. **Given** el usuario quiere compartir el reporte, **When** pulsa "Exportar Reporte", **Then** el PDF generado incluye tanto los gráficos visuales como los testimonios.

---

### User Story 4 - Localización Integral a Español Latino Nativo (Priority: P2)

Como usuario hispanohablante, quiero que toda la interfaz, botones, tooltips, mensajes de error y etapas estén 100% en español latino profesional, para tener una experiencia de usuario fluida y coherente.

**Why this priority**: Elimina la fricción cognitiva del "Spanglish" actual y formaliza la identidad del producto para el mercado objetivo.

**Independent Test**: Inspección de la UI completa y pruebas automatizadas verificando que no existan cadenas en inglés sin traducir en botones, barras de estado, formularios o reportes.

**Acceptance Scenarios**:

1. **Given** cualquier pantalla del sistema, **When** el usuario navega por las 3 etapas, **Then** todos los textos usan terminología de marketing en español latino:
   - "Deploy focus group simulation" → "Lanzar simulación de panel"
   - "Step 1 of 3: Briefing Deck" → "Paso 1 de 3: Brief de campaña"
   - "Step 2 of 3: Live Focus Group" → "Paso 2 de 3: Simulación en vivo"
   - "Step 3 of 3: Executive Dossier" → "Paso 3 de 3: Dossier de resultados"
   - "Brand" → "Marca"
   - "Target Audience" → "Público objetivo"
2. **Given** una falla de red o validación, **Then** el mensaje de error se presenta en español claro y comprensible, sin stack traces técnicos.

### User Story 5 - Modelo Copiloto Híbrido: Selección Asistida de Público y Zonas (Priority: P1)

Como media buyer o director de campaña, quiero tener la opción de fijar la ciudad/mercado y el enfoque de estrato socioeconómico (NSE) como semilla inicial, y que el Agente Estratega proponga la distribución barrial específica mediante chips interactivos y editables, para tener control demográfico preciso sin sufrir fatiga de configuración manual.

**Why this priority**: En pauta publicitaria digital (Meta Ads, TikTok Ads), el presupuesto real está estrictamente atado a la plaza geográfica y nivel adquisitivo. Si la IA decide al 100% a ciegas, puede alucinar barrios o estratos irrelevantes; si el usuario debe configurarlo todo a mano, se destruye la agilidad del producto.

**Independent Test**: Se prueba ingresando una ciudad (ej. Bogotá o Medellín) o dejándola vacía. Se verifica que el Estratega propone las zonas correspondientes con su estrato socioeconómico (NSE) en chips interactivos que el usuario puede eliminar con un clic o añadir nuevas antes de simular.

**Acceptance Scenarios**:

1. **Given** el usuario está en el Stage 1, **When** abre la configuración de público o ejecuta el Agente Estratega, **Then** dispone de selectores semilla opcionales:
   - Ciudad / Mercado (ej: `Medellín`, `Bogotá`, `Cali`, `Barranquilla`, `Nacional` o `Autodetectar por IA`).
   - Enfoque de Nivel Socioeconómico (ej: `Masivo (NSE 2-3)`, `Aspiracional / Medio (NSE 3-4)`, `Premium (NSE 5-6)`, o `Transversal / Todos`).
2. **Given** el usuario presiona "Analizar pieza con IA", **When** el Agente Estratega responde, **Then** genera:
   - Una descripción conceptual del público objetivo (en un campo editable).
   - Una lista de **zonas/barrios y estratos** representados como chips interactivos (ej: `[El Poblado (NSE 6) ✕]`, `[Laureles (NSE 5) ✕]`, `[Envigado (NSE 4) ✕]`).
3. **Given** los chips de zonas generados, **When** el usuario hace clic en el botón `✕` de una zona, **Then** esa zona se elimina de la lista de simulación inmediatamente.
4. **Given** el usuario desea añadir una zona específica no sugerida por el agente, **When** escribe el nombre y selecciona el NSE en el botón `[+ Agregar zona]`, **Then** la zona se incorpora a la simulación.
5. **Given** la simulación se ejecuta, **When** el generador de personas de Python crea las identidades sintéticas, **Then** respeta estrictamente las zonas y estratos validados por el usuario.

---

## No-Objetivos Estrictos (Fuera de Alcance)

- **No habrá conexión a APIs reales de pauta publicitaria:** No se conecta a Meta Ads Manager, TikTok Ads Manager ni Google Ads; Previa.ai es un entorno de pre-validación simulada, no una herramienta de compra programática.
- **No habrá predicción cuantitativa de ROAS o CPA:** No se calculan métricas financieras de retorno ficticio (violaría el Principio I).
- **No habrá edición de video en el navegador:** La app no es un editor de video; recibe briefs de guiones o imágenes/artes estáticos.
- **No habrá autenticación multi-usuario ni pasarelas de pago** en esta feature.

---

## Modelo de Datos y Contratos (Extensiones)

### 1. Payload de Entrada del Brief (`BriefRequest`):
```typescript
interface ZonaSeleccionada {
  nombre: string;
  nse: number; // Estrato socioeconómico 1 al 6
  conteo?: number;
}

interface BriefRequest {
  canal: 'instagram' | 'facebook' | 'tiktok' | 'whatsapp' | 'linkedin';
  formato: string; // ej: 'instagram_reels_ad', 'tiktok_spark_ad', etc.
  esPauta: boolean; // true si es anuncio patrocinado, false si es orgánico
  marca?: string;
  copy: string;
  arteUrl?: string;
  descripcionArte?: string;
  ciudad?: string; // ej: 'Medellín', 'Bogotá', etc.
  publicoObjetivo?: string;
  zonas?: ZonaSeleccionada[];
}
```

### 2. Estructura de Salida del Dashboard (`DashboardMetricas`):
```typescript
interface DashboardMetricas {
  totalPersonas: number;
  embudo: {
    seDetuvieron: number;    // Hook rate
    leyeronCompleto: number; // Retención
    intencionPositiva: number;
  };
  fricciones: Array<{
    categoria: 'precio' | 'credibilidad' | 'claridad' | 'tono' | 'relevancia';
    menciones: number;
    ejemploCita: string;
  }>;
  resumenEjecutivo: string;
  testimonios: Array<{
    nombre: string;
    edad: number;
    zona: string;
    reaccion: 'interesado' | 'esceptico' | 'desinteresado' | 'molesto';
    cita: string;
  }>;
}
```

---

## Done When

- [ ] Matriz de canales y formatos actualizada en `conocimiento/canales.json` de Python y en `web/src/lib/previa/tipos.ts`.
- [ ] Selector de Red Social + Formato implementado en Stage 1 (Next.js).
- [ ] Agente Estratega emite evaluación de compatibilidad de formato.
- [ ] Selector opcional de mercado/ciudad e interactividad con chips de zonas sociodemográficas en la propuesta del Estratega.
- [ ] Prompt de simulación en Python inyecta el formato publicitario y estado de pauta en las personas sintéticas.
- [ ] Stage 3 renderiza el Dashboard analítico visual (embudo de atención y barras de fricciones).
- [ ] Toda la interfaz web y mensajes traducidos 100% a español latino.
- [ ] Suite de pruebas en Python y TypeScript pasando en verde.

