"""Novedades de la versión 2.1.0: motor, Excel e interfaz.

Los cambios de criterio (horario, menciones al Ayuntamiento, colaboración, minutos, ECTS, teoría y
práctica) se comprueban en ejecutar_pruebas.py con pruebas/cambios_2.1.0.json, junto al resultado de
la 2.0.2. Aquí se prueba el resto de lo nuevo.
"""
import json, os, shutil, sys, tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from valoracion import gui, motor, excel
gui.EXIGIR_BASES = False  # estas pruebas son de la lectura de cursos; las bases se prueban en test_bases.py
from openpyxl import load_workbook

fallos = []
def ok(cond, txt):
    print(("OK   " if cond else "FALLO") + " " + txt)
    if not cond:
        fallos.append(txt)

DATOS = os.path.join(RAIZ, "pruebas", "datos")
cfg = motor.Config()
NOMBRE = "Juan Pérez García"

def curso(entidad, titulo, horas):
    return motor.analizar_texto(f"{entidad}\nCERTIFICA que D. {NOMBRE} ha realizado el curso \"{titulo}\" "
                                f"con una duración de {horas} horas.", f"{titulo[:10]}.pdf", cfg, aspirante=NOMBRE)

# ---------------------------------------------------------------- motor
print("== Motor")
a = curso("DIPUTACIÓN DE MÁLAGA", "Prevención de riesgos laborales en oficinas", 20)
b = curso("DIPUTACIÓN DE MÁLAGA", "Prevencion de riesgos laborales en oficina", 20)
motor.marcar_duplicados([a, b])
ok(any("casi idéntico" in x for x in b.alertas) and b.propuesta == motor.VALORABLE,
   "título casi idéntico con las mismas horas: aviso de posible duplicado sin cambiar la propuesta")
c1 = curso("DIPUTACIÓN DE MÁLAGA", "Igualdad de género (2)", 20)
c2 = curso("DIPUTACIÓN DE MÁLAGA", "Igualdad de género (5)", 20)
motor.marcar_duplicados([c1, c2])
ok(not any("duplicado" in x for x in c1.alertas + c2.alertas), "módulos con distinto número no son duplicados")
c3 = curso("DIPUTACIÓN DE MÁLAGA", "Igualdad de género (2)", 20)
c4 = curso("DIPUTACIÓN DE MÁLAGA", "Igualdad de género (2)", 20)
motor.marcar_duplicados([c3, c4])
ok(c4.propuesta == motor.DUDOSO, "duplicado exacto: el segundo DUDOSO (como antes)")
motor.marcar_duplicados([c4])
ok(c4.propuesta == motor.VALORABLE, "al quitar el original, la copia deja de ser duplicado")

with open(os.path.join(RAIZ, "pruebas", "cambios_2.1.0.json"), encoding="utf-8") as f:
    casos = {x["id"]: x["texto"] for x in json.load(f)["casos"]}
for clave in ("ects_discrepancia", "teoria_mas_practica"):
    dudoso = motor.analizar_texto(casos[clave], "curso.pdf", cfg, aspirante=NOMBRE)
    dudoso.editado = True
    dudoso.denominacion += " (revisado)"
    revisado = motor.reanalizar(dudoso, cfg, NOMBRE)
    ok(revisado.propuesta == motor.DUDOSO and revisado.alertas == dudoso.alertas,
       f"corregir el título conserva la duda sobre la duración ({clave})")
    if clave == "ects_discrepancia":
        revisado.horas = 75
        resuelto = motor.reanalizar(revisado, cfg, NOMBRE)
        ok(resuelto.propuesta == motor.VALORABLE and not resuelto.alertas,
           "al corregir la duración y coincidir con los ECTS se resuelve la discrepancia")

# Imagen leída y archivo cerrado (en Windows un archivo abierto no se puede mover ni borrar)
tmp = tempfile.mkdtemp()
foto = os.path.join(tmp, "foto.jpg")
shutil.copy2(os.path.join(DATOS, "10_escaneado.jpg"), foto)
img = motor._abrir_imagen(foto)
abiertos = []
if os.path.isdir("/proc/self/fd"):
    for fd in os.listdir("/proc/self/fd"):
        try:
            abiertos.append(os.readlink(f"/proc/self/fd/{fd}"))
        except OSError:
            pass
ok(img.size[0] > 0 and foto not in abiertos, "la imagen se carga entera y su archivo queda cerrado")

# Cancelación: lanza Cancelado y no devuelve un archivo a medias
escaneado = os.path.join(DATOS, "20_escaneado_dos_certificados.pdf")
paginas = []
try:
    motor.analizar_archivo(escaneado, cfg, NOMBRE, cancelar=lambda: len(paginas) >= 1,
                           progreso=lambda p, t: paginas.append((p, t)))
    ok(False, "cancelar a mitad de un archivo lanza Cancelado")
except motor.Cancelado:
    ok(paginas and paginas[0][1] >= 2, f"cancelar a mitad de un archivo lanza Cancelado (progreso {paginas})")

trab = gui.Trabajador([os.path.join(DATOS, "01_ayto_excel.pdf"), escaneado], cfg, NOMBRE)
fin = {}
trab.progreso.connect(lambda i, n, nombre, pag, tot: setattr(trab, "cancelar", i == 1 and pag >= 1))
trab.terminado.connect(lambda cursos, errores, medias: fin.update(cursos=cursos, errores=errores, medias=medias))
trab.run()  # en el mismo hilo: las señales llegan directamente
ok(len(fin["cursos"]) == 1 and fin["medias"] == os.path.basename(escaneado) and not fin["errores"],
   f"cancelar la lectura conserva los archivos completos y descarta el de a medias ({fin.get('medias')})")

ok(motor.descripcion_ocr().startswith(("Tesseract", "Apple", "OCR integrado", "no disponible")),
   f"motor de OCR: {motor.descripcion_ocr()}")

# ---------------------------------------------------------------- Excel
print("== Excel")
ac = motor.Aspirante(nombre="Ana Alemán Francés", dni="1", cursos=[
    curso("DIPUTACIÓN DE MÁLAGA", "Contratación pública", 60),
    motor.analizar_texto("AYUNTAMIENTO DE MÁLAGA\nCERTIFICA que Ana Alemán Francés ha realizado el curso "
                         "\"Cocina creativa\" de 20 horas", "coc.pdf", cfg, aspirante="Ana Alemán Francés")])
bc = motor.Aspirante(nombre="Juan Pérez García", dni="2", cursos=[curso("DIPUTACIÓN DE MÁLAGA", "Igualdad", 10)])
cfg_x = motor.Config(valor_hora=0.025, tope=1.0)
ruta = os.path.join(tmp, "r.xlsx")
excel.exportar_resumen([ac, bc], cfg_x, ruta)
wb = load_workbook(ruta)
ws = wb["Resumen"]
ok(str(ws["K7"].value).startswith("=IF(G7>0"), "Observaciones del resumen como fórmula")
ok(ws["K7"].font.name == "Book Antiqua" and ws["K7"].font.sz == 11, "formato Book Antiqua 11 conservado")
ok(any("G" in r.formula[0] for rango in ws.conditional_formatting for r in rango.rules),
   "relleno de los aspirantes con dudosos como formato condicional")
ok(not (wb.properties.creator or "").strip() and not (wb.properties.lastModifiedBy or "").strip(),
   "sin metadatos de autoría")
try:
    import formulas
    sol = formulas.ExcelModel().loads(ruta).finish().calculate()
    val = {k.rpartition("!")[2]: v.value[0, 0] for k, v in sol.items()
           if "RESUMEN'" in k.upper() and hasattr(v, "value") and ":" not in k}
    ok(val.get("K7") == "1 curso(s) pendiente(s) de revisión; Alcanza la puntuación máxima",
       f"fórmula calculada (1 dudoso y por encima del máximo): {val.get('K7')!r}")
    ok(val.get("K8") == "", f"sin dudosos y por debajo del máximo: observación vacía ({val.get('K8')!r})")
except ImportError:
    ok(False, "falta la librería «formulas» (grupo de dependencias «pruebas»)")

# ---------------------------------------------------------------- interfaz
print("== Interfaz")
gui.preguntar = lambda *a, **k: True
gui.informar = lambda *a, **k: None
gui.avisar = lambda *a, **k: None
gui.Ventana._ofrecer_abrir = lambda self, r, m: None
datos = os.path.join(tmp, "datos")
os.makedirs(datos)
gui.ruta_datos = lambda: datos
app = gui.AplicacionMac([]); gui.aplicar_tema(app)
w = gui.Ventana(); app.ventana = w; w.show(); QTest.qWait(300)
w.resize(1280, 720)
for visible in (True, False):
    w._mostrar_parametros(visible)
    app.processEvents()
    ok(w.minimumSizeHint().width() <= 1280 and w.minimumSizeHint().height() <= 720,
       f"la ventana cabe en 1280 × 720 con parámetros visibles={int(visible)}")
w.cfg.carpeta_salida = os.path.join(tmp, "salida")
os.makedirs(w.cfg.carpeta_salida)
w.nuevo_aspirante(); w.actual.nombre = NOMBRE
w.actual.cursos = [curso("DIPUTACIÓN DE MÁLAGA", "Hoja de cálculo Excel", 9), curso("DIPUTACIÓN DE MÁLAGA", "Contratación pública", 100),
                   motor.analizar_texto("AYUNTAMIENTO DE MÁLAGA\nCERTIFICA que Juan Pérez García ha realizado el curso "
                                        "\"Cocina creativa\" de 20 horas", "coc.pdf", cfg, aspirante=NOMBRE),
                   curso("DIPUTACIÓN DE MÁLAGA", "Protección de datos personales", 30)]
w._pintar_tabla()
w.tabla.sortItems(gui.C_H, Qt.AscendingOrder)
horas = [float(w.tabla.item(r, gui.C_H).text().replace(",", ".")) for r in range(w.tabla.rowCount())]
ok(horas == sorted(horas), f"ordenar por horas ordena como números: {horas}")
w.tabla.selectRow(0)
ok(w._curso_sel().horas == 9, "tras ordenar, la fila seleccionada corresponde a su curso")
w.actual.nombre = "Ana Rubio Sánchez"
w._reverificar_nombre()
ok(all(motor.AVISO_NOMBRE in c.alertas for c in w.actual.cursos[:2]),
   "al cambiar el nombre se revisan todos los cursos del aspirante")
w.actual.nombre = NOMBRE
w._reverificar_nombre()
ok(all(motor.AVISO_NOMBRE not in c.alertas for c in w.actual.cursos[:2]),
   "al restaurar el nombre se retiran todos los avisos resueltos")
w.ch_dudosos.setChecked(True)
visibles = [r for r in range(w.tabla.rowCount()) if not w.tabla.isRowHidden(r)]
ok(len(visibles) == 1 and w._curso_de_fila(visibles[0]).decision == motor.DUDOSO, "filtro «Solo dudosos»")
w.ch_dudosos.setChecked(False)
w.tabla.clearSelection(); w.tabla.setCurrentCell(-1, -1)
w.siguiente_dudoso()
ok(w._curso_sel() is not None and w._curso_sel().decision == motor.DUDOSO, "«Siguiente dudoso» (F3) lo selecciona")
w.activateWindow(); w.tabla.setFocus(); QTest.qWait(50)
QTest.keyClick(w.tabla, Qt.Key_V); QTest.qWait(50)
c = w._curso_sel()
ok(c is not None and c.decision == motor.VALORABLE and c.decision_manual, "tecla V en la tabla marca VALORABLE")
QTest.keyClick(w.tabla, Qt.Key_N); QTest.qWait(50)
ok(w._curso_sel().decision == motor.NO_VALORABLE, "tecla N en la tabla marca NO VALORABLE")
w.e_nombre.setFocus(); QTest.qWait(50)
antes = w.actual.nombre
QTest.keyClick(w.e_nombre, Qt.Key_V); QTest.qWait(50)
ok(w._curso_sel() is not None and w._curso_sel().decision == motor.NO_VALORABLE,
   "escribir una V en el nombre no cambia la decisión del curso")
w.e_nombre.setText(NOMBRE)

# Eliminar el original de un duplicado recalcula la copia
dup = curso("DIPUTACIÓN DE MÁLAGA", "Protección de datos personales", 30)
w.actual.cursos.append(dup); motor.marcar_duplicados(w.actual.cursos); w._pintar_tabla()
ok(dup.propuesta == motor.DUDOSO, "curso repetido marcado como duplicado")
original = w.actual.cursos[3]
w.tabla.clearSelection()
w.tabla.selectRow(w._fila_de_id(original.id))
w.eliminar_cursos()
ok(dup in w.actual.cursos and dup.propuesta == motor.VALORABLE, "eliminar el original deja valorable la copia")

# Exportar todo
w.nuevo_aspirante(); w.actual.nombre = "Ana Alemán Francés"
w.actual.cursos = [curso("DIPUTACIÓN DE MÁLAGA", "Igualdad de género", 15)]
w.exportar_todo()
sal = w.cfg.carpeta_salida
ok(os.path.exists(os.path.join(sal, "Resumen valoración cursos.xlsx")) and
   len(os.listdir(os.path.join(sal, "Aspirantes"))) == 2, "«Exportar todo» crea el Excel de cada aspirante y el resumen")

# Recuperar enlaza con el proyecto
proyecto = os.path.join(tmp, "Mi proceso.vcursos")
w.ruta_proyecto = proyecto
w._autoguardar()
ok(json.load(open(os.path.join(datos, "autoguardado.json"), encoding="utf-8"))["ruta_proyecto"] == proyecto,
   "el autoguardado recuerda el proyecto")
from pathlib import Path
archivos = [Path(datos, "autoguardado.json"), Path(proyecto)]
originales = [ruta.read_bytes() for ruta in archivos]
diagnostico = gui.Ventana(diagnostico=True)
QTest.qWait(250)
diagnostico.close()
ok(not diagnostico.aspirantes and [ruta.read_bytes() for ruta in archivos] == originales
   and not Path(datos, "autoguardado.anterior.json").exists(),
   "la autoprueba y la medición de arranque no recuperan ni sobrescriben el trabajo")
w2 = gui.Ventana()
w2._recuperar()
ok(w2.ruta_proyecto == proyecto and "Mi proceso.vcursos" in w2.windowTitle() and len(w2.aspirantes) == 2,
   f"recuperar el trabajo lo enlaza con su proyecto ({w2.windowTitle()})")

# Modo lectura: la ventana queda bloqueada salvo «Cancelar»
w._modo_lectura(True)
ok(not w.contenido.isEnabled() and w.panel_prog.isVisible() and w.b_cancelar.isEnabled(), "durante la lectura sólo se puede cancelar")
w._modo_lectura(False)
ok(w.contenido.isEnabled() and not w.panel_prog.isVisible(), "al terminar se desbloquea")
ok(gui.CREDITO in w.findChild(gui.QPushButton, "autor").text() or any(
    gui.AUTOR in b.text() for b in w.findChildren(gui.QPushButton)), "crédito del autor visible en la ventana")
ok(gui.APP_VERSION == motor.__dict__.get("__version__", gui.APP_VERSION), "versión de la ventana")

w.close(); w2.close()
shutil.rmtree(tmp, ignore_errors=True)
print("\nRESULTADO:", "TODO CORRECTO" if not fallos else f"{len(fallos)} FALLO(S): " + "; ".join(fallos))
sys.exit(1 if fallos else 0)
