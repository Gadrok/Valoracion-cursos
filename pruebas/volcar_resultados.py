"""Vuelca a JSON todos los resultados observables de la app (motor y Excel) para comparar versiones.
Uso: python volcar_resultados.py <carpeta_del_codigo> <salida.json> [pdf_extra ...]"""
import glob, json, os, sys, tempfile
codigo, salida = sys.argv[1], sys.argv[2]
extra = sys.argv[3:]
sys.path.insert(0, codigo)
from valoracion import motor, excel
from openpyxl import load_workbook

DATOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos")
CAMPOS = ["paginas", "denominacion", "entidad", "tipo_entidad", "horas", "ects", "horas_computables",
          "materias", "claves", "propuesta", "decision", "motivos", "alertas", "ocr", "lectura_baja"]

def volcar_curso(c):
    return {k: getattr(c, k) for k in CAMPOS}

res = {"analisis": {}, "reanalisis": {}, "excel": {}, "excel_calculado": {}}
cfg = motor.Config()
archivos = sorted(f for f in glob.glob(os.path.join(DATOS, "*"))
                  if os.path.splitext(f)[1].lower() in (".pdf", ".jpg", ".jpeg", ".png")) + extra
aspirantes = []
for f in archivos:
    b = os.path.basename(f)
    nombre = "Hernández Ruiz, Fernando Jesús" if f in extra else ("Ana Alemán Francés" if b.startswith("3") and not b.startswith("30_") is False else "Juan Pérez García")
    if b.startswith(("30_", "31_", "32_", "33_")):
        nombre = "Ana Alemán Francés"
    cursos = motor.analizar_archivo(f, cfg, nombre)
    motor.marcar_duplicados(cursos)
    res["analisis"][b] = [volcar_curso(c) for c in cursos]
    # reaplicar con correcciones manuales
    if cursos and not cursos[0].manual:
        c = cursos[0]
        c.horas = (c.horas or 0) + 5
        c.editado = True
        c.observaciones = "obs"
        r = motor.reanalizar(c, cfg, nombre)
        res["reanalisis"][b] = volcar_curso(r) | {"observaciones": r.observaciones}
    a = motor.Aspirante(nombre=nombre, dni="12345678Z", cursos=motor.analizar_archivo(f, cfg, nombre))
    aspirantes.append(a)

def celdas(ruta):
    wb = load_workbook(ruta)
    out = {}
    for ws in wb.worksheets:
        filas = []
        for fila in ws.iter_rows():
            for c in fila:
                if c.value is None:
                    continue
                v = c.value
                if isinstance(v, str) and len(v) == 10 and v[2] == "/" and v[5] == "/":
                    v = "<fecha>"
                filas.append([c.coordinate, v if isinstance(v, (int, float, str)) else str(v),
                              c.font.name, c.font.sz, c.number_format])
        out[ws.title] = filas
    return out, dict(wb.properties.__dict__)

def calculados(ruta):
    """Valor que Excel mostraría en cada celda con fórmula de la hoja Resumen (None si falta «formulas»)."""
    try:
        import formulas
    except ImportError:
        return None
    sol = formulas.ExcelModel().loads(ruta).finish().calculate()
    out = {}
    for k, v in sol.items():
        hoja, _, celda = k.rpartition("!")
        if hoja.upper().endswith("RESUMEN'") and ":" not in celda:
            val = v.value[0, 0] if hasattr(v, "value") else v
            out[celda] = val if isinstance(val, (int, float, str)) else str(val)
    return out

d = tempfile.mkdtemp()
for cfg_x in (motor.Config(valor_hora=0.01, tope=0.0), motor.Config(valor_hora=0.025, tope=1.5)):
    clave = f"{cfg_x.valor_hora}-{cfg_x.tope}"
    excel.exportar_aspirante(aspirantes[0], cfg_x, os.path.join(d, "a.xlsx"))
    excel.exportar_resumen(aspirantes[:12], cfg_x, os.path.join(d, "r.xlsx"))
    ca, pa = celdas(os.path.join(d, "a.xlsx"))
    cr, pr = celdas(os.path.join(d, "r.xlsx"))
    res["excel"][clave] = {"aspirante": ca, "resumen": cr,
                           "metadatos": {k: str(v) for k, v in pr.items() if k in ("creator", "lastModifiedBy", "title", "subject", "keywords", "description")}}
    res["excel_calculado"][clave] = calculados(os.path.join(d, "r.xlsx"))
    res["totales_" + clave] = [motor.totales(a.cursos, cfg_x) for a in aspirantes]
with open(salida, "w", encoding="utf-8") as fh:
    json.dump(res, fh, ensure_ascii=False, indent=1, sort_keys=True)
print("volcado:", salida, len(res["analisis"]), "archivos")
