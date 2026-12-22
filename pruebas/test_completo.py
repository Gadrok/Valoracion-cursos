"""Batería de regresión: motor, interfaz, guardado y Excel."""
import os, sys, glob, json, shutil, tempfile, time
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QMessageBox
from PySide6.QtTest import QTest
from valoracion import gui, motor, excel
gui.EXIGIR_BASES = False  # estas pruebas son de la lectura de cursos; las bases se prueban en test_bases.py

fallos = []
def ok(cond, txt):
    print(("OK   " if cond else "FALLO") + " " + txt)
    if not cond: fallos.append(txt)

# --- Motor: resultados esperados sobre los certificados de prueba
cfg = motor.Config()
esperado = {
 "01_ayto_excel.pdf": "VALORABLE", "02_iaap_igualdad.pdf": "VALORABLE", "03_ccoo_prl.pdf": "VALORABLE",
 "04_uma_experto.pdf": "VALORABLE", "05_academia_privada.pdf": "NO VALORABLE", "06_diputacion_sin_horas.pdf": "NO VALORABLE",
 "07_master_oficial.pdf": "NO VALORABLE", "08_ayto_cocina.pdf": "DUDOSO", "09_cgt_comunicacion.pdf": "DUDOSO",
 "10_escaneado.jpg": "VALORABLE", "11_fecha_trampa.pdf": "VALORABLE", "12_ects_creditos.pdf": "DUDOSO",
 "30_ingles.pdf": "VALORABLE", "31_gobierno_abierto.pdf": "VALORABLE", "32_orientacion.pdf": "DUDOSO",
 "33_creacion_empresas.pdf": "DUDOSO", "21_copia_autentica_csv.pdf": "VALORABLE", "22_escaneado_girado.pdf": "VALORABLE",
 "23_ilegible.pdf": "DUDOSO"}
for f in sorted(glob.glob("pruebas/datos/[0-3]*")):
    b = os.path.basename(f)
    cs = motor.analizar_archivo(f, cfg, "Ana Alemán Francés" if b.startswith("3") else "Juan Pérez García")
    if b in esperado:
        ok(cs[0].propuesta == esperado[b], f"{b}: {cs[0].propuesta} (esperado {esperado[b]})")
    if b == "13_varios_certificados.pdf":
        ok([c.paginas for c in cs] == ["1", "2-3", "4"], f"{b}: segmentación {[c.paginas for c in cs]}")
    if b == "20_escaneado_dos_certificados.pdf":
        ok(len(cs) == 2 and all(c.propuesta == "VALORABLE" for c in cs), f"{b}: {len(cs)} cursos")
    if b == "11_fecha_trampa.pdf":
        ok(cs[0].horas == 5, f"{b}: horas {cs[0].horas} (esperado 5, no la hora del reloj)")
for f, h in [("/mnt/user-data/uploads/0b37923c-CAMINOS_PARA_ADAPTARSE_AL_CAMBIO.pdf", 30),
             ("/mnt/user-data/uploads/f5d58a98-diploma_2.pdf", 30)]:
    if not os.path.exists(f):
        continue  # certificados reales del autor: sólo en el equipo de desarrollo
    cs = motor.analizar_archivo(f, cfg, "Hernández Ruiz, Fernando Jesús")
    ok(len(cs) == 1 and cs[0].horas == h and cs[0].propuesta == "VALORABLE" and not cs[0].alertas,
       f"{os.path.basename(f)}: {len(cs)} curso(s), {cs[0].horas} h, {cs[0].propuesta}, avisos={cs[0].alertas}")

# --- Interfaz
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
QMessageBox.information = staticmethod(lambda *a, **k: None)
QMessageBox.warning = staticmethod(lambda *a, **k: None)
gui.preguntar = lambda *a, **k: True   # cuadros de mensaje propios (no nativos) de la 2.1
gui.informar = lambda *a, **k: None
gui.avisar = lambda *a, **k: None
gui.Ventana._ofrecer_abrir = lambda self, r, m: None
perfil = tempfile.TemporaryDirectory()
datos = perfil.name
gui.ruta_datos = lambda: datos
app = gui.AplicacionMac([]); gui.aplicar_tema(app)
w = gui.Ventana(); app.ventana = w; w.show(); QTest.qWait(400)
out = os.path.join(datos, "salida"); os.makedirs(out)
w.cfg.carpeta_salida = out

# arrastrar sin aspirante crea uno
ok(w.drop.isEnabled(), "zona de arrastre activa sin aspirante")
w.anadir_rutas([os.path.abspath("pruebas/datos/01_ayto_excel.pdf")])
limite = time.monotonic() + 120
while w.trabajador.isRunning():
    app.processEvents()
    time.sleep(0.01)  # deja ejecutar el hilo de lectura mientras Qt procesa las señales
    if time.monotonic() > limite:
        raise TimeoutError("La lectura no terminó en dos minutos")
QTest.qWait(300)
ok(len(w.aspirantes) == 1 and len(w.actual.cursos) == 1, "arrastrar sin aspirante crea uno y carga el curso")
w.e_nombre.setFocus(); QTest.keyClicks(w.e_nombre, "Perez Garcia, Juan"); QTest.qWait(700)
ok(w.actual.nombre == "Perez Garcia, Juan", "nombre con espacios")
# curso sin horas -> corregir horas en la tabla recalcula la propuesta
c = motor.analizar_texto("AYUNTAMIENTO DE MÁLAGA\nCERTIFICA que Juan Pérez García ha realizado el curso \"Gestión del tiempo\"", "sin_horas.pdf", w.cfg, aspirante="Juan Pérez García")
w.actual.cursos.append(c); w._pintar_tabla()
ok(c.propuesta == "NO VALORABLE", "curso sin horas: NO VALORABLE")
w.tabla.item(1, gui.C_H).setText("12")
c2 = w.actual.cursos[1]
ok(c2.horas == 12 and c2.propuesta == "VALORABLE" and c2.decision == "VALORABLE", f"al indicar 12 h pasa a {c2.propuesta}/{c2.decision}")
# decisión manual se respeta al reaplicar
w.tabla.selectRow(1); w.marcar("DUDOSO"); w.actual.cursos[1].observaciones = "Consultar con tribunal"
w.reaplicar()
ok(w.actual.cursos[1].decision == "DUDOSO" and w.actual.cursos[1].observaciones == "Consultar con tribunal",
   "reaplicar respeta decisión manual y observaciones")
# HTML en denominación
w.actual.cursos[0].denominacion = "Curso <b>roto</b> & más"; w.tabla.selectRow(0); w._sel_curso()
ok("&lt;b&gt;" in w.lb_det.text(), "denominación con < > se muestra como texto")
# guardado atómico + copia anterior
w._autoguardar()
p = os.path.join(datos, "autoguardado.json")
ok(os.path.exists(p) and json.load(open(p))["aspirantes"][0]["nombre"] == "Perez Garcia, Juan", "autoguardado escrito")
# abrir otro proyecto pide guardar el trabajo no guardado (Cancelar = no se pierde nada)
orig = QMessageBox.exec
QMessageBox.exec = lambda self: [b for b in self.buttons() if self.buttonRole(b) == QMessageBox.RejectRole][0].click() or 0
json.dump({"version": 1, "config": {}, "aspirantes": []}, open(os.path.join(datos, "otro.vcursos"), "w"))
w.abrir_externo([os.path.join(datos, "otro.vcursos")])
ok(len(w.aspirantes) == 1, "abrir otro proyecto con Cancelar conserva el trabajo actual")
QMessageBox.exec = orig
# exportaciones
w.exportar_aspirante(); w.exportar_resumen()
ok(os.path.exists(os.path.join(out, "Aspirantes", "Perez Garcia, Juan.xlsx")), "Excel del aspirante (nombre estable)")
ok(os.path.exists(os.path.join(out, "Resumen valoración cursos.xlsx")), "Excel resumen")
# recuperación con autoguardado corrupto -> usa la copia anterior
shutil.copy2(p, os.path.join(datos, "autoguardado.anterior.json"))
open(p, "w").write('{"version": 1, "aspir')
w2 = gui.Ventana(); w2._proyecto_abierto_externo = False
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
w2._recuperar()
ok(len(w2.aspirantes) == 1 and w2.actual.nombre == "Perez Garcia, Juan",
   "recupera la copia anterior si el autoguardado principal está dañado")
print("\n" + ("TODO CORRECTO" if not fallos else f"{len(fallos)} FALLO(S): " + "; ".join(fallos)))
sys.exit(bool(fallos))
