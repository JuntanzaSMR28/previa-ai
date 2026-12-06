# Spec: Previa.ai v1

> Simula el impacto de tus campañas antes de encender el presupuesto.

Estado: **especificación v1** · 26/09/2026

---

## Objetivo

Previa pone una pieza de marketing frente a un público sintético: un grupo de 5 a 8 personas inventadas pero coherentes, cada una con historia de vida, rasgos, valores, contexto social y relación con la marca. Cada persona vive la pieza por su cuenta y cuenta qué le pasó. Al final, un colega de marketing resume lo que vio en el grupo.

**Para quién es la v1:** agencias y equipos de marketing. Sirve para probar piezas propias o de clientes antes de publicarlas. No hay cuentas, pagos ni usuarios externos.

**Qué problema resuelve:** hoy la única forma de saber cómo cae una pieza es publicarla y pagar pauta. Previa da una lectura previa, barata y rápida, de cómo podrían recibirla públicos distintos y por qué.

**Qué NO promete:** predecir resultados. Previa *simula*: muestra reacciones plausibles y sus razones. Si acierta o no frente a la realidad es algo que se mide (ver Criterios de éxito), no que se supone.

### Historias de usuario

1. Como estratega de agencia, describo un público en una frase ("mamás de estrato 3 en Medellín que compran por WhatsApp") y una marca, y obtengo un grupo de personas distintas entre sí que puedo leer y guardar.
2. Como estratega de agencia, paso una pieza de texto y un canal, y veo qué hizo cada persona: si se detuvo o no, qué pensó y qué haría, contado en su propia voz.
3. Como estratega de agencia, leo un resumen corto, en tono de colega, de lo que pasó en el grupo, sin porcentajes ni términos de psicología.
4. Como estratega de agencia, comparo dos versiones de una pieza frente a **exactamente el mismo grupo**, para saber si la reacción cambió por el copy y no por el público.
5. Como estratega de agencia, corro un banco de pruebas que me dice si un cambio en los prompts empeoró algo y cómo va Previa frente a casos reales.

---

## Mapa de capacidades (aprobado)

| Módulo | Qué hace | Depende de |
|---|---|---|
| `modelo` | Conexión al modelo de IA (proveedor configurable), reintentos, caché, conteo de costo | — |
| `personas` | Público descrito → 5-8 historias de vida con capas; guarda y reutiliza grupos | `modelo` |
| `simulacion` | Persona × pieza × canal → ruta de comportamiento completa | `modelo`, `personas` |
| `sintesis` | Reacciones del grupo → resumen de colega; comparación de dos piezas | `simulacion` |
| `evaluacion` | Diversidad, sensibilidad, regresiones y casos reales | `personas`, `simulacion`, `sintesis` |
| `cli` | Comando `previa` | todos |

**Orden de construcción:** `modelo` → `personas` → `simulacion` → `sintesis` → `cli`. La `evaluacion` crece junto con cada módulo. Su primera prueba, la de diversidad, llega apenas exista `personas`.

---

## El modelo de persona (capas)

Cada persona se genera como un **relato de vida** (150-300 palabras) y, además, como datos estructurados por capas. El relato es lo que lee el modelo al simular; las capas sirven para garantizar variedad y para que el banco de pruebas pueda verificarla. Esto sale del estudio de Stanford de 2024: los agentes construidos desde historias de vida superaron a los construidos solo con datos demográficos.

| Capa | Contenido | Base |
|---|---|---|
| Rasgos | Cinco rasgos en bajo / medio / alto | Cinco Grandes |
| Valores | 2-3 valores dominantes de los 10 de Schwartz | Schwartz |
| Contexto | Círculo cercano (familia, amigos, trabajo) · entorno (ciudad, barrio, estrato) · cultura (región, generación, religión si aplica) | Bronfenbrenner |
| Situación | Etapa de vida, preocupaciones actuales, momento del mes, tiempo y paciencia disponibles | — |
| Relación con la marca | Nueva / cliente contento / cliente con queja abierta / excliente / nunca la ha oído, con el detalle concreto | Hallazgo Rappi-Frisby-Avianca |
| Canal | Canales que usa y cómo los usa | Conocimiento de canales heredado |

**Fuera de la v1:** identidad social como capa aparte (entra indirectamente por "¿qué dirían los suyos?"), personas construidas con datos reales de clientes, MBTI y eneagrama (descartados por falta de respaldo).

**Relación con la marca:** si el usuario da una marca pero no cuenta cómo viene la relación del público con ella, `previa` hace **máximo 2 preguntas** antes de generar el grupo. Si no sabe, sigue, pero avisa que la lectura vale menos. El generador reparte la relación entre las personas según esas respuestas. No pone a todas iguales.

---

## La ruta de comportamiento

Cada persona se simula **en una llamada aislada**: no ve lo que dijeron las demás. Esto evita que el grupo se contagie y que todas terminen sonando a una sola.

```
pre-lectura de la pieza (1 vez, modelo principal) ──→ a cada persona:

exposición ──→ atención ──→ lectura ──→ consecuencia ──→ testimonio
 (canal y       (filtro:     (8 preguntas,   (qué hace)       (en su voz)
  momento)       ¿se detiene?) solo si se detuvo)
```

**1. Exposición.** Dónde y cuándo le aparece la pieza, según el canal y su situación: scroll del feed a las 10 p.m., WhatsApp en medio del trabajo, correo el lunes.

**2. Filtro de atención.** Si no lo pasa, la ruta termina en **ni lo vio**.
- ¿Algo la hace detenerse?
- ¿Le importa?

**3. Lectura** (solo si se detuvo). Cada respuesta debe salir de una capa concreta de la persona, no de sentido común genérico:
1. ¿Es bueno o malo para ella?
2. ¿Le cree o le suena a cuento?
3. ¿La entienden o la culpan?
4. ¿Decide con calma o la acorralan?
5. ¿Encaja con lo que valora?
6. ¿Le gusta cómo se ve y cómo suena?
7. ¿Qué dirían los suyos?
8. ¿Qué trae con la marca? **Pesa más que todas las demás juntas.**

**4. Consecuencia.** Exactamente una de estas:

| Código interno | Cómo se dice |
|---|---|
| `ni_lo_vio` | Ni lo vio |
| `lo_ignora` | Lo vio y siguió de largo |
| `actua` | Actúa (compra, responde, comparte) |
| `desconfia` | Se queda, pero desconfiando |
| `se_va_callado` | Se va callado |
| `reclama` | Reclama en público |

**5. Testimonio.** 2-4 frases en primera persona, con la voz de esa persona, como si se lo contara a un amigo.

**Pre-lectura de la pieza (una vez por pieza, antes de las personas).** Una sola llamada con el modelo principal revisa si la pieza menciona un lugar, fecha, evento o marca real que cargue historia pública (regla heredada; caso "survived"). También anota qué promete, qué pide y qué tono tiene. Esa lectura se le pasa a cada persona como "lo que cualquiera en Colombia sabría". Existe por dos razones: el conocimiento del mundo es justo lo que fallan los modelos baratos (medido en `agentes/modelos_probados.json`), y hacerlo una vez por pieza sale más barato que hacerlo seis veces. La búsqueda web queda **fuera de la v1**: si el modelo duda, lo marca en vez de inventar.

**Canal:** la v1 soporta `whatsapp`, `instagram`, `facebook`, `linkedin` y `email`, con el conocimiento de canal heredado del agente, incluidas sus marcas VERIFICADO / SIN VERIFICAR.

**Piezas de solo texto:** copy, caption, correo, mensaje o guion. Opcionalmente, `--visual` recibe una descripción en palabras de la imagen ("foto de la hamburguesa en fondo negro"), que las personas toman como parte de la pieza. Es la forma de responder la pregunta 6 sin procesar imágenes.

---

## La síntesis

- Tono de colega de marketing, 5-10 frases, en lenguaje de gente.
- Agrupa por patrón, no persona por persona: "las que ya te conocen lo pasaron de largo; las dos que se detuvieron desconfiaron por el precio".
- Cita 1-2 testimonios textuales cuando ilustran el punto.
- Cierra con lo más accionable: qué cambiaría en la pieza, o por qué no hay que tocarla.
- **Prohibido:** porcentajes, puntajes, gráficos, nombres de teorías o de rasgos psicológicos. Los conteos en palabras ("dos de seis ni lo vieron") se permiten; ver Preguntas abiertas.
- **Comparar:** con dos piezas sobre el mismo grupo, la síntesis dice qué cambió, en quiénes y por qué.

El detalle por persona (su ruta completa) se guarda siempre y se muestra con `--detalle`.

---

## Stack técnico

- **Python 3.11** (el mismo de `agentes/`).
- **`openai`** como cliente para cualquier proveedor compatible con la API de OpenAI. Proveedor, URL, llave y modelo van en `.env`, sin quedar amarrados a OpenRouter.
- **`python-dotenv`** para la configuración.
- **Modelos (decidido 27/09/2026):** OpenRouter con **Claude Sonnet 5** (`anthropic/claude-sonnet-5`), el único que pasó el banco de pruebas del agente de emociones (17/20). Hay dos roles, cada uno configurable:
  - `MODEL_PRINCIPAL` (Sonnet 5): generar el grupo, la pre-lectura de la pieza y la síntesis. Son pocas llamadas y necesitan conocimiento del mundo.
  - `MODEL_PERSONAS` (Sonnet 5 por ahora): las llamadas de cada persona, que son el grueso del costo. Solo pasa a un modelo más barato si ese modelo aguanta el banco de pruebas (criterio 10).
  - `MODEL_REVISOR`: un modelo barato para el banco de pruebas.
- **Biblioteca estándar** para el resto: `argparse`, `json`, `dataclasses`, `concurrent.futures` (las personas se simulan en paralelo), `unittest`.
- Almacenamiento en **archivos JSON**. Sin base de datos en la v1.

Cualquier dependencia adicional se pregunta primero.

---

## Comandos

```bash
# instalar
python -m pip install -r requirements.txt

# grupos
python previa.py grupo crear mamas-medellin --publico "mamás de estrato 3 en Medellín que compran por WhatsApp" --marca "Frisby" --n 6
python previa.py grupo ver mamas-medellin
python previa.py grupo listar

# simular una pieza
python previa.py simular piezas/promo.txt --grupo mamas-medellin --canal whatsapp
python previa.py simular piezas/promo.txt --grupo mamas-medellin --canal instagram --visual "foto del combo en fondo rojo" --detalle

# comparar dos versiones frente al mismo grupo
python previa.py comparar piezas/promo-a.txt piezas/promo-b.txt --grupo mamas-medellin --canal instagram

# pruebas unitarias (sin llamar al modelo)
python -m unittest discover -s tests -v

# banco de pruebas (llama al modelo real; cuesta)
python evaluar.py --veces 3
python evaluar.py --veces 3 --comparar
python evaluar.py --solo diversidad
```

Al final de cada comando que llama al modelo se muestra: llamadas, tokens y costo en USD.

---

## Estructura del proyecto

```
previa-ai/
├── SPEC.md               → este documento
├── README.md             → cómo usarlo, en corto
├── requirements.txt
├── .env.example          → PROVEEDOR_URL, API_KEY, MODEL_PRINCIPAL, MODEL_PERSONAS, MODEL_REVISOR
├── .gitignore            → .env, grupos/, simulaciones/, resultados/
├── previa.py             → punto de entrada del CLI (módulo cli)
├── evaluar.py            → banco de pruebas (módulo evaluacion)
├── previa/
│   ├── modelo.py         → cliente, reintentos, caché, costo
│   ├── personas.py       → generar, validar, guardar y cargar grupos
│   ├── simulacion.py     → la ruta de comportamiento por persona
│   ├── sintesis.py       → resumen y comparación
│   └── almacen.py        → lectura y escritura de JSON
├── prompts/
│   ├── personas.md
│   ├── simulacion.md
│   └── sintesis.md
├── conocimiento/
│   ├── capas.json        → definición de capas y valores permitidos
│   └── canales.json      → heredado del agente, con VERIFICADO / SIN VERIFICAR
├── casos/
│   ├── sensibilidad.json → casos donde personas distintas DEBEN reaccionar distinto
│   └── reales.json       → casos con recepción real conocida (REAL-IG y siguientes)
├── ejemplos/             → piezas y grupos de ejemplo sin datos de clientes
├── tests/                → unittest, con un modelo falso: sin red ni costo
├── grupos/               → (ignorado por git) grupos guardados
├── simulaciones/         → (ignorado por git) cada corrida con su detalle
└── resultados/           → (ignorado por git) corridas del banco de pruebas
```

`grupos/` y `simulaciones/` quedan fuera de git a propósito: pueden contener piezas de clientes que no están publicadas.

---

## Estilo de código

Igual que `agentes/`: nombres en español, docstrings en español que dicen el *porqué*, comentarios solo donde la decisión no es obvia, sin abstracciones de más.

```python
class Consecuencia(str, Enum):
    NI_LO_VIO = "ni_lo_vio"
    LO_IGNORA = "lo_ignora"
    ACTUA = "actua"
    DESCONFIA = "desconfia"
    SE_VA_CALLADO = "se_va_callado"
    RECLAMA = "reclama"


@dataclass
class Reaccion:
    persona: str
    se_detuvo: bool
    por_que: str                 # por qué se detuvo o no, en su voz
    lectura: dict[str, str]      # las 8 preguntas; vacío si no se detuvo
    consecuencia: Consecuencia
    testimonio: str


def simular(persona: Persona, pieza: Pieza, modelo: Modelo) -> Reaccion:
    """Pone a una persona frente a la pieza, sola.

    No recibe lo que dijeron las demás: si lo viera, el grupo se contagia
    y terminan sonando a una sola persona.
    """
    datos = modelo.json(PROMPT_SIMULACION, persona=persona.relato, pieza=pieza.texto, canal=pieza.canal)
    return Reaccion.desde_json(datos, persona=persona.nombre)
```

Convenciones:
- El modelo responde en **JSON por dentro**, que se valida al recibirlo. Si viene mal formado, se reintenta una vez y luego falla con un mensaje claro. Nunca se rellena en silencio.
- El `modelo` se pasa como argumento (no es un global), para poder cambiarlo por uno falso en las pruebas.
- Los prompts viven en `prompts/*.md`, no dentro del código.
- `max_tokens` holgado (8192 o más): el razonamiento interno del modelo cuenta dentro de ese tope. Aprendizaje de `agentes/`.

---

## Estrategia de pruebas

**Nivel 1: pruebas unitarias** (`tests/`, `unittest`, sin red). Usan un modelo falso que devuelve JSON fijo. Cubren:
- validación de personas y reacciones (capas completas, consecuencia válida, lectura vacía cuando `ni_lo_vio`)
- rechazo de JSON mal formado
- guardado y carga de grupos (el mismo grupo produce las mismas personas al recargar)
- detector de jerga y porcentajes en la síntesis
- cálculo de costo

Se corren antes de cada commit.

**Nivel 2: banco de pruebas** (`evaluar.py`, modelo real). Heredado del harness de `agentes/`, con `--veces`, `--comparar` y revisor en un modelo barato:
- **Diversidad:** en 3 públicos de prueba, las personas del grupo no repiten combinación de valores y relación con la marca, y el revisor no las marca como estereotipo ni como la misma voz.
- **Sensibilidad:** casos diseñados para que personas con capas distintas reaccionen distinto (por ejemplo, la misma pieza a una clienta con queja abierta y a una fan). Si reaccionan igual, falla.
- **Atención:** una pieza promocional genérica en Instagram debe dejar al menos a una persona en `ni_lo_vio`.
- **Casos reales:** recepción real conocida. Arranca con los 3 casos REAL-IG (Rappi, Frisby, Avianca) archivados en `agentes/_archivo_2026-09-23/eliminados/casos.json`.
- **Regresiones:** `--comparar` dice, caso por caso, qué cambió respecto a la corrida anterior.

**Reglas del banco** (aprendidas en `agentes/`):
- No es determinista. Una corrida no prueba nada; toda conclusión sale de `--veces 3` como mínimo, y un cambio de 1 o 2 casos entre corridas es ruido.
- Las etiquetas esperadas **no se ajustan para que coincidan con la salida**: eso vuelve el banco circular. Solo los casos reales dicen si Previa acierta.

---

## Límites

**Siempre:**
- Mostrar al equipo el código modificado (completo o el diff) y esperar visto bueno antes de cualquier `git commit` o `git push`.
- Correr las pruebas unitarias antes de proponer un commit.
- Simular cada persona en una llamada aislada.
- Mostrar el costo de cada corrida que llama al modelo.
- Hablar hacia afuera en lenguaje de gente: sin teorías, rasgos, puntajes ni porcentajes.
- Correr `evaluar.py --veces 3` antes de afirmar que un cambio de prompt mejoró algo.

**Preguntar primero:**
- Agregar cualquier dependencia.
- Cambiar el filtro de atención, las 8 preguntas o las consecuencias.
- Cambiar el proveedor o el modelo por defecto.
- Tocar cualquier archivo de `agentes/` (solo se lee y se copia conocimiento).
- Crear el repo remoto en GitHub o cambiar su visibilidad.
- Crear el atajo global `previa` fuera del repo (`~/.local/bin/`).
- Correr el banco de pruebas completo más de una vez seguida (cuesta).

**Nunca:**
- Commitear `.env`, llaves, grupos o simulaciones con piezas de clientes.
- Presentar un resultado como predicción o probabilidad de lo que va a pasar.
- Generar personas con datos personales reales de clientes (Ley 1581).
- Usar MBTI, eneagrama o perfiles hechos solo con datos demográficos.
- Ajustar las etiquetas de los casos para que coincidan con lo que sale.
- Copiar el código de `agentes/` tal cual: se reescribe lo que haga falta.

---

## Criterios de éxito de la v1

1. **Grupo:** `grupo crear` produce N personas (5 a 8, por defecto 6), cada una con relato de 150-300 palabras y todas las capas completas, guardadas y recargables sin cambios.
2. **Diversidad:** en los 3 públicos de prueba, ninguna pareja de personas repite a la vez valores dominantes y relación con la marca, y el revisor no marca ninguna como estereotipo en al menos 2 de 3 corridas.
3. **Aislamiento y estructura:** el 100% de las reacciones pasa la validación. Cada persona tiene su consecuencia y su testimonio, y la lectura está vacía cuando no se detuvo.
4. **Atención:** en el caso de la promoción genérica, al menos una persona queda en `ni_lo_vio` en 3 de 3 corridas.
5. **Sensibilidad:** en los casos de sensibilidad, las personas con capas opuestas terminan en consecuencias distintas en al menos 2 de 3 corridas.
6. **Casos reales:** en los 3 casos REAL-IG, la síntesis identifica la reacción dominante real en al menos 2 de 3 corridas por caso.
7. **Lenguaje:** ninguna síntesis contiene porcentajes ni términos de la lista prohibida (verificado automáticamente).
8. **Comparar:** con dos piezas frente al mismo grupo, se usan las mismas personas sin regenerarlas, y la síntesis nombra en quiénes cambió la reacción.
9. **Costo y tiempo:** una simulación de 6 personas con síntesis se muestra con su costo y termina en menos de 2 minutos. Meta de costo: US$0,25 o menos con Sonnet 5 en todo (estimado US$0,15-0,20). **Medido el 01/10/2026** en 12 simulaciones de 6 personas con pre-lectura, síntesis y revisión: US$0,15 a US$0,23 (promedio US$0,19, ninguna sobre la meta) y de 47 a 131 s; una de las 12 pasó de 2 minutos.
10. **Modelo barato para personas:** un candidato reemplaza a Sonnet 5 en `MODEL_PERSONAS` solo si, en 3 corridas, pasa los criterios 2, 4 y 5 al mismo nivel que Sonnet 5. Si no, se queda Sonnet 5.

---

## Preguntas abiertas

1. ~~Proveedor y modelo por defecto.~~ **Resuelto 27/09/2026:** OpenRouter con Sonnet 5 y dos roles (ver Stack técnico). El saldo al 27/09 es de ~US$8,4, así que el banco de pruebas arranca con pocos casos.
2. **Conteos en la síntesis.** ¿"Dos de seis ni lo vieron" te parece bien, o también suena a reporte?
3. **Tamaño del grupo por defecto:** ¿6 está bien?
4. ~~Repo remoto.~~ **Resuelto 27/09/2026:** GitHub privado, creado con el primer commit.
5. **Casos reales siguientes.** Después de los 3 de Instagram, ¿de dónde salen más? Por ejemplo, piezas publicadas de clientes, con su permiso, comparando lo que Previa dijo con lo que pasó.
6. **Alcance geográfico:** la v1 asume público colombiano. ¿Confirmas?
