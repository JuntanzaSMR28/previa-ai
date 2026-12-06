import { readFile } from "node:fs/promises";
import path from "node:path";
import { modoDelMotor } from "@/lib/previa/motor";

export const maxDuration = 120;

const TIPOS_IMAGEN = new Set(["image/png", "image/jpeg", "image/webp", "image/gif"]);
const TIPOS_VIDEO = new Set(["video/mp4", "video/webm", "video/quicktime"]);
const MAX_IMAGEN_BYTES = 10 * 1024 * 1024;
const MAX_VIDEO_BYTES = 25 * 1024 * 1024;

interface ConfigProveedor {
  apiKey: string;
  baseUrl: string;
  modeloMultimodal: string;
}

/** Lee API_KEY y PROVEEDOR_URL del .env en la raíz del repositorio (o de process.env). */
async function leerConfigProveedor(): Promise<ConfigProveedor | null> {
  const mapa: Record<string, string> = {};
  const raiz = process.env.PREVIA_RAIZ || path.resolve(process.cwd(), "..");
  try {
    const crudo = await readFile(path.join(raiz, ".env"), "utf8");
    for (const linea of crudo.split(/\r?\n/)) {
      const limpia = linea.trim();
      if (!limpia || limpia.startsWith("#")) continue;
      const idx = limpia.indexOf("=");
      if (idx === -1) continue;
      const clave = limpia.slice(0, idx).trim();
      const valor = limpia.slice(idx + 1).trim().replace(/^["']|["']$/g, "");
      mapa[clave] = valor;
    }
  } catch {
    // Si no hay .env en raíz, intentamos con process.env
  }

  const apiKey = (mapa.API_KEY || process.env.API_KEY || "").trim();
  const baseUrl = (mapa.PROVEEDOR_URL || process.env.PROVEEDOR_URL || "https://openrouter.ai/api/v1").trim().replace(/\/$/, "");
  const modeloMultimodal = (mapa.MODEL_MULTIMODAL || process.env.MODEL_MULTIMODAL || "google/gemini-3.8-flash").trim();
  if (!apiKey) return null;
  return { apiKey, baseUrl, modeloMultimodal };
}

function limpiarJson(texto: string): Record<string, unknown> | null {
  let limpio = texto.trim();
  if (limpio.startsWith("```")) {
    limpio = limpio.replace(/^```(?:json)?\s*/i, "").replace(/```\s*$/, "").trim();
  }
  try {
    const parsed = JSON.parse(limpio);
    return typeof parsed === "object" && parsed !== null ? (parsed as Record<string, unknown>) : null;
  } catch {
    return null;
  }
}

export async function POST(request: Request): Promise<Response> {
  let formData: FormData;
  try {
    formData = await request.formData();
  } catch {
    return Response.json({ ok: false, error: "Envía el archivo como multipart/form-data." }, { status: 400 });
  }

  const archivo = formData.get("archivo");
  if (!(archivo instanceof File)) {
    return Response.json({ ok: false, error: "Falta el archivo de imagen o video." }, { status: 400 });
  }

  const esImagen = TIPOS_IMAGEN.has(archivo.type);
  const esVideo = TIPOS_VIDEO.has(archivo.type);
  if (!esImagen && !esVideo) {
    return Response.json(
      { ok: false, error: "Formato no soportado. Usa PNG, JPG, WEBP, GIF, MP4, WEBM o MOV." },
      { status: 400 },
    );
  }

  const limite = esVideo ? MAX_VIDEO_BYTES : MAX_IMAGEN_BYTES;
  if (archivo.size > limite) {
    const mb = Math.round(limite / (1024 * 1024));
    return Response.json(
      { ok: false, error: `El archivo supera el límite de ${mb} MB para ${esVideo ? "video" : "imagen"}.` },
      { status: 400 },
    );
  }

  if (modoDelMotor() === "mock") {
    return Response.json({
      ok: true,
      copy_sugerido: "Copy de ejemplo extraído automáticamente de la pieza multimedia.",
      descripcion_visual: "Descripción visual de demostración generada sin consumir créditos de API.",
      marca_detectada: null,
      emisor_sugerido: null,
      modo: "mock",
    });
  }

  const config = await leerConfigProveedor();
  if (!config) {
    return Response.json(
      { ok: false, error: "Falta API_KEY en el archivo .env de la raíz del repositorio." },
      { status: 500 },
    );
  }

  const bytes = Buffer.from(await archivo.arrayBuffer());
  const dataUrl = `data:${archivo.type};base64,${bytes.toString("base64")}`;

  const prompt =
    "Eres un analista creativo de campañas de marketing en español latinoamericano. " +
    `Analiza esta pieza publicitaria (${esVideo ? "video con audio y texto en pantalla" : "imagen publicitaria"}) y devuelve SOLO un JSON válido sin texto adicional:\n` +
    "{\n" +
    '  "copy_sugerido": "Transcripción fiel de lo hablado en el video (si aplica) + textos clave en pantalla o copy visible, redactado listo para evaluar como pieza publicitaria",\n' +
    '  "descripcion_visual": "Descripción concreta en 2 a 4 frases de qué se ve, estética, colores, ritmo, personas o producto mostrado, para que un panel que no ve imágenes pueda imaginarlo con precisión",\n' +
    '  "marca_detectada": "Nombre de la marca visible o mencionada, o null si no aparece",\n' +
    '  "emisor_sugerido": "Quién parece publicar o hablar en la pieza (ej. cuenta oficial, creador, negocio local), o null"\n' +
    "}";

  const bloqueMedia = esVideo
    ? { type: "video_url", video_url: { url: dataUrl } }
    : { type: "image_url", image_url: { url: dataUrl } };

  try {
    const respuesta = await fetch(`${config.baseUrl}/chat/completions`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${config.apiKey}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        model: config.modeloMultimodal,
        max_tokens: 2048,
        messages: [
          {
            role: "user",
            content: [{ type: "text", text: prompt }, bloqueMedia],
          },
        ],
      }),
    });

    const cuerpo = (await respuesta.json()) as {
      choices?: { message?: { content?: string } }[];
      error?: { message?: string };
    };

    if (!respuesta.ok) {
      return Response.json(
        {
          ok: false,
          error: `El proveedor rechazó el análisis multimodal (${respuesta.status}): ${cuerpo.error?.message || "revisa tu API_KEY o saldo."}`,
        },
        { status: respuesta.status === 401 || respuesta.status === 402 ? 500 : 502 },
      );
    }

    const texto = cuerpo.choices?.[0]?.message?.content || "";
    const datos = limpiarJson(texto);
    if (!datos) {
      return Response.json(
        { ok: false, error: "El modelo multimodal no devolvió un JSON legible." },
        { status: 502 },
      );
    }

    return Response.json({
      ok: true,
      copy_sugerido: typeof datos.copy_sugerido === "string" ? datos.copy_sugerido.trim() : "",
      descripcion_visual: typeof datos.descripcion_visual === "string" ? datos.descripcion_visual.trim() : "",
      marca_detectada: typeof datos.marca_detectada === "string" ? datos.marca_detectada.trim() || null : null,
      emisor_sugerido: typeof datos.emisor_sugerido === "string" ? datos.emisor_sugerido.trim() || null : null,
      modo: "real",
    });
  } catch (error) {
    return Response.json(
      { ok: false, error: `No se pudo conectar para analizar el archivo: ${error instanceof Error ? error.message : String(error)}` },
      { status: 502 },
    );
  }
}
