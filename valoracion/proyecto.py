# -*- coding: utf-8 -*-
"""Archivo de proyecto (.vcursos): formato 2 y conversión automática desde el formato 1 (2.1.0).

El formato 2 conserva las claves del formato 1 («config» y «aspirantes» con sus «cursos») y añade el
baremo del proceso, de modo que la 2.1.0 todavía puede abrir un proyecto guardado con la 3.0 (ignora
lo que no conoce). Antes de convertir un proyecto del formato 1 se guarda una copia intacta junto al
original. Un archivo de un formato posterior se avisa y no se abre ni se modifica.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import shutil

from .baremo import modelo as bm
from .baremo import plantillas

FORMATO = 2
EXTENSION = ".vcursos"


class ProyectoPosterior(Exception):
    """El archivo es de una versión posterior de la aplicación: no se abre para no estropearlo."""


class ProyectoNoValido(Exception):
    pass


def version_de(d: dict) -> int:
    v = d.get("version", 1)
    if not isinstance(v, int) or v < 1:
        raise ProyectoNoValido("El archivo no indica una versión de formato válida.")
    return v


def comprobar_version(d: dict):
    v = version_de(d)
    if v > FORMATO:
        app = d.get("app") or "posterior"
        raise ProyectoPosterior(f"Este proyecto se guardó con una versión posterior de la aplicación ({app}, formato {v}). "
                                f"Esta versión solo admite hasta el formato {FORMATO}. El archivo no se ha abierto ni "
                                f"modificado: actualiza la aplicación para abrirlo.")
    return v


def convertir_v1(d: dict) -> dict:
    """Proyecto del formato 1 al 2: mismos datos y un baremo «Formación» con los mismos parámetros."""
    v2 = dict(d)
    v2["version"] = FORMATO
    v2["baremo"] = plantillas.desde_config_2_1_0(d.get("config") or {}).to_dict()
    v2["convertido_desde"] = {"formato": 1, "app": d.get("app", ""),
                              "fecha": _dt.datetime.now().strftime("%d/%m/%Y %H:%M")}
    return v2


def normalizar(d: dict) -> dict:
    """Cualquier formato admitido a formato 2 (en memoria, sin tocar archivos)."""
    if not isinstance(d, dict) or not isinstance(d.get("aspirantes", []), list):
        raise ProyectoNoValido("El archivo no tiene la estructura de un proyecto.")
    v = comprobar_version(d)
    if v == 1:
        return convertir_v1(d)
    if "baremo" not in d:
        raise ProyectoNoValido("Al proyecto le falta el baremo.")
    bm.Baremo.from_dict(d["baremo"])  # valida la estructura y las cifras
    return d


def ruta_copia(ruta: str) -> str:
    base, ext = os.path.splitext(ruta)
    candidata = f"{base} (copia 2.1.0){ext}"
    n = 2
    while os.path.exists(candidata):
        candidata = f"{base} (copia 2.1.0, {n}){ext}"
        n += 1
    return candidata


def _misma_copia(ruta: str) -> str:
    """Copia ya hecha y con el mismo contenido (abrir dos veces el mismo proyecto no duplica la copia)."""
    base, ext = os.path.splitext(ruta)
    try:
        with open(ruta, "rb") as f:
            original = f.read()
    except OSError:
        return ""
    for nombre in sorted(os.listdir(os.path.dirname(ruta) or ".")):
        cand = os.path.join(os.path.dirname(ruta), nombre)
        if nombre.startswith(os.path.basename(base) + " (copia 2.1.0") and nombre.endswith(ext):
            try:
                with open(cand, "rb") as f:
                    if f.read() == original:
                        return cand
            except OSError:
                pass
    return ""


def leer(ruta: str):
    """Lee un proyecto de disco. Devuelve (datos en formato 2, ruta de la copia del original o "").

    Si el archivo es del formato 1 se guarda antes una copia intacta junto al original. El original no
    se modifica hasta que se guarde el proyecto.
    """
    try:
        with open(ruta, encoding="utf-8") as f:
            d = json.load(f)
    except ValueError as e:
        raise ProyectoNoValido(f"El archivo no es un proyecto válido: {e}") from None
    if not isinstance(d, dict):
        raise ProyectoNoValido("El archivo no tiene la estructura de un proyecto.")
    v = comprobar_version(d)
    copia = ""
    if v == 1:
        copia = _misma_copia(ruta)
        if not copia:
            copia = ruta_copia(ruta)
            shutil.copy2(ruta, copia)
    d = normalizar(d)
    if copia:
        d["convertido_desde"]["copia"] = os.path.basename(copia)
    return d, copia


def datos(app: str, config: dict, baremo: bm.Baremo, aspirantes: list, extra: dict = None) -> dict:
    """Contenido del archivo en formato 2."""
    d = {"version": FORMATO, "app": app, "config": config, "baremo": baremo.to_dict(),
         "aspirantes": [a.to_dict() for a in aspirantes]}
    if extra:
        d.update({k: v for k, v in extra.items() if k not in d})
    return d
