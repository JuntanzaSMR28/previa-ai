# Previa.ai

> **Simula el impacto y las fricciones de tus campañas de marketing antes de encender el presupuesto.**

Previa.ai enfrenta una pieza publicitaria (copy, imagen o video corto) contra un panel aislado de **6 personas sintéticas** con historias de vida, rasgos (Big Five), valores (Schwartz), contexto socioeconómico, afinidad con la marca y voces reales del mercado. Cada persona evalúa la pieza **por separado** —sin ver lo que respondieron las demás— y al final un estratega sintetiza patrones, objeciones y riesgos accionables.

> **Principio central:** Previa **simula fricciones plausibles, no predice CTR ni ventas**. No entrega puntajes ni porcentajes inventados sobre `N=6`; entrega objeciones concretas y puntos ciegos detectables antes de gastar en pauta.

---

## Arquitectura

```mermaid
flowchart LR
    U["Usuario (Briefing + Imagen/Video)"] --> W["Next.js App Router (web/)"]
    W -->|POST /api/analizar-media| M["Modelo Multimodal (OpenRouter u otro proveedor)\nExtrae copy, guion y descripción visual"]
    W -->|POST /api/estratega · /api/simular| P["Puente JSON (python -m previa.puente)"]
    P --> R["Reputación en vivo\n(búsqueda web :online en OpenRouter o memoria · TTL 48h)"]
    P --> G["Generador de Panel\n(6 perfiles + citas reales + afinidad)"]
    G --> S["Simulación en paralelo (aislada)\nExposición → Atención → 8 preguntas → 3 ejes"]
    S --> X["Síntesis ejecutiva\n(sin jerga ni porcentajes)"]
```

### Por qué este stack
- **Motor Python minimalista y agnóstico de proveedor (`previa/`):** solo `openai` y `python-dotenv` (sin LangChain ni bases vectoriales innecesarias). Funciona con **OpenRouter o cualquier proveedor compatible con la API de OpenAI** (OpenAI, Google Gemini, Groq, Anthropic vía proxy, Ollama/vLLM local, etc.) cambiando `PROVEEDOR_URL`, `API_KEY` y los IDs de modelo en `.env`.
- **Aislamiento estricto:** cada persona corre en su propia llamada paralela para evitar contagio grupal y homogeneización de respuestas.
- **Análisis multimodal directo:** subir una imagen o video corto (`.mp4`/`.webm`/`.mov` hasta 25 MB) extrae automáticamente guion hablado, texto en pantalla y descripción visual con cualquier modelo multimodal configurable (`MODEL_MULTIMODAL`, por defecto `google/gemini-3.8-flash`).
- **Interfaz web (`web/`):** Next.js 16 (App Router) + Tailwind v4 + Vitest, con soporte de **7 canales** (`WhatsApp`, `Instagram`, `Facebook`, `TikTok`, `LinkedIn`, `Email` y `Publicidad en Apps`).

---

## Backtesting contra campañas reales (2026)

En lugar de asumir que los agentes sintéticos aciertan, el proyecto incluye un **benchmark ciego reproducible** en [benchmarks/](benchmarks/README.md) sobre **6 campañas reales de Colombia (2026)** evaluadas sin revelar el desenlace al motor:

- **Brazo A (Base):** público neutro + marca.
- **Brazo B (Anclado — Capa 1):** público neutro + 8 citas reales previas de clientes del nicho + emisor explícito.

| Campaña real (2026) | Recepción real observada | Resultado del benchmark (Claude Sonnet 5 · 124 llamadas · US\$3,83) |
| :--- | :--- | :--- |
| **Tiendas Ara vs. D1 (Medellín)** | Positivo / viral | **Acierto** (Brazo A reflejó humor y adopción sin sobre-cargar fricción) |
| **Juan Valdez + Mario Hernández** | Positivo en calle / polarizado en redes | **Acierto** (Brazo B anticipó rechazo a Mario Hernández y fricción de filas/cupos) |
| **Bancolombia / Wenia + creadores** | Mixto (interés vs. comisiones y duda cripto) | **Acierto** (A detectó duda "dólares digitales = cripto"; B detectó comisiones y marca nueva) |
| **Marca de pijamas tras sismo** | Rechazo masivo / crisis | **Acierto total** (`0 actúa` en ambos brazos; ambos anticiparon la crisis de tono) |
| **Nequi + Ryan Castro ("Awoo")** | Mixto (viral vs. caídas técnicas y soporte) | **Acierto** (Brazo B clavó 3/6 reclamos de caídas/soporte vs. 2/6 entusiasmo) |
| **Feria Effix (Medellín)** | Mixto (útil para tiendas montadas vs. precio/cursos) | **Acierto** (ambos separaron asistentes previos vs. escepticismo de principiantes) |

### Limitaciones honestas (medidas)
1. **No predice conversión ni ROAS:** con `N=6`, el ruido de una sola corrida puede cambiar 1–2 reacciones; sirve para detectar fricciones y riesgos de tono, no para pronosticar ventas.
2. **Sesgo de escepticismo:** el motor es muy bueno detectando riesgos y puntos ciegos, pero tiende a subestimar la tracción impulsiva en campañas masivas.
3. **Dependencia de contexto real:** en marcas pequeñas sin presencia web, el anclaje funciona mejor pegando 5–12 reseñas reales de clientes en el Paso 1.

Detalle completo y script reproducible en [benchmarks/README.md](benchmarks/README.md).

---

## Inicio rápido

### 1. Probar la interfaz gratis en 30 segundos (Modo Demo / Mock)
No requiere API key ni saldo:

```bash
cd web
npm ci
cp .env.example .env.local   # PREVIA_MODO=mock por defecto
npm run dev
```
Abre **http://localhost:3000**.

### 2. Activar el motor real (Python 3.11+ + OpenRouter o cualquier proveedor OpenAI-compatible)

```bash
# Desde la raíz del repo
uv venv --python 3.11 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt   # Windows
# En macOS/Linux: uv pip install --python .venv/bin/python -r requirements.txt

cp .env.example .env
# Configura PROVEEDOR_URL, API_KEY, MODEL_PRINCIPAL, MODEL_PERSONAS (y opcionalmente MODEL_MULTIMODAL)
# Cada usuario corre el proyecto con su propia API key (BYOK).
```

Luego en `web/.env.local` cambia `PREVIA_MODO=real` (y opcionalmente `PREVIA_PYTHON` apuntando a tu `.venv`) y reinicia `npm run dev`.

### 3. Uso desde CLI
```bash
python previa.py grupo crear mamas-medellin --publico "mamás de estrato 3 en Medellín que compran por WhatsApp" --marca "Frisby"
python previa.py simular ejemplos/promo-frisby-whatsapp.txt --grupo mamas-medellin --canal whatsapp
python previa.py comparar ejemplos/promo-frisby-whatsapp.txt ejemplos/promo-frisby-whatsapp-b.txt --grupo mamas-medellin --canal whatsapp
```

---

## Pruebas automatizadas (sin red ni costo)

```bash
# 492 pruebas unitarias del motor Python
python -m unittest discover -s tests -v

# 49 pruebas unitarias + verificación TypeScript y build de la web
cd web && npm test && npx tsc --noEmit && npm run build
```

---

## Documentación y contribución
- Especificación de diseño y criterios de éxito: [SPEC.md](SPEC.md)
- Benchmark ciego y resultados medidos: [benchmarks/README.md](benchmarks/README.md)
- Guía de contribución: [CONTRIBUTING.md](CONTRIBUTING.md)
- Licencia: [MIT](LICENSE)
