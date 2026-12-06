import { correrReputacion, modoDelMotor } from "@/lib/previa/motor";
import { leerPeticionReputacion } from "@/lib/previa/peticion";
import type { CodigoDeError, ExpedienteMarca, RespuestaReputacion } from "@/lib/previa/tipos";
import mockPropuesta from "@/mocks/propuesta-medellin.json";

export const maxDuration = 180;

const ESTADO_HTTP: Record<CodigoDeError, number> = {
  entrada: 400,
  configuracion: 500,
  modelo: 502,
  interno: 500,
};

function responder(respuesta: RespuestaReputacion): Response {
  return Response.json(respuesta, { status: respuesta.ok ? 200 : ESTADO_HTTP[respuesta.codigo] });
}

export async function POST(request: Request): Promise<Response> {
  let cuerpo: unknown;
  try {
    cuerpo = await request.json();
  } catch {
    return responder({ ok: false, error: "La petición no es JSON válido.", codigo: "entrada" });
  }
  const leida = leerPeticionReputacion(cuerpo);
  if ("error" in leida) {
    return responder({ ok: false, error: leida.error, codigo: "entrada" });
  }
  if (modoDelMotor() === "mock") {
    const expedienteMock = mockPropuesta.propuesta.reputacion as ExpedienteMarca;
    return responder({
      ok: true,
      expediente: {
        ...expedienteMock,
        marca: leida.peticion.marca,
      },
      modo: "mock",
    });
  }
  const respuesta = await correrReputacion(leida.peticion);
  return responder(respuesta.ok ? { ...respuesta, modo: "real" } : respuesta);
}
