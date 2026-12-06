import { spawn } from "node:child_process";
import path from "node:path";
import type {
  ErrorDelMotor,
  ModoDelMotor,
  PeticionEstratega,
  PeticionReputacion,
  PeticionSimular,
  RespuestaDeReputacion,
  RespuestaDelEstratega,
  RespuestaDelMotor,
} from "./tipos";

/** Una corrida medida va de 47 a 131 s (tasks/todo.md, Tarea 12); armar un grupo nuevo le suma. */
export const LIMITE_EN_MS = 5 * 60 * 1000;
/** El estratega son de una a cuatro llamadas cortas: si pasa de esto, el proveedor está colgado. */
export const LIMITE_DEL_ESTRATEGA_EN_MS = 3 * 60 * 1000;

/** Hasta cuándo esperar al motor y qué decir si no llega. */
interface Limite {
  ms: number;
  agotado: string;
}

/** Por defecto, mock: mientras se diseña la interfaz no se gasta saldo. */
export function modoDelMotor(): ModoDelMotor {
  return process.env.PREVIA_MODO === "real" ? "real" : "mock";
}

function raizDelRepositorio(): string {
  return process.env.PREVIA_RAIZ || path.resolve(process.cwd(), "..");
}

function comandoDePython(): string {
  return process.env.PREVIA_PYTHON || (process.platform === "win32" ? "python" : "python3");
}

function fallaInterna(error: string): ErrorDelMotor {
  return { ok: false, error, codigo: "interno" };
}

function esRespuesta<T>(datos: unknown): datos is T | ErrorDelMotor {
  return typeof datos === "object" && datos !== null && typeof (datos as { ok?: unknown }).ok === "boolean";
}

/** Corre una simulación completa: la pieza frente al grupo y la síntesis. */
export function correrMotor(peticion: PeticionSimular): Promise<RespuestaDelMotor | ErrorDelMotor> {
  return correrPuente<RespuestaDelMotor>(peticion, {
    ms: LIMITE_EN_MS,
    agotado: `El motor pasó de ${LIMITE_EN_MS / 60000} minutos y se detuvo; la corrida no quedó guardada.`,
  });
}

/** Le pide al Agente Estratega la propuesta de panel (una llamada al modelo, hasta cuatro si corrige). */
export function correrEstratega(peticion: PeticionEstratega): Promise<RespuestaDelEstratega | ErrorDelMotor> {
  return correrPuente<RespuestaDelEstratega>(
    { accion: "proponer_panel", ...peticion },
    {
      ms: LIMITE_DEL_ESTRATEGA_EN_MS,
      agotado: `El estratega pasó de ${LIMITE_DEL_ESTRATEGA_EN_MS / 60000} minutos sin responder y se detuvo; no se simuló a nadie.`,
    },
  );
}

/** Consulta la reputación de la marca y su memoria viva en redes sociales. */
export function correrReputacion(peticion: PeticionReputacion): Promise<RespuestaDeReputacion | ErrorDelMotor> {
  return correrPuente<RespuestaDeReputacion>(
    { accion: "obtener_reputacion", ...peticion },
    {
      ms: LIMITE_DEL_ESTRATEGA_EN_MS,
      agotado: `La consulta de reputación pasó de ${LIMITE_DEL_ESTRATEGA_EN_MS / 60000} minutos sin responder.`,
    },
  );
}

/**
 * Corre `python -m previa.puente` desde la raíz del repositorio con la petición por stdin.
 *
 * El motor imprime un solo JSON por stdout y sus avisos de avance por stderr, que aquí van
 * al log del servidor. Nunca lanza: cualquier falla vuelve como `ErrorDelMotor`. Si el
 * cliente cierra la página, la corrida sigue hasta el final, porque lo que ya se pagó se
 * guarda en simulaciones/ solo al terminar. Si pasa del límite, se detiene y vuelve como falla
 * del modelo: para entonces ya hubo llamadas, y se pagan aunque no lleguen.
 */
function correrPuente<T>(entrada: object, limite: Limite): Promise<T | ErrorDelMotor> {
  return new Promise((resolver) => {
    const python = comandoDePython();
    // Sin el comentario, Turbopack ve un cwd dinámico y mete el proyecto entero en el despliegue;
    // el motor corre desde la raíz del repositorio y no necesita nada del bundle.
    const proceso = spawn(/*turbopackIgnore: true*/ python, ["-m", "previa.puente"], {
      cwd: raizDelRepositorio(),
      env: { ...process.env, PYTHONIOENCODING: "utf-8", PYTHONUTF8: "1" },
    });
    let salida = "";
    let avisos = "";
    let seAgotoElTiempo = false;
    const reloj = setTimeout(() => {
      seAgotoElTiempo = true;
      proceso.kill();
    }, limite.ms);

    proceso.stdout.setEncoding("utf8");
    proceso.stderr.setEncoding("utf8");
    proceso.stdout.on("data", (trozo: string) => {
      salida += trozo;
    });
    proceso.stderr.on("data", (trozo: string) => {
      avisos += trozo;
      for (const linea of trozo.split("\n")) {
        if (linea.trim()) console.info(`[previa] ${linea}`);
      }
    });
    // Si Python muere antes de leer la petición, escribirle da EPIPE; ese caso lo cuenta "close".
    proceso.stdin.on("error", () => {});

    proceso.on("error", (error) => {
      clearTimeout(reloj);
      resolver(fallaInterna(`No pude arrancar Python con «${python}» (${error.message}). Revisa PREVIA_PYTHON.`));
    });
    proceso.on("close", (codigo) => {
      clearTimeout(reloj);
      if (seAgotoElTiempo) {
        resolver({ ok: false, error: limite.agotado, codigo: "modelo" });
        return;
      }
      try {
        const datos: unknown = JSON.parse(salida);
        if (esRespuesta<T>(datos)) {
          resolver(datos);
          return;
        }
      } catch {
        // Sin JSON en stdout: Python se cayó antes de responder (falta un paquete, otra versión...).
      }
      const ultimas = avisos.trim().split("\n").slice(-3).join(" ");
      resolver(fallaInterna(`El motor terminó sin respuesta (código ${codigo}). ${ultimas}`.trim()));
    });

    proceso.stdin.end(JSON.stringify(entrada));
  });
}
