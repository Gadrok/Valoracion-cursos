# -*- coding: utf-8 -*-
"""Baremos de partida y conversión desde la 2.1.0.

* desde_config_2_1_0: el baremo «Formación» de un proyecto de la 2.1.0 (mismo valor por hora, tope,
  mínimo, palabras clave y las 16 materias), con su forma de redondear para dar puntos idénticos.
* solo_formacion: baremo nuevo con un único apartado de formación (tan sencillo como la 2.1.0).
* biblioteca y insercion: bases públicas del Ayuntamiento, con la cita literal de cada cifra. Sirven
  para duplicarlas y cambiar cifras; cada proceso nuevo parte de la resolución de sus propias bases.
"""
from __future__ import annotations

import datetime as _dt
from decimal import Decimal

from .. import reglas
from . import criterios as crit
from . import modelo as m
from .modelo import Apartado, Baremo, Cita, Regla, ValorTabla, dec

ID_REGLA_FORMACION = "formacion"   # regla de los cursos en los baremos de formación


def materias_iniciales() -> list:
    """Las 16 materias de la 2.1.0 con sus palabras clave (lista inicial de cualquier baremo)."""
    return [{"clave": nombre, "nombre": nombre, "fuertes": list(pesos.get(2, [])), "debiles": list(pesos.get(1, [])),
             "solo_titulo_debiles": nombre in reglas.DEBILES_SOLO_TITULO}
            for nombre, pesos in reglas.MATERIAS.items()]


def _equivalencia_ects() -> dict:
    return {"ects": {"unidad": "hora", "factor": Decimal(reglas.ECTS_HORAS)}}


def _hoy() -> str:
    return _dt.date.today().strftime("%d/%m/%Y")


def _formacion(valor, tope, horas_minimas=None, claves_plaza="", claves_excluir="") -> Apartado:
    regla = Regla(id=ID_REGLA_FORMACION, nombre="Cursos de formación", forma=m.POR_UNIDAD, unidad="hora",
                  valor=dec(valor),
                  condiciones={"horas_minimas": str(dec(horas_minimas) or 0), "claves_plaza": claves_plaza or "",
                               "claves_excluir": claves_excluir or ""})
    return Apartado(id="formacion", nombre="Formación", tipo="formacion", tope=dec(tope), reglas=[regla])


def desde_config_2_1_0(cfg: dict) -> Baremo:
    """Baremo equivalente a los parámetros de un proyecto de la 2.1.0 (confirmado: ya se venía aplicando)."""
    tope = dec(cfg.get("tope")) or Decimal(0)
    b = Baremo(nombre="Formación (proyecto de la 2.1.0)", proceso=cfg.get("convocatoria", "") or "",
               total=tope if tope > 0 else None,
               apartados=[_formacion(cfg.get("valor_hora", 0.01), tope if tope > 0 else None,
                                     cfg.get("horas_minimas"), cfg.get("claves_plaza", ""),
                                     cfg.get("claves_excluir", ""))],
               equivalencias=_equivalencia_ects(), materias=materias_iniciales(),
               redondeo=m.Redondeo(decimales=4, nivel="total", modo="compatible_2_1_0"),
               origen="Conversión automática de un proyecto de la versión 2.1.0")
    crit.decidir(b, "redondeo", "total", "Criterio heredado de la versión 2.1.0: cuatro decimales, calculados "
                                         "exactamente como en esa versión.", _hoy())
    b.confirmar(_hoy(), "Confirmado al convertir el proyecto: son los parámetros que ya se aplicaban en la 2.1.0.")
    return b


def solo_formacion(valor=Decimal("0.01"), tope=None) -> Baremo:
    b = Baremo(nombre="Formación", apartados=[_formacion(valor, tope)], total=dec(tope),
               equivalencias=_equivalencia_ects(), materias=materias_iniciales(), origen="Baremo nuevo de formación")
    crit.completar(b)
    return b


def sincronizar_formacion(b: Baremo, cfg) -> bool:
    """Lleva al baremo los parámetros de formación de la ventana. Devuelve True si algo cambió."""
    ap = b.apartado("formacion")
    if ap is None or not ap.reglas:
        return False
    r = ap.reglas[0]
    tope = dec(cfg.tope) if cfg.tope and cfg.tope > 0 else None
    nuevo = {"valor": dec(cfg.valor_hora), "tope": tope,
             "condiciones": {"horas_minimas": str(dec(cfg.horas_minimas) or 0), "claves_plaza": cfg.claves_plaza or "",
                             "claves_excluir": cfg.claves_excluir or ""}}
    solo_form = len(list(b.recorrer())) == 1
    cambio = (r.valor != nuevo["valor"] or ap.tope != tope or r.condiciones != nuevo["condiciones"]
              or (solo_form and b.total != tope) or b.proceso != (cfg.convocatoria or ""))
    if cambio:
        r.valor, ap.tope, r.condiciones = nuevo["valor"], tope, nuevo["condiciones"]
        if solo_form:
            b.total = tope
        b.proceso = cfg.convocatoria or ""
    return cambio


# ----------------------------------------------------------------------------
# Bases públicas del Ayuntamiento (cifras comprobadas en cada PDF el 21/12/2026)
# ----------------------------------------------------------------------------
def _c(texto, base, pagina):
    return Cita(texto=texto, base=base, pagina=pagina)


def _materias_bases():
    mats = materias_iniciales()
    for x in mats:  # denominación literal de las bases
        if x["nombre"] == "Habilidades sociales y comunicación":
            x["nombre"] = "Habilidades sociales y comunicación oral/escrita"
    return mats


def biblioteca() -> Baremo:
    """Auxiliar de Biblioteca, grupo C1 (concurso oposición, turno libre)."""
    b = Baremo(nombre="Auxiliar de Biblioteca (C1)", proceso="Dos plazas de Auxiliar de Biblioteca, grupo C1",
               total=Decimal("35"), cita=_c("6.2.- FASE CONCURSO (Máximo: 35 puntos)", "6.2", 7),
               origen="Bases públicas del Ayuntamiento de Benalmádena (Auxiliar de Biblioteca)")
    b.equivalencias = {"ects": {"unidad": "hora", "factor": Decimal(25)}}
    b.materias = _materias_bases()
    b.entidades = [
        {"clave": "administraciones", "nombre": "Ayuntamiento de Benalmádena, Centros Oficiales o Administraciones Públicas",
         "cita": _c("Se valorarán cursos que hayan sido convocados u homologados por el Ayuntamiento de Benalmádena, "
                    "Centros Oficiales o Administraciones Públicas", "6.2", 7).to_dict()},
        {"clave": "asociaciones_biblioteconomia", "nombre": "Asociaciones profesionales de biblioteconomía y documentación",
         "ejemplos": ["Asociación Andaluza de Bibliotecas", "Sociedad Española de Documentación e Información Científica",
                      "ANABAD"],
         "cita": _c("así como cursos de Asociaciones Profesionales del campo de la biblioteconomía y documentación tales "
                    "como Asociación Andaluza de Bibliotecas, Sociedad Española de Documentación e Información "
                    "Científica, ANABAD, etc., realizados y acreditados por dichas organizaciones", "6.2", 7).to_dict()},
        {"clave": "colegios_sindicatos_afedap", "nombre": "Colegios Profesionales y sindicatos del AFEDAP",
         "cita": _c("También se valorarán cursos de Colegios Profesionales y Organizaciones Sindicales integrantes del "
                    "Acuerdo de Formación para el Empleo de las Administraciones Públicas", "6.2", 7).to_dict()},
        {"clave": "universidades_creditos", "nombre": "Universidades públicas y privadas con créditos",
         "cita": _c("Igualmente se valorarán Cursos de universidades públicas y privadas que tengan valoración en "
                    "créditos universitarios. 1 ECST= 25 HORAS", "6.2", 7).to_dict()},
    ]
    b.fecha_referencia_cita = _c("referidos siempre a la fecha de expiración del plazo de presentación", "3.2", 3)
    form = Apartado(id="formacion", nombre="Formación", tipo="formacion", tope=Decimal(12),
                    cita=_c("FORMACIÓN. Este apartado se valorará con un máximo de 12 puntos.", "6.2", 7),
                    reglas=[Regla(id=ID_REGLA_FORMACION, nombre="Cursos de formación relacionados con la plaza",
                                  forma=m.POR_UNIDAD, unidad="hora", valor=Decimal("0.018"),
                                  condiciones={"horas_minimas": "0", "claves_plaza": "", "claves_excluir": ""},
                                  cita=_c("La formación se valorará a razón de 0,018 Punto la hora hasta un máximo "
                                          "de 12 puntos.", "6.2", 7))])
    tit = Apartado(id="titulacion", nombre="Titulación distinta relacionada con la plaza", tipo="titulacion",
                   tope=Decimal(2),
                   cita=_c("TITULACIÓN DISTINTA RELACIONADA CON LA PLAZA CONVOCADA. Este apartado se valorará con un "
                           "máximo de 2 puntos.", "6.2", 8),
                   reglas=[Regla(id="titulacion", nombre="Titulación distinta a la exigida", forma=m.POR_TABLA,
                                 unidad="elemento", seleccion=m.MEJOR,
                                 condiciones={"exigida": "Bachiller, FPII o titulación equivalente"},
                                 cita=_c("(Solo se valorará una titulación, la de máxima puntuación)", "6.2", 8),
                                 tabla=[ValorTabla("biblioteconomia", "Titulación universitaria en la rama de "
                                                   "Biblioteconomía y documentación", Decimal(2),
                                                   _c("Titulaciones universitarias en la rama de Biblioteconomía y "
                                                      "documentación (Diplomatura, licenciatura, grado).", "6.2", 8)),
                                        ValorTabla("otro_grado", "Otro Grado Universitario o equivalente", Decimal(1),
                                                   _c("Otro Grado Universitario o equivalente", "6.2", 8))])])
    cond = {"categoria": "Auxiliar de Biblioteca", "grupo": "C1"}
    exp = Apartado(id="experiencia", nombre="Experiencia", tipo="experiencia", tope=Decimal("17.5"),
                   cita=_c("DENOMINACIÓN DE LA EXPERIENCIA. Este apartado se valorará con un máximo de 17,5 puntos.",
                           "6.2", 9),
                   reglas=[Regla(id="exp_local", nombre="Administración Local", forma=m.POR_UNIDAD, unidad="dia",
                                 valor=Decimal("0.0096"), condiciones=dict(cond, ambito="administracion_local"),
                                 cita=_c("Por cada día trabajado en la Administración Local como Auxiliar de "
                                         "Biblioteca, Grupo C1", "6.2", 9)),
                           Regla(id="exp_otra_admin", nombre="Otra Administración", forma=m.POR_UNIDAD, unidad="dia",
                                 valor=Decimal("0.0052"), condiciones=dict(cond, ambito="otra_administracion"),
                                 cita=_c("Por cada día trabajado en cualquier otra Administración como Auxiliar de "
                                         "Biblioteca, Grupo C1", "6.2", 9)),
                           Regla(id="exp_privada", nombre="Empresa privada", forma=m.POR_UNIDAD, unidad="dia",
                                 valor=Decimal("0.0031"), condiciones=dict(cond, ambito="empresa_privada"),
                                 cita=_c("Por cada día trabajado en la Empresa Privada como Auxiliar de Biblioteca, "
                                         "Grupo C1", "6.2", 9))])
    proc = Apartado(id="procesos", nombre="Proceso selectivo superado", tipo="procesos", tope=Decimal("3.5"),
                    cita=_c("PROCESO SELECTIVO SUPERADO de la plaza a la que se opta. Este apartado se valorará con "
                            "un máximo de 3,5 puntos.", "6.2", 9),
                    reglas=[Regla(id="procesos", nombre="Proceso selectivo superado", forma=m.POR_ELEMENTO,
                                  unidad="elemento", valor=Decimal("1.75"),
                                  condiciones={"completo": True, "ejercicios_minimos": 2,
                                               "ambito": "administracion_local", "misma_plaza": True,
                                               "excluir_sistema": "concurso"},
                                  cita=_c("1,75 Puntos por proceso selectivo.", "6.2", 9))])
    b.apartados = [form, tit, exp, proc]
    crit.completar(b)
    return b


def insercion() -> Baremo:
    """Técnico/a de acompañamiento a la inserción en el ámbito de la discapacidad intelectual (bolsa, C1)."""
    b = Baremo(nombre="Técnico de acompañamiento a la inserción (C1)",
               proceso="Bolsa de Técnico/a de acompañamiento a la inserción en el ámbito de la discapacidad intelectual",
               total=Decimal("25"), cita=_c("6.2.- FASE CONCURSO: (Máximo 25 Puntos)", "6.2", 9),
               origen="Bases públicas del Ayuntamiento de Benalmádena (Técnico de acompañamiento a la inserción)")
    b.equivalencias = {"ects": {"unidad": "hora", "factor": Decimal(25)},
                       "cfc": {"unidad": "hora", "factor": Decimal(10)}}
    b.materias = _materias_bases()
    b.entidades = [
        {"clave": "administraciones", "nombre": "Ayuntamiento de Benalmádena, Centros Oficiales o Administraciones Públicas",
         "cita": _c("Se valorarán cursos que hayan sido convocados u homologados por el Ayuntamiento de Benalmádena, "
                    "Centros Oficiales o Administraciones Públicas.", "6.2", 9).to_dict()},
        {"clave": "colegios_sindicatos_afedap", "nombre": "Colegios Profesionales y sindicatos del AFEDAP",
         "cita": _c("También se valorarán cursos de Colegios Profesionales y Organizaciones Sindicales integrantes del "
                    "Acuerdo de Formación para el Empleo de las Administraciones Públicas", "6.2", 9).to_dict()},
        {"clave": "universidades_creditos", "nombre": "Universidades públicas y privadas con créditos",
         "cita": _c("Igualmente se valorarán Cursos de universidades públicas y privadas que tengan valoración en "
                    "créditos universitarios. 1 ECTS= 25", "6.2", 9).to_dict()},
        {"clave": "creditos_sanitarios", "nombre": "Formación continuada de las profesiones sanitarias (créditos CFC)",
         "cita": _c("Se valorarán actividades de formación y/o cursos que cuenten con valoración en créditos CFC "
                    "correspondientes a la acreditación Comisión de Formación Continuada de las Profesiones "
                    "Sanitarias del Sistema Nacional de Salud. 1 Crédito = 10 HORAS", "6.2", 10).to_dict()},
        {"clave": "tercer_sector_fondos_publicos",
         "nombre": "Entidades privadas y del Tercer Sector con formación financiada por fondos públicos",
         "cita": _c("Cursos organizados e impartidos por Entidades Privadas y Organizaciones pertenecientes al Tercer "
                    "Sector de Acción Social cuyo certificado de aprovechamiento acredite acciones formativas "
                    "financiadas por fondos públicos.", "6.2", 10).to_dict()},
    ]
    form = Apartado(id="formacion", nombre="Formación", tipo="formacion", tope=Decimal(12),
                    cita=_c("Este apartado se valorará con un MÁXIMO DE 12 PUNTOS.", "6.2", 9),
                    reglas=[Regla(id=ID_REGLA_FORMACION, nombre="Cursos de formación relacionados con la plaza",
                                  forma=m.POR_UNIDAD, unidad="hora", valor=Decimal("0.028"),
                                  condiciones={"horas_minimas": "0", "claves_plaza": "", "claves_excluir": ""},
                                  cita=_c("La formación se valorará a razón de 0,028 Punto la hora.", "6.2", 9))])

    def t(clave, nombre, valor, texto):
        return ValorTabla(clave, nombre, Decimal(valor), _c(texto, "6.2", 11))
    tit = Apartado(id="titulacion", nombre="Otra titulación distinta relacionada con la plaza", tipo="titulacion",
                   tope=Decimal(3),
                   cita=_c("OTRA TITULACIÓN DISTINTA RELACIONADA CON LA PLAZA CONVOCADA. Este apartado se valorará "
                           "con un MÁXIMO DE 3 PUNTOS.", "6.2", 10),
                   reglas=[Regla(id="titulacion", nombre="Titulación distinta relacionada con la plaza",
                                 forma=m.POR_TABLA, unidad="elemento", seleccion=m.TODOS,
                                 condiciones={"exigida": "Bachiller o técnico grado medio de FP o titulación equivalente"},
                                 cita=_c("Máximo 3 puntos.", "6.2", 11),
                                 tabla=[t("master", "Máster", "2", "Master...…………………………………… 2 Puntos."),
                                        t("licenciatura_grado", "Licenciatura o Grado", "2",
                                          "Licenciatura o Grado…………………….. 2 Puntos."),
                                        t("experto_maestria", "Experto o Maestría", "1",
                                          "Experto o Maestría ………………..…….. 1 Punto."),
                                        t("cfgs", "Ciclo formativo de grado superior", "1",
                                          "CFGS………………………………………. 1 Punto."),
                                        t("certificado_profesionalidad", "Certificado de Profesionalidad", "0.5",
                                          "Certificado de Profesionalidad………….. 0,5 Punto.")])])
    exp = Apartado(id="experiencia", nombre="Experiencia", tipo="experiencia", tope=Decimal(10),
                   cita=_c("Este apartado se valorará con un MÁXIMO DE 10 PUNTOS.", "6.2", 11),
                   reglas=[Regla(id="experiencia", nombre="Plaza o puesto de contenido funcional similar",
                                 forma=m.POR_UNIDAD, unidad="dia", valor=Decimal("0.0046"),
                                 excluir_inicial=Decimal(1095),
                                 condiciones={"ambito": "publico_o_privado",
                                              "exclusion_inicial": "Primeros 36 meses (3 años) en el ámbito de las "
                                                                   "personas con discapacidad: 1.095 días"},
                                 cita=_c("La experiencia laboral en el ámbito de las personas con discapacidad hasta "
                                         "los 36 meses se considerará requisito de acceso de los/as aspirantes, no "
                                         "pudiendo contabilizarse en la Fase de Concurso los mencionados primeros 36 "
                                         "meses (3 años).", "6.2", 11))])
    b.apartados = [form, tit, exp]
    crit.completar(b)
    return b


PLANTILLAS = {"solo_formacion": solo_formacion, "biblioteca": biblioteca, "insercion": insercion}
