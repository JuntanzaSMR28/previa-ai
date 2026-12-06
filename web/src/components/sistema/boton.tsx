import type { ButtonHTMLAttributes, ReactNode } from "react";

const VARIANTES = {
  // La acción principal de cada etapa: relleno neón dentro del borde negro, sombra dura que se hunde al presionar.
  primario:
    "min-h-14 w-full bg-neon px-5 py-4 text-sm sombra-dura hover:-translate-x-px hover:-translate-y-px hover:shadow-[5px_5px_0_0_var(--tinta)] active:translate-x-[3px] active:translate-y-[3px] active:shadow-none disabled:translate-0 disabled:bg-papel-hundido disabled:text-tinta-tenue disabled:shadow-none",
  // Acciones de apoyo sobre el papel.
  secundario:
    "min-h-11 bg-papel px-4 py-2 sombra-dura-sm hover:bg-papel-hundido active:translate-x-[2px] active:translate-y-[2px] active:shadow-none disabled:translate-0 disabled:text-tinta-tenue disabled:shadow-none",
  // Sobre un bloque negro: el borde y el relleno se invierten.
  invertido:
    "min-h-11 border-papel bg-papel px-4 py-2 hover:bg-neon active:translate-y-[2px] disabled:border-tinta-tenue disabled:bg-transparent disabled:text-tinta-tenue",
} as const;

type BotonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variante?: keyof typeof VARIANTES;
  /**
   * Los corchetes del lenguaje de la marca: «[ DEPLOY ]». Son decorativos, el lector de pantalla no
   * los lee. Van dentro del texto y sin espacio: si el texto no cabe en una línea, cada corchete baja
   * pegado a su palabra en vez de quedarse suelto en el borde del botón.
   */
  corchetes?: boolean;
  icono?: ReactNode;
};

export function Boton({
  variante = "secundario",
  corchetes = true,
  icono,
  className = "",
  type = "button",
  children,
  ...resto
}: BotonProps) {
  return (
    <button
      type={type}
      className={`rotulo inline-flex cursor-pointer items-center justify-center gap-2 border-2 border-tinta text-tinta transition-[transform,box-shadow,background-color] duration-100 disabled:cursor-not-allowed ${VARIANTES[variante]} ${className}`}
      {...resto}
    >
      {icono}
      <span className="text-center text-balance">
        {corchetes && (
          <span aria-hidden className="mr-2">
            [
          </span>
        )}
        {children}
        {corchetes && (
          <span aria-hidden className="ml-2">
            ]
          </span>
        )}
      </span>
    </button>
  );
}
