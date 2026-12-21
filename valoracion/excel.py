# -*- coding: utf-8 -*-
"""Exportación a Excel: hoja por aspirante y resumen final."""
from __future__ import annotations

import datetime as _dt
import os
import re

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import FormulaRule

from . import reglas
from .motor import VALORABLE, NO_VALORABLE, DUDOSO

FUENTE = "Book Antiqua"
F = Font(name=FUENTE, size=11)
FB = Font(name=FUENTE, size=11, bold=True)
FBW = Font(name=FUENTE, size=11, bold=True, color="FFFFFF")
FILL_HEAD = PatternFill("solid", fgColor="1F3864")
FILL_LABEL = PatternFill("solid", fgColor="D9E1F2")
FILL = {VALORABLE: PatternFill("solid", fgColor="E2EFDA"),
        NO_VALORABLE: PatternFill("solid", fgColor="F8D7DA"),
        DUDOSO: PatternFill("solid", fgColor="FFF2CC")}
THIN = Side(style="thin", color="A6A6A6")
BORDE = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
JUST = Alignment(horizontal="justify", vertical="top", wrap_text=True)
CENT = Alignment(horizontal="center", vertical="top", wrap_text=True)
DER = Alignment(horizontal="right", vertical="top")
ORDEN = {VALORABLE: 0, DUDOSO: 1, NO_VALORABLE: 2}


def _limpiar_meta(wb):
    wb.properties.creator = ""
    wb.properties.lastModifiedBy = ""
    wb.properties.title = ""
    wb.properties.description = ""
    wb.properties.keywords = ""
    wb.properties.subject = ""
    wb.properties.category = ""


def nombre_archivo_seguro(s: str) -> str:
    s = re.sub(r"[\\/:*?\"<>|]+", " ", s or "").strip()
    return re.sub(r"\s+", " ", s)[:80] or "Aspirante"


class Formula(str):
    """Marca una cadena como fórmula de Excel (el resto de textos se guardan siempre como texto)."""


try:
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
except Exception:  # pragma: no cover
    ILLEGAL_CHARACTERS_RE = re.compile(r"[\000-\010]|[\013-\014]|[\016-\037]")


def _texto_seguro(v: str) -> str:
    v = ILLEGAL_CHARACTERS_RE.sub(" ", v)
    return v[:32000]


def _celda(ws, ref, valor, font=F, fill=None, align=JUST, borde=True, fmt=None):
    c = ws[ref]
    if isinstance(valor, Formula):
        c.value = str(valor)
    elif isinstance(valor, str):
        c.value = _texto_seguro(valor)
        c.data_type = "s"  # un texto que empiece por "=" no debe convertirse en fórmula
    else:
        c.value = valor
    c.font = font
    c.alignment = align
    if fill:
        c.fill = fill
    if borde:
        c.border = BORDE
    if fmt:
        c.number_format = fmt
    return c


COLS = [("Nº", 5), ("Archivo", 24), ("Pág.", 6), ("Denominación del curso", 42), ("Entidad", 30),
        ("Tipo de entidad", 22), ("Horas", 8), ("ECTS", 7), ("Horas computables", 11),
        ("Materia relacionada", 30), ("Propuesta automática", 15), ("Decisión final", 15),
        ("Motivación / avisos", 60), ("Observaciones", 30), ("Puntos", 10)]


def hoja_aspirante(ws, asp, cfg, valor_ref=None, tope_ref=None):
    """Escribe la valoración de un aspirante en la hoja ws.
    valor_ref/tope_ref: referencias (p. ej. "Resumen!$D$3") para enlazar con el resumen.
    Devuelve un diccionario con las celdas de totales."""
    ws.sheet_view.showGridLines = False
    for i, (_, w) in enumerate(COLS, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ultima = get_column_letter(len(COLS))
    ws.merge_cells(f"A1:{ultima}1")
    _celda(ws, "A1", "VALORACIÓN DE FORMACIÓN (CURSOS) · FASE DE CONCURSO", FB, align=CENT, borde=False)
    datos = [("Convocatoria / plaza", cfg.convocatoria or ""),
             ("Aspirante", asp.nombre.strip()),
             ("DNI/NIE", (asp.dni or "").strip()),
             ("Valor por hora (puntos)", Formula("=" + valor_ref) if valor_ref else cfg.valor_hora),
             ("Puntuación máxima del apartado (0 = sin límite)", Formula("=" + tope_ref) if tope_ref else cfg.tope),
             ("Fecha de valoración", _dt.date.today().strftime("%d/%m/%Y"))]
    for i, (k, v) in enumerate(datos, 3):
        ws.merge_cells(f"A{i}:D{i}")
        _celda(ws, f"A{i}", k, FB, FILL_LABEL)
        for col in "BCD":
            ws[f"{col}{i}"].border = BORDE
        ws.merge_cells(f"E{i}:G{i}")
        fmt = "0.0000" if i in (6,) else ("0.00" if i == 7 else None)
        _celda(ws, f"E{i}", v, F, align=DER if isinstance(v, (int, float, Formula)) else JUST, fmt=fmt)
        for col in "FG":
            ws[f"{col}{i}"].border = BORDE
    VALOR, TOPE = "$E$6", "$E$7"
    fh = 10
    for i, (t, _) in enumerate(COLS, 1):
        _celda(ws, f"{get_column_letter(i)}{fh}", t, FBW, FILL_HEAD, CENT)
    ws.row_dimensions[fh].height = 32
    cursos = sorted(asp.cursos, key=lambda c: ORDEN.get(c.decision, 3))
    r = fh
    for n, c in enumerate(cursos, 1):
        r = fh + n
        vals = [n, c.archivo, c.paginas, c.denominacion, c.entidad, c.tipo_entidad,
                c.horas if c.horas is not None else None, c.ects if c.ects is not None else None,
                c.horas_computables, "; ".join(c.materias), c.propuesta, c.decision, c.motivo_txt(),
                c.observaciones, None]
        for i, v in enumerate(vals, 1):
            col = get_column_letter(i)
            al = DER if i in (1, 7, 8, 9, 15) else (CENT if i in (3, 11, 12) else JUST)
            fmt = "0.##" if i in (7, 8, 9) else None
            _celda(ws, f"{col}{r}", v, F, align=al, fmt=fmt)
        ws[f"L{r}"].fill = FILL.get(c.decision, FILL[DUDOSO])
        ws[f"L{r}"].font = FB
        ws[f"K{r}"].fill = FILL.get(c.propuesta, FILL[DUDOSO])
        _celda(ws, f"O{r}", Formula(f'=IF(L{r}="{VALORABLE}",I{r}*{VALOR},0)'), F, align=DER, fmt="0.0000")
    fin = max(r, fh + 1)
    if cursos:
        dv = DataValidation(type="list", formula1=f'"{VALORABLE},{DUDOSO},{NO_VALORABLE}"', allow_blank=False)
        ws.add_data_validation(dv)
        dv.add(f"L{fh + 1}:L{fin}")
        for est, fill in FILL.items():
            ws.conditional_formatting.add(f"L{fh + 1}:L{fin}",
                                          FormulaRule(formula=[f'L{fh + 1}="{est}"'], fill=fill))
        ws.auto_filter.ref = f"A{fh}:{ultima}{fin}"
    ws.freeze_panes = f"A{fh + 1}"
    # Totales
    t0 = fin + 2
    rng_l, rng_i, rng_o = f"L{fh + 1}:L{fin}", f"I{fh + 1}:I{fin}", f"O{fh + 1}:O{fin}"
    tot = [("Cursos presentados", f"=COUNTA(D{fh + 1}:D{fin})", "0"),
           ("Cursos valorados", f'=COUNTIF({rng_l},"{VALORABLE}")', "0"),
           ("Cursos no valorados", f'=COUNTIF({rng_l},"{NO_VALORABLE}")', "0"),
           ("Cursos dudosos pendientes de revisión", f'=COUNTIF({rng_l},"{DUDOSO}")', "0"),
           ("Horas valoradas", f'=SUMIF({rng_l},"{VALORABLE}",{rng_i})', "0.##"),
           ("Puntuación bruta", f"=SUM({rng_o})", "0.0000"),
           ("PUNTUACIÓN FINAL DEL APARTADO", f"=IF({TOPE}>0,MIN({TOPE},SUM({rng_o})),SUM({rng_o}))", "0.0000")]
    for i, (k, f, fmt) in enumerate(tot):
        rr = t0 + i
        ws.merge_cells(f"K{rr}:N{rr}")
        _celda(ws, f"K{rr}", k, FB, FILL_LABEL)
        for col in "LMN":
            ws[f"{col}{rr}"].border = BORDE
        _celda(ws, f"O{rr}", Formula(f), FB if i == len(tot) - 1 else F, align=DER, fmt=fmt)
    ws.print_options.horizontalCentered = True
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = f"{fh}:{fh}"
    return {"presentados": f"O{t0}", "valorados": f"O{t0 + 1}", "no": f"O{t0 + 2}", "dudosos": f"O{t0 + 3}",
            "horas": f"O{t0 + 4}", "bruto": f"O{t0 + 5}", "final": f"O{t0 + 6}"}


def hoja_criterios(wb, cfg):
    ws = wb.create_sheet("Criterios")
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 4
    ws.column_dimensions["B"].width = 110
    _celda(ws, "B1", "CRITERIOS DE VALORACIÓN APLICADOS", FB, borde=False)
    r = 3
    for t in reglas.CRITERIOS_TEXTO:
        _celda(ws, f"A{r}", "•", F, borde=False, align=CENT)
        _celda(ws, f"B{r}", t, F, borde=False)
        r += 1
    r += 1
    _celda(ws, f"B{r}", "Materias relacionadas con la plaza (en todo caso):", FB, borde=False)
    r += 1
    for m in reglas.MATERIAS:
        _celda(ws, f"A{r}", "•", F, borde=False, align=CENT)
        _celda(ws, f"B{r}", m, F, borde=False)
        r += 1
    if cfg.claves_plaza.strip():
        r += 1
        _celda(ws, f"B{r}", "Funciones de la plaza (palabras clave adicionales): " + cfg.claves_plaza, F, borde=False)
    r += 2
    _celda(ws, f"B{r}", f"Valor por hora: {cfg.valor_hora} puntos. Puntuación máxima del apartado: "
                         f"{cfg.tope if cfg.tope else 'sin límite'}. Equivalencia: 1 ECTS = 25 horas.", F, borde=False)
    r += 2
    _celda(ws, f"B{r}", "La columna «Propuesta automática» es orientativa; la «Decisión final» es la adoptada tras la revisión.",
           F, borde=False)


def exportar_aspirante(asp, cfg, ruta):
    wb = Workbook()
    ws = wb.active
    ws.title = "Valoración"
    hoja_aspirante(ws, asp, cfg)
    hoja_criterios(wb, cfg)
    _limpiar_meta(wb)
    os.makedirs(os.path.dirname(ruta) or ".", exist_ok=True)
    wb.save(ruta)
    return ruta


def exportar_resumen(aspirantes, cfg, ruta):
    wb = Workbook()
    ws = wb.active
    ws.title = "Resumen"
    ws.sheet_view.showGridLines = False
    cols = [("Nº", 5), ("Aspirante", 38), ("DNI/NIE", 14), ("Cursos presentados", 12), ("Valorados", 11),
            ("No valorados", 11), ("Dudosos pendientes", 12), ("Horas valoradas", 12), ("Puntuación bruta", 13),
            ("Puntuación final", 13), ("Observaciones", 40)]
    for i, (_, w) in enumerate(cols, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.merge_cells("A1:K1")
    _celda(ws, "A1", "RESUMEN DE VALORACIÓN DE FORMACIÓN (CURSOS)", FB, align=CENT, borde=False)
    ws.merge_cells("A2:K2")
    _celda(ws, "A2", cfg.convocatoria or "", F, align=CENT, borde=False)
    ws.merge_cells("A3:C3"); _celda(ws, "A3", "Valor por hora (puntos)", FB, FILL_LABEL)
    _celda(ws, "D3", cfg.valor_hora, F, align=DER, fmt="0.0000")
    ws.merge_cells("A4:C4"); _celda(ws, "A4", "Puntuación máxima (0 = sin límite)", FB, FILL_LABEL)
    _celda(ws, "D4", cfg.tope, F, align=DER, fmt="0.00")
    for col in "BC":
        ws[f"{col}3"].border = BORDE
        ws[f"{col}4"].border = BORDE
    fh = 6
    for i, (t, _) in enumerate(cols, 1):
        _celda(ws, f"{get_column_letter(i)}{fh}", t, FBW, FILL_HEAD, CENT)
    ws.row_dimensions[fh].height = 32
    # Hojas por aspirante (fuente de verdad: si se cambia una decisión en su hoja, el resumen se actualiza)
    usados = {"resumen", "detalle de cursos", "criterios"}
    hojas = []
    for n, a in enumerate(aspirantes, 1):
        base = re.sub(r"[\[\]:*?/\\']", " ", f"{n:02d} {a.nombre.strip() or 'Aspirante'}")[:28].strip() or f"{n:02d}"
        nombre, k = base, 2
        while nombre.lower() in usados:
            nombre = f"{base[:25]}_{k}"; k += 1
        usados.add(nombre.lower())
        wsa = wb.create_sheet(nombre)
        refs = hoja_aspirante(wsa, a, cfg, valor_ref="Resumen!$D$3", tope_ref="Resumen!$D$4")
        hojas.append((nombre, refs))
    r = fh
    for n, a in enumerate(aspirantes, 1):
        r = fh + n
        hoja, refs = hojas[n - 1]
        q = "'" + hoja + "'!"
        # Observaciones con fórmula: se actualizan si el tribunal cambia decisiones en las hojas
        pend = f'IF(G{r}>0,G{r}&" curso(s) pendiente(s) de revisión","")'
        maxi = f'IF(AND($D$4>0,I{r}>$D$4),"Alcanza la puntuación máxima","")'
        obs = Formula(f'={pend}&IF(AND(G{r}>0,$D$4>0,I{r}>$D$4),"; ","")&{maxi}')
        vals = [n, a.nombre.strip(), a.dni.strip(), Formula("=" + q + refs["presentados"]),
                Formula("=" + q + refs["valorados"]), Formula("=" + q + refs["no"]),
                Formula("=" + q + refs["dudosos"]), Formula("=" + q + refs["horas"]),
                Formula(f"=H{r}*$D$3"), Formula(f"=IF($D$4>0,MIN($D$4,I{r}),I{r})"), obs]
        for i, v in enumerate(vals, 1):
            al = JUST if i in (2, 11) else (CENT if i == 3 else DER)
            fmt = "0.0000" if i in (9, 10) else ("0.##" if i == 8 else None)
            _celda(ws, f"{get_column_letter(i)}{r}", v, FB if i == 10 else F, align=al, fmt=fmt)
    fin = max(r, fh + 1)
    # Dudosos pendientes en amarillo, también si el tribunal cambia decisiones dentro del Excel
    ws.conditional_formatting.add(f"G{fh + 1}:G{fin}", FormulaRule(formula=[f"G{fh + 1}>0"], fill=FILL[DUDOSO]))
    ws.auto_filter.ref = f"A{fh}:K{fin}"
    ws.freeze_panes = f"A{fh + 1}"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True

    # Detalle global
    wd = wb.create_sheet("Detalle de cursos")
    wd.sheet_view.showGridLines = False
    dcols = [("Aspirante", 30), ("DNI/NIE", 13)] + COLS[1:-1] + [("Puntos", 10)]
    for i, (_, w) in enumerate(dcols, 1):
        wd.column_dimensions[get_column_letter(i)].width = w
    for i, (t, _) in enumerate(dcols, 1):
        _celda(wd, f"{get_column_letter(i)}1", t, FBW, FILL_HEAD, CENT)
    wd.row_dimensions[1].height = 32
    r = 1
    for a in aspirantes:
        for c in sorted(a.cursos, key=lambda c: ORDEN.get(c.decision, 3)):
            r += 1
            vals = [a.nombre.strip(), (a.dni or "").strip(), c.archivo, c.paginas, c.denominacion, c.entidad, c.tipo_entidad,
                    c.horas, c.ects, c.horas_computables, "; ".join(c.materias), c.propuesta, c.decision,
                    c.motivo_txt(), c.observaciones, Formula(f'=IF(M{r}="{VALORABLE}",J{r}*Resumen!$D$3,0)')]
            for i, v in enumerate(vals, 1):
                al = DER if i in (8, 9, 10, 16) else (CENT if i in (2, 4, 12, 13) else JUST)
                fmt = "0.##" if i in (8, 9, 10) else ("0.0000" if i == 16 else None)
                _celda(wd, f"{get_column_letter(i)}{r}", v, F, align=al, fmt=fmt)
            wd[f"M{r}"].fill = FILL.get(c.decision, FILL[DUDOSO])
            wd[f"M{r}"].font = FB
    wd.auto_filter.ref = f"A1:{get_column_letter(len(dcols))}{max(r, 2)}"
    wd.freeze_panes = "C2"

    hoja_criterios(wb, cfg)
    orden = ["Resumen", "Detalle de cursos"] + [h for h, _ in hojas] + ["Criterios"]
    wb._sheets = [wb[n] for n in orden]
    wb.active = 0
    _limpiar_meta(wb)
    os.makedirs(os.path.dirname(ruta) or ".", exist_ok=True)
    wb.save(ruta)
    return ruta
