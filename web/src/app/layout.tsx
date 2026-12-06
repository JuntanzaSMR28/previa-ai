import type { Metadata } from "next";
import { Geist } from "next/font/google";
import "./globals.css";

// Una sola familia en todo el producto: Geist Sans (titulares en negrita y mayúsculas).
const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Previa.ai — Estudio de Grupos Focales Sintéticos",
  description: "Simula el impacto de tu campaña publicitaria antes de encender presupuesto real.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="es" className={`${geistSans.variable} h-full antialiased`}>
      <body className="flex min-h-full flex-col font-sans">{children}</body>
    </html>
  );
}
