# -*- coding: utf-8 -*-
"""Comprobaciones al configurar un baremo. Solo avisan: nunca corrigen nada."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from . import criterios as crit
from . import modelo as m
from .calculo import es


@dataclass
class Aviso:
    clave: str          # suma_topes, tope_inalcanzable, tramos_hueco, tramos_solape, falta_cifra, criterio, ...
    texto: str
    donde: str = ""     # apartado o regla afectada
    grave: bool = True  # False: recomendación (p. ej. falta la cita de las bases)


def _maximo_regla(r: m.Regla) -> Optional[Decimal]:
    """Máximo que puede dar una regla, o None si no tiene límite (por unidad sin tope)."""
    if r.forma == m.POR_TABLA:
        valores = sorted((v.valor for v in r.tabla), reverse=True)
        n = 1 if r.seleccion == m.MEJOR else (r.n_mejores if r.seleccion == m.N_MEJORES else r.max_elementos)
        maximo = sum(valores[:n], Decimal(0)) if n is not None else None
    elif r.forma == m.POR_TRAMOS:
        mayor = max((t.valor for t in r.tramos), default=Decimal(0))
        n = 1 if r.seleccion == m.MEJOR else (r.n_mejores if r.seleccion == m.N_MEJORES else r.max_elementos)
        maximo = mayor * n if n is not None else None
    elif r.forma == m.POR_ELEMENTO:
        n = 1 if r.seleccion == m.MEJOR else (r.n_mejores if r.seleccion == m.N_MEJORES else r.max_elementos)
        maximo = (r.valor or Decimal(0)) * n if n is not None else None
    else:
        maximo = None
    if r.tope is not None:
        maximo = r.tope if maximo is None else min(maximo, r.tope)
    return maximo


def _maximo_apartado(a: m.Apartado) -> Optional[Decimal]:
    partes = [_maximo_regla(r) for r in a.reglas] + [_maximo_apartado(h) for h in a.apartados]
    maximo = None if any(p is None for p in partes) else sum(partes, Decimal(0))
    if a.tope is not None:
        maximo = a.tope if maximo is None else min(maximo, a.tope)
    return maximo


def _comprobar_suma(nombre: str, tope: Optional[Decimal], hijos: list, avisos: list):
    if tope is None or not hijos:
        return
    sin_tope = [h.nombre or "(sin nombre)" for h in hijos if h.tope is None]
    if sin_tope:
        avisos.append(Aviso("suma_topes", f"No se puede comprobar si los topes suman {es(tope)}: "
                                          f"sin tope en {', '.join(sin_tope)}.", nombre, grave=False))
        return
    suma = sum((h.tope for h in hijos), Decimal(0))
    if suma != tope:
        avisos.append(Aviso("suma_topes", f"Los topes de los apartados suman {es(suma)} y el tope {nombre} es "
                                          f"{es(tope)}.", nombre))


def _comprobar_tramos(r: m.Regla, donde: str, avisos: list):
    tramos = sorted(r.tramos, key=lambda t: (t.desde is not None, t.desde or 0))
    for a, b in zip(tramos, tramos[1:]):
        if a.hasta is None or (b.desde is not None and a.hasta >= b.desde):
            avisos.append(Aviso("tramos_solape", f"Los tramos «{es(a.desde)} a {es(a.hasta) or 'más'}» y «{es(b.desde)} "
                                                 f"a {es(b.hasta) or 'más'}» se solapan.", donde))
        elif b.desde is not None and b.desde > a.hasta:
            hueco = "un valor intermedio" if b.desde - a.hasta <= 1 else "los valores intermedios"
            avisos.append(Aviso("tramos_hueco", f"Entre {es(a.hasta)} y {es(b.desde)} hay un hueco: {hueco} "
                                                f"(por ejemplo {es((a.hasta + b.desde) / 2)}) no cae en ningún tramo.",
                                donde))


def comprobar(baremo: m.Baremo) -> list:
    avisos = []
    _comprobar_suma("del concurso", baremo.total if baremo.total is not None else baremo.tope_global(),
                    baremo.apartados, avisos)
    if baremo.total is not None and baremo.tope_global() is not None and baremo.tope_global() < baremo.total:
        avisos.append(Aviso("tope_porcentaje", f"El tope en porcentaje ({es(baremo.tope_global())}) es menor que el "
                                               f"tope total ({es(baremo.total)}): se aplicará el menor.", "el concurso"))
    if not baremo.apartados:
        avisos.append(Aviso("vacio", "El baremo no tiene apartados.", "el concurso"))
    for a in baremo.recorrer():
        donde = a.nombre or "(apartado sin nombre)"
        if not a.reglas:  # con reglas propias, los subapartados son solo una parte del tope
            _comprobar_suma(f"de «{donde}»", a.tope, a.apartados, avisos)
        if not a.reglas and not a.apartados:
            avisos.append(Aviso("vacio", f"El apartado «{donde}» no tiene reglas.", donde))
        sin_limite = [r for r in a.reglas if _maximo_regla(r) is None]
        if a.tope is not None and (a.reglas or a.apartados) and not sin_limite and not any(_maximo_apartado(h) is None for h in a.apartados):
            bruto = sum((_maximo_regla(r) for r in a.reglas), Decimal(0)) + \
                sum((_maximo_apartado(h) for h in a.apartados), Decimal(0))
            if bruto < a.tope:
                avisos.append(Aviso("tope_inalcanzable", f"El tope de «{donde}» ({es(a.tope)}) es inalcanzable: "
                                                         f"como máximo se pueden obtener {es(bruto)}.", donde))
        if a.cita.vacia():
            avisos.append(Aviso("sin_cita", f"El apartado «{donde}» no tiene la cita de las bases.", donde, grave=False))
        for r in a.reglas:
            dr = f"{donde}: {r.nombre or 'regla sin nombre'}"
            if r.forma in (m.POR_UNIDAD, m.POR_ELEMENTO) and r.valor is None:
                avisos.append(Aviso("falta_cifra", "Falta la puntuación de la regla.", dr))
            if r.forma == m.POR_TABLA and not r.tabla:
                avisos.append(Aviso("falta_cifra", "La tabla de valores está vacía.", dr))
            if r.forma == m.POR_TRAMOS:
                if not r.tramos:
                    avisos.append(Aviso("falta_cifra", "No hay tramos.", dr))
                _comprobar_tramos(r, dr, avisos)
            if r.seleccion == m.N_MEJORES and not r.n_mejores:
                avisos.append(Aviso("falta_cifra", "Falta cuántos elementos se valoran (los N mejores).", dr))
            if r.bloque is not None and r.bloque <= 0:
                avisos.append(Aviso("falta_cifra", "El tamaño del bloque debe ser mayor que cero.", dr))
            if r.coeficientes and (r.bloque is not None or r.fraccion_superior is not None):
                avisos.append(Aviso("coeficiente", "Los coeficientes no se aplican cuando la regla puntúa por bloques "
                                                   "o fracciones.", dr))
            if r.tope is not None and a.tope is not None and r.tope > a.tope:
                avisos.append(Aviso("tope_regla", f"El tope de la regla ({es(r.tope)}) supera el del apartado "
                                                  f"({es(a.tope)}).", dr, grave=False))
            if r.cita.vacia():
                avisos.append(Aviso("sin_cita", "La regla no tiene la cita de las bases.", dr, grave=False))
    tipos = {a.tipo for a in baremo.recorrer()}
    if "experiencia" in tipos and not baremo.fecha_referencia:
        avisos.append(Aviso("fecha_referencia", "Falta la fecha de referencia de los méritos.", "el concurso"))
    if crit.falta_fecha_plazo(baremo):
        avisos.append(Aviso("fecha_fin_plazo", "Falta la fecha de fin del plazo de presentación de solicitudes "
                                               "(dd/mm/aaaa), hasta la que cuentan los contratos en vigor.",
                            "criterios"))
    for c in crit.pendientes(baremo):
        avisos.append(Aviso("criterio", f"Falta fijar el criterio: {c.pregunta} ({crit.NO_PREVISTO.lower()}).",
                            "criterios"))
    return avisos
