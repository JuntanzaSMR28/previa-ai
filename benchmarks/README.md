# Benchmark de Validación Ciega (Campañas Reales 2026)

Para evitar autoengaño al evaluar agentes sintéticos, Previa.ai incluye un protocolo de **backtesting ciego** contra 6 campañas reales de Colombia (2026) con recepción pública documentada en redes sociales (`casos_2026.json`).

## Protocolo
- **Sin fugas de desenlace:** El público descrito (`publico_neutro`) nunca revela cómo reaccionó la gente.
- **Evaluación ciega A vs. B:** Cada campaña corre bajo dos condiciones y el orden se aleatoriza en `reporte_ciego.md` antes de revelar `clave_ciega.json`:
  - **Brazo A (Base):** `generar_grupo` con público neutro + marca.
  - **Brazo B (Anclado — Capa 1):** `generar_grupo` con 8 citas reales previas de clientes del nicho/marca (`citas_reales`) + `emisor` explícito.

## Resultados medidos (01/12/2026 · Claude Sonnet 5 · 124 llamadas · US$3,83)

| Caso (2026) | Recepción real | Brazo A (Base) | Brazo B (Anclado) | Resultado |
| :--- | :--- | :--- | :--- | :--- |
| `2026-01-ara-vs-d1-medellin` | Positivo / viral | 3 actúa, 1 ignora, 1 ni vio, 1 reclama | 3 actúa, 2 reclama, 1 desconfía | **Brazo A** (B sobre-cargó fricción) |
| `2026-02-juan-valdez-mario-hernandez` | Positivo calle / polarizado redes | Desvió reclamo a "puntos perdidos" | Clavó polarización por Mario Hernández + filas/cupos | **Brazo B** |
| `2026-03-bancolombia-wenia-creadores` | Mixto (curiosidad vs comisiones/cripto) | Clavó duda sobre "dólares digitales = cripto" | Clavó marca Wenia nueva + pedir números de comisiones | **Empate** |
| `2026-04-pijamas-sismo-agosto` | Rechazo masivo / crisis | `0 actúa`, 4 reclama, 1 se va callado | `0 actúa`, 3 reclama, 2 desconfía, 1 se va callado | **Empate alto (6/6 crisis)** |
| `2026-05-nequi-ryan-castro` | Mixto (viral vs caídas/soporte + ruido) | Metió persona que "ni conoce Nequi" | 3/6 caídas/plata retenida + 2 entusiasmados | **Brazo B** |
| `2026-06-feria-effix-boletas` | Mixto (tiendas montadas vs cursos/precio) | Clavó proveedores vs "solo venden cursos" | Clavó clientes previos vs novatos/precio | **Empate** |

## Hallazgos y limitaciones honestas
1. **Qué sí hace bien:** En **6 de 6 casos**, el motor separó campañas positivas, mixtas/polarizadas y crisis reputacionales, y anticipó objeciones concretas reales.
2. **Cuándo aporta el anclaje en citas reales (Capa 1):** Cuando el resultado depende de reputación o polarización externa al copy (`Nequi`, `Juan Valdez`).
3. **Sesgos detectados (corregidos en v1.1):**
   - *Queja abierta obligatoria:* Antes de v1.1, el motor tendía a inventar un reclamo de soporte en casi todos los grupos.
   - *Exceso de escepticismo:* El motor detecta muy bien riesgos, pero subestima la tracción real (`actua`) en campañas masivas.
   - *Fricción práctica de uso:* Ningún brazo detectó la incomodidad del sonido `"Awoo"` en oficinas; en v1.1 se agregó el chequeo de rutina diaria en la lectura y los 3 ejes estructurados (`emocion_dominante`, `punto_confuso`, `objecion_principal`).
4. **No predice CTR ni ventas:** Previa es un detector cualitativo de fricciones y puntos ciegos, no un modelo estadístico de conversión.

## Cómo reproducirlo
```bash
python benchmarks/correr_benchmark.py --validar
python benchmarks/correr_benchmark.py --correr --caso 2026-05-nequi-ryan-castro --veces 1
```
