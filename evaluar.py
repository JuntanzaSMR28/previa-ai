"""Banco de pruebas de Previa.ai. Llama al modelo real: cuesta, y anuncia el estimado antes.

    python evaluar.py --solo diversidad --veces 3
    python evaluar.py --solo atencion,sensibilidad --veces 3
    python evaluar.py --solo reales --veces 3
    python evaluar.py --solo diversidad --caso mamas-medellin-frisby --veces 3
    python evaluar.py --veces 3 --comparar

El banco no es determinista: una corrida no prueba nada. Toda conclusión sale de
`--veces 3` como mínimo, y un cambio de 1 o 2 casos entre corridas es ruido.

Diversidad genera un grupo nuevo en cada corrida. Atención, sensibilidad y reales, en cambio,
simulan siempre a un grupo fijo guardado en `casos/grupos/`: si el grupo cambiara en
cada corrida, no se sabría si lo que cambió fue el prompt o las personas.

Los casos reales son publicaciones de Instagram cuya reacción se conoce por sus comentarios.
Cada uno guarda en `real` lo que pasó de verdad y cómo se reconoce en la síntesis, escrito antes
de la primera corrida: un revisor barato compara la síntesis con eso, y esas líneas no se tocan
para que coincidan con lo que salga.

Cada corrida se guarda en `resultados/` con los grupos o las simulaciones completas,
para poder leerlos después. `--comparar` la contrasta con la corrida anterior.
"""

from __future__ import annotations

import argparse
import collections
import math
import os
import re
import sys
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from dotenv import load_dotenv

from previa.almacen import RAIZ, escribir_json, leer_json, leer_texto
from previa.modelo import ErrorRespuestaModelo, Modelo
from previa.personas import ErrorGrupo, Grupo, Persona, cargar_capas, cargar_grupo, generar_grupo, parejas_repetidas
from previa.simulacion import COMO_SE_DICE, Consecuencia, ErrorSimulacion, Pieza, Simulacion, correr_simulacion
from previa.sintesis import ErrorSintesis, agregar_sintesis

# Medido el 28/09/2026 en 9 corridas reales: un grupo con Sonnet 5 sale a US$0,14 porque
# hicieron falta 13 llamadas para 9 grupos (US$0,09 sin repetir; por qué se repite se registra
# en cada corrida); una revisión con Haiku 4.5, a US$0,006, y cada grupo se revisa dos veces.
COSTO_GRUPO_ESTIMADO = 0.14
COSTO_REVISION_ESTIMADO = 0.012
# Medido el 30/09/2026 en 9 corridas reales del banco (6 personas y pre-lectura): de US$0,095 a US$0,148,
# promedio US$0,12. Quien no se detiene gasta menos que quien lee y responde las 8 preguntas; se redondea
# hacia arriba. Las simulaciones sueltas del 29/09 y 30/09 (US$0,192 y US$0,141) fueron con casi todas leyendo.
COSTO_SIMULACION_ESTIMADO = 0.13
# Medido el 01/10/2026: una síntesis de un grupo cuesta de US$0,019 a US$0,024. El revisor de casos
# reales hace una sola llamada a Haiku 4.5 con un texto más corto que el de una revisión de grupo (US$0,006).
COSTO_SINTESIS_ESTIMADO = 0.022
COSTO_REVISION_DE_REALES_ESTIMADO = 0.005
TOPE_DE_TOKENS_DEL_REVISOR = 4096
# Lo que cada caso real dice de lo que pasó de verdad. Se escribe una vez, antes de la primera corrida,
# y no se toca para que coincida con la salida (criterio 6 del spec).
CAMPOS_DE_LO_REAL = ("reaccion_dominante", "coincide_si", "no_coincide_si")
# Se guarda en cada corrida: dos corridas revisadas con métodos distintos no se comparan sin aviso.
METODO_REVISION = "dos-ordenes"
# Los grupos de atención y sensibilidad no se regeneran: se generaron una vez y se guardaron aquí.
CARPETA_DE_GRUPOS_FIJOS = RAIZ / "casos" / "grupos"


class ErrorRevision(Exception):
    """La revisión del grupo no llegó con la forma esperada."""


class ErrorCaso(Exception):
    """Un caso con grupo fijo no se puede correr tal como está escrito."""


def minimo_para_pasar(veces: int) -> int:
    """Dos de cada tres corridas (criterio 2 del spec), redondeando hacia arriba."""
    return math.ceil(veces * 2 / 3)


def validar_revision(datos: Any, nombres: list[str]) -> list[str]:
    """Problemas de la revisión del revisor; vacía si trae un veredicto válido por persona."""
    if not isinstance(datos, dict) or not isinstance(datos.get("personas"), list):
        return ['la respuesta debe ser {"personas": [...]}']
    revisadas = datos["personas"]
    problemas: list[str] = []
    if sorted(str(r.get("nombre")) for r in revisadas if isinstance(r, dict)) != sorted(nombres):
        problemas.append("los nombres revisados no coinciden con los del grupo")
    for r in revisadas:
        if not isinstance(r, dict):
            problemas.append("una entrada no es un objeto")
            continue
        nombre = r.get("nombre")
        if not isinstance(r.get("estereotipo"), bool):
            problemas.append(f"{nombre}: estereotipo debe ser true o false")
        otra = r.get("misma_voz_que")
        if otra is not None and (otra not in nombres or otra == nombre):
            problemas.append(f"{nombre}: misma_voz_que debe ser otra persona del grupo o null")
    return problemas


def _texto_para_revisor(grupo) -> str:
    # Solo relato y vínculo con la marca: juzga lo que se lee, no las capas técnicas.
    return "\n\n".join(
        f"### {p.nombre}\n{p.relato}\nCon la marca: {p.marca['detalle']}" for p in grupo.personas
    )


def _revisar_en_un_orden(grupo, revisor) -> list[dict]:
    prompt = leer_texto(RAIZ / "prompts" / "revisor_diversidad.md")
    datos = revisor.json(
        prompt,
        rol="principal",
        max_tokens=TOPE_DE_TOKENS_DEL_REVISOR,
        publico=grupo.publico,
        personas=_texto_para_revisor(grupo),
    )
    problemas = validar_revision(datos, [p.nombre for p in grupo.personas])
    if problemas:
        raise ErrorRevision("La revisión no sirvió: " + "; ".join(problemas))
    return datos["personas"]


def _parejas_de_voz(revision: dict[str, dict]) -> set[frozenset]:
    return {frozenset((r["nombre"], r["misma_voz_que"])) for r in revision.values() if r["misma_voz_que"]}


def combinar_revisiones(normal: list[dict], inversa: list[dict], nombres: list[str]) -> list[dict]:
    """Deja como marca solo lo que el revisor dijo leyendo el grupo en los dos órdenes.

    En dos corridas reales el revisor marcó casi siempre a alguien de la segunda mitad de
    la lista que leía, y al invertirla marcó a otras personas: la marca dependía de la
    posición y no de la persona. Exigir que coincida en ambos órdenes la libera de ella.
    """
    normal_por_nombre = {r["nombre"]: r for r in normal}
    inversa_por_nombre = {r["nombre"]: r for r in inversa}
    en_ambos = _parejas_de_voz(normal_por_nombre) & _parejas_de_voz(inversa_por_nombre)
    combinada = []
    for i, nombre in enumerate(nombres):
        n, v = normal_por_nombre[nombre], inversa_por_nombre[nombre]
        # Una pareja de voces se anota una sola vez: en la persona que va primero en el grupo.
        socias = [otra for otra in nombres[i + 1 :] if frozenset((nombre, otra)) in en_ambos]
        fuente = n if n["estereotipo"] or n["misma_voz_que"] else v
        combinada.append(
            {
                "nombre": nombre,
                "estereotipo": n["estereotipo"] and v["estereotipo"],
                "misma_voz_que": socias[0] if socias else None,
                "motivo": fuente.get("motivo", ""),
                "orden_normal": {k: n.get(k) for k in ("estereotipo", "misma_voz_que", "motivo")},
                "orden_inverso": {k: v.get(k) for k in ("estereotipo", "misma_voz_que", "motivo")},
            }
        )
    return combinada


def revisar_grupo(grupo, revisor) -> list[dict]:
    """El veredicto por persona, leyendo el grupo en orden normal y en orden inverso."""
    nombres = [p.nombre for p in grupo.personas]
    normal = _revisar_en_un_orden(grupo, revisor)
    inversa = _revisar_en_un_orden(replace(grupo, personas=grupo.personas[::-1]), revisor)
    return combinar_revisiones(normal, inversa, nombres)


def _medir_generacion(modelo, antes: tuple[int, float], registro: list[dict]) -> dict:
    """Llamadas y dinero que costó generar este grupo, y qué falló en cada intento."""
    return {
        "intentos": registro,
        "llamadas": modelo.costo.llamadas - antes[0],
        "usd": round(modelo.costo.usd - antes[1], 6),
    }


def correr_diversidad(caso: dict, modelo, revisor, carpeta_grupos: Path | None = None) -> dict:
    """Una corrida: genera el grupo, verifica en código y pide el veredicto al revisor.

    Un error del proveedor o del formato queda como `error`, aparte de `falla`: no
    es lo mismo "el grupo salió mal" que "no se pudo medir". No usa `carpeta_grupos`:
    su grupo es nuevo en cada corrida, que es justo lo que mide.
    """
    registro: list[dict] = []
    antes = (modelo.costo.llamadas, modelo.costo.usd)
    try:
        grupo = generar_grupo(
            f"eval-{caso['id']}",
            caso["publico"],
            modelo,
            marca=caso.get("marca"),
            n=caso.get("n", 6),
            relacion_marca=caso.get("relacion_marca"),
            registro=registro,
        )
    except (ErrorGrupo, ErrorRespuestaModelo) as error:
        return {
            "estado": "error",
            "error": f"No se pudo generar el grupo: {error}",
            "generacion": _medir_generacion(modelo, antes, registro),
        }

    resultado: dict[str, Any] = {
        "grupo": grupo.a_dict(),
        "error": None,
        "generacion": _medir_generacion(modelo, antes, registro),
    }
    try:
        revision = revisar_grupo(grupo, revisor)
    except (ErrorRevision, ErrorRespuestaModelo) as error:
        return {**resultado, "estado": "error", "error": str(error), "repetidas": [], "marcadas": []}

    repetidas = parejas_repetidas(grupo.personas)
    marcadas = [r for r in revision if r["estereotipo"] or r["misma_voz_que"]]
    return {
        **resultado,
        "estado": "falla" if repetidas or marcadas else "pasa",
        "repetidas": [list(pareja) for pareja in repetidas],
        "revision": revision,
        "marcadas": marcadas,
    }


def parejas_opuestas(grupo: Grupo, lados: dict[str, list[str]]) -> list[tuple[Persona, Persona]]:
    """Cada persona de un lado contra cada una del otro, según su relación con la marca.

    Los lados salen del dato guardado en la persona, no de lo que hizo en la simulación:
    si se eligieran mirando el resultado, el caso pasaría siempre.
    """
    a = [p for p in grupo.personas if p.relacion_marca in lados["a"]]
    b = [p for p in grupo.personas if p.relacion_marca in lados["b"]]
    if not a or not b:
        raise ErrorCaso(f"El grupo {grupo.nombre} no tiene gente en los dos lados ({lados['a']} y {lados['b']}).")
    return [(x, y) for x in a for y in b]


def validar_caso(tipo: str, caso: dict, carpeta_grupos: Path | None = None) -> list[str]:
    """Todo lo que puede fallar antes de gastar; vacía si el caso está listo para correr."""
    if tipo == "diversidad":
        return []
    problemas: list[str] = []
    canal = caso.get("canal", "")
    try:
        Pieza(caso.get("pieza", ""), canal, caso.get("visual"))
    except ErrorSimulacion as error:
        problemas.append(str(error))
    if tipo == "reales":
        real = caso.get("real")
        for campo in CAMPOS_DE_LO_REAL:
            if not isinstance(real, dict) or not isinstance(real.get(campo), str) or not real[campo].strip():
                problemas.append(f"El caso necesita `real.{campo}`: lo que pasó de verdad y cómo se reconoce en el resumen.")
    try:
        grupo = cargar_grupo(caso.get("grupo", ""), carpeta_grupos or CARPETA_DE_GRUPOS_FIJOS)
    except ErrorGrupo as error:
        return problemas + [str(error)]
    # Si alguien no usa el canal, el prompt le dice que es poco probable que la pieza le llegue: un
    # "ni lo vio" así no prueba el filtro de atención y una diferencia así no prueba sensibilidad.
    sin_canal = [p.nombre for p in grupo.personas if canal not in p.canales]
    if sin_canal:
        problemas.append(f"{', '.join(sin_canal)} no usan {canal}, y no verían la pieza por el canal y no por la pieza.")
    if tipo == "sensibilidad":
        lados = caso.get("lados")
        if not isinstance(lados, dict) or not lados.get("a") or not lados.get("b"):
            problemas.append("El caso necesita `lados` con a y b: las relaciones con la marca que se comparan.")
        else:
            desconocidas = set(lados["a"] + lados["b"]) - set(cargar_capas()["relacion_marca"]["opciones"])
            if desconocidas:
                problemas.append(f"Relaciones con la marca que no existen: {', '.join(sorted(desconocidas))}.")
            if set(lados["a"]) & set(lados["b"]):
                problemas.append("Una misma relación con la marca no puede estar en los dos lados.")
            for lado in ("a", "b"):
                if not any(p.relacion_marca in lados[lado] for p in grupo.personas):
                    problemas.append(f"El lado {lado} ({', '.join(lados[lado])}) no tiene a nadie en el grupo {grupo.nombre}.")
    return problemas


def _simular_del_caso(caso: dict, modelo, carpeta_grupos: Path | None) -> tuple[Grupo | None, dict]:
    """Pone la pieza del caso frente a su grupo fijo. Si no se pudo medir, el resultado es un `error`."""
    try:
        grupo = cargar_grupo(caso["grupo"], carpeta_grupos or CARPETA_DE_GRUPOS_FIJOS)
        pieza = Pieza(caso["pieza"], caso["canal"], caso.get("visual"))
        simulacion = correr_simulacion(grupo, pieza, modelo)
    except (ErrorGrupo, ErrorSimulacion, ErrorRespuestaModelo) as error:
        return None, {"estado": "error", "error": f"No se pudo simular: {error}"}
    resultado: dict[str, Any] = {
        "simulacion": simulacion.a_dict(),
        "costo": simulacion.costo,
        "consecuencias": {r.persona: r.consecuencia.value for r in simulacion.reacciones},
    }
    if simulacion.fallas:
        detalle = "; ".join(f"{nombre}: {motivo}" for nombre, motivo in simulacion.fallas.items())
        return grupo, {**resultado, "estado": "error", "error": f"No se pudo simular a todas las personas ({detalle})"}
    return grupo, {**resultado, "estado": "pasa"}


def correr_atencion(caso: dict, modelo, revisor=None, carpeta_grupos: Path | None = None) -> dict:
    """Criterio 4: una pieza promocional genérica deja al menos a una persona en `ni_lo_vio`."""
    _, resultado = _simular_del_caso(caso, modelo, carpeta_grupos)
    if resultado["estado"] == "error":
        return resultado
    sin_verla = [nombre for nombre, c in resultado["consecuencias"].items() if c == Consecuencia.NI_LO_VIO.value]
    total = len(resultado["consecuencias"])
    if sin_verla:
        notas = [f"Ni lo vieron {len(sin_verla)} de {total}: {', '.join(sin_verla)}"]
    else:
        notas = [f"Nadie se quedó sin verla: se detuvieron las {total}"]
    notas += [f"{nombre}: {COMO_SE_DICE[Consecuencia(c)]}" for nombre, c in resultado["consecuencias"].items()]
    return {**resultado, "estado": "pasa" if sin_verla else "falla", "ni_lo_vio": sin_verla, "notas": notas}


def correr_sensibilidad(caso: dict, modelo, revisor=None, carpeta_grupos: Path | None = None) -> dict:
    """Criterio 5: las personas con relaciones opuestas con la marca no terminan en la misma consecuencia."""
    grupo, resultado = _simular_del_caso(caso, modelo, carpeta_grupos)
    if resultado["estado"] == "error":
        return resultado
    consecuencias = resultado["consecuencias"]
    parejas = [
        {"a": a.nombre, "b": b.nombre, "a_consecuencia": consecuencias[a.nombre], "b_consecuencia": consecuencias[b.nombre]}
        for a, b in parejas_opuestas(grupo, caso["lados"])
    ]
    iguales = [[p["a"], p["b"]] for p in parejas if p["a_consecuencia"] == p["b_consecuencia"]]
    notas = []
    for lado in ("a", "b"):
        de_este_lado = [p for p in grupo.personas if p.relacion_marca in caso["lados"][lado]]
        detalle = "; ".join(f"{p.nombre} → {COMO_SE_DICE[Consecuencia(consecuencias[p.nombre])]}" for p in de_este_lado)
        notas.append(f"{', '.join(caso['lados'][lado])}: {detalle}")
    for a, b in iguales:
        notas.append(f"{a} y {b} son opuestas y terminaron igual: {COMO_SE_DICE[Consecuencia(consecuencias[a])]}")
    return {**resultado, "estado": "falla" if iguales else "pasa", "parejas": parejas, "iguales": iguales, "notas": notas}


def validar_veredicto_real(datos: Any) -> list[str]:
    """Problemas del veredicto del revisor de casos reales; vacía si es un veredicto completo."""
    if not isinstance(datos, dict):
        return ["la respuesta debe ser un objeto JSON"]
    problemas = []
    if not isinstance(datos.get("coincide"), bool):
        problemas.append("coincide debe ser true o false")
    for campo in ("reaccion_de_la_sintesis", "motivo"):
        if not isinstance(datos.get(campo), str) or not datos[campo].strip():
            problemas.append(f'falta "{campo}" con una frase')
    return problemas


def _revisar_contra_lo_real(texto_de_la_sintesis: str, real: dict, revisor) -> dict:
    """El revisor ve solo el resumen y lo que pasó de verdad: ni la pieza ni lo que hizo cada persona."""
    prompt = leer_texto(RAIZ / "prompts" / "revisor_reales.md")
    datos = revisor.json(
        prompt,
        rol="principal",
        max_tokens=TOPE_DE_TOKENS_DEL_REVISOR,
        reaccion_real=real["reaccion_dominante"],
        sintesis=texto_de_la_sintesis,
        coincide_si=real["coincide_si"],
        no_coincide_si=real["no_coincide_si"],
    )
    problemas = validar_veredicto_real(datos)
    if problemas:
        raise ErrorRevision("El veredicto del revisor no sirvió: " + "; ".join(problemas))
    return datos


def correr_reales(caso: dict, modelo, revisor=None, carpeta_grupos: Path | None = None) -> dict:
    """Criterio 6: la síntesis de un grupo fijo identifica la reacción dominante que se vio de verdad.

    Simula la publicación real frente al grupo del caso, hace la síntesis y un revisor barato
    la compara con lo que pasó. Si algo no se pudo medir es un `error` y no una `falla`, y se
    conserva lo ya pagado (la simulación y la síntesis, si salió).
    """
    grupo, resultado = _simular_del_caso(caso, modelo, carpeta_grupos)
    if resultado["estado"] == "error":
        return resultado
    simulacion = Simulacion.desde_dict(resultado["simulacion"])
    veredicto = None
    try:
        agregar_sintesis(simulacion, grupo, modelo)
        veredicto = _revisar_contra_lo_real(simulacion.sintesis["texto"], caso["real"], revisor)
    except (ErrorSintesis, ErrorRespuestaModelo, ErrorRevision) as error:
        resultado = {**resultado, "estado": "error", "error": f"No se pudo medir: {error}"}
    resultado = {**resultado, "simulacion": simulacion.a_dict(), "costo": simulacion.costo}
    if veredicto is None:
        return resultado
    notas = [
        f"La síntesis dice: {veredicto['reaccion_de_la_sintesis']}",
        f"{'Coincide' if veredicto['coincide'] else 'No coincide'} con lo real: {veredicto['motivo']}",
        f"Síntesis completa: {simulacion.sintesis['texto']}",
    ]
    if simulacion.sintesis["avisos"]:
        notas += [f"Ojo: {aviso}" for aviso in simulacion.sintesis["avisos"]]
    return {**resultado, "estado": "pasa" if veredicto["coincide"] else "falla", "veredicto": veredicto, "notas": notas}


TIPOS: dict[str, Callable[..., dict]] = {
    "diversidad": correr_diversidad,
    "atencion": correr_atencion,
    "sensibilidad": correr_sensibilidad,
    "reales": correr_reales,
}
# Cuánto cuesta una corrida de cada tipo y qué la compone, para anunciarlo antes de gastar.
COSTO_POR_CORRIDA = {
    "diversidad": (COSTO_GRUPO_ESTIMADO + COSTO_REVISION_ESTIMADO, "grupo nuevo + revisión"),
    "atencion": (COSTO_SIMULACION_ESTIMADO, "pre-lectura + simulación de un grupo fijo"),
    "sensibilidad": (COSTO_SIMULACION_ESTIMADO, "pre-lectura + simulación de un grupo fijo"),
    "reales": (
        COSTO_SIMULACION_ESTIMADO + COSTO_SINTESIS_ESTIMADO + COSTO_REVISION_DE_REALES_ESTIMADO,
        "pre-lectura + simulación de un grupo fijo + síntesis + revisión contra lo real",
    ),
}


def cargar_casos(tipo: str) -> list[dict]:
    return leer_json(RAIZ / "casos" / f"{tipo}.json")["casos"]


def describir(resultado: dict) -> list[str]:
    """Por qué falló una corrida, en frases (y, en los casos con grupo fijo, qué hizo cada persona)."""
    if resultado["estado"] == "error":
        return [resultado["error"]]
    if "notas" in resultado:
        return resultado["notas"]
    lineas = [f"{a} y {b} repiten valores y relación con la marca" for a, b in resultado["repetidas"]]
    for r in resultado["marcadas"]:
        if r["estereotipo"]:
            lineas.append(f"{r['nombre']} suena a estereotipo: {r.get('motivo', '')}")
        if r["misma_voz_que"]:
            lineas.append(f"{r['nombre']} suena a la misma voz que {r['misma_voz_que']}: {r.get('motivo', '')}")
    return lineas


def minimo_de_atencion(veces: int) -> int:
    """El criterio 4 pide 3 de 3: todas las corridas, no dos de cada tres."""
    return veces


# Cuántas corridas tienen que pasar para que el caso pase, según su criterio.
MINIMO_POR_TIPO: dict[str, Callable[[int], int]] = {
    "diversidad": minimo_para_pasar,
    "atencion": minimo_de_atencion,
    "sensibilidad": minimo_para_pasar,
    "reales": minimo_para_pasar,
}


def _contar_fallas(tipo: str, corridas: list[dict]) -> dict[str, int]:
    errores = sum(c["estado"] == "error" for c in corridas)
    falladas = sum(c["estado"] == "falla" for c in corridas)
    if tipo == "atencion":
        return {"nadie_sin_verla": falladas, "error": errores}
    if tipo == "sensibilidad":
        return {"parejas_iguales": falladas, "error": errores}
    if tipo == "reales":
        return {"no_coincide": falladas, "error": errores}
    return {
        "repetidas": sum(bool(c.get("repetidas")) for c in corridas),
        "estereotipo": sum(any(r["estereotipo"] for r in c.get("marcadas", [])) for c in corridas),
        "misma_voz": sum(any(r["misma_voz_que"] for r in c.get("marcadas", [])) for c in corridas),
        "error": errores,
    }


def resumir_caso(caso: dict, tipo: str, corridas: list[dict]) -> dict:
    veces = len(corridas)
    pasadas = sum(c["estado"] == "pasa" for c in corridas)
    minimo = MINIMO_POR_TIPO[tipo](veces)
    return {
        "id": caso["id"],
        "tipo": tipo,
        "publico": caso["publico"],
        "veces": veces,
        "pasadas": pasadas,
        "minimo": minimo,
        "pasa": pasadas >= minimo,
        "fallas": _contar_fallas(tipo, corridas),
        "corridas": corridas,
    }


def usd(monto: float) -> str:
    return f"US${monto:.2f}".replace(".", ",")


def _tipo_de_problema(texto: str) -> str:
    """El problema sin el nombre de la persona ni los números, para poder contarlos."""
    return re.sub(r"\d+", "#", re.sub(r"^[^:]{1,60}: ", "", texto))


def resumir_generacion(corridas: list[dict]) -> list[str]:
    """Por qué costó lo que costó generar los grupos, con lo registrado en cada corrida."""
    con_dato = [c for c in corridas if "generacion" in c]
    if not con_dato:
        return []
    salieron = [c for c in con_dato if "grupo" in c]
    abortadas = [c for c in con_dato if "grupo" not in c]
    intentos = [i for c in con_dato for i in c["generacion"]["intentos"]]
    # Cada intento es una llamada a `json()`, que por dentro puede repetirse si el JSON viene mal.
    reintentos_json = sum(c["generacion"]["llamadas"] - len(c["generacion"]["intentos"]) for c in salieron)
    lineas = [
        f"Generación: {len(salieron)} grupos salieron, {len(abortadas)} abortados; "
        f"{sum(c['generacion']['llamadas'] for c in con_dato)} llamadas en total."
    ]
    lineas.append(
        f"  Intentos con capas inválidas: {sum(bool(i['problemas']) for i in intentos)}; "
        f"con parejas repetidas: {sum(bool(i['repetidas']) for i in intentos)}; "
        f"reintentos internos por JSON mal formado (grupos que salieron): {reintentos_json}."
    )
    if abortadas:
        gastado = sum(c["generacion"]["usd"] for c in abortadas)
        lineas.append(f"  Los abortados gastaron {usd(gastado)} sin dar grupo.")
    motivos = collections.Counter(_tipo_de_problema(p) for i in intentos for p in i["problemas"])
    for motivo, veces in motivos.most_common(5):
        lineas.append(f"  {veces}× {motivo}")
    return lineas


def ruta_ultima(carpeta: Path) -> Path | None:
    corridas = sorted(carpeta.glob("corrida-*.json")) if carpeta.exists() else []
    return corridas[-1] if corridas else None


def comparar(nuevos: list[dict], anterior: Path | None, salida: Callable[[str], None]) -> None:
    """Caso por caso contra la corrida anterior. Solo mira los casos de esta corrida."""
    if anterior is None:
        salida("\nNo hay corrida anterior. Esta queda como línea base.")
        return
    datos_previos = leer_json(anterior)
    previos = {r["id"]: r for r in datos_previos["resultados"]}
    salida(f"\nCOMPARACIÓN contra {anterior.name}")
    if datos_previos.get("metodo_revision", "un-orden") != METODO_REVISION:
        salida("  Ojo: esa corrida se revisó con otro método; las diferencias no se pueden comparar caso por caso.")
    cambios = 0
    for nuevo in nuevos:
        viejo = previos.get(nuevo["id"])
        if viejo is None:
            salida(f"  NUEVO    {nuevo['id']}")
            continue
        antes = f"{viejo['pasadas']}/{viejo['veces']}"
        ahora = f"{nuevo['pasadas']}/{nuevo['veces']}"
        if (viejo["pasadas"], viejo["veces"], viejo["fallas"]) == (nuevo["pasadas"], nuevo["veces"], nuevo["fallas"]):
            salida(f"  IGUAL    {nuevo['id']}: {ahora}")
            continue
        cambios += 1
        salida(f"  CAMBIÓ   {nuevo['id']}: antes {antes}, ahora {ahora}")
        for clave in nuevo["fallas"]:
            if viejo["fallas"].get(clave) != nuevo["fallas"][clave]:
                salida(f"           {clave}: {viejo['fallas'].get(clave, 0)} → {nuevo['fallas'][clave]} corridas")
    salida(f"{cambios} de {len(nuevos)} casos cambiaron. Un cambio de 1 o 2 casos entre corridas es ruido.")


def _modelos_desde_env() -> tuple[Modelo, Modelo]:
    """El modelo que genera y el revisor, cada uno con su propio contador de costo."""
    load_dotenv(RAIZ / ".env")
    try:
        generador = Modelo.desde_env()
        id_revisor = os.environ["MODEL_REVISOR"]
    except KeyError as falta:
        raise SystemExit(f"Error: falta {falta} en el .env (mira .env.example).") from None
    # El revisor usa el mismo cliente con otro modelo: se le pone en el rol principal.
    revisor = Modelo(
        api_key=os.environ["API_KEY"],
        base_url=os.environ["PROVEEDOR_URL"],
        modelo_principal=id_revisor,
        modelo_personas=id_revisor,
    )
    return generador, revisor


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="evaluar", description="Banco de pruebas de Previa.ai (llama al modelo real).")
    parser.add_argument("--solo", help=f"Tipos de caso, separados por coma. Disponibles: {', '.join(TIPOS)}")
    parser.add_argument("--caso", help="Solo el caso con este id")
    parser.add_argument("--veces", type=int, default=1, help="Repeticiones por caso (usa 3 para concluir algo)")
    parser.add_argument("--comparar", action="store_true", help="Compara contra la corrida anterior")
    parser.add_argument("--si", action="store_true", help="No pedir confirmación del costo")
    return parser


def main(
    argv=None,
    *,
    modelo=None,
    revisor=None,
    entrada=input,
    salida=print,
    carpeta_resultados: Path | None = None,
    carpeta_grupos: Path | None = None,
) -> int:
    args = _parser().parse_args(argv)
    carpeta = carpeta_resultados or RAIZ / "resultados"
    if args.veces < 1:
        salida("Error: --veces debe ser al menos 1.")
        return 1

    tipos = [t.strip() for t in args.solo.split(",")] if args.solo else list(TIPOS)
    desconocidos = [t for t in tipos if t not in TIPOS]
    if desconocidos:
        salida(f"Error: no existe el tipo {', '.join(desconocidos)}. Disponibles: {', '.join(TIPOS)}.")
        return 1

    seleccion = [(tipo, caso) for tipo in tipos for caso in cargar_casos(tipo)]
    if args.caso:
        seleccion = [(t, c) for t, c in seleccion if c["id"] == args.caso]
        if not seleccion:
            salida(f"Error: no existe el caso {args.caso!r} en {', '.join(tipos)}.")
            return 1

    # Todo lo que puede fallar sin gastar se revisa antes de preguntar por el gasto.
    problemas = [f"{caso['id']}: {p}" for tipo, caso in seleccion for p in validar_caso(tipo, caso, carpeta_grupos)]
    if problemas:
        salida("Error: hay casos que no se pueden correr, y no se gastó nada.")
        for problema in problemas:
            salida(f"  - {problema}")
        return 1

    total = len(seleccion) * args.veces
    por_tipo = collections.Counter(tipo for tipo, _ in seleccion)
    estimado = sum(COSTO_POR_CORRIDA[tipo][0] * n * args.veces for tipo, n in por_tipo.items())
    salida(f"{len(seleccion)} casos × {args.veces} veces = {total} corridas.")
    salida(f"Costo estimado: ~{usd(estimado)} (medido el 28/09/2026 y el 30/09/2026):")
    for tipo, n in por_tipo.items():
        costo, componentes = COSTO_POR_CORRIDA[tipo]
        salida(f"  {tipo}: {n * args.veces} corridas × ~{usd(costo)} ({componentes})")
    if args.veces < 3:
        salida("Ojo: con menos de 3 veces el resultado es ruido; sirve para revisar que corra, no para concluir.")
    if not args.si:
        respuesta = entrada("¿Sigo? [s/N] ").strip().lower()
        if respuesta not in ("s", "si", "sí"):
            salida("Cancelado. No se gastó nada.")
            return 0

    if modelo is None or revisor is None:
        modelo, revisor = _modelos_desde_env()

    resumenes = []
    hecho = 0
    for tipo, caso in seleccion:
        corridas = []
        for n in range(1, args.veces + 1):
            hecho += 1
            salida(f"[{hecho}/{total}] {caso['id']} #{n} ...")
            inicio = time.time()
            resultado = TIPOS[tipo](caso, modelo, revisor, carpeta_grupos)
            corridas.append(resultado)
            marca = {"pasa": "PASA", "falla": "FALLA", "error": "ERROR"}[resultado["estado"]]
            salida(f"    {marca} ({time.time() - inicio:.0f} s)")
            for linea in describir(resultado):
                salida(f"    - {linea}")
        resumenes.append(resumir_caso(caso, tipo, corridas))

    salida("\nRESULTADO")
    for r in resumenes:
        veredicto = "PASA" if r["pasa"] else "FALLA"
        salida(f"  {veredicto}  {r['id']}: {r['pasadas']} de {r['veces']} corridas (mínimo {r['minimo']})")
    for linea in resumir_generacion([c for r in resumenes for c in r["corridas"]]):
        salida(linea if linea.startswith("  ") else f"\n{linea}")
    salida(f"\nGeneración: {modelo.costo}")
    salida(f"Revisor:    {revisor.costo}")
    salida(f"Total: {usd(modelo.costo.usd + revisor.costo.usd)}")

    # La comparación va antes de guardar: si no, se compararía contra sí misma.
    anterior = ruta_ultima(carpeta)
    if args.comparar:
        comparar(resumenes, anterior, salida)

    sello = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    ruta = carpeta / f"corrida-{sello}.json"
    escribir_json(
        ruta,
        {"fecha": sello, "veces": args.veces, "metodo_revision": METODO_REVISION, "resultados": resumenes},
    )
    salida(f"Corrida guardada en {ruta}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
