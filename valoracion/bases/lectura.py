# -*- coding: utf-8 -*-
"""Lectura de las bases por reglas: propone apartados, máximos y valores sin inventar cifras.

Busca expresiones habituales en las bases («FASE CONCURSO (Máximo: 35 puntos)», «Este apartado se
valorará con un máximo de 12 puntos», «0,018 punto la hora», «Por cada día trabajado en...
0,0096 punto», «1,75 puntos por proceso», «Máster..... 2 puntos», «1 ECTS = 25 horas», «referidos
a la fecha de...»). Cada cifra sale con su cita literal y su página. Lo que no sabe asociar con
seguridad (cifras sueltas, tablas descolocadas, tiempos excluidos) lo deja en «pendientes» para que
el tribunal lo complete en la pantalla de revisión. El resultado pasa por la misma verificación que
la respuesta de una IA externa (propuesta.construir).
"""
from __future__ import annotations

import re

from decimal import Decimal

from . import propuesta as pr

_NUM = r"(?<![\w.,])(\d+(?:[.,]\d+)?)"
_F = re.I | re.S

# Líneas de cabecera y pie que se repiten en cada página de una resolución firmada
_CABECERAS = re.compile(r"^\s*(documento firmado electr[oó]nicamente|comprobada mediante el csv|p[aá]gina \d+ de \d+\s*$|"
                        r"referencia:\s|procedimiento:\s|https?://\S+\s*$)", re.I)

_CONCURSO = re.compile(r"fase\s+(?:de\s+)?concurso\W{0,6}(?:[^.]{0,40}?)m[aá]xim[oa]\W{0,4}(?:de\s+)?" + _NUM +
                       r"\s*puntos?\W{0,2}", _F)
_APARTADO = re.compile(r"(?:este\s+apartado|se\s+valorar[aá])\s+(?:se\s+valorar[aá]\s+)?(?:con\s+)?(?:un\s+)?"
                       r"(?:m[aá]ximo|m[aá]xima\s+puntuaci[oó]n)\s+(?:de\s+)?" + _NUM + r"\s*puntos?", _F)
_APARTADO_TITULO = re.compile(r"(?m)^\s*(?:[A-Z]|\d+(?:\.\d+)*)[).\-–]+\s*([^\n(]{3,90}?)\s*\(\s*(?:hasta\s+un\s+)?"
                              r"m[aá]ximo(?:\s+de)?:?\s*" + _NUM + r"\s*puntos?\s*\)")
_POR_UNIDAD = re.compile(_NUM + r"\s*puntos?\s*(?:/|\s+(?:la|el|por(?:\s+cada)?|cada)\s+)(hora|d[ií]a|mes|a[ñn]o)\b", _F)
_POR_CADA = re.compile(r"por\s+cada\s+(hora|d[ií]a|mes|a[ñn]o)\b((?:(?!por\s+cada).){0,240}?)" + _NUM + r"\s*puntos?", _F)
_POR_ELEMENTO = re.compile(_NUM + r"\s*puntos?\s+por\s+(?:cada\s+)?(?!cada\b|hora|d[ií]a|mes|a[ñn]o)([a-záéíóúñ]+(?:\s+[a-záéíóúñ]+)?)", _F)
_FILA_TABLA = re.compile(r"(?m)^[\s•\-]*([^\n.…]{2,80}?)\s*[.…·_]{2,}[.…·_\s]*" + _NUM + r"\s*puntos?", re.I)
_ECTS = re.compile(r"(?<!\d)1\s*(?:cr[eé]dito\s*)?(ECTS|ECST|E\.C\.T\.S\.?)\s*=\s*(\d+)(?:\s*horas?)?", _F)
_ECTS2 = re.compile(r"cr[eé]ditos?\s+ects\s+(?:equivale|equivalen|se\s+computar[aá]n?\s+como|ser[aá]n?)\s+(?:a\s+)?(\d+)\s*horas", _F)
_CREDITO = re.compile(r"(?<!\d)1\s*cr[eé]dito\s*=\s*(\d+)\s*horas?", _F)
_FECHA_REF = re.compile(r"m[eé]ritos[^.]{0,200}?referid[oa]s?\s+(?:siempre\s+)?a\s+la\s+(fecha\s+[^.;:,]{5,120})", _F)
_MINIMO_HORAS = re.compile(r"(?:al\s+menos|m[ií]nim[oa]\s+de|igual\s+o\s+superior\s+a)\s+" + _NUM + r"\s*horas", _F)
_SUPERIOR_HORAS = re.compile(r"(?<!igual\s)(?<!o\s)superior(?:es)?\s+a\s+" + _NUM + r"\s*horas", _F)
_EXCLUIDO = re.compile(r"(?:no\s+pudiendo\s+contabilizarse|no\s+se\s+(?:valorar|computar|contabilizar)[aá]n?|"
                       r"requisito\s+de\s+acceso)[^.]{0,160}?" + _NUM + r"\s*(meses|a[ñn]os|d[ií]as)", _F)
_SOLO_UNA = re.compile(r"solo\s+se\s+valorar[aá]\s+una|s[oó]lo\s+se\s+valorar[aá]\s+una|la\s+de\s+(?:m[aá]xima|mayor)\s+puntuaci[oó]n|"
                       r"no\s+(?:son|ser[aá]n)\s+acumulables", _F)
_FIN_CONCURSO = re.compile(r"el\s+tribunal\s+s[oó]lo\s+valorar[aá]|se\s+acreditar[aá]n?\s+mediante|"
                           r"acreditaci[oó]n\s+de\s+los\s+m[eé]ritos|calificaci[oó]n\s+(?:final|definitiva)|"
                           r"(?<![\d.])\d{1,2}\.\d{1,2}\.?\s*[-–]+\s*[A-ZÁÉÍÓÚÑ]{3,}", re.I)
_PUNTOS_SUELTOS = re.compile(_NUM + r"\s*puntos?\b", _F)

_UNIDAD = {"hora": "hora", "dia": "dia", "día": "dia", "mes": "mes", "ano": "anio", "año": "anio"}


def _limpiar(pagina: str) -> str:
    return "\n".join(ln for ln in (pagina or "").splitlines() if not _CABECERAS.search(ln))


def _plano(t: str) -> str:
    return re.sub(r"\s+", " ", t).strip()


def _cifra(t: str) -> str:
    return t.replace(",", ".")


def _unidad(t: str) -> str:
    return _UNIDAD[t.lower().replace("í", "i").replace("ñ", "n") if t.lower() not in _UNIDAD else t.lower()]


def _frase_antes(plano: str, pos: int) -> int:
    """Inicio del título que precede a «Este apartado...»: desde el último signo de cierre o viñeta, y
    si hay un tramo en mayúsculas («... Seguridad y salud TITULACIÓN DISTINTA ...»), desde ese tramo."""
    antes = plano[:pos].rstrip()
    antes = antes.rstrip(".:; ")
    cortes = [antes.rfind(c) for c in (". ", ": ", "; ", "•", "PUNTUACIÓN", ") ")]
    # Guion de lista: «... Seguridad y salud - Otra Titulación distinta ...»
    guiones = [x.start() for x in re.finditer(r"(?<=\s)[-–]\s+(?=[A-ZÁÉÍÓÚÑ])", antes)]
    if guiones and guiones[-1] > max(cortes):
        cortes.append(guiones[-1])
    ini = max(cortes)
    if ini >= 0 and antes[ini] not in "-–":
        ini += 1 if antes[ini] in ".:;•)" else len("PUNTUACIÓN")
    ini = max(ini, 0)
    trozo = antes[ini:]
    mm = re.search(r"\b[A-ZÁÉÍÓÚÑ]{3,}(?:\s+[A-ZÁÉÍÓÚÑ]{1,})+\b|\b[A-ZÁÉÍÓÚÑ]{4,}\b", trozo)
    if mm and mm.start() > 0:
        ini += mm.start()
    while ini < len(plano) and plano[ini] in " -•":
        ini += 1
    return ini


def _es_punto_de_lista(plano: str, ini: int, titulo: str) -> bool:
    """El título es un punto de una lista («- Otra Titulación...») y no un encabezado en mayúsculas."""
    minusculas = sum(ch.islower() for ch in titulo) > sum(ch.isupper() for ch in titulo)
    return minusculas and plano[:ini].rstrip().endswith(("-", "–", "•"))


def _es(x) -> str:
    return format(Decimal(x).normalize(), "f").replace(".", ",")


def _anidar(aps: list, dentro: list, total, pend: list) -> list:
    """Pone dentro del apartado anterior los que las bases presentan como un punto de su lista, solo si
    las cuentas lo confirman: los máximos de primer nivel suman el total sin ellos y no con ellos."""
    if not any(dentro) or dentro[0]:
        return aps
    fuera = [a for a, d in zip(aps, dentro) if not d]
    suma = sum(Decimal(a["tope"]) for a in fuera)
    confirma = total is not None and suma == Decimal(total)
    salida = []
    for a, d in zip(aps, dentro):
        if not d:
            salida.append(a)
            continue
        padre = salida[-1] if confirma else next(x for x in reversed(fuera) if aps.index(x) < aps.index(a))
        if confirma and Decimal(a["tope"]) <= Decimal(padre["tope"]):
            padre.setdefault("apartados", []).append(a)
            cuenta = " + ".join(_es(x["tope"]) for x in fuera)
            pend.append(f"Comprueba que «{a['nombre']}» va dentro de «{padre['nombre']}»: en las bases es un punto de "
                        f"ese apartado y así los máximos suman el total ({cuenta} = {_es(total)}). Si no es así, sácalo "
                        f"con «Mover a».")
        else:
            salida.append(a)
            pend.append(f"«{a['nombre']}» parece un punto de «{padre['nombre']}», pero los máximos no lo confirman. "
                        f"Si va dentro, intégralo con «Mover a».")
    return salida


def _nombre_titulo(t: str) -> str:
    t = t.strip(" .:-•")
    if sum(ch.isupper() for ch in t) > sum(ch.islower() for ch in t):
        t = t.lower()
        t = t[:1].upper() + t[1:]
    return t[:120]


def _tipo(nombre: str, texto: str) -> str:
    n = nombre.lower()
    for tipo, pat in (("formacion", r"formaci|curso"), ("experiencia", r"experiencia|servicios\s+prestados|trabajad"),
                      ("titulacion", r"titulaci|t[ií]tulo"), ("procesos", r"proceso|oposici|ejercicio")):
        if re.search(pat, n):
            return tipo
    for tipo, pat in (("formacion", r"\bcursos?\b|\bhora\b"), ("experiencia", r"por\s+cada\s+(d[ií]a|mes)\s+trabajad")):
        if re.search(pat, texto, re.I):
            return tipo
    return "otros"


_BASE_PLANO = re.compile(r"(?:^|(?<=\s))(\d{1,2}(?:\.\d{1,2})+)\.?(?:\s*[-–]+)?\s+(?=[A-ZÁÉÍÓÚÑ])")


def _base_anterior(planos: list, n_pag: int, pos: int, por_defecto: str = "") -> str:
    """Último número de base («6.2», «3.2») que aparece antes de esa posición (texto plano de la página)."""
    for i in range(n_pag - 1, -1, -1):
        t = planos[i] if i != n_pag - 1 else planos[i][:pos]
        ms = list(_BASE_PLANO.finditer(t))
        if ms:
            return ms[-1].group(1)
    return por_defecto


def _cita(texto, base, pagina) -> dict:
    return {"texto": _plano(texto), "base": base or "", "pagina": pagina}


def leer(doc) -> dict:
    """Propuesta (formato de propuesta.py) sacada del documento de bases."""
    pags = [_limpiar(p) for p in doc.paginas]
    planos = [_plano(p) for p in pags]
    prop = {"formato": pr.FORMATO, "proceso": "", "apartados": [], "equivalencias": [], "pendientes": []}
    pend = prop["pendientes"]

    # Fase de concurso: dónde empieza y su máximo
    ini_pag, ini_pos, base_conc = 0, 0, ""
    for i, pl in enumerate(planos):
        mc = _CONCURSO.search(pl)
        if mc:
            base_conc = _base_anterior(planos, i + 1, mc.start() + 1)
            prop["total"] = {"puntos": _cifra(mc.group(1)), "cita": _cita(pl[mc.start():mc.end()], base_conc, i + 1)}
            ini_pag, ini_pos = i, mc.end()
            break
    else:
        pend.append("No se ha encontrado la puntuación máxima de la fase de concurso: indícala a mano.")

    # Apartados: «Este apartado se valorará con un máximo de N puntos» o «A) Formación (máximo N puntos)»
    marcas = []   # (pagina, inicio, fin, nombre, tope, cita)
    for i in range(ini_pag, len(planos)):
        pl = planos[i]
        desde = ini_pos if i == ini_pag else 0
        for ma in _APARTADO.finditer(pl, desde):
            ini = _frase_antes(pl, ma.start())
            nombre = _nombre_titulo(pl[ini:ma.start()])
            marcas.append((i, ini, ma.end(), nombre or "Apartado", ma.group(1), pl[ini:ma.end()]))
        for ma in _APARTADO_TITULO.finditer(pags[i]):
            nombre = ma.group(1)
            if re.search(r"concurso|oposici", nombre, re.I):
                continue
            pos = pl.find(_plano(ma.group(0)))
            if pos < desde:
                continue
            marcas.append((i, pos, pos + len(_plano(ma.group(0))), _nombre_titulo(nombre), ma.group(2),
                           _plano(ma.group(0))))
    marcas.sort(key=lambda x: (x[0], x[1]))
    if not marcas:
        pend.append("No se han encontrado los apartados del concurso: añádelos a mano.")

    dentro = []   # qué apartados aparecen como un punto de la lista del anterior
    for k, (pg, ini, fin, nombre, tope, cita_txt) in enumerate(marcas):
        dentro.append(_es_punto_de_lista(planos[pg], ini, cita_txt.split(". ")[0]))
        # Texto del apartado: hasta el siguiente apartado (o, en el último, hasta el final de la página siguiente)
        if k + 1 < len(marcas):
            pg2, ini2 = marcas[k + 1][0], marcas[k + 1][1]
        else:
            pg2, ini2 = min(pg + 1, len(planos) - 1), None
        trozos = []   # (pagina, texto plano, texto con líneas)
        for i in range(pg, pg2 + 1):
            a = fin if i == pg else 0
            b = ini2 if (i == pg2 and ini2 is not None) else len(planos[i])
            if a < b:
                trozos.append((i + 1, planos[i][a:b]))
        if k + 1 == len(marcas):
            cortados = []
            for pagina, t in trozos:
                mf = _FIN_CONCURSO.search(t)
                cortados.append((pagina, t[:mf.start()] if mf else t))
                if mf:
                    break
            trozos = cortados
        texto = " ".join(t for _, t in trozos)
        base = _base_anterior(planos, pg + 1, ini, base_conc) or base_conc
        tipo = _tipo(nombre, texto)
        ap = {"nombre": nombre, "tipo": tipo, "tope": _cifra(tope), "cita": _cita(cita_txt, base, pg + 1), "reglas": []}
        usados = {_cifra(tope)}
        vistos = set()

        def regla(nombre_r, forma, unidad, valor, cita_txt, pagina, **extra):
            clave = (forma, unidad, valor)
            if clave in vistos:
                return
            vistos.add(clave)
            usados.add(valor)
            ap["reglas"].append(dict({"nombre": nombre_r, "forma": forma, "unidad": unidad, "valor": valor,
                                      "cita": _cita(cita_txt, base, pagina)}, **extra))

        for pagina, t in trozos:
            for mm in _POR_CADA.finditer(t):
                frase = _plano(mm.group(0))
                nom = _plano("Por cada " + mm.group(1) + mm.group(2)).rstrip(" .,:")
                regla(nom[:120], "unidad", _unidad(mm.group(1)), _cifra(mm.group(3)), frase, pagina)
            for mm in _POR_UNIDAD.finditer(t):
                ini_f = max(t.rfind(". ", 0, mm.start()) + 2, t.rfind("- ", 0, mm.start()) + 2, 0)
                frase = t[ini_f:mm.end()]
                if len(frase) > 200:
                    frase = t[mm.start():mm.end()]
                nom = "Cursos de formación" if tipo == "formacion" else f"Por {mm.group(2).lower()}"
                regla(nom, "unidad", _unidad(mm.group(2)), _cifra(mm.group(1)), frase, pagina)
            for mm in _POR_ELEMENTO.finditer(t):
                fin_f = t.find(".", mm.end())
                frase = t[mm.start():fin_f + 1 if 0 <= fin_f < mm.end() + 60 else mm.end()]
                regla(f"Por {mm.group(2).lower()}", "elemento", "elemento", _cifra(mm.group(1)), frase, pagina)
        # Tablas con puntos de relleno («Máster........ 2 puntos»), en el texto con saltos de línea
        filas = []
        for i in range(pg, pg2 + 1):
            t = pags[i]
            for mf in _FILA_TABLA.finditer(t):
                p_plano = planos[i].find(_plano(mf.group(0)))
                if i == pg and p_plano < fin or (i == pg2 and ini2 is not None and p_plano >= ini2):
                    continue
                filas.append({"nombre": mf.group(1).strip(" .…•-"), "valor": _cifra(mf.group(2)),
                              "cita": _cita(mf.group(0), base, i + 1)})
        if len(filas) >= 2:
            sel = "mejor" if _SOLO_UNA.search(texto) else "todos"
            ap["reglas"].append({"nombre": nombre, "forma": "tabla", "unidad": "elemento", "seleccion": sel,
                                 "tabla": filas, "cita": ap["cita"]})
            usados |= {f["valor"] for f in filas}
            if sel == "todos":
                pend.append(f"«{nombre}»: las bases no dicen claramente si los méritos de la tabla se suman o "
                            f"solo cuenta el de más puntos. Compruébalo.")
        # Titulación con una sola puntuación en la columna de puntos («1 punto» por tenerla)
        if tipo == "titulacion" and not ap["reglas"]:
            for pagina, t in trozos:
                puntos = list(_PUNTOS_SUELTOS.finditer(t))
                if not re.search(r"en\s+posesi[oó]n", t, re.I) or len({_cifra(x.group(1)) for x in puntos}) != 1:
                    continue
                valor = _cifra(puntos[0].group(1))
                if len(t) > 500 or Decimal(valor) > Decimal(_cifra(tope)):
                    continue
                regla("Por titulación", "elemento", "elemento", valor, t, pagina)
                pend.append(f"«{nombre}»: se propone {_es(valor)} punto{'' if valor == '1' else 's'} por cada titulación, "
                            f"con el máximo de {_es(_cifra(tope))}. Compruébalo.")
                break
        # Mínimo de horas en formación (la cifra lleva su propia cita)
        if tipo == "formacion":
            r0 = next((r for r in ap["reglas"] if r["unidad"] == "hora"), None)
            for pagina, t in trozos:
                mm = _MINIMO_HORAS.search(t)
                if mm and r0 is not None and "minimo" not in r0:
                    ini_f = max(t.rfind(". ", 0, mm.start()) + 2, t.rfind("• ", 0, mm.start()) + 2, 0)
                    r0["minimo"] = _cifra(mm.group(1))
                    r0["citas_cifras"] = {"minimo": _cita(t[ini_f:mm.end()], base, pagina)}
                    usados.add(r0["minimo"])
                ms = _SUPERIOR_HORAS.search(t)
                if ms:
                    pend.append(f"«{nombre}»: las bases piden cursos de duración superior a {ms.group(1)} horas. "
                                f"Fija el mínimo a mano (superior a {ms.group(1)} no incluye {ms.group(1)}).")
        # Tiempo excluido por ser requisito de acceso
        for _, t in trozos:
            mm = _EXCLUIDO.search(t)
            if mm:
                pend.append(f"«{nombre}»: las bases excluyen los primeros {mm.group(1)} {mm.group(2)} (requisito de "
                            f"acceso). Fija a mano el tiempo excluido en la unidad de la regla.")
                usados.add(_cifra(mm.group(1)))
        # Cifras de puntos que no se han podido asociar
        sueltas = []
        for _, t in trozos:
            for mm in _PUNTOS_SUELTOS.finditer(t):
                c = _cifra(mm.group(1))
                if c not in usados and c not in sueltas:
                    sueltas.append(c)
        if sueltas:
            pend.append(f"«{nombre}»: hay cifras que no se han podido asociar a una regla ("
                        + "; ".join(s.replace(".", ",") + (" punto" if s == "1" else " puntos") for s in sueltas) + "). Complétalo a mano.")
        if not ap["reglas"]:
            pend.append(f"«{nombre}»: no se ha encontrado la forma de puntuar. Añade la regla a mano.")
        prop["apartados"].append(ap)
    prop["apartados"] = _anidar(prop["apartados"], dentro, (prop.get("total") or {}).get("puntos"), pend)

    # Equivalencias en horas y fecha de referencia (en todo el documento)
    for i, pl in enumerate(planos):
        base = ""
        for mm in _ECTS.finditer(pl):
            base = _base_anterior(planos, i + 1, mm.start(), base_conc)
            if not any(e["de"] == "ects" for e in prop["equivalencias"]):
                prop["equivalencias"].append({"de": "ects", "horas": mm.group(2), "cita": _cita(mm.group(0), base, i + 1)})
        for mm in _ECTS2.finditer(pl):
            if not any(e["de"] == "ects" for e in prop["equivalencias"]):
                base = _base_anterior(planos, i + 1, mm.start(), base_conc)
                prop["equivalencias"].append({"de": "ects", "horas": mm.group(1), "cita": _cita(mm.group(0), base, i + 1)})
        for mm in _CREDITO.finditer(pl):
            contexto = pl[max(0, mm.start() - 400):mm.start()]
            if re.search(r"\bCFC\b|formaci[oó]n\s+continuada", contexto, re.I):
                if not any(e["de"] == "cfc" for e in prop["equivalencias"]):
                    base = _base_anterior(planos, i + 1, mm.start(), base_conc)
                    prop["equivalencias"].append({"de": "cfc", "horas": mm.group(1),
                                                  "cita": _cita(mm.group(0), base, i + 1)})
            else:
                pend.append(f"Página {i + 1}: «{_plano(mm.group(0))}» sin decir de qué créditos se trata. "
                            f"Añade la equivalencia a mano si procede.")
        if "fecha_referencia" not in prop:
            mm = _FECHA_REF.search(pl)
            if mm:
                base = _base_anterior(planos, i + 1, mm.start())
                fr = _plano(mm.group(1))
                prop["fecha_referencia"] = {"texto": fr[:1].upper() + fr[1:],
                                            "cita": _cita(mm.group(0), base, i + 1)}
    if "fecha_referencia" not in prop:
        pend.append("Las bases no dicen a qué fecha se refieren los méritos: indícala a mano.")
    return prop


def proponer(doc):
    """Lee las bases y devuelve (baremo, informe) ya verificados (propuesta.construir)."""
    return pr.construir(leer(doc), doc, "Lectura de las bases por reglas")
