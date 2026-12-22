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
