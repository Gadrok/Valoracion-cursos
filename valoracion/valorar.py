# -*- coding: utf-8 -*-
"""Une los méritos de un aspirante con el baremo: de aquí salen las puntuaciones de la pantalla.

Los cursos de la 2.1.0 son los méritos del apartado de formación. El resto de apartados se irá
alimentando con sus analizadores (experiencia, titulaciones, procesos, otros méritos).
"""
from __future__ import annotations

from decimal import Decimal

from .baremo import calculo, plantillas
from .baremo import modelo as bm
from .estados import VALORABLE, NO_VALORABLE, DUDOSO


def elementos_de_cursos(cursos, regla: str = plantillas.ID_REGLA_FORMACION) -> list:
    return [calculo.Elemento(id=c.id, regla=regla, decision=c.decision,
                             cantidad=Decimal(repr(float(c.horas_computables or 0))), unidad="hora",
                             descripcion=c.denominacion,
                             origen={"archivo": c.archivo, "paginas": c.paginas, "ruta": c.ruta},
                             original=c.horas_computables)
            for c in cursos]


def resultado(baremo: bm.Baremo, aspirante, otros=()) -> calculo.Resultado:
    return calculo.calcular(baremo, elementos_de_cursos(aspirante.cursos) + list(otros))


def totales_formacion(cursos, baremo: bm.Baremo) -> dict:
    """Totales del apartado de formación con las mismas claves que motor.totales de la 2.1.0."""
    res = calculo.calcular(baremo, elementos_de_cursos(cursos))
    ap = res.apartado("formacion")
    val = [c for c in cursos if c.decision == VALORABLE]
    r = baremo.redondeo
    bruto = sum((rr.bruto for rr in ap.reglas), calculo.Fraction(0)) if ap else calculo.Fraction(0)
    return {"n": len(cursos), "valorables": len(val),
            "no": sum(1 for c in cursos if c.decision == NO_VALORABLE),
            "dudosos": sum(1 for c in cursos if c.decision == DUDOSO),
            "horas": round(sum(c.horas_computables for c in val), 2),
            "bruto": float(calculo.redondear(bruto, r)),
            "final": float(calculo.redondear(ap.final, r)) if ap else 0.0}


def puntos_cursos(cursos, baremo: bm.Baremo) -> dict:
    """Puntos de cada curso (id -> float con los decimales del baremo)."""
    res = calculo.calcular(baremo, elementos_de_cursos(cursos))
    ap = res.apartado("formacion")
    out = {c.id: 0.0 for c in cursos}
    if ap:
        for ln in ap.lineas():
            out[ln.elemento.id] = float(calculo.redondear(ln.puntos, baremo.redondeo)) if ln.cuenta else 0.0
    return out


def regla_formacion(baremo: bm.Baremo):
    """Regla que puntúa los cursos (la de identificador «formacion»), o None si el baremo no la tiene."""
    for ap in baremo.apartados:
        for a in ap.recorrer():
            for r in a.reglas:
                if r.id == plantillas.ID_REGLA_FORMACION:
                    return r
    return None


def config_analisis(cfg, baremo: bm.Baremo):
    """Copia de la configuración de la ventana con lo que el lector de cursos toma del baremo:
    materias y palabras clave, horas de un crédito ECTS y condiciones de la regla de formación."""
    from dataclasses import asdict
    from .motor import Config
    c = Config(**asdict(cfg))
    if baremo.materias:
        c.materias = {m["nombre"]: {2: list(m.get("fuertes") or []), 1: list(m.get("debiles") or [])}
                      for m in baremo.materias if m.get("nombre")}
        c.debiles_solo_titulo = {m["nombre"] for m in baremo.materias if m.get("solo_titulo_debiles")}
    ects = baremo.equivalencias.get("ects")
    if ects and ects.get("unidad") == "hora" and ects.get("factor"):
        c.ects_horas = float(ects["factor"])
    r = regla_formacion(baremo)
    if r is not None:
        cond = r.condiciones
        c.horas_minimas = float(bm.dec(cond.get("horas_minimas")) or 0)
        c.claves_plaza = cond.get("claves_plaza", c.claves_plaza) or ""
        c.claves_excluir = cond.get("claves_excluir", c.claves_excluir) or ""
    return c
