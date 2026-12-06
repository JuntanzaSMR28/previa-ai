"""Puente con la interfaz web: lee una petición JSON por stdin y devuelve la respuesta por stdout.

La web (las rutas de `web/src/app/api/`) lo corre como `python -m previa.puente` desde la raíz del
repositorio. Por stdout sale un solo JSON y nada más; los avisos de avance ("Leyendo la
pieza...") van por stderr para no ensuciarlo. En todas las acciones se valida lo que puede
fallar sin gastar antes de llamar al modelo.

La petición dice qué hacer en "accion"; sin ella, se simula (así llegaban las peticiones antes
de que hubiera más de una acción, y siguen sirviendo igual).

"simular" hace lo mismo que `previa.py simular` y guarda la corrida aunque la síntesis falle,
porque las reacciones ya se pagaron. Trae la pieza y un grupo, guardado o por armar:

    {"pieza": "...", "canal": "whatsapp", "visual": "...",      (visual es opcional)
     "grupo": "mamas-medellin"}                                  un grupo guardado, o
     "publico": "...", "marca": "...", "relacion": "..."}        uno nuevo (marca y relacion opcionales)

y responde `{"ok": true, "simulacion", "grupo", "costo_grupo", "sin_sintesis", "etiquetas"}`.
`costo_grupo` es lo que costó armar el grupo nuevo (null con un grupo guardado): el costo de la
simulación no lo incluye, y la web lo necesita para mostrar lo que de verdad se gastó.

"proponer_panel" corre el agente estratega (`previa.estratega`): lee la pieza antes de simular
y propone en qué ciudad, qué público y cómo se reparten las personas por zonas, para que la
agencia no tenga que escribir el público a mano. Marca y ciudad son pistas opcionales:

    {"accion": "proponer_panel", "pieza": "...", "canal": "whatsapp",
     "visual": "...", "marca": "...", "ciudad": "..."}             (las tres últimas, opcionales)

y responde `{"ok": true, "propuesta", "costo"}`, con lo que costó proponerlo y nada más: una
llamada, y hasta cuatro si hubo que corregir la propuesta o el modelo devolvió un JSON roto (cada
intento se paga).

Si algo falla, la respuesta es `{"ok": false, "error", "codigo"}`. El código dice de quién es la
falla: `entrada` (la petición, antes de gastar; también una acción que no existe),
`configuracion` (el .env, o el proveedor que rechaza la llave, el saldo o el modelo; sin gasto),
`modelo` (ya con gasto) o `interno`.
"""

from __future__ import annotations

import json
import os
import sys
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, TextIO

from dotenv import load_dotenv

from previa.almacen import RAIZ, guardar_simulacion
from previa.estratega import ErrorEstratega, proponer_panel
from previa.modelo import ErrorConfiguracionModelo, ErrorRespuestaModelo, Modelo
from previa.personas import ErrorGrupo, Grupo, cargar_grupo, generar_grupo, guardar_grupo
from previa.simulacion import (
    COMO_SE_DICE,
    ETIQUETAS_DE_LECTURA,
    PREGUNTAS_DE_LECTURA,
    Consecuencia,
    ErrorSimulacion,
    Pieza,
    cargar_canales,
    correr_simulacion,
    foto_del_costo,
)
from previa.sintesis import ErrorSintesis, agregar_sintesis

# Primero los grupos de quien usa Previa; después los fijos del banco, que sirven para probar.
CARPETAS_DE_GRUPOS = (RAIZ / "grupos", RAIZ / "casos" / "grupos")
ACCIONES = ("simular", "proponer_panel", "obtener_reputacion")


class ErrorPuente(Exception):
    """Una falla con su código, para que la web sepa cómo contestar."""

    def __init__(self, mensaje: str, codigo: str) -> None:
        super().__init__(mensaje)
        self.codigo = codigo


def etiquetas() -> dict[str, Any]:
    """Cómo se dicen hacia afuera las consecuencias, las preguntas y los canales.

    Viajan en cada respuesta para que la web no copie estos textos y se desalinee del motor.
    """
    return {
        "consecuencias": {c.value: COMO_SE_DICE[c] for c in Consecuencia},
        "lectura": [{"clave": clave, "pregunta": ETIQUETAS_DE_LECTURA[clave]} for clave in PREGUNTAS_DE_LECTURA],
        "canales": {clave: canal["nombre"] for clave, canal in cargar_canales()["canales"].items()},
    }


def _texto_opcional(peticion: dict[str, Any], campo: str) -> str | None:
    valor = peticion.get(campo)
    if valor is None:
        return None
    if not isinstance(valor, str):
        raise ErrorPuente(f"{campo} debe ser texto.", "entrada")
    return valor.strip() or None


def _leer_pieza(peticion: Any) -> Pieza:
    """La pieza, el canal y la imagen; lo mismo para todas las acciones."""
    if not isinstance(peticion, dict):
        raise ErrorPuente("La petición debe ser un objeto JSON.", "entrada")
    texto, canal = peticion.get("pieza"), peticion.get("canal")
    if not isinstance(texto, str) or not isinstance(canal, str):
        raise ErrorPuente("La petición debe traer la pieza y el canal como texto.", "entrada")
    formato = _texto_opcional(peticion, "formato")
    emisor = _texto_opcional(peticion, "emisor")
    es_pauta_val = peticion.get("es_pauta", True)
    es_pauta = bool(es_pauta_val) if isinstance(es_pauta_val, bool) else True
    try:
        return Pieza(
            texto, canal, _texto_opcional(peticion, "visual"), formato=formato, es_pauta=es_pauta, emisor=emisor
        )
    except ErrorSimulacion as error:
        raise ErrorPuente(str(error), "entrada") from None


def _citas_opcionales(peticion: dict[str, Any]) -> list[str] | None:
    valor = peticion.get("citas_reales")
    if valor is None:
        return None
    if not isinstance(valor, list) or not all(isinstance(c, str) for c in valor):
        raise ErrorPuente("citas_reales debe ser una lista de textos.", "entrada")
    limpias = [c.strip() for c in valor if c.strip()]
    return limpias or None


def _leer_peticion(
    peticion: Any,
) -> tuple[Pieza, str | None, str | None, str | None, str | None, list[str] | None, str | None]:
    """La pieza y de dónde sale el grupo; todo lo que se puede revisar sin llamar al modelo."""
    pieza = _leer_pieza(peticion)
    grupo, publico = _texto_opcional(peticion, "grupo"), _texto_opcional(peticion, "publico")
    if bool(grupo) == bool(publico):
        raise ErrorPuente("Di un grupo guardado (grupo) o un público para armar uno (publico), uno de los dos.", "entrada")
    afinidad = _texto_opcional(peticion, "afinidad")
    if afinidad and afinidad.lower() not in ("mixto", "afines", "frio"):
        raise ErrorPuente("afinidad debe ser 'mixto', 'afines' o 'frio'.", "entrada")
    return (
        pieza,
        grupo,
        publico,
        _texto_opcional(peticion, "marca"),
        _texto_opcional(peticion, "relacion"),
        _citas_opcionales(peticion),
        afinidad.lower() if afinidad else None,
    )


def _buscar_grupo(nombre: str, carpetas: tuple[Path, ...]) -> Grupo:
    for carpeta in carpetas:
        if (carpeta / f"{nombre}.json").exists():
            return cargar_grupo(nombre, carpeta)
    # Sin encontrarlo, `cargar_grupo` da el error de siempre (y rechaza nombres que no son de grupo).
    return cargar_grupo(nombre, carpetas[0])


# Las que lee `Modelo.desde_env`. .env.example las trae vacías: vacía es lo mismo que ausente.
VARIABLES_DEL_MODELO = ("API_KEY", "PROVEEDOR_URL", "MODEL_PRINCIPAL", "MODEL_PERSONAS")


def _modelo_desde_env() -> Modelo:
    load_dotenv(RAIZ / ".env")
    for variable in VARIABLES_DEL_MODELO:
        if not os.environ.get(variable, "").strip():
            raise ErrorPuente(f"Falta {variable} en el .env (mira .env.example).", "configuracion")
    return Modelo.desde_env()


def _gasto_desde(antes: dict[str, Any], modelo: Any) -> dict[str, Any]:
    """Lo que gastó el modelo desde la foto `antes`, aunque ya trajera gasto anterior."""
    despues = foto_del_costo(modelo)
    gasto = {clave: despues[clave] - antes[clave] for clave in despues}
    gasto["usd"] = round(gasto["usd"], 6)
    return gasto


def responder(
    peticion: Any,
    modelo: Any = None,
    *,
    avisar: Callable[[str], None] = lambda texto: None,
    carpetas_de_grupos: tuple[Path, ...] = CARPETAS_DE_GRUPOS,
    carpeta_simulaciones: Path | None = None,
) -> dict[str, Any]:
    """Corre la simulación pedida y la devuelve como diccionario; nunca lanza por una falla esperada.

    `modelo` y las carpetas se pueden cambiar para probar sin red ni disco real. Un grupo nuevo
    se guarda en la primera de `carpetas_de_grupos`, para poder volver a usarlo.
    """
    try:
        pieza, nombre, publico, marca, relacion, citas_reales, afinidad = _leer_peticion(peticion)
        grupo = None
        if nombre:
            try:
                grupo = _buscar_grupo(nombre, carpetas_de_grupos)
            except ErrorGrupo as error:
                raise ErrorPuente(str(error), "entrada") from None
        modelo = modelo or _modelo_desde_env()

        # De aquí en adelante ya se gasta: una falla es del modelo, no de la petición.
        costo_grupo = None
        try:
            if grupo is None:
                avisar("Armando el grupo...")
                antes = foto_del_costo(modelo)
                nuevo = f"web-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
                if not relacion and not citas_reales and marca:
                    from previa.reputacion import formatear_relacion_marca, obtener_reputacion_marca
                    try:
                        ciudad_marca = peticion.get("ciudad") if isinstance(peticion, dict) else None
                        modo_rep = "real" if hasattr(modelo, "cliente") else "mock"
                        exp = obtener_reputacion_marca(
                            marca,
                            ciudad_marca or "Medellín",
                            modo=modo_rep,
                            modelo=modelo if modo_rep == "real" else None,
                        )
                        relacion = formatear_relacion_marca(exp)
                    except Exception:
                        pass
                if afinidad and afinidad != "mixto":
                    from previa.reputacion import formatear_afinidad
                    bloque_afinidad = formatear_afinidad(afinidad)
                    relacion = f"{bloque_afinidad}\n\n{relacion}" if relacion else bloque_afinidad
                grupo = generar_grupo(
                    nuevo,
                    publico,
                    modelo,
                    marca=marca,
                    relacion_marca=relacion,
                    citas_reales=citas_reales,
                )
                guardar_grupo(grupo, carpetas_de_grupos[0])
                costo_grupo = _gasto_desde(antes, modelo)
            sim = correr_simulacion(grupo, pieza, modelo, avisar=avisar)
        except ErrorConfiguracionModelo as error:
            raise ErrorPuente(str(error), "configuracion") from None
        except (ErrorGrupo, ErrorSimulacion, ErrorRespuestaModelo) as error:
            raise ErrorPuente(str(error), "modelo") from None

        # Igual que en la CLI: si la síntesis falla, lo ya pagado se guarda y se avisa.
        sin_sintesis = None
        if sim.reacciones:
            try:
                agregar_sintesis(sim, grupo, modelo, avisar=avisar)
            except (ErrorSintesis, ErrorRespuestaModelo) as error:
                sin_sintesis = str(error)
        sim.id = guardar_simulacion(sim.a_dict(), carpeta_simulaciones).stem
    except ErrorPuente as error:
        return {"ok": False, "error": str(error), "codigo": error.codigo}
    return {
        "ok": True,
        "simulacion": sim.a_dict(),
        "grupo": grupo.a_dict(),
        "costo_grupo": costo_grupo,
        "sin_sintesis": sin_sintesis,
        "etiquetas": etiquetas(),
    }


def responder_estratega(
    peticion: Any, modelo: Any = None, *, avisar: Callable[[str], None] = lambda texto: None
) -> dict[str, Any]:
    """Propone el panel para la pieza pedida y lo devuelve con su costo; nunca lanza por una falla esperada.

    El costo es el de esta propuesta sola (con sus reintentos, si los hubo), aunque `modelo` ya
    traiga gasto anterior: la web lo muestra aparte del de la simulación que viene después.
    """
    try:
        pieza = _leer_pieza(peticion)
        marca, ciudad = _texto_opcional(peticion, "marca"), _texto_opcional(peticion, "ciudad")
        enfoque_nse = _texto_opcional(peticion, "enfoque_nse")
        sondear_reputacion = bool(peticion.get("sondear_reputacion", False)) if isinstance(peticion, dict) else False
        modelo = modelo or _modelo_desde_env()

        # De aquí en adelante ya se gasta: una falla es del modelo, no de la petición.
        antes = foto_del_costo(modelo)
        avisar("Leyendo el copy para proponer el panel...")
        try:
            propuesta = proponer_panel(
                pieza,
                modelo,
                marca=marca,
                ciudad=ciudad,
                enfoque_nse=enfoque_nse,
                sondear_reputacion=sondear_reputacion,
            )
        except ErrorConfiguracionModelo as error:
            raise ErrorPuente(str(error), "configuracion") from None
        except (ErrorEstratega, ErrorRespuestaModelo) as error:
            raise ErrorPuente(str(error), "modelo") from None
        costo = _gasto_desde(antes, modelo)
    except ErrorPuente as error:
        return {"ok": False, "error": str(error), "codigo": error.codigo}
    return {"ok": True, "propuesta": propuesta.a_dict(), "costo": costo}


def responder_reputacion(
    peticion: Any,
    modelo: Any = None,
    *,
    avisar: Callable[[str], None] = lambda texto: None,
    carpeta_marcas: Path | None = None,
) -> dict[str, Any]:
    """Consulta o sondea la reputación y memoria viva de una marca en redes sociales."""
    try:
        if not isinstance(peticion, dict):
            raise ErrorPuente("La petición debe ser un objeto JSON.", "entrada")
        marca = _texto_opcional(peticion, "marca")
        if not marca:
            raise ErrorPuente("La petición debe incluir el nombre de la marca (marca).", "entrada")
        ciudad = _texto_opcional(peticion, "ciudad") or "Medellín"
        forzar_refresco = bool(peticion.get("forzar_refresco", False))

        from previa.reputacion import obtener_reputacion_marca

        if modelo is None:
            try:
                modelo = _modelo_desde_env()
                modo = "real"
            except Exception:
                modelo = None
                modo = "mock"
        else:
            modo = "mock" if not hasattr(modelo, "proveedor") else "real"

        expediente = obtener_reputacion_marca(
            marca,
            ciudad,
            forzar_refresco=forzar_refresco,
            modo=modo,
            modelo=modelo,
            carpeta=carpeta_marcas,
        )
    except ErrorPuente as error:
        return {"ok": False, "error": str(error), "codigo": error.codigo}
    except Exception as error:
        return {"ok": False, "error": f"Falla inesperada al consultar reputación: {error}", "codigo": "interno"}
    return {"ok": True, "expediente": expediente.a_dict()}


def atender(
    peticion: Any, modelo: Any = None, *, avisar: Callable[[str], None] = lambda texto: None, **carpetas: Any
) -> dict[str, Any]:
    """Manda la petición a su acción. Sin "accion" se simula, como antes de que hubiera otras.

    Una acción que no existe es de entrada y no llega al modelo: adivinar cuál se quiso decir
    podría gastar en algo que nadie pidió.
    """
    accion = peticion.get("accion") if isinstance(peticion, dict) else None
    if accion is None or accion == "simular":
        return responder(peticion, modelo, avisar=avisar, **carpetas)
    if accion == "proponer_panel":
        return responder_estratega(peticion, modelo, avisar=avisar)
    if accion == "obtener_reputacion":
        return responder_reputacion(
            peticion, modelo, avisar=avisar, carpeta_marcas=carpetas.get("carpeta_marcas")
        )
    return {
        "ok": False,
        "error": f"Acción desconocida: {accion!r}. Las que hay: {', '.join(ACCIONES)}.",
        "codigo": "entrada",
    }


def main(
    entrada: TextIO | None = None,
    salida: TextIO | None = None,
    avisos: TextIO | None = None,
    *,
    modelo: Any = None,
    **carpetas: Any,
) -> int:
    """Lee la petición, responde con un solo JSON y devuelve 0 si salió bien o 1 si no."""
    entrada, salida, avisos = entrada or sys.stdin, salida or sys.stdout, avisos or sys.stderr

    def avisar(texto: str) -> None:
        print(texto, file=avisos, flush=True)

    try:
        peticion = json.loads(entrada.read())
    # ValueError cubre el JSON roto y los bytes que no son UTF-8; RecursionError, un JSON anidado sin
    # fin. Las tres son de la petición, y la web necesita su JSON de vuelta también en esos casos.
    except (ValueError, RecursionError):
        respuesta: dict[str, Any] = {"ok": False, "error": "La petición no es JSON válido.", "codigo": "entrada"}
    else:
        try:
            respuesta = atender(peticion, modelo, avisar=avisar, **carpetas)
        except Exception as error:  # noqa: BLE001 — la web siempre necesita un JSON de vuelta
            traceback.print_exc(file=avisos)
            respuesta = {"ok": False, "error": f"Falla inesperada del motor: {error}", "codigo": "interno"}
    salida.write(json.dumps(respuesta, ensure_ascii=False))
    salida.flush()
    return 0 if respuesta["ok"] else 1


if __name__ == "__main__":
    for flujo in (sys.stdin, sys.stdout, sys.stderr):
        flujo.reconfigure(encoding="utf-8")
    sys.exit(main())
