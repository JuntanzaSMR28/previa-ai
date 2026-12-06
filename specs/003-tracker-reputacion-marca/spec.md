# Feature Specification: Tracker de Reputación y Pulso en Redes Sociales (Living Brand Memory)

**Feature Branch**: `feature/003-tracker-reputacion-marca`  
**Created**: 2026-10-16  
**Status**: Draft  
**Version**: 1.0.0  

---

## Contexto y Visión de Negocio

Previa.ai evalúa cómo reacciona un grupo focal de 6 personas sintéticas frente a una pieza publicitaria. Sin embargo, en el mundo real, **ningún anuncio se evalúa en el vacío**:
1. Si una marca tiene quejas recientes en TikTok o X por demoras en entregas o soporte deficiente, un anuncio que prometa "entrega inmediata" generará reclamos y escepticismo inmediato.
2. Si la marca es completamente nueva en el mercado (cero huella digital), la audiencia reaccionará con la desconfianza natural que produce un remitente desconocido.
3. Dejar el conocimiento de marca a prompts estáticos o inventados por la IA produce alucinaciones desfasadas de la actualidad de la marca.

Esta feature implementa un **Tracker de Reputación Viva (Living Brand Memory)** que sondea en tiempo real la conversación pública en redes sociales (TikTok, X/Twitter, Reddit, Google Reviews y foros locales) y genera un expediente estructurado que alimenta directamente la psicología de las personas sintéticas.

---

## Principios y Restricciones (Constitution Enforcement)

- **Principio I (Simula, no predice):** El tracker no predice el valor de las acciones ni ventas futuras; reporta el pulso cualitativo y cuantitativo observado de la conversación pública reciente.
- **Sin Scraping Frágil:** No se programan scrapers locales vulnerables a bloqueos de IP de Meta o TikTok. Se utilizan búsquedas estructuradas con operadores teledirigidos (`site:tiktok.com`, `site:twitter.com`, `site:reddit.com`) a través de un proveedor de Search Grounding (Tavily / Serper / Mock) con fallback a marcas sin huella.
- **Caché Persistente con TTL (7 días):** Para evitar latencia y consumo innecesario de APIs, las marcas investigadas se almacenan en `conocimiento/marcas/{slug}.json`. Si el usuario re-evalúa la misma marca durante la semana, el expediente se recupera de inmediato.
- **Cero Fricción para el Usuario:** El usuario solo escribe el nombre de la marca y la ciudad; el tracker investiga automáticamente en segundo plano.

---

## User Scenarios & Acceptance Criteria

### User Story 1 — Sondeo de Reputación Pública en Redes Sociales (Priority: P1)

Como director creativo o estratega de medios, quiero que Previa investigue qué se dice públicamente de la marca en redes sociales (TikTok, X, Reddit, reseñas), para que el análisis de la campaña considere la reputación real del anunciante.

**Criterios de Aceptación:**
1. **Given** un brief con una marca (ej: *"Brasa Aburrá"*) y una plaza (ej: *"Medellín"*), **When** se ejecuta el análisis del estratega o se solicita el sondeo de marca, **Then** el sistema genera un expediente con:
   - `temperatura`: `"favorable"` | `"friccion_latente"` | `"en_crisis"` | `"neutra"`.
   - `reconocimiento`: `"alto"` | `"medio"` | `"emergente"` | `"desconocido"`.
   - `dolores_recurrentes`: Lista de hasta 3 objeciones/quejas reales detectadas en redes.
   - `virtudes_reconocidas`: Lista de hasta 2 atributos positivos reconocidos por clientes.
   - `menciones_clave`: 2-3 citas o testimonios resumidos de publicaciones reales en redes.
2. **Given** una marca nueva o sin huella digital en internet (Cold Start), **When** el tracker no encuentra menciones suficientes, **Then** clasifica el reconocimiento como `"desconocido"` y la temperatura como `"neutra"`, instruyendo al panel sintético a evaluar la pieza como un consumidor escéptico frente a un desconocido.
3. **Given** el sistema opera en modo `mock` (sin claves de búsqueda web configuradas), **Then** carga un expediente de demostración local sin fallar ni arrojar errores de red.

---

### User Story 2 — Inyección de la Memoria Viva en los Arquetipos de Personas (Priority: P1)

Como modelador de focus groups, quiero que los arquetipos de personas sintéticas (`previa/personas.py`) adopten la reputación detectada en sus variables de relación previa con la marca, para que sus reacciones no sean genéricas sino fundamentadas en experiencias plausibles.

**Criterios de Aceptación:**
1. **Given** un expediente de marca con dolores detectados (ej: *"quejas por demoras en domicilios"*), **When** se generan las 6 personas, **Then** al menos una persona con perfil de queja abierta o escepticismo asume ese dolor específico en su atributo `persona.marca.detalle`.
2. **Given** personas que ya conocen la marca favorablemente, **Then** su historial `persona.marca.detalle` refleja las virtudes reales detectadas en el expediente.
3. **Given** personas que nunca han oído de la marca, **Then** reaccionan con la cautela natural de un remitente desconocido en el formato publicitario elegido.

---

### User Story 3 — Componente de Control de Reputación en el Estudio (Paso 1) (Priority: P2)

Como usuario del estudio web, quiero ver en el Paso 1 una tarjeta visual con el diagnóstico del tracker sobre la marca y poder añadir o ajustar fricciones conocidas manualmente antes de simular.

**Criterios de Aceptación:**
1. **Given** la marca escrita en el brief, **When** el estratega analiza la pieza, **Then** se muestra una tarjeta Neo-brutalista de *"Pulso de Marca en Redes"* con badge de temperatura (`[🟢 Favorable]`, `[🟡 Fricción]`, `[🔴 Crisis]`, `[⚪ Nueva / Sin huella]`).
2. **Given** los dolores y virtudes sugeridos, **When** el usuario desea agregar un dolor específico que conoce internamente de su cliente, **Then** dispone de chips interactivos para activar o desactivar dolores que el panel sintético debe poner a prueba.

---

### User Story 4 — Visualización en el Dossier Ejecutivo y Reporte PDF (Priority: P2)

Como directivo que lee el reporte final, quiero ver en el dashboard analítico y en el PDF de 2 páginas cómo la reputación previa de la marca afectó el resultado del anuncio.

**Criterios de Aceptación:**
1. **Given** la página 1 del reporte PDF y la pantalla del dossier (Paso 3), **Then** incluye un bloque sintético:
   - *"Reputación Previa en Redes: {temperatura} ({reconocimiento})"*
   - *"Fricciones auditadas en la simulación: [lista de dolores]"*
2. **Given** la síntesis ejecutiva del estratega, **Then** evalúa si el anuncio logra vencer o mitigar la fricción detectada en redes.

---

## Modelo de Datos

```typescript
export type TemperaturaMarca = "favorable" | "friccion_latente" | "en_crisis" | "neutra";
export type ReconocimientoMarca = "alto" | "medio" | "emergente" | "desconocido";

export interface MencionRedSocial {
  plataforma: "tiktok" | "twitter" | "reddit" | "google_reviews" | "otra";
  resumen: string;
  sentimiento: "positivo" | "negativo" | "neutral";
}

export interface ExpedienteMarca {
  marca: string;
  ciudad: string;
  fecha_sondeo: string; // ISO 8601
  vigente_hasta: string; // ISO 8601 (7 días después)
  reconocimiento: ReconocimientoMarca;
  temperatura: TemperaturaMarca;
  dolores_recurrentes: string[];
  virtudes_reconocidas: string[];
  menciones_clave: MencionRedSocial[];
  resumen_ejecutivo: string;
  origen: "redes_en_vivo" | "cache_local" | "muestra_demo" | "sin_huella";
}
```

---

## No-Objetivos Estrictos (Fuera de Alcance)

- **No habrá login con cuentas de redes sociales del usuario:** No se solicita acceso OAuth a cuentas privadas de Twitter ni Meta.
- **No habrá scraping directo con browsers headless locales (Puppeteer/Selenium) en el backend:** Se evitan dependencias pesadas y riesgo de baneo de IP.
- **No se almacenarán datos personales (PII) de usuarios de redes:** Solo se sintetizan tópicos y citas anónimas generales de la marca.
