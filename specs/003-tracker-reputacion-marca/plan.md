# Architectural Plan: Tracker de Reputación y Pulso en Redes Sociales (Living Brand Memory)

**Feature Branch**: `feature/003-tracker-reputacion-marca`  
**Created**: 2026-10-16  
**Status**: Ready  

---

## 1. Arquitectura del Sistema

```
[Usuario / Brief en Web]
        │ (Marca + Ciudad)
        ▼
[/api/estratega (Next.js)]
        │ (peticion: { pieza, canal, marca, ciudad, ... })
        ▼
[previa/puente.py (Python Engine)]
        │
        ├──▶ [previa/reputacion.py]
        │        │
        │        ├── 1. Consultar Caché: `conocimiento/marcas/{slug}.json` (TTL: 7 días)
        │        │      └── Si existe y es válido ──▶ Retornar expediente en memoria (0s)
        │        │
        │        └── 2. Si no existe o venció:
        │               ├── Búsqueda Grounding teledirigida a Redes (TikTok, X, Reddit, Reviews)
        │               ├── Síntesis con LLM (Temperatura, Dolores, Virtudes, Citas)
        │               └── Guardar en `conocimiento/marcas/{slug}.json`
        │
        ├──▶ [previa/estratega.py] ── Incorpora expediente en `Propuesta.reputacion`
        │
        └──▶ [previa/personas.py] ── Siembra dolores reales en `persona.marca.detalle`
```

---

## 2. Componentes Backend (Python)

### 2.1. `previa/reputacion.py`
- Módulo encargado de gestionar el expediente de marca.
- **Clases de Datos:**
  ```python
  @dataclass
  class MencionRedSocial:
      plataforma: str  # "tiktok", "twitter", "reddit", "google_reviews", "otra"
      resumen: str
      sentimiento: str  # "positivo", "negativo", "neutral"

  @dataclass
  class ExpedienteMarca:
      marca: str
      ciudad: str
      fecha_sondeo: str
      vigente_hasta: str
      reconocimiento: str  # "alto", "medio", "emergente", "desconocido"
      temperatura: str  # "favorable", "friccion_latente", "en_crisis", "neutra"
      dolores_recurrentes: list[str]
      virtudes_reconocidas: list[str]
      menciones_clave: list[MencionRedSocial]
      resumen_ejecutivo: str
      origen: str  # "redes_en_vivo", "cache_local", "muestra_demo", "sin_huella"
  ```
- **Funciones:**
  - `obtener_reputacion_marca(marca: str, ciudad: str, forzar_refresco: bool = False, modo: str = "mock") -> ExpedienteMarca`
  - `cargar_cache(slug: str) -> ExpedienteMarca | None`
  - `guardar_cache(expediente: ExpedienteMarca) -> None`
  - `slug_marca(nombre: str) -> str`

### 2.2. Inyección en `previa/personas.py`
- `generar_personas(publico: str, ciudad: str, zonas: list[Zona], marca: str, expediente: ExpedienteMarca | None = None) -> list[Persona]`
- Cuando `expediente` contiene `dolores_recurrentes` y personas con relación `"cliente_con_queja_abierta"` o `"desconfia"`, se le inyecta literalmente el dolor detectado en internet (ej: `"Le cobraron doble y en TikTok vio que a otros les pasó igual"` o `"Pide seguido pero en redes vio que el pollo está llegando frío"`).

---

## 3. Contratos Frontend y TypeScript

### 3.1. `web/src/lib/previa/tipos.ts`
- Declaración de `ExpedienteMarca`, `TemperaturaMarca`, `ReconocimientoMarca`, `MencionRedSocial`.
- Extender `Propuesta` con `reputacion?: ExpedienteMarca`.

### 3.2. `web/src/lib/previa/briefing.ts`
- Extender `Briefing` con `reputacion: ExpedienteMarca | null`.

---

## 4. Componentes UI Neo-Brutalistas

### 4.1. `web/src/components/estudio/tarjeta-reputacion.tsx`
- Componente interactivo que renderiza:
  - Badge de Temperatura de Redes: `[Favorable / Alta Lealtad]`, `[Fricción Latente]`, `[Crisis de Reputación]`, `[Marca Nueva]`.
  - Píldoras de dolores reales encontrados en TikTok/X/Reddit.
  - Citas destacadas de publicaciones de clientes en redes.
  - Botón de refresco `[🔄 Actualizar pulso]`.

### 4.2. `web/src/components/tablero/reporte.tsx` (Página 1 del PDF de 2 páginas)
- Bloque compacto debajo de la ficha de campaña:
  `Salud y Reputación en Redes: {temperatura} · {reconocimiento} | Fricciones auditadas: [lista]`

---

## 5. Estrategia de Pruebas y Verificación

1. **Pruebas unitarias de Python (`tests/test_reputacion.py`):**
   - Cacheo en disco con TTL de 7 días.
   - Fallback a marca sin huella digital si no hay resultados.
   - Modo mock para corridas deterministas y pruebas de CI.
   - Inyección correcta de dolores en arquetipos de `previa/personas.py`.
2. **Pruebas de TypeScript y Contratos:**
   - Serialización JSON sin pérdida de campos.
   - Integración con Vitest (`npm test`).
3. **Compilación Next.js:**
   - `npx tsc --noEmit` y `npm run build` limpios.
