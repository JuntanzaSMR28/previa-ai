# Tareas: Previa.ai v1

Orden de ejecución. Ninguna tarea toca más de 5 archivos. Antes de cada commit, el equipo revisa el código.

Comandos de verificación:
- Pruebas unitarias: `python -m unittest discover -s tests -v`
- Banco de pruebas: `python evaluar.py --veces 3` (cuesta; se anuncia antes)

---

## Fase 1: Base

### - [x] Tarea 1: Esqueleto del repo y GitHub privado

Deja el repo listo para trabajar: dependencias, configuración de ejemplo, lo que git ignora y un README corto. Primer commit y repo privado en GitHub.

**Aceptación:**
- [x] `.gitignore` excluye `.env`, `grupos/`, `simulaciones/`, `resultados/` y `__pycache__/`
- [x] `.env.example` trae `PROVEEDOR_URL`, `API_KEY`, `MODEL_PRINCIPAL`, `MODEL_PERSONAS` y `MODEL_REVISOR`, con Sonnet 5 por defecto
- [x] Existe el repo privado en GitHub y `main` está subido (después de que el equipo revise)

**Verificación:** `git status` limpio tras el commit; `git check-ignore .env` confirma que la llave no sube; el repo aparece como privado en GitHub.

**Depende de:** nada · **Archivos:** `.gitignore`, `.env.example`, `requirements.txt`, `README.md` · **Tamaño:** S

### - [x] Tarea 2: Módulo `modelo`

Cliente para cualquier proveedor compatible con OpenAI, con dos roles (principal y personas), reintentos ante fallas de red o límite de tasa, `json()` que valida la respuesta y reintenta una vez, y un contador de llamadas, tokens y costo. Incluye `ModeloFalso` para las pruebas.

**Aceptación:**
- [x] `modelo.json(...)` devuelve un diccionario válido o lanza un error claro después de un reintento; nunca devuelve algo vacío en silencio
- [x] El costo de cada llamada se acumula y se puede imprimir; se verifica si OpenRouter lo devuelve directamente (confirmado: llega en `usage.cost` pidiéndolo con `extra_body={"usage": {"include": True}}`)
- [x] `max_tokens` por defecto en 8192

**Verificación:** pruebas unitarias con `ModeloFalso` (JSON bueno, JSON malo, reintento); una llamada real mínima que imprime su costo (menos de US$0,01).

**Depende de:** 1 · **Archivos:** `previa/__init__.py`, `previa/modelo.py`, `tests/test_modelo.py` · **Tamaño:** S

### Punto de control 1
- [x] Pruebas pasan
- [x] Una llamada real responde y muestra su costo

---

## Fase 2: Personas (el riesgo mayor va primero)

### - [x] Tarea 3: Generar y guardar un grupo

Define las capas en `conocimiento/capas.json`, escribe el prompt de generación y el código que convierte un público descrito en N personas (relato + capas), las valida y las guarda. El grupo se genera en una sola llamada y el código revisa que ninguna pareja repita valores y relación con la marca.

**Aceptación:**
- [x] Cada persona trae un relato de 150 a 300 palabras y todas las capas con valores permitidos
- [x] Si dos personas repiten valores dominantes y relación con la marca, se regenera una vez y luego se avisa
- [x] Un grupo guardado se recarga idéntico

**Verificación:** pruebas unitarias con `ModeloFalso` (validación, rechazo de capas incompletas, detección de duplicados, guardar y cargar).

**Depende de:** 2 · **Archivos:** `conocimiento/capas.json`, `prompts/personas.md`, `previa/personas.py`, `previa/almacen.py`, `tests/test_personas.py` · **Tamaño:** M

### - [x] Tarea 4: Comandos `grupo crear`, `ver` y `listar`

Primer comando usable. Si hay marca pero no se cuenta cómo viene la relación, hace máximo 2 preguntas antes de generar. Muestra a cada persona en lenguaje de gente, sin nombres de rasgos ni teorías.

**Aceptación:**
- [x] `python previa.py grupo crear <nombre> --publico "..." [--marca "..."] [--n 6]` genera, muestra y guarda el grupo
- [x] Las preguntas sobre la marca aparecen solo cuando hay marca y falta la relación, y nunca son más de 2
- [x] `ver` muestra la historia de cada persona sin exponer las capas técnicas

**Verificación:** manual. Crear un grupo real (~US$0,09, medido) y que el equipo lo lea (hecho 28/09/2026) y que el equipo lo lea.

**Depende de:** 3 · **Archivos:** `previa.py`, `tests/test_cli.py` · **Tamaño:** S

### - [x] Tarea 5: Banco de pruebas y prueba de diversidad

Esqueleto de `evaluar.py` heredado del de `agentes/` (`--veces`, `--comparar`, `--solo`, resultados en `resultados/`, revisor barato) y el primer tipo de caso: diversidad, con 3 públicos de prueba.

**Aceptación:**
- [x] La verificación en código revisa que no se repitan combinaciones de capas
- [x] El revisor dice por persona si suena a estereotipo o a la misma voz que otra
- [x] Se anuncia el costo estimado antes de correr y se muestra el real al terminar

**Verificación:** `python evaluar.py --solo diversidad --veces 3` (~US$1,30 medido; salió US$1,32) corre y reporta el resultado de cada público.

**Depende de:** 3 · **Archivos:** `evaluar.py`, `casos/diversidad.json`, `tests/test_evaluar.py` · **Tamaño:** M

### Punto de control 2 (el importante)
- [x] el equipo lee 3 grupos reales y dice si suenan a gente distinta (29/09/2026: auténticos, variados, sin clichés vacíos ni voces repetidas)
- [x] La diversidad pasa en al menos 2 de 3 corridas (criterio 2). Ojo: con el revisor de orden invariante se midió re-puntuando los 9 grupos de la primera corrida (3 de 3 públicos); no hubo una corrida nueva con ese método. Con el revisor de un solo orden, que tenía sesgo de posición, pasaba 1 de 3.
- [x] **Si no pasa, se itera el prompt de personas aquí y no se avanza.** No hizo falta: reforzar el prompt no ayudó y se revirtió; el problema era el revisor.

---

## Fase 3: Simulación

### - [x] Tarea 6: Pre-lectura de la pieza y conocimiento de canales

Pasa el conocimiento de canales de `agentes/prompt.md` a `conocimiento/canales.json`, con las marcas VERIFICADO / SIN VERIFICAR. Escribe la pre-lectura: una llamada con el modelo principal que detecta historia pública y anota qué promete, qué pide y qué tono tiene la pieza.

**Aceptación:**
- [x] Soporta los 5 canales del spec, y un canal desconocido da un error claro
- [x] La pre-lectura del caso Adidas "survived" menciona el atentado de Boston
- [x] Si la pre-lectura duda, lo marca en vez de inventar

**Verificación:** pruebas unitarias; caso Adidas real con 3 corridas (~US$0,10). Hecho el 29/09/2026: 3 de 3 mencionan el atentado de 2013; 2 corridas con un evento inventado marcaron certeza baja sin inventar historia; las 5 costaron US$0,073.

**Depende de:** 2 · **Archivos:** `conocimiento/canales.json`, `prompts/prelectura.md`, `previa/simulacion.py`, `tests/test_simulacion.py` · **Tamaño:** M

### - [x] Tarea 7: Ruta de comportamiento por persona

El corazón del proyecto: exposición → atención → 8 preguntas → consecuencia → testimonio, una llamada aislada por persona, en paralelo, con validación estricta.

**Aceptación:**
- [x] Cada reacción trae una consecuencia válida y un testimonio en primera persona
- [x] Con `ni_lo_vio`, la lectura queda vacía
- [x] Ninguna llamada de persona recibe lo que dijeron las demás (verificado en prueba)

**Verificación:** pruebas unitarias con `ModeloFalso`, incluido el aislamiento. Hecho el 29/09/2026 (136 pruebas); el aislamiento se comprobó además con mutaciones: la prueba detecta a propósito fugas de un fragmento del relato ajeno, de un nombre ajeno y de una reacción ajena. El prompt todavía no se ha probado con el modelo real: eso llega en la Tarea 8 (~US$0,20).

**Depende de:** 3, 6 · **Archivos:** `prompts/simulacion.md`, `previa/simulacion.py`, `tests/test_simulacion.py` (y `previa/modelo.py` con su prueba, por el cerrojo del contador de costo al escribir desde varios hilos) · **Tamaño:** M

### - [x] Tarea 8: Comando `simular` con detalle por persona

Conecta todo: carga el grupo, hace la pre-lectura, simula a cada persona, guarda la corrida en `simulaciones/` y muestra qué hizo cada una, más el costo. La síntesis llega en la Tarea 10.

**Aceptación:**
- [x] `python previa.py simular <pieza.txt> --grupo X --canal Y [--visual "..."]` funciona de punta a punta
- [x] Termina en menos de 2 minutos con 6 personas y muestra el costo
- [x] Cada corrida queda guardada y se puede releer

**Verificación:** manual. Una simulación real (~US$0,20) que el equipo lee. Hecho el 29/09/2026 (169 pruebas): `mamas-medellin` con la promo de Frisby por WhatsApp, 65 s, US$0,192, sin fallas, releída con `simulacion listar` y `ver`. el equipo leyó las voces y las aprobó. Quedó a la vista, para medir en la Tarea 9: las 6 personas se detuvieron (nadie en `ni_lo_vio`), 5 terminaron en `desconfia` y 5 dieron la misma razón (el número desconocido), porque la pre-lectura les pasa sus dudas de estafa.

**Depende de:** 7 · **Archivos:** `previa.py`, `previa/almacen.py`, `tests/test_cli.py` · **Tamaño:** S

### - [x] Tarea 9: Casos de atención y sensibilidad

Suma al banco los casos donde la reacción debe variar: una promoción genérica donde alguien no debería ni verla, y piezas frente a personas con capas opuestas (por ejemplo, queja abierta contra fan).

**Aceptación:**
- [x] Caso de atención: al menos una persona en `ni_lo_vio` (criterio 4)
- [x] Casos de sensibilidad: las personas opuestas terminan en consecuencias distintas (criterio 5)
- [x] Los grupos de estos casos están fijos en `casos/`, no se regeneran en cada corrida

**Verificación:** `python evaluar.py --solo atencion,sensibilidad --veces 3` (~US$1,80 estimado; salió US$1,08 más US$0,15 de los dos grupos fijos). Hecho el 30/09/2026 (201 pruebas): atención pasa 3 de 3 (mínimo 3); sensibilidad pasa 2 de 3 con la promoción y 3 de 3 con la garantía (mínimo 2). Reglas: atención pasa si al menos una persona queda en `ni_lo_vio`; sensibilidad pasa si ninguna de las 3 personas contentas termina con la misma consecuencia que ninguna de las 3 con queja abierta (9 parejas, todas distintas). Los lados salen de la relación con la marca guardada en la persona. La corrida que falló (promoción, la 2) fue Catalina: respondió en el chat reclamando su caso sin resolver, y eso cae en `actua` porque esa consecuencia incluye "respondes"; las consecuencias no se cambiaron.

**Depende de:** 5, 7 · **Archivos:** `casos/atencion.json`, `casos/sensibilidad.json`, `casos/grupos/` (2 grupos), `evaluar.py`, `tests/test_evaluar.py` y `.gitignore` (`/grupos/` anclado, para que git no ignore `casos/grupos/`). Con los dos ajustes previos (las dudas de la pre-lectura ya no llegan a las personas; filtro de atención con motivo real): `previa.py`, `previa/simulacion.py`, `prompts/simulacion.md`, `prompts/prelectura.md`, `tests/test_cli.py`, `tests/test_simulacion.py` · **Tamaño:** S

### Punto de control 3
- [x] Simulación de punta a punta leída por el equipo (la de Frisby del 29/09/2026; las del banco de sensibilidad las leyó en el resumen)
- [x] Criterios 3, 4 y 5 medidos con 3 corridas (30/09/2026: 54 de 54 reacciones válidas; atención 3 de 3; sensibilidad 2 de 3 y 3 de 3). Cerrado por el equipo el 30/09/2026. Queda sin hacer, a decisión suya: el contraste de atención con el prompt anterior, para ahorrar los ~US$0,30 para la Fase 4.

---

## Fase 4: Síntesis, comparación y casos reales

### - [x] Tarea 10: Síntesis de colega y detector de jerga

Junta las reacciones en 5 a 10 frases que agrupan por patrón, citan 1 o 2 testimonios y cierran con lo accionable. Un detector revisa que no haya porcentajes ni palabras de la lista prohibida; si aparecen, se regenera una vez. `--detalle` muestra también la ruta de cada persona.

**Aceptación:**
- [x] `simular` termina con la síntesis
- [x] El detector atrapa porcentajes y los términos prohibidos (prueba con ejemplos)
- [x] Los conteos en palabras ("dos de seis") sí pasan

**Verificación:** pruebas unitarias del detector; una simulación real leída por el equipo. Hecho el 30/09 y el 01/10/2026 (257 pruebas, 56 nuevas; se rompió el código a propósito de 12 maneras y alguna prueba detectó las 12). Con el modelo real: dos muestras de la síntesis sobre la corrida guardada del 30/09 (US$0,024 y US$0,019; entre una y otra se ajustó el prompt para que abra con conteos en palabras), que el equipo leyó y aprobó, y una corrida completa de `simular` con `mamas-medellin` y la promo de Frisby: 50 s, US$0,1445, 9 llamadas (la novena es el reintento de una persona; el motivo no se registra), síntesis a la primera, sin hallazgos del detector y con las citas textuales. Son muestras sueltas, no una medición. **Lo que el detector no atrapa:** esa síntesis dijo que el plazo del domingo "no presionó a nadie" y Rosalba contó que le puso "un poco de apuro"; generalizar es un riesgo del modelo y no de la jerga, y se mide con los casos reales de la Tarea 12. La pre-lectura de esa corrida salió sin dudas (en las dos corridas anteriores salieron 3, una de ellas "si la promoción es real"); con ellas se fueron también las dudas legítimas (dónde aplica la oferta, costo del domicilio). Es una sola muestra: confirmarla en el banco antes de afirmar que quitar el ejemplo fue la causa.

**Depende de:** 8 · **Archivos:** `prompts/sintesis.md`, `previa/sintesis.py`, `previa.py`, `tests/test_sintesis.py`, y por fuerza `previa/simulacion.py` (guardar la síntesis en la corrida y dos ayudantes que se vuelven públicos), `tests/test_simulacion.py` y `tests/test_cli.py` (los modelos falsos y el comando la esperan) · **Tamaño:** M

### - [x] Tarea 11: Comando `comparar`

Dos piezas frente al mismo grupo, sin regenerarlo, y una síntesis que dice qué cambió, en quiénes y por qué.

**Aceptación:**
- [x] Usa exactamente las mismas personas en las dos piezas (verificado en prueba)
- [x] La síntesis nombra en quiénes cambió la reacción (criterio 8)

**Verificación:** prueba unitaria de reutilización; una comparación real (~US$0,40). Hecho el 01/10/2026 (291 pruebas, 34 nuevas). Las pruebas comprueban que cada persona recibe el mismo relato, ficha y relación con la marca ante A y ante B, y que el grupo guardado no se toca. Quién cambió lo decide el código (cambió la consecuencia) y la síntesis debe nombrarlo: si no, se regenera una vez y, si sigue sin hacerlo, sale con "Ojo:". Con el modelo real: `mamas-medellin`, la promo de Frisby por WhatsApp (A, la de siempre) contra una B que quita la urgencia y promete confirmar el valor del domicilio (`ejemplos/promo-frisby-whatsapp-b.txt`); 121 s, US$0,3504, síntesis a la primera, sin fallas. Se guarda en `comparaciones/` (ignorada en git) con las dos corridas completas. Resultado: solo Camila cambió (de `desconfia` con la A a `actua` con la B). La cita que la síntesis le atribuye está textual en su lectura (`decide_con_calma`), no en su testimonio.

**Lo que esa comparación enseñó (una muestra, no una medición):**
- **El ruido de una corrida es del tamaño de la señal.** La misma pieza A corrida a las 14:19 y otra vez en esta comparación cambió en 2 de 6 personas (Marleny y Camila, de `actua` a `desconfia`), más que lo que cambió de A a B (1 de 6). Con una sola corrida por pieza no se puede separar el efecto de la pieza del azar de la corrida; la síntesis lo avisó ("puede ser cosa de esta corrida"). Habría que decidir si `comparar` necesita repetir cada pieza (`--veces`) o medir antes el ruido de base.
- **La atribución causal va un paso más allá de la evidencia.** La síntesis dice que a Camila la movió no sentirse apurada; su propio "por qué me detuve" con la B apunta a su ritual de premio al cerrar una venta, que también estaba con la A. Es del mismo tipo que la generalización de la Tarea 10: se mide con los casos reales de la Tarea 12.
- **La síntesis sí leyó algo útil que yo no había visto:** pedir la dirección antes de dar el valor del domicilio les dio a Rosalba y a Estefanía un motivo nuevo para desconfiar. Es un defecto de la pieza B que yo escribí, no del modelo.
- **Reintentos:** 3 de las 12 simulaciones necesitaron una segunda llamada (18 llamadas en vez de 15, unos US$0,09) y el motivo sigue sin registrarse; es la tercera vez que aparece.
- **Legibilidad:** la síntesis cumple las 6 a 12 frases, pero salió en un solo párrafo con frases muy largas.

**Depende de:** 10 · **Archivos:** `previa/sintesis.py` (la comparación y el bucle de regeneración compartido con la síntesis simple), `previa.py`, `prompts/comparacion.md`, `tests/test_sintesis.py`, y por fuerza `tests/test_cli.py`, `tests/test_simulacion.py` (el modelo falso reconoce la síntesis comparativa), `.gitignore` y `ejemplos/promo-frisby-whatsapp-b.txt` · **Tamaño:** S

### - [ ] Tarea 12: Casos reales en el banco

Pasa los 3 casos REAL-IG (Rappi, Frisby, Avianca) de `agentes/_archivo_2026-09-23/eliminados/casos.json` a `casos/reales.json`, cada uno con su público descrito a partir de los comentarios reales. El revisor compara la reacción dominante de la síntesis con la real.

**Aceptación:**
- [x] Los 3 casos corren con su grupo fijo
- [ ] Cada caso pasa si la síntesis identifica la reacción dominante real en al menos 2 de 3 corridas (criterio 6). **No se cumple:** Rappi 3 de 3, Avianca 2 de 3 (justo, ver abajo), Frisby 1 de 3 (0 de 3 antes de declarar la fuente)
- [x] Las etiquetas reales no se ajustan para que coincidan con la salida (lo real, los grupos y las definiciones de coincidencia no se tocaron; lo que sí cambió, y está declarado, es lo que ven las personas: ver abajo)

**Verificación:** `python evaluar.py --solo reales --veces 3` (~US$1,80 estimado; salió US$3,04 en total). Hecho el 01/10/2026 (321 pruebas, 30 nuevas; se rompió `evaluar.py` a propósito de 14 maneras y alguna prueba detectó las 14). Tipo `reales` en el banco: simula la publicación frente al grupo fijo, hace la síntesis y un revisor (Haiku 4.5) la compara con lo observado; error no es falla. Los casos y lo real se escribieron y se commitearon antes de correr nada (`79a4bf3`), los grupos también (`0a9b3c7`).

**Qué pasó, en orden:**
1. Tres grupos fijos: US$0,39 (anunciados ~US$0,22).
2. Primer banco, US$1,45: Rappi 3 de 3, Frisby 0 de 3, Avianca 3 errores. Los errores fueron un 402 de OpenRouter (créditos: el saldo real era US$1,03 y la API reserva crédito por cada llamada simultánea), no fallas de Previa; mi cálculo de saldo estaba mal porque la cuenta es compartida con otros proyectos.
3. Frisby: las tres síntesis decían que nada confirmaba que fuera la marca. El texto no nombra a Frisby y las personas no sabían que lo publica su perfil oficial, como lo vio quien comentó. Se declaró la fuente en `visual` de Frisby y de Avianca (su texto tampoco nombra la marca; el de Rappi sí), con la nota en cada caso de que fue posterior a la primera corrida (`69baa96`), y se re-corrieron los dos (US$1,20).
4. Con la fuente declarada, la desconfianza por no saber si es la marca desapareció (una síntesis lo dice textual), pero Frisby sigue en 1 de 3.

**Lo que dicen los resultados (una sola tanda, no una medición definitiva):**
- **Rappi pasa, pero casi por construcción:** el grupo se describió con un problema sin resolver en las 6 personas, como pedía el plan. El criterio 6 mide si Previa traduce un público con esa historia a su reacción dominante, no si predice un público desconocido.
- **Avianca pasa en el papel, con una lectura generosa del revisor:** en las dos corridas que pasaron, 4 de 6 `lo_ignora` ("le dan el beneficio de la duda sin sentirse llamadas a actuar") y el revisor lo aceptó como "la mayoría conectó"; en la tercera, con 3 `desconfia`, dijo que no. El mismo patrón recibió veredictos distintos: falta medir cuánto cambia el veredicto del revisor sobre la misma síntesis antes de leer 2 de 3 como firme.
- **Frisby: lo real viene de quien comentó; el grupo incluye a quien pasa de largo.** Con la fuente declarada, en 2 de 3 corridas 3 de 6 se unieron al canal (`actua`) y en 1 las 6 fueron `lo_ignora`. El revisor rechazó una de las dos corridas donde la mitad se unió, porque la síntesis la contó como "genérica y no le habla a nadie". Es una lectura discutible, y no se corrigió el veredicto.
- **Las síntesis:** los conteos coinciden con lo que hizo cada persona en las 12 donde se pudo verificar, las citas con nombre son textuales y no salió ningún aviso de jerga (criterio 7); una se regeneró y salió limpia. Eran densas (225 a 295 palabras en 5 a 9 frases) y con algún cierre rotundo ("todas, sin excepción"). Se afinó el prompt de la síntesis simple (dos párrafos, frases de unas 25 palabras, evitar «todas/ninguna/nadie» salvo que el conteo lo diga) y se probó en 3 simulaciones guardadas: frase promedio de 38 a 17, de 47 a 26 y de 32 a 33 palabras, absolutos de 5 a 1, de 5 a 3 y de 1 a 0, sin errores en lo verificado (citas textuales y conteos correctos); una frase llegó a 74 palabras porque las citas la inflan. **Con el mismo cambio en `comparacion.md`, la única muestra dijo que pedir la dirección antes de dar el valor del domicilio «no acorrala», al revés de lo que dijeron 3 de las 5 personas que se detuvieron (el hallazgo de la Tarea 11):** `comparacion.md` se dejó como estaba, a la espera de más muestras. Las pruebas de párrafos costaron US$0,28 y no los ~US$0,10 anunciados: el prompt nuevo hacía que el modelo escribiera saltos de línea reales dentro del JSON y el lector estricto los rechazaba (ahora `json.loads(strict=False)`, con su prueba).
- **Criterio 9, medido en 12 simulaciones completas** (pre-lectura, 6 personas, síntesis y revisión): US$0,15 a US$0,23 (promedio US$0,19, ninguna sobre US$0,25) y de 47 a 131 s; una de las 12 pasó de 2 minutos.
- **Producto:** Previa necesita que se le diga quién publica la pieza (hoy solo existe `--visual`); sin eso, una cuenta de la propia marca se lee como desconocida.

**Depende de:** 5, 10 · **Archivos:** `casos/reales.json`, `casos/grupos/` (3 grupos), `evaluar.py`, `prompts/revisor_reales.md`, `tests/test_evaluar.py` · **Tamaño:** S

### Punto de control 4
- [x] Criterios de éxito 1 a 9 del spec medidos (01/10/2026). **El 6 NO se cumple** (Rappi 3 de 3, Avianca 2 de 3, Frisby 1 de 3; el mínimo era 2 de 3 en cada caso) y se cierra así por decisión de el equipo; el 9 se cumple en costo y en tiempo salvo 1 de 12 corridas con 131 s
- [x] Costo real por simulación registrado en el spec (criterio 9, 01/10/2026)
- [x] el equipo revisa las salidas y confirma los conteos (en palabras), el tamaño del grupo (6) y el alcance colombiano (confirmados el 01/10/2026)

**Cerrado por el equipo el 01/10/2026: v1 del motor de Previa.ai.** `main` pasó a `dev` (avance rápido) ese día. Quedan fuera de la v1, a decisión suya: la Tarea 13; medir la estabilidad del revisor de casos reales (~US$0,07); más muestras de la comparación con dos párrafos antes de tocar `comparacion.md`; un dato de «quién publica la pieza» (hoy solo existe `--visual`); registrar el motivo de los reintentos de las personas.

---

## Fase 5: Ahorro (opcional; se pregunta antes de gastar)

### - [ ] Tarea 13: Probar un modelo barato para las personas

**Fuera de la v1 por decisión de el equipo (01/10/2026):** a US$0,19 por simulación (medido) el costo ya es bueno y prefiere mantener Sonnet 5 en las personas. Queda sin hacer.

Corre diversidad, atención y sensibilidad con un candidato en `MODEL_PERSONAS`, manteniendo Sonnet 5 como principal. Se elige el candidato mirando precios y lo medido hasta ahí.

**Aceptación:**
- [ ] El candidato queda solo si iguala a Sonnet 5 en los criterios 2, 4 y 5 en 3 corridas (criterio 10)
- [ ] El resultado se anota en un `modelos_probados.json`, ganen o pierdan

**Verificación:** `python evaluar.py --solo diversidad,atencion,sensibilidad --veces 3` con el candidato.

**Depende de:** punto de control 4 · **Archivos:** `.env` (local), `modelos_probados.json` · **Tamaño:** XS

---

## Fase 6: Interfaz web (Pulso Urbano & Focus Group Studio)

La interfaz de la agencia en Next.js, sobre el motor de la v1 (desde W12, un flujo en tres etapas con sistema neo-brutalista). Las tareas siguen la regla de máximo 5 archivos; el primer paso que pidió el equipo (puente, tipos y mock) quedó repartido en W2, W3 y W4.

### - [x] Tarea W1: Esqueleto del cockpit

`web/` con Next.js 16 (App Router), Tailwind v4 y Lucide; estudio oscuro, bordes de 1px, un color por estado y las cuatro zonas vacías.

**Aceptación:**
- [x] `npm run lint` y `npm run build` pasan
- [x] Las tres columnas (25 / 50 / 25) y el dock se ven en escritorio y se apilan en móvil sin scroll horizontal

**Verificación:** capturas a 1440 px y 390 px (03/10/2026).

**Depende de:** punto de control 4 · **Archivos:** `web/src/app/globals.css`, `web/src/app/layout.tsx`, `web/src/app/page.tsx`, `web/src/components/cockpit/panel.tsx`, `web/README.md` (más lo que genera `create-next-app`) · **Tamaño:** S

### - [x] Tarea W2: Ciudad, barrio y edad en las personas

El mapa y las cartas necesitan dónde vive cada persona y su edad como datos aparte; antes solo estaban dentro del relato y de `contexto.entorno`, en texto libre y sin orden fijo.

**Aceptación:**
- [x] Un grupo nuevo trae `ciudad`, `barrio` y `edad` (entero de 14 a 99), y `validar_persona` los exige
- [x] Los grupos guardados antes cargan igual, con los tres en `null` (incluidos los grupos fijos del banco, que no se tocan)
- [x] Las 322 pruebas siguen pasando; solo la persona de prueba compartida ganó los tres campos

**Verificación:** `python -m unittest discover -s tests -v` (328 pruebas, 6 nuevas, 03/10/2026).

**Depende de:** W1 · **Archivos:** `previa/personas.py`, `prompts/personas.md`, `tests/test_personas.py` · **Tamaño:** XS

### - [x] Tarea W3: Puente con el motor y simulación de ejemplo

`python -m previa.puente` recibe la petición por stdin y devuelve un solo JSON por stdout (avisos por stderr), con el mismo orden que `simular`: valida antes de gastar y guarda la corrida aunque falle la síntesis. El mock (Medellín, marca ficticia «Brasa Aburrá», 2 compran, 3 con fricción, 1 ni lo vio) sirve para diseñar sin gastar.

**Aceptación:**
- [x] Corre con un grupo guardado (`grupos/` o los fijos de `casos/grupos/`) o arma uno nuevo desde un público
- [x] Cada falla vuelve como JSON con su código: `entrada` (sin llamar al modelo), `configuracion`, `modelo` o `interno`
- [x] El mock pasa los validadores del motor: grupo, pre-lectura, cada reacción, síntesis sin jerga y con citas textuales

**Verificación:** `python -m unittest discover -s tests -v` (350 pruebas, 22 del puente y el mock); a mano, el puente como proceso sin `.env` frena antes de gastar.

**Depende de:** W2 · **Archivos:** `previa/puente.py`, `tests/test_puente.py`, `web/src/mocks/simulacion-medellin.json` · **Tamaño:** S

### - [x] Tarea W4: Ruta `/api/simular` y tipos del contrato

La ruta de Next.js revisa la petición y contesta con el mock (por defecto) o corriendo el motor (`PREVIA_MODO=real`). Los tipos de TypeScript son espejo del JSON del motor, y el mapeo de las seis consecuencias a los cuatro colores y las tres categorías del tablero queda en un solo lugar.

**Aceptación:**
- [x] Modo mock: 200 con la simulación de ejemplo; 400 con el error si la petición está mal
- [x] Modo real: corre el puente de verdad y le pasa los avisos al log; si Python no arranca, se cae o pasa de 5 minutos, contesta un error claro y no se queda colgada

**Verificación:** `npm run lint` y `npm run build`; peticiones reales a la ruta en los dos modos, y en el real con un Python de prueba que corre el puente con el modelo falso (sin gastar), otro que se cae y uno que no existe (03/10/2026).

**Depende de:** W3 · **Archivos:** `web/src/lib/previa/tipos.ts`, `web/src/lib/previa/estados.ts`, `web/src/lib/previa/peticion.ts`, `web/src/lib/previa/motor.ts`, `web/src/app/api/simular/route.ts` · **Tamaño:** S

### - [x] Tarea W5: Pruebas de la web y lógica de las cartas

Vitest para la lógica de la interfaz, y `voces.ts`: junta a cada persona con su reacción (en el orden del grupo, sin esconder a quien no se pudo simular), las iniciales del avatar, el lugar (barrio y ciudad, o el entorno en los grupos viejos) y la etiqueta corta de lo que hizo.

**Aceptación:**
- [x] `npm test` corre sin red; las pruebas usan el mock, que ya pasa los validadores del motor
- [x] El mapeo de colores y categorías decidido con el equipo queda probado (2 de 6 compra, 3 de 6 fricción, 1 de 6 sin atención en el mock)

**Verificación:** `npm test` (17 pruebas, 03/10/2026). Vitest 4 y no 5: el 5 pide Node 22.12 o más, y el 4 corre con el mismo Node que Next 16.

**Depende de:** W4 · **Archivos:** `web/vitest.config.mts`, `web/package.json`, `web/src/lib/previa/voces.ts`, `web/src/lib/previa/voces.test.ts`, `web/src/lib/previa/estados.test.ts` (más `package-lock.json`, que genera npm) · **Tamaño:** S

### - [x] Tarea W6: Las cartas de identidad

La columna de Las Voces Vivas: una carta por persona con avatar provisional (iniciales sobre un tono propio y un halo del color del estado que respira), nombre, edad, barrio, lo que hizo y su cita en primera persona. Leyenda de los cuatro colores, esqueletos mientras corre y aviso con reintento si falla.

**Aceptación:**
- [x] Borde, halo y punto del color del estado: verde actúa, ámbar desconfía o se va callado, coral reclama, slate ni lo vio o siguió de largo
- [x] Si no caben todas, la lista se desliza y la última carta se desvanece hasta llegar al final
- [x] Con «reducir movimiento» no hay animaciones; los textos pasan contraste 4.5:1 (se aclaró `--tinta-tenue`, que estaba en 2.9:1)

**Verificación:** capturas a 1440, 1920 y 390 px; medición de contraste de los colores; una imagen de prueba pasada a `Avatar` carga por `next/image` (03/10/2026).

**Depende de:** W5 · **Archivos:** `web/src/app/globals.css`, `web/src/components/voces/avatar.tsx`, `web/src/components/voces/carta.tsx`, `web/src/components/voces/voces-vivas.tsx` · **Tamaño:** S

### - [x] Tarea W7: El expediente y el cockpit conectado

Al hacer clic en una carta se abre su expediente, un panel lateral: su historia, su relación con la marca, cómo usa el canal, cómo le llegó la pieza, por qué se detuvo o no, y las ocho preguntas en el orden del motor (o por qué no las respondió). El cockpit pide la simulación a `/api/simular`: sola al abrir en modo mock y nunca en el real, que cuesta.

**Aceptación:**
- [x] Se abre con clic o con teclado y se cierra con Escape, con la X o con un clic en el fondo; el foco vuelve a la carta
- [x] Quien ni lo vio no muestra preguntas vacías, sino por qué no las respondió
- [x] En modo real la página no llama al motor; `PREVIA_MODO` se lee en cada visita y no al compilar

**Verificación:** recorrido en Chromium con clics, teclado, Escape, fondo y X, en escritorio y móvil, sin errores de consola; error del motor simulado (se ve el aviso y «Reintentar» vuelve a pedir); en modo real, cero llamadas al motor (03/10/2026).

**Depende de:** W6 · **Archivos:** `web/src/components/voces/expediente.tsx`, `web/src/components/cockpit/cockpit.tsx`, `web/src/app/page.tsx`, `web/src/lib/previa/motor.ts`, `web/src/app/api/simular/route.ts` · **Tamaño:** S

### - [x] Tarea W8: Un ícono por consecuencia

El validador de paletas mostró que el verde de «actúa» y el coral de «reclama» casi no se distinguen con daltonismo rojo-verde (ΔE 4.6 en deuteranopia; el piso es 6 a 8). Los colores los definió el equipo y se quedan: lo que cambia es que cada consecuencia lleva además su forma, así el estado nunca depende solo del color.

**Aceptación:**
- [x] Cada consecuencia tiene su ícono (actúa ✓, desconfía ?, se va callado −, reclama megáfono, ni lo vio ojo tachado, siguió de largo flecha), del color de su estado
- [x] Lo usan la carta, el expediente, el tablero y el reporte

**Verificación:** `node scripts/validate_palette.js` de la guía de visualización sobre el panel oscuro y sobre papel blanco; capturas (03/10/2026).

**Depende de:** W7 · **Archivos:** `web/src/components/voces/icono-de-consecuencia.tsx`, `web/src/components/voces/carta.tsx`, `web/src/components/voces/expediente.tsx` · **Tamaño:** XS

### - [x] Tarea W9: Lógica del tablero

`tablero.ts`: quiénes cayeron en cada categoría, «Julián reclama» en una frase, los párrafos de la síntesis, la primera frase del relato, la fecha legible sin pasar por la zona horaria del navegador y el nombre del PDF.

**Aceptación:**
- [x] En el mock: Compra = Luz Marina y Sandra; Fricción = Julián, Dora y Paula; Sin atención = Yeison
- [x] Quien no se pudo simular no cuenta en ninguna categoría

**Verificación:** `npm test` (28 pruebas, 11 nuevas, 03/10/2026).

**Depende de:** W8 · **Archivos:** `web/src/lib/previa/tablero.ts`, `web/src/lib/previa/tablero.test.ts` · **Tamaño:** XS

### - [x] Tarea W10: El tablero ejecutivo y el reporte en PDF

El dock muestra el balance en personas («2 de 6 Compra · 3 de 6 Fricción · 1 de 6 Sin atención»), nunca en porcentajes, con quién y qué hizo debajo de cada número (cada nombre abre su expediente), y la síntesis del estratega en sus párrafos. Crece con la síntesis hasta un tope, porque es lo que más lee un director. **Exportar reporte** imprime un documento claro, hecho para papel, que se guarda como PDF sin dependencias.

**Aceptación:**
- [x] Sin síntesis, lo dice y explica que las reacciones siguen en las cartas; si alguien no se pudo simular, el tablero lo avisa
- [x] Exportar solo funciona con una corrida lista; en modo real sin corrida queda deshabilitado
- [x] El reporte avisa cuando son datos de ejemplo, cierra con «simula, no predice» y no deja hojas casi vacías ni preguntas sin el nombre de quién las respondió
- [x] En papel, los colores de estado pasan a tonos más oscuros (3:1 o más sobre blanco) y los márgenes salen blancos

**Verificación:** capturas a 1440, 1920 y 390 px; PDF generado por Chromium con la hoja de impresión (5 hojas A4) y revisado hoja por hoja; título del PDF durante la impresión; clic en un nombre del tablero abre su expediente; cero errores de consola (03/10/2026).

**Depende de:** W9 · **Archivos:** `web/src/components/tablero/tablero-ejecutivo.tsx`, `web/src/components/tablero/reporte.tsx`, `web/src/components/cockpit/panel.tsx`, `web/src/components/cockpit/cockpit.tsx`, `web/src/app/globals.css` · **Tamaño:** M

### - [x] Tarea W11: Lo que encontró la revisión del tablero

Revisión del Paso 4 con cinco lentes independientes (correctitud, impresión, accesibilidad, SPEC y textos, visual) y un verificador por hallazgo que intentó refutarlo: 27 hallazgos, 25 confirmados con evidencia y 2 descartados. Se arreglaron todos los confirmados.

**Aceptación:**
- [x] El balance y la síntesis no se salen del tablero aunque las seis personas caigan en una categoría o tengan nombres compuestos: cada columna tiene su scroll y se desvanece mientras haya más
- [x] La síntesis va un párrafo por columna (antes, columnas CSS dentro de un scroll partían el texto y se leía en desorden); con más ancho, la del ejemplo cabe entera a 1440 px
- [x] En pantallas bajas, la página se desplaza en vez de aplastar Las voces vivas; entre 1024 y 1279 px los indicadores se apilan
- [x] El PDF sale en el papel de cada quien (antes forzaba A4 y en carta encogía al 94 %), sin títulos solos al pie de la hoja, con las ocho preguntas enteras y con el nombre de quién las respondió, y sin los motivos técnicos del motor
- [x] Textos: «Paula se va sin decir nada» (la etiqueta «se va callado» no concuerda en una frase con nombre de mujer), un aviso honesto si no se pudo simular a nadie (y Exportar deshabilitado), el motivo de «sin síntesis» aparte de la frase, «Ejemplo» en el pie y en el nombre del PDF de los datos de demostración, y la ayuda de «Guardar como PDF» en Exportar
- [x] Detalles: el esqueleto de carga ya no tapa el tablero, la página no salta al llegar el resultado, el botón y el título bajan juntos en móvil, el ícono queda en la primera línea de un nombre largo, y los nombres del tablero dicen al lector de pantalla que abren el expediente

**Verificación:** los mismos casos de los revisores con Playwright (las seis en Fricción con nombres largos a 1024, 1280 y 1440 px; síntesis larga; nadie simulado; sin síntesis; carga lenta; 390 px) y PDFs en carta y A4 revisados hoja por hoja; `npm test` (29 pruebas) y las 350 de Python (03/10/2026).

**Depende de:** W10 · **Archivos:** `web/src/lib/use-hay-mas-abajo.ts`, `web/src/components/voces/voces-vivas.tsx`, `web/src/components/tablero/tablero-ejecutivo.tsx`, `web/src/components/cockpit/cockpit.tsx`, `web/src/components/cockpit/panel.tsx`; y en un segundo commit `web/src/components/tablero/reporte.tsx`, `web/src/app/globals.css`, `web/src/lib/previa/tablero.ts`, `web/src/lib/previa/tablero.test.ts` · **Tamaño:** S


### - [x] Tarea W12: Sistema de diseño neo-brutalista

el equipo pidió dejar el estudio oscuro por un editorial técnico: papel eggshell `#F4F1EA`, estructuras negras `#111111`, bordes de 2px, sombras duras y acentos neón (verde, ámbar señal, coral). Una sola familia, Geist Sans, con titulares en negrita y mayúsculas; sale Instrument Serif.

**Aceptación:**
- [x] Los colores, las sombras duras y el rótulo viven como tokens y utilidades en `globals.css`; `Boton` y `Bloque` son las piezas base
- [x] Los neones (1.2–2.7:1 sobre el papel) solo van como relleno dentro de un borde negro o sobre negro; texto e íconos de color usan las versiones `-tinta` (4.8:1 o más)
- [x] El anillo de foco se ve sobre papel y sobre los bloques negros; el reporte en PDF queda sin la tipografía editorial

**Verificación:** contraste medido de cada par de tokens; capturas a 390 y 1440 px; `npm run build` y lint (04/10/2026).

**Depende de:** W11 · **Archivos:** `web/src/app/globals.css`, `web/src/app/layout.tsx`, `web/src/components/sistema/boton.tsx`, `web/src/components/sistema/bloque.tsx`, `web/src/components/tablero/reporte.tsx` · **Tamaño:** S

### - [x] Tarea W13: El Agente Estratega en el motor

Antes de simular, el estratega lee la pieza con el modelo principal y propone a quiénes ponerla: la ciudad, el público (el texto exacto que recibe `generar_grupo`) y el reparto de las personas por zonas reales. Es una propuesta: la agencia edita el público antes de lanzar. El puente la atiende con `"accion": "proponer_panel"`.

**Aceptación:**
- [x] Las zonas suman exactamente el tamaño del panel; respeta las pistas de marca y ciudad de la agencia; exige la clave `marca` (null si la pieza no nombra ninguna); sin jerga en el público, los perfiles ni las razones
- [x] No inventa historia con la marca (si ya le compran o tienen una queja): si cambia la lectura, va en las dudas
- [x] Una corrección si la propuesta no sirve; después, error claro con código `modelo`
- [x] El puente devuelve JSON con su código también ante UTF-8 inválido o JSON muy anidado; la propuesta de ejemplo pasa los mismos validadores

**Verificación:** 420 pruebas de Python con `ModeloFalso`; revisión del motor con 6 hallazgos, todos corregidos (clave `marca` ausente, pistas no exigidas, historia inventada en las razones, pruebas laxas del mock, docstring del costo, entradas que no devolvían JSON) (04/10/2026).

**Depende de:** W3 · **Archivos:** `previa/estratega.py`, `prompts/estratega.md`, `tests/test_estratega.py`; y en un segundo commit `previa/puente.py`, `tests/test_puente.py`, `web/src/app/api/estratega/route.ts`, `web/src/mocks/propuesta-medellin.json` · **Tamaño:** M

### - [x] Tarea W14: Lógica del brief y contrato del estratega en la web

Lo que decide el Stage 1 sin interfaz: qué falta para analizar y para lanzar, cuándo vence la propuesta, qué viaja al motor y los sellos del dossier. El lanzador del motor sirve a sus dos acciones.

**Aceptación:**
- [x] La propuesta vence si cambia el copy o el canal; el público editado o, si no, el de la propuesta, es el que viaja a la simulación
- [x] Con arte cargado, el brief exige describirlo: el motor lee palabras, no píxeles
- [x] Arte de PNG, JPG, WEBP o GIF de hasta 10 MB; lo demás se rechaza con un mensaje claro
- [x] `/api/estratega` revisa la petición igual que `/api/simular`

**Verificación:** `npm test` (46 pruebas) y `tsc` (04/10/2026).

**Depende de:** W13 · **Archivos:** `web/src/lib/previa/briefing.ts`, `web/src/lib/previa/briefing.test.ts`, `web/src/lib/previa/sellos.ts`, `web/src/lib/previa/sellos.test.ts`, `web/src/lib/previa/tipos.ts`; y en un segundo commit `web/src/lib/previa/motor.ts`, `web/src/lib/previa/peticion.ts` · **Tamaño:** S

### - [x] Tarea W15: Stage 1 (Briefing Deck) y el flujo en tres etapas

La pantalla única pasa a tres etapas con «Step N of 3». El Stage 1 tiene el arte (arrastrar o elegir, con vista previa), las píldoras de canal, el copy, la marca y el Agente Estratega; **Deploy focus group simulation** lanza y pasa al Stage 2. Los Stages 2 y 3 quedan provisionales hasta su propio paso. Sale el cockpit de tres columnas.

**Aceptación:**
- [x] La barra fija al pie dice exactamente qué falta antes de lanzar, o el costo estimado en modo real; si la corrida falla, vuelve al brief con el error
- [x] El estratega corre con un botón (en modo real cuesta) y muestra mercado, marca, reparto por zonas, razones, dudas y el público editable
- [x] En modo demo un aviso dice que cualquier brief devuelve el ejemplo
- [x] Al cambiar de etapa el foco va al título; Edit brief conserva el brief y el arte; móvil sin scroll horizontal

**Verificación:** recorrido en Chromium en modo mock (imagen inválida, arrastrar y soltar, descripción obligatoria, propuesta vencida, foco, flechas en los canales, 390 px) y de punta a punta en modo real con un modelo falso (el público editado llega a `generar_grupo`); sin llave, el error del estratega se ve en la interfaz; cada commit compila solo (04/10/2026).

**Depende de:** W12, W14 · **Archivos:** `web/src/components/estudio/agente-estratega.tsx`, `barra-de-etapas.tsx`, `selector-de-canal.tsx`, `zona-de-carga.tsx`; luego `estudio.tsx`, `etapa-briefing.tsx`, `etapa-dossier.tsx`, `etapa-en-vivo.tsx`, `web/src/app/page.tsx`; y el retiro del cockpit en un tercer commit · **Tamaño:** M

### - [x] Tarea W16: Lo que encontró la revisión del Stage 1

Revisión del sistema de diseño y el Stage 1 con cinco lentes independientes (correctitud, accesibilidad, diseño, textos y motor), cada una con un verificador que intentó refutar sus hallazgos reproduciéndolos: 58 hallazgos, 45 confirmados (2 altos, 11 medios, 32 bajos; los dos altos eran el mismo, visto por dos lentes) y 13 descartados. Se arreglaron todos los confirmados.

**Aceptación:**
- [x] La barra fija de Deploy no tapa el control que tiene el foco a ningún ancho (WCAG 2.4.11): reserva su alto real con `scroll-padding-bottom`, va de borde a borde, se suelta en ventanas bajas (zoom de 200 % o más) y el error de una corrida va en el flujo, bajo el título
- [x] Deploy espera a que el estratega termine; una respuesta vieja no pisa un brief nuevo ni el público que se está escribiendo
- [x] El estratega conserva el foco mientras analiza, anuncia la fase en una frase, no baja el contraste por debajo de AA, dice cuánto cobra y muestra el costo de cada propuesta en modo real; si la agencia escribe otra marca o edita el público, dice qué se va a simular
- [x] Las fallas se cuentan en inglés según su código, con el texto del motor plegado; una variable vacía del `.env` y una llave, saldo o modelo rechazados por el proveedor son `configuracion` (sin tres reintentos inútiles); pasar del límite de tiempo es `modelo`, porque ya hubo gasto; el estratega tiene su propio límite de 3 minutos
- [x] La propuesta del estratega tiene que nombrar cada zona en el público (es lo único que recibe `generar_grupo`), no repite zonas, no acepta «Sin marca» o «N/A» como marca, compara las pistas por palabras enteras y revisa la jerga también en la ciudad, las zonas y las dudas
- [x] La simulación devuelve `costo_grupo`, lo que costó armar el grupo nuevo
- [x] Zona de carga: el foco sigue al arte, soltar sobre la vista previa lo reemplaza, quitar el arte borra su descripción, el arrastre no parpadea; Brand se llama Brand; textos en inglés sin `lang="es"`; una sola familia tipográfica también en `<code>`; los tiempos ya no prometen 1 a 2 minutos

**Verificación:** un script de Playwright con los escenarios de los revisores (Tab completo con y sin propuesta a 1920, 1440, 1280, 768, 390 y 375 px sin ningún foco tapado; estratega demorado; carga, cambio y retiro del arte; falla de configuración y de red; 640x360; 320 px sin scroll horizontal), todo en verde y sin errores de consola; capturas revisadas a 1440, 390 y 320 px; 432 pruebas de Python y 49 de la web (04/10/2026).

**Depende de:** W15 · **Archivos:** en siete commits de máximo 5 archivos: el estratega (`previa/estratega.py`, `tests/test_estratega.py`, `prompts/estratega.md`); el motor (`previa/modelo.py`, `previa/puente.py`, `tests/test_modelo.py`, `tests/test_puente.py`, el mock de la simulación); el contrato (`motor.ts`, `tipos.ts`, la ruta del estratega); las fallas (`fallas.ts` y su prueba, `briefing.ts` y su prueba); el sistema (`boton.tsx`, `globals.css`, `barra-de-etapas.tsx`, `zona-de-carga.tsx`); el Stage 1 (`estudio.tsx`, `agente-estratega.tsx`, `etapa-briefing.tsx`, `etapa-en-vivo.tsx`, `aviso-de-falla.tsx`); y la documentación · **Tamaño:** M

### - [ ] Tarea W17: Una corrida real medida, para diseñar el Stage 2

el equipo pidió, antes del Stage 2, una corrida real completa (estratega, grupo y síntesis) con un caso del banco de la Tarea 12: la duración medida, el costo real y la respuesta cruda del estratega. `medir_corrida.py` la hace igual que la web (estratega con la marca como pista; simulación con el público propuesto, que arma un grupo nuevo) y anota cada llamada al modelo.

**Aceptación:**
- [x] El medidor anota por llamada la fase, la persona, los tiempos, los tokens, el costo que informa el proveedor, el texto crudo, los reintentos de red y las correcciones; por persona, cuándo llega desde que empieza la fase
- [x] Si la corrida se corta (Ctrl+C, SIGTERM) lo ya pagado queda medido: cada llamada va a un `.jsonl` apenas termina y la medición parcial se guarda marcada como interrumpida
- [x] Una corrida incompleta (alguien sin reacción, sin síntesis, llamadas sin costo informado) no sale como buena: lo dice el resumen y sale con 1; avisa si la web habría cortado un tramo (3 y 5 minutos)
- [ ] **La corrida real.** Bloqueada en esta sesión: no hay `API_KEY` y el proxy del entorno rechaza `openrouter.ai` (403). En una sesión con la llave como variable de entorno y `openrouter.ai` en los dominios permitidos: `cp .env.example .env` (la variable de entorno manda sobre el `.env` vacío) y `python medir_corrida.py --caso frisby`, en segundo plano

**Verificación:** 24 pruebas con un proveedor falso (también con el SDK real y un transporte falso para los reintentos HTTP); de punta a punta en seco, y con SIGTERM real durante la pre-lectura y durante las personas, que quedaron medidas. Revisión adversarial con tres lentes (fidelidad con la web, exactitud de la medición, uso): 26 hallazgos, 20 confirmados y arreglados (05/10/2026).

**Depende de:** W16 · **Archivos:** `medir_corrida.py`, `tests/test_medir_corrida.py`, `.gitignore`, `README.md`, `tasks/todo.md` · **Tamaño:** S
