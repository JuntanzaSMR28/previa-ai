import { correrMotor, modoDelMotor } from "@/lib/previa/motor";
import { leerPeticion } from "@/lib/previa/peticion";
import type { CodigoDeError, RespuestaDelMotor, RespuestaSimular } from "@/lib/previa/tipos";
import mock from "@/mocks/simulacion-medellin.json";

// Lo que tarda una corrida real; ver LIMITE_EN_MS en lib/previa/motor.ts.
export const maxDuration = 300;

const ESTADO_HTTP: Record<CodigoDeError, number> = {
  entrada: 400,
  configuracion: 500,
  modelo: 502,
  interno: 500,
};

function responder(respuesta: RespuestaSimular): Response {
  return Response.json(respuesta, { status: respuesta.ok ? 200 : ESTADO_HTTP[respuesta.codigo] });
}

/**
 * Corre una simulación: la pieza frente a seis personas, cada una por su cuenta, y la síntesis.
 *
 * En modo mock devuelve siempre la misma corrida de ejemplo (src/mocks), sea cual sea la pieza,
 * pero revisa la petición igual que el modo real para que los errores se vean desde ya.
 */
export async function POST(request: Request): Promise<Response> {
  let cuerpo: unknown;
  try {
    cuerpo = await request.json();
  } catch {
    return responder({ ok: false, error: "La petición no es JSON válido.", codigo: "entrada" });
  }
  const leida = leerPeticion(cuerpo);
  if ("error" in leida) {
    return responder({ ok: false, error: leida.error, codigo: "entrada" });
  }
  if (modoDelMotor() === "mock") {
    // tests/test_puente.py (TestMock) comprueba que el mock pasa los mismos validadores que una corrida real.
    const respuestaMock = mock as RespuestaDelMotor;
    const marcaUsuario = "marca" in leida.peticion ? leida.peticion.marca?.trim() : undefined;
    const copyUsuario = leida.peticion.pieza?.trim();
    const canalUsuario = leida.peticion.canal;
    const formatoUsuario = leida.peticion.formato;
    const esPautaUsuario = leida.peticion.es_pauta;
    const esCopiaEjemplo = copyUsuario?.toLowerCase().includes("brasa aburrá");
    const marcaFinal = marcaUsuario || (esCopiaEjemplo ? respuestaMock.simulacion.marca : null);

    return responder({
      ...respuestaMock,
      grupo: {
        ...respuestaMock.grupo,
        marca: marcaFinal,
      },
      simulacion: {
        ...respuestaMock.simulacion,
        marca: marcaFinal,
        pieza: {
          ...respuestaMock.simulacion.pieza,
          texto: copyUsuario || respuestaMock.simulacion.pieza.texto,
          canal: canalUsuario || respuestaMock.simulacion.pieza.canal,
          ...(formatoUsuario !== undefined ? { formato: formatoUsuario } : {}),
          ...(esPautaUsuario !== undefined ? { es_pauta: esPautaUsuario } : {}),
        },
      },
      modo: "mock",
    });
  }
  const respuesta = await correrMotor(leida.peticion);
  return responder(respuesta.ok ? { ...respuesta, modo: "real" } : respuesta);
}
