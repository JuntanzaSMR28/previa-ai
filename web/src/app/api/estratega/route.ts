import { correrEstratega, modoDelMotor } from "@/lib/previa/motor";
import { leerPeticionEstratega } from "@/lib/previa/peticion";
import type { CodigoDeError, RespuestaDelEstratega, RespuestaEstratega } from "@/lib/previa/tipos";
import mock from "@/mocks/propuesta-medellin.json";

// De una a cuatro llamadas cortas: motor.ts lo corta a los 3 minutos y esto deja margen.
export const maxDuration = 300;

const ESTADO_HTTP: Record<CodigoDeError, number> = {
  entrada: 400,
  configuracion: 500,
  modelo: 502,
  interno: 500,
};

function responder(respuesta: RespuestaEstratega): Response {
  return Response.json(respuesta, { status: respuesta.ok ? 200 : ESTADO_HTTP[respuesta.codigo] });
}

/**
 * El Agente Estratega: lee el copy y propone el panel (ciudad, público y reparto por zonas).
 *
 * En modo mock devuelve siempre la propuesta de ejemplo (src/mocks), sea cual sea el copy, pero
 * revisa la petición igual que el modo real. En el real cuesta una llamada al modelo principal, y
 * hasta cuatro si hay que corregir la propuesta o el JSON.
 */
export async function POST(request: Request): Promise<Response> {
  let cuerpo: unknown;
  try {
    cuerpo = await request.json();
  } catch {
    return responder({ ok: false, error: "La petición no es JSON válido.", codigo: "entrada" });
  }
  const leida = leerPeticionEstratega(cuerpo);
  if ("error" in leida) {
    return responder({ ok: false, error: leida.error, codigo: "entrada" });
  }
  if (modoDelMotor() === "mock") {
    // Si el usuario especificó una marca, la adoptamos en la propuesta del mock para no forzar la marca de ejemplo.
    const respuestaMock = mock as RespuestaDelEstratega;
    const marcaUsuario = leida.peticion.marca?.trim();
    const ciudadUsuario = leida.peticion.ciudad?.trim();
    const esCopiaEjemplo = leida.peticion.pieza.toLowerCase().includes("brasa aburrá");
    const marcaFinal = marcaUsuario || (esCopiaEjemplo ? respuestaMock.propuesta.marca : null);

    return responder({
      ...respuestaMock,
      propuesta: {
        ...respuestaMock.propuesta,
        marca: marcaFinal,
        ...(ciudadUsuario && ciudadUsuario !== "auto" ? { ciudad: ciudadUsuario } : {}),
        ...(respuestaMock.propuesta.reputacion && {
          reputacion: {
            ...respuestaMock.propuesta.reputacion,
            marca: marcaFinal || "Marca en análisis",
          },
        }),
      },
      modo: "mock",
    });
  }
  const respuesta = await correrEstratega(leida.peticion);
  return responder(respuesta.ok ? { ...respuesta, modo: "real" } : respuesta);
}
