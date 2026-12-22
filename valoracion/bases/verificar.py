# -*- coding: utf-8 -*-
"""Comprobaciones de citas y cifras contra el texto de las bases.

Se compara por palabras y cifras, sin tener en cuenta mayúsculas, tildes, signos ni saltos de línea,
porque el texto de un PDF trae cortes y espacios que no se ven en pantalla ("1 ECST= 25 HORAS" y
"1 ECST = 25 horas" son la misma cita). Las cifras se comparan como cifras: 17,5 aparece en
"17,5", "17.5" o "17,50"; 2 aparece en "2" o en "dos".
"""
from __future__ import annotations

import re
import unicodedata
from decimal import Decimal

_NUM = r"\d+(?:[.,´'’]\d+)*"
_TOKEN = re.compile(_NUM + r"|[a-z]+")
_PALABRAS_NUMERO = {
    "cero": 0, "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7,
    "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15,
    "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veinticinco": 25,
    "treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90,
    "cien": 100, "ciento": 100,
}


def _sin_tildes(t: str) -> str:
    t = unicodedata.normalize("NFKD", t)
    return "".join(ch for ch in t if not unicodedata.combining(ch))


def tokens(texto: str) -> list:
    """Palabras y cifras del texto, en minúsculas y sin tildes. Une las palabras partidas con guion al
    final de línea ("biblio-\\nteconomía")."""
    t = _sin_tildes((texto or "").lower())
    t = re.sub(r"(?<=[a-z])-\s*\n\s*(?=[a-z])", "", t)
    out = []
    for tok in _TOKEN.findall(t):
        if tok[0].isdigit():
            tok = re.sub(r"[.,´'’]", ",", tok)
        out.append(tok)
    return out


def normalizar(texto: str) -> str:
    return " ".join(tokens(texto))


def _cifras(tok: str) -> set:
    """Valores que puede representar una cifra escrita: "1,095" es 1,095 o 1095 (punto de millares)."""
    if tok in _PALABRAS_NUMERO:
        return {Decimal(_PALABRAS_NUMERO[tok])}
    if not tok[0].isdigit():
        return set()
    partes = tok.split(",")
    vals = set()
    try:
        if len(partes) == 1:
            vals.add(Decimal(partes[0]))
        elif len(partes) == 2:
            vals.add(Decimal(partes[0] + "." + partes[1]))
        if all(len(p) == 3 for p in partes[1:]):
            vals.add(Decimal("".join(partes)))
    except Exception:
        pass
    return vals


def cifras_de(texto: str) -> set:
    """Todas las cifras que aparecen en un texto, como Decimal."""
    out = set()
    for tok in tokens(texto):
        out |= _cifras(tok)
    return out


def cifra_en(texto: str, valor) -> bool:
    """¿Aparece la cifra en el texto? Compara valores, no escrituras (17,50 = 17,5)."""
    if valor is None:
        return True
    v = Decimal(str(valor))
    return any(x == v for x in cifras_de(texto))


def paginas_con(doc, cita_texto: str) -> list:
    """Páginas del documento que contienen la cita (también si empieza en una y acaba en la siguiente)."""
    aguja = normalizar(cita_texto)
    if not aguja:
        return []
    aguja = f" {aguja} "
    norm = [f" {normalizar(p)} " for p in doc.paginas]
    out = [i + 1 for i, p in enumerate(norm) if aguja in p]
    if not out:
        for i in range(len(norm) - 1):
            if aguja in norm[i] + norm[i + 1].lstrip():
                out.append(i + 1)
    return out


def base_en_documento(doc, base: str) -> bool:
    """¿Aparece el número de base ("6.2", "V.A.3") en algún sitio del documento?"""
    if not base:
        return True
    aguja = normalizar(base)
    return bool(aguja) and any(f" {aguja} " in f" {normalizar(p)} " for p in doc.paginas)
