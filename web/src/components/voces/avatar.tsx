import Image from "next/image";
import type { Estado } from "@/lib/previa/estados";
import { iniciales } from "@/lib/previa/voces";

const TAMANOS = {
  carta: { px: 40, letra: "text-lg" },
  expediente: { px: 88, letra: "text-4xl" },
} as const;

/** Un número estable por nombre: la misma persona tiene siempre el mismo tono y el mismo ritmo. */
function semilla(texto: string): number {
  let numero = 0;
  for (const letra of texto) numero = (numero * 31 + (letra.codePointAt(0) ?? 0)) >>> 0;
  return numero;
}

type AvatarProps = {
  nombre: string;
  estado: Estado | null;
  /** Ruta de una imagen estática (en public/) cuando la haya; mientras tanto, iniciales. */
  imagen?: string | null;
  tamano?: keyof typeof TAMANOS;
};

/**
 * El avatar con su halo del color del estado. Por ahora son las iniciales sobre un tono propio
 * de cada persona; cuando lleguen las ilustraciones, basta con pasarle `imagen`.
 * Es decorativo: el nombre siempre va escrito al lado.
 */
export function Avatar({ nombre, estado, imagen = null, tamano = "carta" }: AvatarProps) {
  const { px, letra } = TAMANOS[tamano];
  const numero = semilla(nombre);
  const tono = numero % 360;
  return (
    <span
      aria-hidden
      data-estado={estado ?? undefined}
      className="relative inline-flex shrink-0"
      style={{ width: px, height: px }}
    >
      <span
        className="absolute -inset-1.5 rounded-full bg-estado opacity-25 blur-md motion-safe:animate-respirar"
        // Cada halo respira a su ritmo: desfasados, el grupo se ve vivo y no como un semáforo.
        style={{ animationDelay: `-${numero % 4500}ms` }}
      />
      <span
        className="relative flex size-full items-center justify-center overflow-hidden rounded-full border border-estado/80"
        style={{ background: `radial-gradient(circle at 30% 25%, hsl(${tono} 28% 30%), hsl(${tono} 30% 12%))` }}
      >
        {imagen ? (
          <Image src={imagen} alt="" fill sizes={`${px}px`} className="object-cover" />
        ) : (
          <span className={`font-editorial italic text-tinta ${letra}`}>{iniciales(nombre)}</span>
        )}
      </span>
    </span>
  );
}
