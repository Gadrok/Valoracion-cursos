"""Pruebas de equivalencia de Valoración de Cursos 2.0 frente a la versión 1.6.

1) Motor y Excel: se vuelcan todos los resultados (análisis de 22 certificados de prueba, correcciones
   manuales, totales y cada celda de los Excel: valores, fórmulas, fuente, formato y metadatos) y se
   comparan con pruebas/referencia_v1.6.json, generado con la versión 1.6.
   Los certificados escaneados dependen del motor de OCR (la referencia se generó con Tesseract): con
   otro motor (Apple Vision, OCR de Windows) en ellos sólo se comparan páginas, horas y propuesta.
2) Interfaz (test_completo.py): 35 comprobaciones de uso real (cargar, corregir, reaplicar, guardar,
   recuperar, exportar...).
3) Archivo de 40 cursos (test_extractos.py): separación y apertura de cada curso por separado.
4) OCR por sistema (test_ocr_plataformas.py): Windows usa su OCR integrado y macOS el de Apple.

Uso (desde la carpeta del proyecto):  .venv/bin/python pruebas/ejecutar_pruebas.py
Necesita las dependencias de la app; para los escaneados fuera de macOS/Windows, Tesseract.
"""
import json, os, subprocess, sys, tempfile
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
for seccion in ("reanalisis", "excel"):
    for clave, v in ref[seccion].items():
        if seccion == "reanalisis" and not motor_igual and any(c["ocr"] for c in ref["analisis"][clave]):
            continue
        if seccion == "excel" and not motor_igual:
            continue  # el Excel incluye los escaneados; se compara la parte digital a través del análisis
        if act[seccion].get(clave) != v:
            fallos.append(f"{seccion} distinto en {clave}")
for clave in [k for k in ref if k.startswith("totales_")]:
    if motor_igual and act.get(clave) != ref[clave]:
        fallos.append(f"totales distintos ({clave})")
print(f"Equivalencia con la versión 1.6: {len(ref['analisis'])} certificados, "
      f"{'TODO IDÉNTICO' if not fallos else str(len(fallos)) + ' diferencias'}")
for f in fallos:
    print("  ·", f)

for prueba in ("test_completo.py", "test_extractos.py", "test_ocr_plataformas.py"):
    r = subprocess.run([sys.executable, os.path.join(AQUI, prueba)], cwd=RAIZ, capture_output=True, text=True)
    salida = r.stdout + r.stderr
    ok = r.returncode == 0 and "FALLO" not in salida and "False" not in salida.split("\n")[-50:].__str__()
    print(f"{prueba}: {'correcto' if ok else 'FALLO'}")
    if not ok:
        fallos.append(prueba)
        print(salida[-3000:])
print("\nRESULTADO:", "TODO CORRECTO" if not fallos else f"{len(fallos)} FALLO(S)")
sys.exit(1 if fallos else 0)
