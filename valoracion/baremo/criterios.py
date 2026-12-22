# -*- coding: utf-8 -*-
"""Cuestiones que las bases no suelen regular y que el tribunal fija una vez por proceso.

La app no elige por su cuenta: mientras un criterio necesario esté pendiente, los méritos a los que
afecta se proponen DUDOSO («no previsto en las bases») y no hay exportación definitiva. Al decidirlo
queda escrito con su fecha y aparece en el Excel.
"""
from __future__ import annotations

import copy

from . import modelo as m

AVISO_JURISPRUDENCIA = "Cuestión con jurisprudencia. Comprueba el criterio antes de confirmarlo"
NO_PREVISTO = "No previsto en las bases"

CATALOGO = [
    {"clave": "redondeo", "pregunta": "Redondeo de la puntuación", "tipos": None, "opciones": [
        {"clave": "total", "nombre": "Solo el total final, con los decimales indicados"},
        {"clave": "apartado", "nombre": "Cada apartado (el total es la suma de los apartados ya redondeados)"},
        {"clave": "elemento", "nombre": "Cada mérito (todas las sumas con valores ya redondeados)"}]},
    {"clave": "jornada_parcial", "pregunta": "Servicios a jornada parcial", "tipos": ("experiencia",),
     "aviso": AVISO_JURISPRUDENCIA, "opciones": [
        {"clave": "naturales", "nombre": "Días naturales, sin reducción"},
        {"clave": "proporcional", "nombre": "Proporcional al porcentaje de jornada"},
        {"clave": "cotizados", "nombre": "Días cotizados que indica la vida laboral"}]},
    {"clave": "solapes", "pregunta": "Periodos que se solapan", "tipos": ("experiencia",), "opciones": [
        {"clave": "una_vez", "nombre": "Cada día cuenta una sola vez (en el periodo de mayor valor)"},
        {"clave": "sumar", "nombre": "Se suman todos los periodos"}]},
    {"clave": "excedencias", "pregunta": "Excedencia por cuidado de hijos, maternidad y situaciones similares",
     "tipos": ("experiencia",), "aviso": AVISO_JURISPRUDENCIA, "opciones": [
        {"clave": "computa", "nombre": "Computa"}, {"clave": "no_computa", "nombre": "No computa"}]},
    {"clave": "vacaciones", "pregunta": "Vacaciones retribuidas y no disfrutadas", "tipos": ("experiencia",),
     "opciones": [{"clave": "computa", "nombre": "Computa"}, {"clave": "no_computa", "nombre": "No computa"}]},
    {"clave": "contrato_en_vigor", "pregunta": "Contrato en vigor (sin fecha de baja)", "tipos": ("experiencia",),
     "opciones": [{"clave": "fin_plazo", "nombre": "Hasta el fin del plazo de presentación de solicitudes"},
                  {"clave": "fecha_informe", "nombre": "Hasta la fecha del informe de vida laboral"},
                  {"clave": "fecha_referencia", "nombre": "Hasta la fecha de referencia de los méritos"}]},
    {"clave": "meses_anios", "pregunta": "Meses y años expresados en las bases", "tipos": ("experiencia",),
     "opciones": [{"clave": "dias_fijos", "nombre": "Conversión a días fijos (mes de 30 días, año de 365)"},
                  {"clave": "fecha_a_fecha", "nombre": "Fecha a fecha en el calendario"}]},
]


def nuevo(clave: str) -> m.Criterio:
    d = next(c for c in CATALOGO if c["clave"] == clave)
    return m.Criterio(clave=clave, pregunta=d["pregunta"], opciones=copy.deepcopy(d["opciones"]),
                      aviso=d.get("aviso", ""))


def necesarios(baremo: m.Baremo) -> list:
    """Claves de los criterios que este baremo necesita, según los tipos de mérito que contiene."""
    tipos = {a.tipo for a in baremo.recorrer()}
    return [c["clave"] for c in CATALOGO if c["tipos"] is None or tipos & set(c["tipos"])]


def completar(baremo: m.Baremo) -> list:
    """Añade al baremo los criterios necesarios que aún no tiene (pendientes). Devuelve los añadidos."""
    nuevos = []
    for clave in necesarios(baremo):
        if baremo.criterio(clave) is None:
            c = nuevo(clave)
            baremo.criterios.append(c)
            nuevos.append(c)
    return nuevos


def opciones(c: m.Criterio) -> list:
    """Opciones que se ofrecen: las guardadas con el criterio y las añadidas después al catálogo."""
    cat = next((x["opciones"] for x in CATALOGO if x["clave"] == c.clave), [])
    claves = {o["clave"] for o in cat}
    return copy.deepcopy(cat) + [o for o in c.opciones if o.get("clave") not in claves]


def falta_fecha_plazo(baremo: m.Baremo) -> bool:
    """Se ha elegido contar hasta el fin del plazo de solicitudes, pero falta escribir una fecha válida."""
    c = baremo.criterio("contrato_en_vigor")
    return bool("contrato_en_vigor" in necesarios(baremo) and c is not None and c.decision == "fin_plazo"
                and m.leer_fecha(baremo.fecha_fin_plazo) is None)


def pendientes(baremo: m.Baremo) -> list:
    necesarios_ = set(necesarios(baremo))
    return [c for c in baremo.criterios if c.clave in necesarios_ and c.pendiente] + \
        [nuevo(k) for k in necesarios_ if baremo.criterio(k) is None]


def decidir(baremo: m.Baremo, clave: str, opcion: str, texto: str, fecha: str):
    """Fija un criterio. El de redondeo se refleja en la configuración de redondeo del baremo."""
    c = baremo.criterio(clave) or nuevo(clave)
    if c not in baremo.criterios:
        baremo.criterios.append(c)
    if opcion not in {o["clave"] for o in c.opciones}:
        c.opciones = opciones(c)
    if opcion not in {o["clave"] for o in c.opciones}:
        raise m.ErrorBaremo(f"Opción no válida para «{c.pregunta}»: {opcion!r}")
    c.decision, c.texto, c.fecha = opcion, texto, fecha
    if clave == "redondeo":
        baremo.redondeo.nivel = opcion
    return c
