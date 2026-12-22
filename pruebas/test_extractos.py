import os, sys, time, tempfile
os.environ["QT_QPA_PLATFORM"]="offscreen"; sys.path.insert(0,'.')
from PySide6.QtWidgets import QMessageBox
from PySide6.QtTest import QTest
from PySide6.QtGui import QDesktopServices
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
from valoracion import gui, motor
gui.EXIGIR_BASES = False  # estas pruebas son de la lectura de cursos; las bases se prueban en test_bases.py
perfil = tempfile.TemporaryDirectory()
gui.ruta_datos = lambda: perfil.name
gui.preguntar = lambda *a, **k: True
gui.informar = gui.avisar = lambda *a, **k: None
gui.Ventana._recuperar = lambda self: None
abiertos=[]; QDesktopServices.openUrl = staticmethod(lambda u: abiertos.append(u.toLocalFile()) or True)
app=gui.AplicacionMac([]); gui.aplicar_tema(app); w=gui.Ventana(); w.show()
w.nuevo_aspirante(); w.e_nombre.setText("Pérez García, Juan"); w._datos_aspirante()
t0=time.time(); w.anadir_rutas([os.path.abspath('pruebas/datos/40_aspirante_40_cursos.pdf'), os.path.abspath('pruebas/datos/01_ayto_excel.pdf'), os.path.abspath('pruebas/datos/20_escaneado_dos_certificados.pdf')])
limite = time.monotonic() + 120
while w.trabajador.isRunning():
    app.processEvents()
    time.sleep(0.01)  # deja ejecutar el hilo de lectura mientras Qt procesa las señales
    if time.monotonic() > limite:
        raise TimeoutError("La lectura no terminó en dos minutos")
QTest.qWait(300)
cs=w.actual.cursos; esp=open('pruebas/datos/40_aspirante_40_cursos.esperado.txt').read().split("\n")
grandes=[c for c in cs if c.archivo=='40_aspirante_40_cursos.pdf']
print("cursos separados:", len(grandes), "| segmentación correcta:", [c.paginas for c in grandes]==esp, f"| {time.time()-t0:.1f}s")
print("extractos:", sum(1 for c in grandes if c.ruta_extracto and os.path.exists(c.ruta_extracto)), "de", len(grandes),
      "| archivo de un solo curso sin extracto:", [c for c in cs if c.archivo=='01_ayto_excel.pdf'][0].ruta_extracto == "",
      "| escaneado con 2 cursos:", [bool(c.ruta_extracto) for c in cs if c.archivo.startswith('20_')])
import pypdfium2 as pdfium
ok=True
for c in grandes:
    d=pdfium.PdfDocument(c.ruta_extracto); n=len(d); txt=d[0].get_textpage().get_text_range(); d.close()
    if n!=len(motor.paginas_a_indices(c.paginas)) or c.denominacion.split(" (")[0] not in txt: ok=False; print("MAL", c.paginas, n)
print("cada extracto tiene sus páginas y su curso:", ok)
dud=[i for i,c in enumerate(cs) if c.decision!="VALORABLE" and c.archivo=='40_aspirante_40_cursos.pdf'][0]
w.tabla.selectRow(dud); w.abrir_documento(); w.abrir_original()
w.tabla.selectRow([i for i,c in enumerate(cs) if c.archivo=='01_ayto_excel.pdf'][0]); w.abrir_documento()
for a in abiertos: print("abre:", os.path.basename(a))
os.remove(cs[dud].ruta_extracto); abiertos.clear(); w.tabla.selectRow(dud); w.abrir_documento(); print("borrado y regenerado al abrir:", os.path.exists(abiertos[0]))
w._sel_curso(); print("detalle indica páginas:", "Documento: páginas" in w.lb_det.text())
d=pdfium.PdfDocument(abiertos[0]); print("metadatos del extracto:", {k:v for k,v in d.get_metadata_dict().items() if v})
