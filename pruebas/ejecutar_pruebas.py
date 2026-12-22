"""Pruebas de Valoración de Cursos frente a la versión 1.6 y a los cambios explicados de la 2.1.0.

1) Motor y Excel: se vuelcan todos los resultados (análisis de 22 certificados de prueba, correcciones
   manuales, totales y cada celda de los Excel: valores, fórmulas, fuente, formato y metadatos) y se
   comparan con pruebas/referencia_v1.6.json, generado con la versión 1.6.
   Los certificados escaneados dependen del motor de OCR (la referencia se generó con Tesseract): con
   otro motor (Apple Vision, OCR de Windows) en ellos sólo se comparan páginas, horas y propuesta.
   Toda diferencia tiene que figurar, explicada, en pruebas/cambios_2.1.0.json; si no, es un fallo.
2) Casos de criterio que cambian en la 2.1.0 (cambios_2.1.0.json): se muestra el resultado de la
   2.0.2 y el de la 2.1.0 con su explicación y se comprueba que el actual es el previsto.
3) Interfaz (test_completo.py) y novedades de la 2.1.0 (test_novedades.py).
4) Archivo de 40 cursos (test_extractos.py): separación y apertura de cada curso por separado.
5) OCR por sistema (test_ocr_plataformas.py): Windows usa su OCR integrado y macOS el de Apple.
6) Versión única (test_version.py).
7) Motor de baremo (test_baremo.py): pruebas de aceptación B y C (cálculo) y formas de puntuar.
8) Compatibilidad con la 2.1.0 (test_compatibilidad.py): prueba de aceptación A.
9) Baremo desde las bases (test_bases.py): prueba de aceptación F con unas bases ficticias.

Uso (desde la carpeta del proyecto):  .venv/bin/python pruebas/ejecutar_pruebas.py
Necesita las dependencias de la app y las del grupo «pruebas»; para los escaneados fuera de
macOS/Windows, Tesseract.
"""
import json, os, re, subprocess, sys, tempfile
AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="vc_pruebas_")  # no tocar los datos reales del usuario
if sys.platform == "win32":
    os.environ["APPDATA"] = os.environ["HOME"]

fallos = []
nueva = os.path.join(tempfile.mkdtemp(), "nueva.json")
subprocess.run([sys.executable, os.path.join(AQUI, "volcar_resultados.py"), RAIZ, nueva], check=True)
ref = json.load(open(os.path.join(AQUI, "referencia_v1.6.json"), encoding="utf-8"))
cambios = json.load(open(os.path.join(AQUI, "cambios_2.1.0.json"), encoding="utf-8"))
explicados = []  # (explicación, celdas comprobadas)
act = json.load(open(nueva, encoding="utf-8"))
motor_igual = sys.platform not in ("darwin", "win32")  # la referencia usa Tesseract (Linux)
for archivo, cursos_ref in ref["analisis"].items():
    cursos = act["analisis"].get(archivo)
    escaneado = any(c["ocr"] for c in cursos_ref)
    if escaneado and not motor_igual:
        a = [(c["paginas"], c["horas"], c["propuesta"]) for c in cursos_ref]
        b = [(c["paginas"], c["horas"], c["propuesta"]) for c in cursos or []]
    else:
        a, b = cursos_ref, cursos
    if a != b:
        fallos.append(f"análisis distinto en {archivo}")


def cambio_excel(hoja, celda):
    col = re.match(r"[A-Z]+", celda).group(0)
    return next((c for c in cambios["excel"] if c["hoja"] == hoja and c["columna"] == col), None)


def comparar_excel(clave, v_ref, v_act, calculado):
    """Compara celda a celda; las celdas de un cambio explicado se comprueban por su valor calculado."""
    malas, vistas = [], {}
    for libro in v_ref:
        if libro == "metadatos":
            if v_ref[libro] != v_act.get(libro):
                malas.append("metadatos")
            continue
        for hoja in set(v_ref[libro]) | set(v_act.get(libro, {})):
            a = {x[0]: x for x in v_ref[libro].get(hoja, [])}
            b = {x[0]: x for x in v_act.get(libro, {}).get(hoja, [])}
            for celda in set(a) | set(b):
                if a.get(celda) == b.get(celda):
                    continue
                cambio = cambio_excel(hoja, celda) if libro == "resumen" else None
                if cambio is None:
                    malas.append(f"{libro}/{hoja}!{celda}")
                    continue
                if calculado is None:
                    malas.append(f"{libro}/{hoja}!{celda} (falta la librería «formulas» para comprobarla)")
                    continue
                esperado = a[celda][1] if celda in a else ""
                formato_igual = celda not in a or a[celda][2:] == b.get(celda, [None] * 5)[2:]
                if calculado.get(celda) != esperado or not formato_igual:
                    malas.append(f"{libro}/{hoja}!{celda}: calcula {calculado.get(celda)!r}, la 1.6 ponía {esperado!r}")
                else:
                    vistas.setdefault(cambio["explicacion"], set()).add(celda)
    for f in malas:
        fallos.append(f"excel distinto en {clave}: {f}")
    for expl, celdas_ok in vistas.items():
        explicados.append((expl, f"{clave}: {len(celdas_ok)} celdas con el mismo valor calculado que la 1.6"))


for clave, v in ref["reanalisis"].items():
    if not motor_igual and any(c["ocr"] for c in ref["analisis"][clave]):
        continue
    cambio = cambios["reanalisis"].get(clave)
    esperado = v
    if cambio:
        esperado = v | cambio["campos"]
        explicados.append((cambio["explicacion"], f"reanálisis de {clave}"))
    if act["reanalisis"].get(clave) != esperado:
        fallos.append(f"reanalisis distinto en {clave}")
if motor_igual:  # el Excel incluye los escaneados; fuera de Linux se compara la parte digital a través del análisis
    for clave, v in ref["excel"].items():
        comparar_excel(clave, v, act["excel"].get(clave, {}), act.get("excel_calculado", {}).get(clave))
for clave in [k for k in ref if k.startswith("totales_")]:
    if motor_igual and act.get(clave) != ref[clave]:
        fallos.append(f"totales distintos ({clave})")
print(f"Equivalencia con la versión 1.6: {len(ref['analisis'])} certificados, "
      f"{'SIN DIFERENCIAS INEXPLICADAS' if not fallos else str(len(fallos)) + ' diferencias'}")
for f in fallos:
    print("  ·", f)
for expl, detalle in explicados:
    print("  · cambio explicado:", detalle)
    print("      ", expl)

# Casos de criterio que cambian en la 2.1.0
sys.path.insert(0, RAIZ)
from valoracion import motor
CAMPOS_CASO = ("propuesta", "horas_computables", "tipo_entidad", "motivos", "alertas")
print(f"\nCasos de criterio de la 2.1.0 ({len(cambios['casos'])}):")
for caso in cambios["casos"]:
    r = motor.analizar_texto(caso["texto"], "caso.pdf", motor.Config(), aspirante="Juan Pérez García")
    actual = {k: getattr(r, k) for k in CAMPOS_CASO}
    antes, previsto = caso["v2_0_2"], caso["v2_1_0"]
    ok = actual == previsto
    resumen = lambda d: f"{d['propuesta']} ({d['horas_computables']:g} h)"
    cambio = "sin cambios" if antes == previsto else f"{resumen(antes)} → {resumen(previsto)}"
    print(f"  {'·' if ok else 'FALLO'} {caso['id']}: {cambio}")
    if antes != previsto:
        print("      ", caso["explicacion"])
    if not ok:
        fallos.append(f"caso {caso['id']}")
        print("       obtenido:", actual)

print()
for prueba in ("test_completo.py", "test_novedades.py", "test_extractos.py", "test_ocr_plataformas.py",
               "test_version.py", "test_baremo.py", "test_compatibilidad.py", "test_bases.py"):
    r = subprocess.run([sys.executable, os.path.join(AQUI, prueba)], cwd=RAIZ, capture_output=True, text=True)
    salida = r.stdout + r.stderr
    ok = r.returncode == 0 and "FALLO" not in salida and "False" not in salida.split("\n")[-50:].__str__()
    print(f"{prueba}: {'correcto' if ok else 'FALLO'}")
    if not ok:
        fallos.append(prueba)
        print(salida[-3000:])
print("\nRESULTADO:", "TODO CORRECTO" if not fallos else f"{len(fallos)} FALLO(S)")
sys.exit(1 if fallos else 0)
