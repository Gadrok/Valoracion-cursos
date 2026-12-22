# -*- coding: utf-8 -*-
"""A quién afecta cambiar un baremo que ya se ha aplicado, y en cuánto.

Antes de sustituir un baremo confirmado por otro, la pantalla muestra la puntuación de cada
aspirante con el baremo anterior y con el nuevo. Solo se listan los que cambian.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass
class Cambio:
    aspirante: str
    antes: Decimal
    despues: Decimal

    @property
    def diferencia(self) -> Decimal:
        return self.despues - self.antes


def _total(baremo, aspirante) -> Decimal:
    from .. import valorar
    from . import calculo
    res = valorar.resultado(baremo, aspirante)
    return calculo.redondear(res.total, baremo.redondeo)


def impacto(anterior, nuevo, aspirantes) -> list:
    """Lista de Cambio (solo aspirantes cuya puntuación cambia), en el orden de la lista."""
    out = []
    for a in aspirantes:
        if not getattr(a, "cursos", None):
            continue
        x, y = _total(anterior, a), _total(nuevo, a)
        if x != y:
            out.append(Cambio(a.nombre.strip() or "(sin nombre)", x, y))
    return out


def hay_cambio_de_puntos(anterior, nuevo) -> bool:
    """¿Cambia algo que puntúa? (el nombre o las palabras clave de la plaza no cuentan)."""
    return anterior.huella() != nuevo.huella()
