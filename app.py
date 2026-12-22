# -*- coding: utf-8 -*-
"""Valoración de Cursos: punto de entrada.

Creado por Fernando Jesús Hernández Ruiz, Técnico de Administración General, Ayuntamiento de Benalmádena.
"""
import sys

# Certificado digital mínimo para la autoprueba (PDF de 1,5 KB, sin metadatos)
_PDF_PRUEBA = "JVBERi0xLjMKJZOMi54gUmVwb3J0TGFiIEdlbmVyYXRlZCBQREYgZG9jdW1lbnQgKG9wZW5zb3VyY2UpCjEgMCBvYmoKPDwKL0YxIDIgMCBSCj4+CmVuZG9iagoyIDAgb2JqCjw8Ci9CYXNlRm9udCAvSGVsdmV0aWNhIC9FbmNvZGluZyAvV2luQW5zaUVuY29kaW5nIC9OYW1lIC9GMSAvU3VidHlwZSAvVHlwZTEgL1R5cGUgL0ZvbnQKPj4KZW5kb2JqCjMgMCBvYmoKPDwKL0NvbnRlbnRzIDcgMCBSIC9NZWRpYUJveCBbIDAgMCA1OTUuMjc1NiA4NDEuODg5OCBdIC9QYXJlbnQgNiAwIFIgL1Jlc291cmNlcyA8PAovRm9udCAxIDAgUiAvUHJvY1NldCBbIC9QREYgL1RleHQgL0ltYWdlQiAvSW1hZ2VDIC9JbWFnZUkgXQo+PiAvUm90YXRlIDAgL1RyYW5zIDw8Cgo+PiAKICAvVHlwZSAvUGFnZQo+PgplbmRvYmoKNCAwIG9iago8PAovUGFnZU1vZGUgL1VzZU5vbmUgL1BhZ2VzIDYgMCBSIC9UeXBlIC9DYXRhbG9nCj4+CmVuZG9iago1IDAgb2JqCjw8Ci9BdXRob3IgKCkgL0NyZWF0aW9uRGF0ZSAoRDoyMDI2MTEyODIwMjkwOSswMScwMCcpIC9DcmVhdG9yICgpIC9LZXl3b3JkcyAoKSAvTW9kRGF0ZSAoRDoyMDI2MTEyODIwMjkwOSswMScwMCcpIC9Qcm9kdWNlciAoKSAKICAvU3ViamVjdCAodW5zcGVjaWZpZWQpIC9UaXRsZSAoKSAvVHJhcHBlZCAvRmFsc2UKPj4KZW5kb2JqCjYgMCBvYmoKPDwKL0NvdW50IDEgL0tpZHMgWyAzIDAgUiBdIC9UeXBlIC9QYWdlcwo+PgplbmRvYmoKNyAwIG9iago8PAovRmlsdGVyIFsgL0FTQ0lJODVEZWNvZGUgL0ZsYXRlRGVjb2RlIF0gL0xlbmd0aCAzNTcKPj4Kc3RyZWFtCkdhdCZHNCY8YUonRiFGLl5aKCVVKGVqOiNdP1plWCxZS0dKZW0yKWZQRis2VjlyJyVAcSI5PTAqMnRMRmlDTl1qPTY+PG5hMmFVP0pbcmJVUlkpIiMoW3JsQ19KWlRgUE9HJF0+VmJ1QW88L0tySms2dHViVGI7cmlrdCUhZi1dPFhAaDg4NjhcLlNSTEY0V1M4PSZ1czIxKXIuKCsoN2wuQ0wrVlF1QzFtXFVmMF9eJjk8LidKWj1RNmc5Qz1RX1Ypbm1Bc0d0Z3Izb2hFTic3OkVZXjIoPW5XW3BbVmJOWyVTPmxSaEtNK1glXXNxVHE8IVA9Xi1XbXBZLjU2RkNgbkpNIlloPUFCTy4kOUUpa2ooJ0hZO1IsZDJWWCNXOFZKMEAiLTdHKCZdSTEqXTZcZVYuP0ZgRCJgJ2IjZ0RSUEEyQjdWRklMKU1YXSpsSklAPDVlJTFTPDBlZGtYZj5gUzV+PmVuZHN0cmVhbQplbmRvYmoKeHJlZgowIDgKMDAwMDAwMDAwMCA2NTUzNSBmIAowMDAwMDAwMDYxIDAwMDAwIG4gCjAwMDAwMDAwOTIgMDAwMDAgbiAKMDAwMDAwMDE5OSAwMDAwMCBuIAowMDAwMDAwNDAyIDAwMDAwIG4gCjAwMDAwMDA0NzAgMDAwMDAgbiAKMDAwMDAwMDY2NyAwMDAwMCBuIAowMDAwMDAwNzI2IDAwMDAwIG4gCnRyYWlsZXIKPDwKL0lEIApbPGQ4MGIzMDExYTcxMDBjNDdhZjNhNGMwYzE4ZDM4OTY5PjxkODBiMzAxMWE3MTAwYzQ3YWYzYTRjMGMxOGQzODk2OT5dCiUgUmVwb3J0TGFiIGdlbmVyYXRlZCBQREYgZG9jdW1lbnQgLS0gZGlnZXN0IChvcGVuc291cmNlKQoKL0luZm8gNSAwIFIKL1Jvb3QgNCAwIFIKL1NpemUgOAo+PgpzdGFydHhyZWYKMTE3MwolJUVPRgo="


def _selftest():
    """Autoprueba de la app compilada: OCR, lectura de PDF, Excel sin metadatos y ventana.
    Devuelve 0 si todo funciona, 2 si sólo falla el OCR (aviso), 1 si falla otra cosa."""
    import base64, os, shutil, tempfile, zipfile
    from PIL import Image, ImageDraw, ImageFont
    from valoracion import motor, excel
    tmpd = tempfile.mkdtemp(prefix="vc_autoprueba_")
    fallos, aviso_ocr = [], False

    # 1) OCR (Apple Vision en macOS, Windows.Media.Ocr en Windows)
    img = Image.new("RGB", (1600, 600), "white")
    d = ImageDraw.Draw(img)
    fuente = None
    for f in ("/System/Library/Fonts/Supplemental/Arial.ttf", r"C:\Windows\Fonts\arial.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.exists(f):
            fuente = ImageFont.truetype(f, 48)
            break
    fuente = fuente or ImageFont.load_default()
    for i, l in enumerate(["AYUNTAMIENTO DE BENALMADENA", "CERTIFICA que ha realizado el curso",
                           "\"Prevencion de riesgos laborales\"", "con una duracion de 20 horas."]):
        d.text((60, 60 + i * 110), l, fill="black", font=fuente)
    ruta_img = os.path.join(tmpd, "ocr.png")
    img.save(ruta_img)
    cfg = motor.Config()
    c = motor.analizar_archivo(ruta_img, cfg)[0]
    ok_ocr = c.horas == 20 and c.propuesta == motor.VALORABLE
    print("OCR:", "correcto" if ok_ocr else f"FALLO ({c.horas}, {c.propuesta})", repr(c.texto[:80]))
    if not ok_ocr:
        if sys.platform == "win32":
            aviso_ocr = True  # en Windows depende del paquete de idioma; no impide usar la app
        else:
            fallos.append("OCR")

    # 2) PDF digital
    ruta_pdf = os.path.join(tmpd, "certificado.pdf")
    with open(ruta_pdf, "wb") as fh:
        fh.write(base64.b64decode(_PDF_PRUEBA))
    p = motor.analizar_archivo(ruta_pdf, cfg, "Prueba Autotest")[0]
    ok_pdf = (p.horas == 25 and p.propuesta == motor.VALORABLE and "Igualdad" in p.materias
              and not p.ocr and not p.alertas)
    print("PDF digital:", "correcto" if ok_pdf else f"FALLO ({p.horas}, {p.propuesta}, {p.materias}, {p.alertas})")
    if not ok_pdf:
        fallos.append("PDF")

    # 3) Excel: fórmulas, fuente y metadatos limpios
    a = motor.Aspirante(nombre="Prueba Autotest", dni="00000000T", cursos=[c, p])
    ruta_x = os.path.join(tmpd, "resumen.xlsx")
    excel.exportar_resumen([a], cfg, ruta_x)
    with zipfile.ZipFile(ruta_x) as z:
        meta = z.read("docProps/core.xml").decode("utf-8")
    ok_x = "<dc:creator>" not in meta.replace("<dc:creator></dc:creator>", "") and "openpyxl" not in meta.lower()
    print("Excel:", "correcto" if ok_x else "FALLO (metadatos)")
    if not ok_x:
        fallos.append("Excel")

    # 4) Interfaz: se construye la ventana principal (sin mostrarla si no hay pantalla)
    try:
        from PySide6.QtWidgets import QApplication
        from valoracion import gui
        app = QApplication.instance() or QApplication([sys.argv[0]])
        gui.aplicar_tema(app)
        v = gui.Ventana(diagnostico=True)
        v.close()
        print("Ventana: correcto")
    except Exception as e:
        print("Ventana: FALLO", e)
        fallos.append("Ventana")

    # 5) Baremo: lectura de unas bases ficticias y pantalla del baremo (módulos de carga aplazada)
    try:
        from valoracion import gui_baremo, valorar
        from valoracion.bases import documento, lectura
        doc = documento.DocumentoBases(archivo="bases.pdf", paginas=[
            "6.2.- FASE DE CONCURSO (Máximo: 10 puntos)\nFORMACIÓN. Este apartado se valorará con un máximo de "
            "10 puntos.\nLa formación se valorará a razón de 0,02 puntos la hora."])
        b, _ = lectura.proponer(doc)
        r = valorar.regla_formacion(b)
        a2 = motor.Aspirante(nombre="Prueba Autotest", cursos=[p])
        ok_b = (b.total == 10 and r is not None and str(r.valor) == "0.02"
                and str(valorar.resultado(b, a2).total) == "1/2")
        dlg = gui_baremo.DialogoBaremo(b, doc, [a2])
        dlg.close()
        print("Baremo:", "correcto" if ok_b else "FALLO (lectura de bases)")
        if not ok_b:
            fallos.append("Baremo")
    except Exception as e:
        print("Baremo: FALLO", e)
        fallos.append("Baremo")

    print("Motor de OCR:", motor.descripcion_ocr())
    shutil.rmtree(tmpd, ignore_errors=True)
    if fallos:
        print("SELFTEST FALLO:", ", ".join(fallos))
        return 1
    print("SELFTEST OK" + (" (OCR no disponible en este Windows)" if aviso_ocr else ""))
    return 2 if aviso_ocr else 0


def _salida_a_archivo(ruta):
    """La app compilada no tiene consola (sys.stdout es None en Windows): el informe va a un archivo."""
    f = open(ruta, "w", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = f
    return f


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        i = sys.argv.index("--selftest")
        if len(sys.argv) > i + 1 and not sys.argv[i + 1].startswith("-"):
            _salida_a_archivo(sys.argv[i + 1])
        elif sys.stdout is None:
            import os, tempfile
            _salida_a_archivo(os.path.join(tempfile.gettempdir(), "valoracion_cursos_autoprueba.txt"))
        sys.exit(_selftest())
    from valoracion.gui import main
    sys.exit(main())
