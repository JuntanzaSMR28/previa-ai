<!--
SYNC IMPACT REPORT
Version change: 1.0.0 (Initial Ratification)
Bump rationale: MAJOR. Ratificación inicial de la constitución de Previa.ai bajo la metodología Spec-Driven Development (SDD). Establece las reglas inmutables de simulación, gobierno de costos, arquitectura híbrida (Python + Next.js) y honestidad de producto.

Estructura de Principios:
  I. Simula, No Predice (NON-NEGOTIABLE)
  II. Aislamiento Estricto de Personas (Cero Contagio) (NON-NEGOTIABLE)
  III. Control y Transparencia de Costos de Inferencia (NON-NEGOTIABLE)
  IV. Contrato Tipado del Puente (Next.js ↔ Python)
  V. Honestidad, Accesibilidad y Diseño Neo-Brutalista
  VI. La Spec como Fuente de la Verdad (Cero Código Sombra)
Secciones: Alcance y Stack Tecnológico | Estructura de Etapas (Stages) | Governance
-->

# Previa.ai Constitution

## Core Principles

Los Principios I, II y III son reglas de dominio inmutables: el equipo de ingeniería y los agentes de IA MUST respetarlas estrictamente en cualquier especificación, plan o código fuente.

### I. Simula, No Predice (NON-NEGOTIABLE)
El sistema MUST NOT prometer predicciones matemáticas exactas, probabilidades de éxito ni porcentajes de conversión sobre campañas de marketing. Previa.ai MUST presentar exclusivamente reacciones plausibles y razones fundamentadas en historias de vida y psicología social.

**Rationale**: Un modelo de lenguaje no puede adivinar el futuro del mercado. Prometer predicciones engaña al usuario y destruye la confianza técnica del producto.

### II. Aislamiento Estricto de Personas (NON-NEGOTIABLE)
La simulación de cada persona sintética MUST ejecutarse en una llamada aislada al modelo, sin acceso al contexto ni a las respuestas de las demás personas del grupo. 
El sistema MUST NOT permitir que el grupo se contagie o sintetice opiniones antes de que todas las trayectorias individuales hayan concluido.

**Rationale**: Si las personas del panel ven lo que dijeron las demás, convergen en una sola voz y se pierde la diversidad del focus group (hallazgo crítico de Stanford 2024).

### III. Control y Transparencia de Costos de Inferencia (NON-NEGOTIABLE)
Toda ejecución que invoque modelos de pago en modo real MUST calcular e informar su costo estimado antes del lanzamiento. 
- El sistema MUST persistir en archivos `.jsonl` cualquier llamada ya cobrada por el proveedor, incluso si la corrida se interrumpe prematuramente (Ctrl+C o fallo de red).
- El sistema MUST NOT marcar como exitosa una corrida que haya sufrido pérdidas de datos, timeouts o fallas parciales.

**Rationale**: En sistemas basados en agentes LLM, una corrida descontrolada o una falla silenciosa puede quemar presupuesto sin entregar valor medible.

### IV. Contrato Tipado del Puente (Next.js ↔ Python)
La interfaz web y el motor analítico MUST comunicarse exclusivamente mediante un contrato de intercambio JSON estricto a través de `previa/puente.py` (`stdin`/`stdout`). 
- Toda acción del motor (`proponer_panel`, `simular`, `medir`) MUST estar tipada en TypeScript (`web/src/lib/previa/tipos.ts`) y validada en Python.
- El frontend MUST disponer de un modo `mock` desacoplado para pruebas y desarrollo sin consumo de saldo.

**Rationale**: Garantiza la estabilidad entre el runtime de Node/Next.js y el entorno científico de Python.

### V. Honestidad, Accesibilidad y Diseño Neo-Brutalista
La interfaz web MUST cumplir con accesibilidad WCAG nivel AA (contraste de color mínimo 4.5:1 en textos, gestión estricta del foco del teclado y etiquetas semánticas).
- El sistema de diseño MUST regirse por la estética editorial técnica (papel `#F4F1EA`, bordes duros de 2px, estructuras negras `#111111` y acentos neón controlados).
- La UI MUST NOT mostrar promesas engañosas de tiempos de espera ni ocultar mensajes de error técnicos bajo pantallas genéricas.

**Rationale**: Previa.ai es una herramienta de grado profesional para estrategas de marketing; la claridad visual y la precisión operativa son prioritarias.

### VI. La Spec como Fuente de la Verdad (Cero Código Sombra)
Ningún componente visual ni módulo de Python puede construirse o alterarse sin estar respaldado por una especificación funcional aprobada en `specs/` (siguiendo el flujo Spec-Driven Development: Spec → Plan → Tareas → Código).

**Rationale**: Evita la deuda técnica acumulada (Spec Drift) y asegura que el sistema evolucione de forma predecible.

## Alcance y Stack Tecnológico

Plataforma de simulación de campañas de marketing mediante focus groups sintéticos de alta fidelidad.

- **Frontend / Web:** Next.js (App Router), React 19, Tailwind CSS v4, TypeScript estricto, Vitest y Playwright.
- **Motor Analítico:** Python 3.11+, arquitectura modular (`previa/`), cliente LLM configurable (OpenRouter, Anthropic, OpenAI) y banco de evaluación empírica (`evaluar.py`).
- **Comunicación Inter-Proceso:** Puente serializado JSON CLI (`puente.py`).

## Estructura del Flujo de Usuario (Las 3 Etapas)

La aplicación web opera bajo un flujo secuencial estricto en tres etapas (Stages):
1. **Stage 1 (Briefing Deck):** Carga de pieza publicitaria (arte/copy), selección de canal, pistas de marca y activación del Agente Estratega. *(Implementado)*.
2. **Stage 2 (Simulación en Vivo):** Monitoreo visual en tiempo real de la ruta de comportamiento de cada persona sintética conforme el motor responde. *(Próxima feature a especificar)*.
3. **Stage 3 (Dossier Ejecutivo):** Síntesis estratégica consolidada, desglose de testimonios individuales y exportación a reporte PDF.

## Governance

Esta constitución es la norma de mayor jerarquía del proyecto.
Cualquier cambio de arquitectura, nuevo agente o ajuste en los prompts del motor MUST verificarse contra estos principios antes de implementarse.

**Version**: 1.0.0 | **Ratified**: 2026-10-12
