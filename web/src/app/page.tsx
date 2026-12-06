import { connection } from "next/server";
import { Estudio } from "@/components/estudio/estudio";
import { modoDelMotor } from "@/lib/previa/motor";

export default async function Pagina() {
  // PREVIA_MODO se lee al atender cada visita y no al compilar: cambiarlo en .env.local y
  // reiniciar el servidor basta, sin volver a hacer el build.
  await connection();
  return <Estudio modo={modoDelMotor()} />;
}
