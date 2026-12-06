"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import {
  peticionDeSimulacion,
  peticionDelEstratega,
  problemaDeMedia,
  type Briefing,
} from "@/lib/previa/briefing";
import type { Falla } from "@/lib/previa/fallas";
import type {
  ErrorDelMotor,
  ModoDelMotor,
  PeticionSimular,
  RespuestaDeReputacion,
  RespuestaDelEstratega,
  RespuestaDelMotor,
} from "@/lib/previa/tipos";
import { armarVoces } from "@/lib/previa/voces";
import type { Estrategia } from "./agente-estratega";
import { BarraDeEtapas, type Etapa } from "./barra-de-etapas";
import { EtapaBriefing } from "./etapa-briefing";
import { EtapaDossier } from "./etapa-dossier";
import { EtapaEnVivo } from "./etapa-en-vivo";
import type { Imagen } from "./zona-de-carga";

type Corrida =
  | { fase: "inactiva" }
  | { fase: "corriendo"; desde: number }
  | { fase: "lista"; respuesta: RespuestaDelMotor & { modo: ModoDelMotor } }
  | { fase: "fallida"; falla: Falla };

// En modo mock la respuesta llega al instante: sin un mínimo, el Stage 2 parpadea y no se lee.
const MINIMO_EN_VIVO_MS = 1500;

const BRIEF_VACIO: Briefing = {
  copy: "",
  canal: "whatsapp",
  formato: "directo_outbound",
  esPauta: true,
  ciudadSemilla: "auto",
  enfoqueNse: "todos",
  tieneImagen: false,
  visual: "",
  marca: "",
  propuesta: null,
  reputacion: null,
  publico: "",
  zonasEditadas: null,
  propuestaPara: null,
};

type Fallida = { ok: false; falla: Falla };

async function pedir<T extends { ok: true }>(ruta: string, cuerpo: object): Promise<T | Fallida> {
  try {
    const respuesta = await fetch(ruta, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(cuerpo),
    });
    const datos = (await respuesta.json()) as T | ErrorDelMotor;
    if (datos.ok) return datos;
    return { ok: false, falla: { codigo: datos.codigo ?? "interno", detalle: datos.error ?? "" } };
  } catch {
    // Sin red, o una respuesta que no es JSON (el servidor se cayó a mitad de camino).
    return { ok: false, falla: { codigo: "red", detalle: "" } };
  }
}

type EstudioProps = {
  modo: ModoDelMotor;
};

/**
 * El flujo en tres etapas: STAGE 1 el brief, STAGE 2 mientras corre el motor, STAGE 3 el dossier.
 * Guarda el brief (también el arte, que solo vive en el navegador), la propuesta del estratega y
 * la corrida; al cambiar de etapa lleva el foco al título para que el lector de pantalla lo anuncie.
 */
export function Estudio({ modo }: EstudioProps) {
  const [etapa, setEtapa] = useState<Etapa>(1);
  const [brief, setBrief] = useState<Briefing>(BRIEF_VACIO);
  const [imagen, setImagen] = useState<Imagen | null>(null);
  const [errorDeImagen, setErrorDeImagen] = useState<string | null>(null);
  const [analizandoMedia, setAnalizandoMedia] = useState(false);
  const [estrategia, setEstrategia] = useState<Estrategia>({ fase: "inactiva" });
  const [corrida, setCorrida] = useState<Corrida>({ fase: "inactiva" });
  const titulo = useRef<HTMLHeadingElement>(null);
  const etapaAnterior = useRef<Etapa>(etapa);
  // Cada análisis lleva un número: si cuando llega ya hay otro más nuevo, o el brief se empezó de
  // cero, la respuesta es de un brief que ya no está y no se aplica.
  const analisisVigente = useRef(0);

  // La vista previa es un blob: se libera al cambiarla, quitarla o salir.
  useEffect(() => {
    if (!imagen) return;
    return () => URL.revokeObjectURL(imagen.url);
  }, [imagen]);

  // Solo al cambiar de etapa (no al montar, ni en el segundo efecto del modo estricto de React).
  useEffect(() => {
    if (etapaAnterior.current === etapa) return;
    etapaAnterior.current = etapa;
    window.scrollTo({ top: 0 });
    titulo.current?.focus();
  }, [etapa]);

  const voces = useMemo(() => (corrida.fase === "lista" ? armarVoces(corrida.respuesta) : []), [corrida]);

  function cambiar(cambios: Partial<Briefing>) {
    setBrief((anterior) => ({ ...anterior, ...cambios }));
  }

  async function extraerDesdeMedia(archivo: File, forzarCopy = false) {
    setAnalizandoMedia(true);
    setErrorDeImagen(null);
    try {
      const form = new FormData();
      form.append("archivo", archivo);
      const respuesta = await fetch("/api/analizar-media", { method: "POST", body: form });
      const datos = (await respuesta.json()) as {
        ok: boolean;
        error?: string;
        copy_sugerido?: string;
        descripcion_visual?: string;
        marca_detectada?: string | null;
        emisor_sugerido?: string | null;
      };
      if (!datos.ok) {
        setErrorDeImagen(datos.error || "No se pudo analizar la pieza automáticamente; puedes describirla a mano.");
        return;
      }
      setBrief((anterior) => ({
        ...anterior,
        visual: datos.descripcion_visual || anterior.visual,
        copy: forzarCopy || !anterior.copy.trim() ? datos.copy_sugerido || anterior.copy : anterior.copy,
        marca: !anterior.marca.trim() && datos.marca_detectada ? datos.marca_detectada : anterior.marca,
        emisor: !anterior.emisor?.trim() && datos.emisor_sugerido ? datos.emisor_sugerido : anterior.emisor,
      }));
    } catch {
      setErrorDeImagen("No se pudo conectar para analizar la pieza automáticamente; puedes describirla a mano.");
    } finally {
      setAnalizandoMedia(false);
    }
  }

  function elegirImagen(archivo: File) {
    const problema = problemaDeMedia(archivo);
    if (problema) {
      setErrorDeImagen(problema);
      return;
    }
    setErrorDeImagen(null);
    setImagen({ archivo, url: URL.createObjectURL(archivo) });
    cambiar({ tieneImagen: true });
    void extraerDesdeMedia(archivo, false);
  }

  function quitarImagen() {
    setImagen(null);
    setErrorDeImagen(null);
    // La descripción era de esa imagen: con la próxima no puede cumplir sola el requisito.
    cambiar({ tieneImagen: false, visual: "" });
  }

  async function analizar() {
    if (estrategia.fase === "pensando") return;
    const id = ++analisisVigente.current;
    const para = { copy: brief.copy, canal: brief.canal, formato: brief.formato };
    setEstrategia({ fase: "pensando" });
    const respuesta = await pedir<RespuestaDelEstratega & { modo: ModoDelMotor }>(
      "/api/estratega",
      peticionDelEstratega(brief),
    );
    if (id !== analisisVigente.current) return;
    if (!respuesta.ok) {
      setEstrategia({ fase: "fallida", falla: respuesta.falla });
      return;
    }
    cambiar({
      propuesta: respuesta.propuesta,
      reputacion: respuesta.propuesta.reputacion ?? null,
      publico: respuesta.propuesta.publico,
      propuestaPara: para,
    });
    setEstrategia({ fase: "lista", modo: respuesta.modo, costo: respuesta.costo });
  }

  const [refrescandoReputacion, setRefrescandoReputacion] = useState(false);

  async function refrescarReputacion() {
    const marca = brief.marca.trim() || brief.propuesta?.marca;
    if (!marca || refrescandoReputacion) return;
    setRefrescandoReputacion(true);
    const respuesta = await pedir<RespuestaDeReputacion & { modo: ModoDelMotor }>(
      "/api/reputacion",
      {
        marca,
        ciudad: brief.propuesta?.ciudad || (brief.ciudadSemilla !== "auto" ? brief.ciudadSemilla : "Medellín"),
        forzar_refresco: true,
      },
    );
    setRefrescandoReputacion(false);
    if (respuesta.ok) {
      cambiar({
        reputacion: respuesta.expediente,
        propuesta: brief.propuesta ? { ...brief.propuesta, reputacion: respuesta.expediente } : null,
      });
    }
  }

  async function desplegar() {
    const peticion: PeticionSimular = peticionDeSimulacion(brief);
    const desde = Date.now();
    setErrorDeImagen(null);
    setCorrida({ fase: "corriendo", desde });
    setEtapa(2);
    const respuesta = await pedir<RespuestaDelMotor & { modo: ModoDelMotor }>("/api/simular", peticion);
    await new Promise((listo) => setTimeout(listo, Math.max(0, MINIMO_EN_VIVO_MS - (Date.now() - desde))));
    if (respuesta.ok) {
      setCorrida({ fase: "lista", respuesta });
      setEtapa(3);
    } else {
      setCorrida({ fase: "fallida", falla: respuesta.falla });
      setEtapa(1);
    }
  }

  function nuevoBrief() {
    analisisVigente.current++;
    setBrief(BRIEF_VACIO);
    setImagen(null);
    setErrorDeImagen(null);
    setEstrategia({ fase: "inactiva" });
    setCorrida({ fase: "inactiva" });
    setEtapa(1);
  }

  return (
    <>
      <div className="flex min-h-screen flex-col print:hidden">
        <BarraDeEtapas etapa={etapa} modo={modo} />

        {etapa === 1 && (
          <EtapaBriefing
            titulo={titulo}
            modo={modo}
            brief={brief}
            imagen={imagen}
            errorDeImagen={errorDeImagen}
            analizandoMedia={analizandoMedia}
            estrategia={estrategia}
            fallaDeCorrida={corrida.fase === "fallida" ? corrida.falla : null}
            alCambiar={cambiar}
            alElegirImagen={elegirImagen}
            alQuitarImagen={quitarImagen}
            alReanalizarMedia={() => {
              if (imagen) void extraerDesdeMedia(imagen.archivo, true);
            }}
            alAnalizar={analizar}
            alRefrescarReputacion={refrescarReputacion}
            refrescandoReputacion={refrescandoReputacion}
            alDesplegar={desplegar}
          />
        )}

        {etapa === 2 && corrida.fase === "corriendo" && (
          <EtapaEnVivo
            titulo={titulo}
            modo={modo}
            desde={corrida.desde}
            copy={brief.copy}
            canal={brief.canal}
            imagen={imagen}
          />
        )}

        {etapa === 3 && corrida.fase === "lista" && (
          <EtapaDossier
            titulo={titulo}
            respuesta={corrida.respuesta}
            voces={voces}
            reputacion={brief.reputacion}
            alEditarBrief={() => setEtapa(1)}
            alNuevoBrief={nuevoBrief}
          />
        )}
      </div>
    </>
  );
}
