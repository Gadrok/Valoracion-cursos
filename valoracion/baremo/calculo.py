# -*- coding: utf-8 -*-
"""Cálculo de la puntuación del concurso con decimales exactos.

Todas las operaciones se hacen con fracciones exactas (un tercio es exactamente un tercio) y solo se
redondea donde indique el baremo. El resultado es un desglose: cada mérito, cada regla, cada apartado
con su tope y el total, con la explicación de cada cifra y la cita de la base aplicada. De este
desglose salen la pantalla, el Excel, el Word y los datos exportados, así que no pueden discrepar.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from typing import Optional

from ..estados import VALORABLE
from . import modelo as m


# ----------------------------------------------------------------------------
# Entrada: lo que el cálculo necesita saber de cada mérito
# ----------------------------------------------------------------------------
@dataclass
class Elemento:
    id: str
    regla: str                               # id de la regla que lo puntúa
    decision: str = VALORABLE                # solo puntúa lo que el tribunal deja como VALORABLE
    cantidad: Optional[Decimal] = None       # horas, días, meses o años (o número de elementos)
    unidad: Optional[str] = None             # unidad de la cantidad; si es otra (ects, cfc) se aplica la equivalencia
    clave: Optional[str] = None              # valor de la tabla que le corresponde
    condiciones: tuple = ()                  # condiciones que activan coeficientes ("solo_asistencia")
    grupo: Optional[str] = None              # para bloques: elementos del mismo curso o actividad
    descripcion: str = ""
    origen: dict = field(default_factory=dict)   # documento, páginas...
    original: object = None                  # valor tal como estaba guardado (solo para el cálculo de la 2.1.0)


# ----------------------------------------------------------------------------
# Salida: desglose
# ----------------------------------------------------------------------------
@dataclass
class Linea:
    elemento: Elemento
    cantidad: Optional[Fraction] = None      # cantidad en la unidad de la regla (tras equivalencias)
    computable: Optional[Fraction] = None    # cantidad que puntúa (tras exclusiones)
    puntos: Fraction = Fraction(0)
    cuenta: bool = False                     # suma en el resultado
    explicacion: str = ""
    avisos: list = field(default_factory=list)


@dataclass
class ResultadoRegla:
    regla: m.Regla
    lineas: list = field(default_factory=list)
    bruto: Fraction = Fraction(0)
    final: Fraction = Fraction(0)
    explicacion: list = field(default_factory=list)   # pasos a nivel de regla (bloques, fracciones, tope)
    avisos: list = field(default_factory=list)


@dataclass
class ResultadoApartado:
    apartado: m.Apartado
    reglas: list = field(default_factory=list)
    hijos: list = field(default_factory=list)
    bruto: Fraction = Fraction(0)
    final: Fraction = Fraction(0)
    tope_aplicado: bool = False

    def recorrer(self):
        yield self
        for h in self.hijos:
            yield from h.recorrer()

    def lineas(self):
        for r in self.reglas:
            yield from r.lineas
        for h in self.hijos:
            yield from h.lineas()


@dataclass
class Resultado:
    baremo: m.Baremo
    apartados: list = field(default_factory=list)
    bruto: Fraction = Fraction(0)
    total: Fraction = Fraction(0)
    tope_aplicado: bool = False
    sin_regla: list = field(default_factory=list)   # elementos cuya regla no existe en el baremo

    def apartado(self, id_o_tipo: str) -> Optional[ResultadoApartado]:
        for r in self.apartados:
            for a in r.recorrer():
                if a.apartado.id == id_o_tipo:
                    return a
        for r in self.apartados:
            for a in r.recorrer():
                if a.apartado.tipo == id_o_tipo:
                    return a
        return None

    # Cifras finales ya redondeadas según el baremo (lo que se muestra y se publica)
    def total_redondeado(self) -> Decimal:
        return redondear(self.total, self.baremo.redondeo)

    def final_redondeado(self, ap: ResultadoApartado) -> Decimal:
        return redondear(ap.final, self.baremo.redondeo)


# ----------------------------------------------------------------------------
# Utilidades
# ----------------------------------------------------------------------------
def frac(v) -> Fraction:
    if v is None:
        return Fraction(0)
    if isinstance(v, Fraction):
        return v
    if isinstance(v, float):
        return Fraction(repr(v))
    return Fraction(str(v))


def redondear(x, r: m.Redondeo) -> Decimal:
    """Fracción exacta a Decimal con los decimales del baremo (0,00005 sube)."""
    x = frac(x)
    q = Decimal(1).scaleb(-r.decimales)
    return (Decimal(x.numerator) / Decimal(x.denominator)).quantize(q, rounding=ROUND_HALF_UP) \
        if x.denominator != 1 else Decimal(x.numerator).quantize(q)


def es(x, decimales: Optional[int] = None) -> str:
    """Cifra con coma decimal y punto de miles, sin ceros sobrantes (o con los decimales pedidos)."""
    if x is None:
        return ""
    if isinstance(x, Fraction):
        x = Decimal(x.numerator) if x.denominator == 1 else \
            (Decimal(x.numerator) / Decimal(x.denominator)).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
    elif not isinstance(x, Decimal):
        x = Decimal(str(x))
    if decimales is not None:
        s = format(x.quantize(Decimal(1).scaleb(-decimales), rounding=ROUND_HALF_UP), "f")
    else:
        s = format(x, "f")
        if "." in s:
            s = s.rstrip("0").rstrip(".")
    neg = s.startswith("-")
    entero, _, decs = s.lstrip("-").partition(".")
    grupos = []
    while len(entero) > 3:
        grupos.insert(0, entero[-3:])
        entero = entero[:-3]
    return ("-" if neg else "") + ".".join([entero] + grupos) + ("," + decs if decs else "")


def _unidad(u: str, n: Fraction) -> str:
    nombre = m.NOMBRE_UNIDAD.get(u, u)
    plural = {"hora": "horas", "día": "días", "mes": "meses", "año": "años", "elemento": "elementos"}
    return nombre if n == 1 else plural.get(nombre, nombre + "s")


# ----------------------------------------------------------------------------
# Cálculo de una regla
# ----------------------------------------------------------------------------
def _convertir(e: Elemento, regla: m.Regla, baremo: m.Baremo, linea: Linea) -> Optional[Fraction]:
    if e.cantidad is None:
        return None
    q = frac(e.cantidad)
    if e.unidad and e.unidad != regla.unidad:
        eq = baremo.equivalencias.get(e.unidad)
        if not eq or eq["unidad"] != regla.unidad:
            linea.avisos.append(f"No hay equivalencia configurada de «{e.unidad}» a {m.NOMBRE_UNIDAD[regla.unidad]}")
            return None
        f = frac(eq["factor"])
        linea.explicacion = f"{es(q)} {e.unidad} x {es(f)} = {es(q * f)} {_unidad(regla.unidad, q * f)}. "
        q = q * f
    return q


def _factor(e: Elemento, regla: m.Regla, linea: Linea) -> Fraction:
    f = Fraction(1)
    for c in regla.coeficientes:
        if c.condicion and c.condicion in e.condiciones:
            f *= Fraction(c.numerador, c.denominador)
            linea.explicacion += f"Coeficiente {c.numerador}/{c.denominador} ({c.nombre or c.condicion}). "
    return f


def calcular_regla(regla: m.Regla, elementos: list, baremo: m.Baremo) -> ResultadoRegla:
    res = ResultadoRegla(regla=regla)
    r = baremo.redondeo
    lineas = []
    for e in elementos:
        ln = Linea(elemento=e)
        lineas.append(ln)
        if e.decision != VALORABLE:
            ln.explicacion = f"No puntúa: decisión «{e.decision}»."
            continue
        if regla.forma in (m.POR_UNIDAD, m.POR_TRAMOS):
            q = _convertir(e, regla, baremo, ln)
            if q is None:
                ln.avisos.append("Falta la cantidad (" + m.NOMBRE_UNIDAD.get(regla.unidad, regla.unidad) + ")")
                ln.explicacion += "No puntúa: no consta la cantidad."
                continue
            if regla.minimo is not None and q < frac(regla.minimo):
                ln.cantidad = q
                ln.explicacion += f"No puntúa: {es(q)} {_unidad(regla.unidad, q)} es menos del mínimo ({es(regla.minimo)})."
                continue
            ln.cantidad = ln.computable = q
        ln.cuenta = True
    validas = [ln for ln in lineas if ln.cuenta]

    fijado = None  # bruto calculado para el conjunto de la regla (bloques, fracciones, cálculo de la 2.1.0)
    if regla.forma == m.POR_UNIDAD:
        fijado = _por_unidad(regla, validas, res, baremo)
    elif regla.forma == m.POR_ELEMENTO:
        for ln in validas:
            f = _factor(ln.elemento, regla, ln)
            ln.puntos = frac(regla.valor) * f
            ln.explicacion += f"{es(regla.valor)} puntos por elemento" + (f" x {f}" if f != 1 else "") + f" = {es(ln.puntos)}."
    elif regla.forma == m.POR_TRAMOS:
        for ln in validas:
            t = next((t for t in regla.tramos if t.contiene(ln.computable)), None)
            if t is None:
                ln.cuenta = False
                ln.avisos.append(f"{es(ln.computable)} {_unidad(regla.unidad, ln.computable)} no está en ningún tramo")
                ln.explicacion += f"No puntúa: {es(ln.computable)} no cae en ningún tramo del baremo."
                continue
            f = _factor(ln.elemento, regla, ln)
            ln.puntos = frac(t.valor) * f
            rango = f"de {es(t.desde) if t.desde is not None else '0'} a {es(t.hasta) if t.hasta is not None else 'más'}"
            ln.explicacion += (f"{es(ln.computable)} {_unidad(regla.unidad, ln.computable)}: tramo {rango}, "
                               f"{es(t.valor)} puntos" + (f" x {f}" if f != 1 else "") + f" = {es(ln.puntos)}.")
    elif regla.forma == m.POR_TABLA:
        tabla = {v.clave: v for v in regla.tabla}
        for ln in validas:
            v = tabla.get(ln.elemento.clave or "")
            if v is None:
                ln.cuenta = False
                ln.avisos.append("No corresponde a ningún valor de la tabla")
                ln.explicacion += "No puntúa: no corresponde a ningún valor de la tabla del baremo."
                continue
            f = _factor(ln.elemento, regla, ln)
            ln.puntos = frac(v.valor) * f
            ln.explicacion += f"{v.nombre or v.clave}: {es(v.valor)} puntos" + (f" x {f}" if f != 1 else "") + f" = {es(ln.puntos)}."

    if r.nivel == "elemento":
        for ln in validas:
            ln.puntos = frac(redondear(ln.puntos, r))

    # Selección: solo el mejor, los N mejores o un número máximo de elementos
    limite = None
    if regla.seleccion == m.MEJOR:
        limite, motivo = 1, "solo se valora el de mayor puntuación"
    elif regla.seleccion == m.N_MEJORES and regla.n_mejores:
        limite, motivo = regla.n_mejores, f"solo se valoran los {regla.n_mejores} de mayor puntuación"
    if regla.max_elementos is not None and (limite is None or regla.max_elementos < limite):
        limite, motivo = regla.max_elementos, f"máximo {regla.max_elementos} elementos"
    if limite is not None:
        vivas = [ln for ln in validas if ln.cuenta]
        orden = sorted(range(len(vivas)), key=lambda i: (-vivas[i].puntos, i))
        for pos, i in enumerate(orden):
            if pos >= limite:
                vivas[i].cuenta = False
                vivas[i].explicacion += f" No suma: {motivo}."

    res.lineas = lineas
    res.bruto = fijado if fijado is not None else sum((ln.puntos for ln in lineas if ln.cuenta), Fraction(0))
    res.final = res.bruto
    if regla.tope is not None and res.bruto > frac(regla.tope):
        res.final = frac(regla.tope)
        res.explicacion.append(f"Tope de la regla: {es(res.bruto)} se queda en {es(regla.tope)}.")
    return res


def _por_unidad(regla: m.Regla, validas: list, res: ResultadoRegla, baremo: m.Baremo) -> Optional[Fraction]:
    valor = frac(regla.valor)
    u = regla.unidad
    # Tiempo inicial que no puntúa por ser requisito de acceso: se descuenta de los primeros elementos
    if regla.excluir_inicial:
        resto = frac(regla.excluir_inicial)
        total = sum((ln.computable for ln in validas), Fraction(0))
        res.explicacion.append(f"Se excluyen los primeros {es(resto)} {_unidad(u, resto)} por ser requisito de acceso "
                               f"(de {es(total)} quedan {es(max(total - resto, 0))}).")
        for ln in validas:
            quita = min(resto, ln.computable)
            if quita:
                ln.computable -= quita
                resto -= quita
                ln.explicacion += f"Excluidos {es(quita)} {_unidad(u, quita)} (requisito de acceso). "

    agregado = regla.bloque is not None or regla.fraccion_superior is not None
    if not agregado:
        for ln in validas:
            f = _factor(ln.elemento, regla, ln)
            ln.puntos = ln.computable * valor * f
            ln.explicacion += (f"{es(ln.computable)} {_unidad(u, ln.computable)} x {es(valor)}"
                               + (f" x {f}" if f != 1 else "") + f" = {es(ln.puntos)}.")
        if baremo.redondeo.modo == "compatible_2_1_0":
            # Mismo cálculo que la 2.1.0 (coma flotante y 4 decimales): proyectos convertidos.
            # Se suman los valores tal como estaban guardados (enteros o decimales): Python no suma
            # exactamente igual una lista de decimales que una con enteros mezclados.
            orig = [ln.elemento.original if ln.elemento.original is not None else float(ln.computable) for ln in validas]
            horas = sum(orig)
            for ln, h in zip(validas, orig):
                ln.puntos = Fraction(repr(round(h * float(valor), 4)))
            return Fraction(repr(round(horas * float(valor), 4)))
        return None

    for ln in validas:
        ln.explicacion += f"{es(ln.computable)} {_unidad(u, ln.computable)}. "
        if any(c.condicion in ln.elemento.condiciones for c in regla.coeficientes):
            ln.avisos.append("El coeficiente no se aplica cuando la regla puntúa por bloques o fracciones")
    if regla.bloque is not None:
        b = frac(regla.bloque)
        grupos = {}
        for ln in validas:
            grupos.setdefault(ln.elemento.grupo or ln.elemento.id, Fraction(0))
            grupos[ln.elemento.grupo or ln.elemento.id] += ln.computable
        if regla.acumular_restos:
            total = sum(grupos.values(), Fraction(0))
            n = math.floor(total / b)
            res.explicacion.append(f"{es(total)} {_unidad(u, total)} en total (los restos de actividades distintas se "
                                   f"acumulan): {n} bloque(s) de {es(b)}.")
        else:
            n = sum(math.floor(q / b) for q in grupos.values())
            res.explicacion.append(f"Bloques completos de {es(b)} {_unidad(u, b)} en cada actividad (sin acumular restos): {n}.")
        bruto = n * valor
        res.explicacion.append(f"{n} x {es(valor)} = {es(bruto)}.")
    else:
        total = sum((ln.computable for ln in validas), Fraction(0))
        entero = math.floor(total)
        fs = frac(regla.fraccion_superior)
        n = entero + 1 if total - entero > fs else entero
        res.explicacion.append(f"{es(total)} {_unidad(u, total)}: {entero} completos"
                               + (f" y una fracción superior a {es(fs)}, que cuenta como uno más" if n > entero
                                  else (f" (la fracción de {es(total - entero)} no supera {es(fs)})" if total > entero else ""))
                               + f". {n} x {es(valor)} = {es(n * valor)}.")
        bruto = n * valor
    for ln in validas:
        ln.puntos = Fraction(0)  # la regla puntúa el conjunto; cada línea muestra su aportación en cantidad
    return bruto


# ----------------------------------------------------------------------------
# Cálculo completo
# ----------------------------------------------------------------------------
def _calcular_apartado(ap: m.Apartado, por_regla: dict, baremo: m.Baremo) -> ResultadoApartado:
    res = ResultadoApartado(apartado=ap)
    for regla in ap.reglas:
        res.reglas.append(calcular_regla(regla, por_regla.get(regla.id, []), baremo))
    for hijo in ap.apartados:
        res.hijos.append(_calcular_apartado(hijo, por_regla, baremo))
    res.bruto = sum((r.final for r in res.reglas), Fraction(0)) + sum((h.final for h in res.hijos), Fraction(0))
    res.final = res.bruto
    if ap.tope is not None and res.bruto > frac(ap.tope):
        res.final, res.tope_aplicado = frac(ap.tope), True
    if baremo.redondeo.nivel in ("apartado", "elemento"):
        res.final = frac(redondear(res.final, baremo.redondeo))
    return res


def calcular(baremo: m.Baremo, elementos: list) -> Resultado:
    """Puntuación de un aspirante: elementos (méritos ya decididos) frente al baremo."""
    ids = {r.id for a in baremo.recorrer() for r in a.reglas}
    por_regla = {}
    res = Resultado(baremo=baremo)
    for e in elementos:
        if e.regla in ids:
            por_regla.setdefault(e.regla, []).append(e)
        else:
            res.sin_regla.append(e)
    res.apartados = [_calcular_apartado(a, por_regla, baremo) for a in baremo.apartados]
    res.bruto = sum((a.final for a in res.apartados), Fraction(0))
    res.total = res.bruto
    tope = baremo.tope_global()
    if tope is not None and res.bruto > frac(tope):
        res.total, res.tope_aplicado = frac(tope), True
    return res
