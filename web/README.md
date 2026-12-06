# Previa.ai — Web

> Focus Group Studio: la herramienta donde la agencia pone una pieza frente a un panel simulado de la ciudad, en tres etapas.

Next.js (App Router) + Tailwind CSS + Lucide. El motor de simulación es el de la raíz del repositorio (`previa/`); esta carpeta solo es la interfaz.

**Estado:** sistema de diseño neo-brutalista y flujo en tres etapas. El **Stage 1 (Briefing Deck)** está completo: arte, canal, copy, marca y el Agente Estratega que propone el panel. El Stage 2 (simulador del canal) y el Stage 3 (dossier) funcionan en una versión provisional mientras llega su diseño completo. El avance va en [../tasks/todo.md](../tasks/todo.md) (fase 6).

## Instalar

```bash
cd web
npm install
cp .env.example .env.local
```

## Usar

```bash
npm run dev
```

Abre http://localhost:3000.

### Las tres etapas

1. **Briefing:** se carga el arte (arrastrar o elegir; PNG, JPG, WEBP o GIF de hasta 10 MB), se elige el canal, se pega el copy y, si el copy no la nombra, la marca. El **Agente Estratega** lee el copy y propone el panel: la ciudad, el reparto de las seis personas por zonas y el público que recibe el motor, que se puede editar. **Deploy** lanza la simulación; la barra al pie dice exactamente qué falta antes de poder hacerlo.
2. **Live impact:** mientras corre el motor (provisional: el tiempo transcurrido y la pieza tal como se lanzó).
3. **Dossier:** el balance en personas, la síntesis y la cita de cada persona con su sello (provisional), y el PDF.

**El motor no ve imágenes.** Las personas leen palabras: con un arte cargado, el brief exige describirlo, y esa descripción es lo único de la imagen que entra a la simulación. El arte se queda en el navegador y sirve para mostrar la pieza.

La interfaz habla inglés de agencia; lo que escribe el motor (personas, citas, síntesis, propuesta) sigue en español y va marcado con `lang="es"`.

### Sistema de diseño

Papel eggshell (`#F4F1EA`), estructuras negras, bordes de 2px y sombras duras; una sola familia, Geist Sans, con titulares en negrita y mayúsculas. Los neones (verde, ámbar, coral) casi no contrastan con el papel, así que van siempre como relleno dentro de un borde negro o sobre un bloque negro; para íconos y texto de color están las versiones `-tinta`. Todo está en `src/app/globals.css`; los componentes base, en `src/components/sistema/`.

### El reporte en PDF

**Export executive PDF dossier**, en el Stage 3, abre el diálogo de impresión del navegador: se elige «Guardar como PDF». Lo que se imprime no es la pantalla sino un documento claro hecho para papel (`src/components/tablero/reporte.tsx`, solo visible en `@media print`): la pieza, el balance en personas, la síntesis, lo que se sabe y lo que no de la pieza, y el expediente de cada voz con sus ocho preguntas. Ctrl+P da lo mismo. El nombre que el navegador propone para el archivo lleva la marca, el canal y el día (y «Ejemplo» si son los datos de demostración); en Chrome, el pie de cada hoja dice «Página X de Y». La hoja no tiene tamaño fijo: sale en el papel que elija cada quien, carta o A4.

### Mock o motor real

`PREVIA_MODO` en `.env.local` decide qué contestan `/api/estratega` y `/api/simular`:

- **`mock`** (por defecto): devuelve siempre la propuesta y la simulación de ejemplo (`src/mocks/propuesta-medellin.json` y `src/mocks/simulacion-medellin.json`), sin llamar al modelo ni gastar saldo; la interfaz lo avisa. Sirve para diseñar la interfaz. Revisa la petición igual que el modo real, así que los errores de entrada se ven desde ya.
- **`real`**: corre `python -m previa.puente` desde la raíz del repositorio. Necesita las dependencias de Python y el `.env` de la raíz con la llave (ver el README de la raíz). El estratega es una llamada al modelo principal (unos US$0,02; hasta cuatro si hay que corregir la propuesta) y se corta a los 3 minutos. Una simulación con grupo nuevo cuesta unos US$0,30 y tarda unos minutos: primero se arman las seis personas y después cada una lee la pieza; se corta a los 5 minutos.

### Las rutas

`POST /api/estratega` con `{ pieza, canal, visual?, marca?, ciudad? }` contesta `{ ok, propuesta, costo, modo }` (o el error con su código, igual que la simulación).

`POST /api/simular` con la pieza y un grupo guardado, o un público para armar uno nuevo:

```json
{ "pieza": "¡Hola, vecino! Esta semana...", "canal": "whatsapp", "visual": "Foto del pollo", "grupo": "real-ig-frisby" }
{ "pieza": "...", "canal": "instagram", "publico": "mamás de estrato 3 en Medellín", "marca": "Frisby" }
```

Contesta lo que devuelve el motor (la simulación, el grupo, `costo_grupo` con lo que costó armarlo, la síntesis y las etiquetas para mostrar los códigos) más `modo`. Los errores llegan como `{ "ok": false, "error", "codigo" }`, con estado 400 (`entrada`, antes de gastar), 500 (`configuracion`, sin gasto, o `interno`) o 502 (`modelo`, ya con gasto; también si el motor pasó de su límite de tiempo). El contrato completo está en `src/lib/previa/tipos.ts`.

La interfaz no muestra el texto del error tal cual: el motor escribe en español y para quien lo opera. `src/lib/previa/fallas.ts` da el mensaje en inglés según el código (de quién es la falla y si ya se cobró), y el texto del motor queda plegado como «Technical detail».

El mock no se escribe a mano a ciegas: `tests/test_puente.py` comprueba que pasa los mismos validadores del motor que una corrida real (relatos, reacciones, síntesis sin jerga y con citas textuales).

## Probar

```bash
npm test
npm run lint
npm run build
```

`npm test` corre con Vitest las pruebas de la lógica que pinta las cartas y el tablero (`src/**/*.test.ts`).

Si al **agregar** un paquete npm falla con `Cannot read properties of null (reading 'edgesOut')`, es un bug de npm 10 con las dependencias opcionales de Vitest: agrégalo con `--legacy-peer-deps`. `npm install` y `npm ci` normales, desde el lockfile, funcionan sin eso.

Las pruebas del puente y del mock son de Python: `python -m unittest discover -s tests -v` desde la raíz.
