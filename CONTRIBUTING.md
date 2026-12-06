# Contribuir a Previa.ai

¡Gracias por tu interés en mejorar Previa.ai! Todas las pruebas unitarias corren **sin red y sin costo de API** usando `ModeloFalso` y mocks validados.

## 1. Configurar entorno local

### Backend (Python 3.11+)
```bash
uv venv --python 3.11 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt  # Windows
# En macOS/Linux: uv pip install --python .venv/bin/python -r requirements.txt
```

### Frontend (Next.js)
```bash
cd web
npm ci
cp .env.example .env.local   # Por defecto usa PREVIA_MODO=mock (sin gasto)
```

## 2. Correr todas las pruebas (0 costo)
```bash
# 492 pruebas unitarias del motor Python
python -m unittest discover -s tests -v

# 49 pruebas unitarias + compilación de la interfaz web
cd web
npm test
npm run build
```

## 3. Reglas del proyecto
- **Cero predicciones falsas:** Previa simula reacciones plausibles y fricciones; evita introducir porcentajes o probabilidades numéricas inventadas sobre paneles de `N=6`.
- **Aislamiento estricto:** cada persona sintética se evalúa en una llamada independiente para evitar contagio entre agentes.
- **Cambios en prompts:** cualquier ajuste a `prompts/*.md` debe validarse contra el benchmark ciego en `benchmarks/` antes de afirmar que mejora el motor.
- **Sin secretos ni datos de clientes:** nunca subas `.env`, `.env.local`, `grupos/` ni `simulaciones/`.

## 4. Agregar un caso al benchmark
Si quieres aportar una campaña real verificable a `benchmarks/casos_2026.json`:
1. Incluye `publico_neutro` **sin revelar el resultado**.
2. Congela `resultado_real` y `objeciones_reales` con base en comentarios públicos verificables.
3. Ejecuta `python benchmarks/correr_benchmark.py --validar` antes de abrir tu PR.
