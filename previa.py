"""Punto de entrada del comando `previa`.

Maneja grupos (crear, ver, listar) y simulaciones (simular, y releerlas con
`simulacion ver` y `simulacion listar`). La salida habla en lenguaje de gente: se
muestran las historias y lo que hizo cada persona, no las capas técnicas ni los
códigos internos con que se generaron. `simular` termina con la síntesis de colega.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Callable

from dotenv import load_dotenv

from previa.almacen import (
    RAIZ,
    ErrorAlmacen,
    cargar_simulacion,
    guardar_simulacion,
    listar_simulaciones,
)
from previa.modelo import Costo, ErrorRespuestaModelo, Modelo
from previa.personas import ErrorGrupo, Grupo, cargar_grupo, generar_grupo, guardar_grupo
from previa.simulacion import (
    COMO_SE_DICE,
    ETIQUETAS_DE_LECTURA,
    PREGUNTAS_DE_LECTURA,
    ErrorSimulacion,
    Pieza,
    Simulacion,
    cargar_canales,
    correr_simulacion,
)
from previa.sintesis import (
    Comparacion,
    ErrorSintesis,
    agregar_sintesis,
    agregar_sintesis_de_comparacion,
    correr_comparacion,
)

PREGUNTAS_MARCA = (
    "¿Cómo viene este público con {marca}? Por ejemplo: ya la conocen y les gusta, "
    "tienen quejas, la dejaron de comprar o nunca la han oído. (Enter si no sabes)",
    "¿Pasó algo concreto con {marca} que deba saber: una queja, una promo, un episodio en redes? "
    "(Enter si no sabes)",
)


def preguntar_relacion(marca: str, entrada: Callable[[str], str], salida: Callable[[str], None]) -> str | None:
    """Máximo 2 preguntas sobre cómo viene el público con la marca; `None` si no se sabe."""
    respuestas = []
    for pregunta in PREGUNTAS_MARCA:
        try:
            respuesta = entrada(pregunta.format(marca=marca) + "\n> ").strip()
        except EOFError:
            respuesta = ""
        if respuesta:
            respuestas.append(respuesta)
    if not respuestas:
        salida("Sigo sin saber cómo viene el público con la marca, así que esta lectura valdrá menos.")
        return None
    return " ".join(respuestas)


def formatear_grupo(grupo: Grupo) -> str:
    """Las personas contadas como gente: su historia, su vínculo con la marca y sus canales."""
    lineas = [f"Grupo {grupo.nombre}: {grupo.publico}"]
    if grupo.marca:
        lineas.append(f"Marca: {grupo.marca}")
    for aviso in grupo.avisos:
        lineas.append(f"Ojo: {aviso}")
    for persona in grupo.personas:
        lineas.append("")
        lineas.append(persona.nombre.upper())
        lineas.append(persona.relato)
        if grupo.marca:
            lineas.append(f"Con {grupo.marca}: {persona.marca['detalle']}")
        lineas.append("Canales: " + "; ".join(f"{c} ({uso})" for c, uso in persona.canales.items()))
    return "\n".join(lineas)


def formatear_simulacion(sim: Simulacion, detalle: bool = False) -> str:
    """Qué hizo cada persona. Con `detalle`, también su ruta completa: qué la detuvo y qué pensó."""
    canal = cargar_canales()["canales"][sim.pieza.canal]["nombre"]
    lineas = [f"Simulación {sim.id}", f"Grupo {sim.grupo} · {canal}" + (f" · {sim.marca}" if sim.marca else "")]
    texto = sim.pieza.texto.strip()
    recorte = "…" if len(texto) > 300 else ""
    lineas.append(f'La pieza: "{texto[:300]}{recorte}"')
    if sim.pieza.visual:
        lineas.append(f"Imagen: {sim.pieza.visual}")
    if detalle:
        lineas += ["", "Lo que se sabe alrededor de la pieza:", sim.prelectura.a_texto_para_informe()]
    elif sim.prelectura.referencias:
        lineas += ["", "Ojo con lo que nombra la pieza:"]
        for r in sim.prelectura.referencias:
            aviso = " (no está confirmado)" if r["certeza"] == "baja" else ""
            lineas.append(f"- {r['que']}: {r['historia']}{aviso}")
    for r in sim.reacciones:
        lineas += ["", f"{r.persona.upper()} — {COMO_SE_DICE[r.consecuencia]}", f'"{r.testimonio}"']
        if detalle:
            lineas.append(f"  Le llegó: {r.exposicion}")
            lineas.append(f"  {'Se detuvo' if r.se_detuvo else 'No se detuvo'}: {r.por_que}")
            for clave in PREGUNTAS_DE_LECTURA if r.lectura else ():
                lineas.append(f"  · {ETIQUETAS_DE_LECTURA[clave]} {r.lectura[clave]}")
    for nombre, motivo in sim.fallas.items():
        lineas += ["", f"No se pudo simular a {nombre}: {motivo}"]
    if sim.sintesis:
        lineas += ["", "LO QUE VI EN EL GRUPO", sim.sintesis["texto"]]
        lineas += [f"Ojo: {aviso}" for aviso in sim.sintesis["avisos"]]
    lineas += ["", f"Duración: {sim.segundos:.0f} s · Costo: {Costo(**sim.costo)}"]
    return "\n".join(lineas)


def formatear_comparacion(comp: Comparacion) -> str:
    """Cada persona con lo que hizo ante A y ante B (marcando a quien cambió), y la síntesis."""
    canal = cargar_canales()["canales"][comp.a.pieza.canal]["nombre"]
    lineas = [f"Comparación {comp.id}", f"Grupo {comp.grupo} · {canal}" + (f" · {comp.marca}" if comp.marca else "")]
    for etiqueta, sim in (("A", comp.a), ("B", comp.b)):
        texto = sim.pieza.texto.strip()
        lineas.append(f'Pieza {etiqueta}: "{texto[:200]}{"…" if len(texto) > 200 else ""}"')
        if sim.pieza.visual:
            lineas.append(f"Imagen de la {etiqueta}: {sim.pieza.visual}")
    for a, b in comp.parejas():
        cambio = "" if a.consecuencia == b.consecuencia else "  ← cambió"
        lineas += ["", f"{a.persona.upper()} — A: {COMO_SE_DICE[a.consecuencia]} · B: {COMO_SE_DICE[b.consecuencia]}{cambio}"]
        lineas += [f'  A: "{a.testimonio}"', f'  B: "{b.testimonio}"']
    for nombre, motivo in comp.sin_pareja().items():
        lineas += ["", f"No se compara a {nombre}: {motivo}"]
    if comp.sintesis:
        lineas += ["", "LO QUE CAMBIÓ ENTRE LAS DOS", comp.sintesis["texto"]]
        lineas += [f"Ojo: {aviso}" for aviso in comp.sintesis["avisos"]]
    lineas += ["", f"Duración: {comp.segundos:.0f} s · Costo: {Costo(**comp.costo)}"]
    return "\n".join(lineas)


def _modelo_desde_env() -> Modelo:
    load_dotenv(RAIZ / ".env")
    try:
        return Modelo.desde_env()
    except KeyError as falta:
        raise ErrorGrupo(f"Falta {falta} en el .env (mira .env.example).") from None


def _crear(args: argparse.Namespace, modelo, entrada, salida, carpeta: Path | None) -> None:
    destino = (carpeta or RAIZ / "grupos") / f"{args.nombre}.json"
    if destino.exists() and not args.reemplazar:
        raise ErrorGrupo(f"Ya existe el grupo {args.nombre!r}. Usa --reemplazar si quieres rehacerlo.")
    relacion = args.relacion
    if args.marca and not relacion:
        relacion = preguntar_relacion(args.marca, entrada, salida)
    modelo = modelo or _modelo_desde_env()
    salida("Armando el grupo...")
    grupo = generar_grupo(
        args.nombre, args.publico, modelo, marca=args.marca, n=args.n, relacion_marca=relacion
    )
    guardar_grupo(grupo, carpeta)
    salida("")
    salida(formatear_grupo(grupo))
    salida("")
    salida(f"Guardado en {destino}")
    salida(f"Costo: {modelo.costo}")


def _ver(args: argparse.Namespace, salida, carpeta: Path | None) -> None:
    salida(formatear_grupo(cargar_grupo(args.nombre, carpeta)))


def _listar(salida, carpeta: Path | None) -> None:
    carpeta = carpeta or RAIZ / "grupos"
    nombres = sorted(ruta.stem for ruta in carpeta.glob("*.json")) if carpeta.exists() else []
    if not nombres:
        salida("Todavía no hay grupos. Crea uno con: python previa.py grupo crear <nombre> --publico \"...\"")
        return
    for nombre in nombres:
        grupo = cargar_grupo(nombre, carpeta)
        marca = f" · {grupo.marca}" if grupo.marca else ""
        salida(f"{grupo.nombre} ({len(grupo.personas)} personas{marca}): {grupo.publico}")


def _leer_pieza(ruta: str) -> str:
    try:
        return Path(ruta).read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raise ErrorSimulacion(f"No encuentro el archivo de la pieza: {ruta}") from None
    except UnicodeDecodeError:
        raise ErrorSimulacion(f"El archivo de la pieza no es texto UTF-8: {ruta}") from None


def _simular(args: argparse.Namespace, modelo, salida, carpeta: Path | None, carpeta_simulaciones: Path | None) -> int:
    # Todo lo que puede fallar sin gastar se valida antes de llamar al modelo.
    pieza = Pieza(_leer_pieza(args.pieza), args.canal, args.visual)
    grupo = cargar_grupo(args.grupo, carpeta)
    modelo = modelo or _modelo_desde_env()
    sim = correr_simulacion(grupo, pieza, modelo, avisar=salida)
    # Si la síntesis falla, las reacciones ya se pagaron: la corrida se guarda igual y se avisa.
    # Sin reacciones no hay nada que resumir, y cada falla ya se muestra por su cuenta.
    sin_sintesis = None
    if sim.reacciones:
        try:
            agregar_sintesis(sim, grupo, modelo, avisar=salida)
        except (ErrorSintesis, ErrorRespuestaModelo) as error:
            sin_sintesis = str(error)
    sim.id = guardar_simulacion(sim.a_dict(), carpeta_simulaciones).stem
    salida("")
    salida(formatear_simulacion(sim, args.detalle))
    if sin_sintesis:
        salida("")
        salida(f"No se pudo armar la síntesis: {sin_sintesis}")
    salida("")
    salida(f"Guardada como {sim.id}. Para releerla: python previa.py simulacion ver {sim.id} --detalle")
    return 1 if sim.fallas or sin_sintesis else 0


def _comparar(args: argparse.Namespace, modelo, salida, carpeta: Path | None, carpeta_comparaciones: Path | None) -> int:
    # Todo lo que puede fallar sin gastar se valida antes de llamar al modelo.
    pieza_a = Pieza(_leer_pieza(args.pieza_a), args.canal, args.visual_a)
    pieza_b = Pieza(_leer_pieza(args.pieza_b), args.canal, args.visual_b)
    grupo = cargar_grupo(args.grupo, carpeta)  # una sola carga: las dos piezas ven a las mismas personas
    modelo = modelo or _modelo_desde_env()
    comp = correr_comparacion(grupo, pieza_a, pieza_b, modelo, avisar=salida)
    # Igual que en `simular`: si la síntesis falla, lo ya pagado se guarda y se avisa.
    sin_sintesis = None
    try:
        agregar_sintesis_de_comparacion(comp, grupo, modelo, avisar=salida)
    except (ErrorSintesis, ErrorRespuestaModelo) as error:
        sin_sintesis = str(error)
    destino = carpeta_comparaciones or RAIZ / "comparaciones"
    comp.id = guardar_simulacion(comp.a_dict(), destino).stem
    salida("")
    salida(formatear_comparacion(comp))
    if sin_sintesis:
        salida("")
        salida(f"No se pudo armar la síntesis: {sin_sintesis}")
    salida("")
    salida(f"Guardada en {destino / (comp.id + '.json')}, con la ruta completa de cada persona en las dos piezas.")
    return 1 if comp.sin_pareja() or sin_sintesis else 0


def _ver_simulacion(args: argparse.Namespace, salida, carpeta_simulaciones: Path | None) -> None:
    id_ = args.id
    if not id_:
        ids = listar_simulaciones(carpeta_simulaciones)
        if not ids:
            raise ErrorAlmacen("Todavía no hay simulaciones guardadas.")
        id_ = ids[-1]
    salida(formatear_simulacion(Simulacion.desde_dict(cargar_simulacion(id_, carpeta_simulaciones)), args.detalle))


def _listar_simulaciones(salida, carpeta_simulaciones: Path | None) -> None:
    ids = listar_simulaciones(carpeta_simulaciones)
    if not ids:
        salida("Todavía no hay simulaciones. Corre una con: python previa.py simular <pieza.txt> --grupo X --canal Y")
        return
    for id_ in ids:
        datos = cargar_simulacion(id_, carpeta_simulaciones)
        salida(f"{id_} · grupo {datos['grupo']} · {datos['pieza']['canal']} · {len(datos['reacciones'])} personas")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="previa", description="Simula el impacto de tus campañas antes de encender el presupuesto.")
    comandos = parser.add_subparsers(dest="comando", required=True)
    grupo = comandos.add_parser("grupo", help="Crear, ver y listar grupos de personas").add_subparsers(
        dest="accion", required=True
    )

    crear = grupo.add_parser("crear", help="Genera y guarda un grupo para un público")
    crear.add_argument("nombre", help="Nombre del grupo (minúsculas, números y guiones)")
    crear.add_argument("--publico", required=True, help="Quién es el público, en una frase")
    crear.add_argument("--marca", help="La marca frente a la que se probará")
    crear.add_argument("--n", type=int, default=6, help="Cuántas personas (5 a 8; por defecto 6)")
    crear.add_argument("--relacion", help="Cómo viene el público con la marca; evita las preguntas")
    crear.add_argument("--reemplazar", action="store_true", help="Rehacer un grupo que ya existe")

    ver = grupo.add_parser("ver", help="Muestra un grupo guardado")
    ver.add_argument("nombre")

    grupo.add_parser("listar", help="Lista los grupos guardados")

    simular = comandos.add_parser(
        "simular", help="Pone una pieza frente a un grupo, cuenta qué hizo cada persona y cierra con un resumen"
    )
    simular.add_argument("pieza", help="Archivo de texto con la pieza (copy, caption, correo, mensaje o guion)")
    simular.add_argument("--grupo", required=True, help="Nombre de un grupo guardado")
    simular.add_argument("--canal", required=True, help="whatsapp, instagram, facebook, linkedin o email")
    simular.add_argument("--visual", help="Descripción en palabras de la imagen de la pieza")
    simular.add_argument("--detalle", action="store_true", help="Muestra también la ruta completa de cada persona")

    comparar = comandos.add_parser(
        "comparar", help="Pone dos piezas frente al mismo grupo y cuenta qué cambió, en quiénes y por qué"
    )
    comparar.add_argument("pieza_a", help="Archivo de texto con la primera versión")
    comparar.add_argument("pieza_b", help="Archivo de texto con la segunda versión")
    comparar.add_argument("--grupo", required=True, help="Nombre de un grupo guardado (no se regenera)")
    comparar.add_argument("--canal", required=True, help="whatsapp, instagram, facebook, linkedin o email")
    comparar.add_argument("--visual-a", help="Descripción en palabras de la imagen de la pieza A")
    comparar.add_argument("--visual-b", help="Descripción en palabras de la imagen de la pieza B")

    simulacion = comandos.add_parser("simulacion", help="Releer o listar simulaciones guardadas").add_subparsers(
        dest="accion", required=True
    )
    ver_simulacion = simulacion.add_parser("ver", help="Muestra una simulación guardada (la última si no das id)")
    ver_simulacion.add_argument("id", nargs="?")
    ver_simulacion.add_argument("--detalle", action="store_true", help="Muestra también la ruta completa de cada persona")
    simulacion.add_parser("listar", help="Lista las simulaciones guardadas")
    return parser


def main(
    argv=None,
    *,
    modelo=None,
    entrada=input,
    salida=print,
    carpeta: Path | None = None,
    carpeta_simulaciones: Path | None = None,
    carpeta_comparaciones: Path | None = None,
) -> int:
    """`modelo`, `entrada`, `salida` y las carpetas se pueden cambiar para probar sin red ni disco real."""
    args = _parser().parse_args(argv)
    try:
        if args.comando == "comparar":
            return _comparar(args, modelo, salida, carpeta, carpeta_comparaciones)
        if args.comando == "simular":
            return _simular(args, modelo, salida, carpeta, carpeta_simulaciones)
        if args.comando == "simulacion":
            if args.accion == "ver":
                _ver_simulacion(args, salida, carpeta_simulaciones)
            else:
                _listar_simulaciones(salida, carpeta_simulaciones)
        elif args.accion == "crear":
            _crear(args, modelo, entrada, salida, carpeta)
        elif args.accion == "ver":
            _ver(args, salida, carpeta)
        else:
            _listar(salida, carpeta)
    except (ErrorGrupo, ErrorRespuestaModelo, ErrorSimulacion, ErrorAlmacen) as error:
        salida(f"Error: {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
