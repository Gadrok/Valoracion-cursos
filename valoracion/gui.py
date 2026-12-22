# -*- coding: utf-8 -*-
"""Interfaz gráfica: valoración de cursos aspirante por aspirante.

Creado por Fernando Jesús Hernández Ruiz, Técnico de Administración General, Ayuntamiento de Benalmádena.
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict

lazy import html
lazy import shutil
lazy import threading
lazy import time
lazy import traceback

from PySide6.QtCore import Qt, QItemSelectionModel, QThread, Signal, QUrl, QSettings, QTimer
from PySide6.QtGui import QAction, QColor, QDesktopServices, QKeySequence, QBrush, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
    QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMainWindow, QMenu, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QSizePolicy,
    QSplitter, QStyledItemDelegate, QTableWidget, QTableWidgetItem, QTabWidget, QToolBar, QToolButton,
    QVBoxLayout, QWidget,
)

from . import __version__, motor
lazy from . import excel  # openpyxl (≈110 ms) sólo se carga al exportar el primer Excel
lazy from . import proyecto, valorar
lazy from .baremo import modelo as bm, plantillas
lazy from .bases import documento as doc_bases
lazy from . import gui_baremo
from .motor import VALORABLE, NO_VALORABLE, DUDOSO, ESTADOS, Aspirante, Config, Curso

APP_NOMBRE = "Valoración de Cursos"
APP_VERSION = __version__
AUTOR = "Fernando Jesús Hernández Ruiz"
AUTOR_CARGO = "Técnico de Administración General"
AUTOR_ENTIDAD = "Ayuntamiento de Benalmádena"
CREDITO = f"{AUTOR}, {AUTOR_CARGO}, {AUTOR_ENTIDAD}"
COLORES = {VALORABLE: "#DFF2E1", NO_VALORABLE: "#F8DADD", DUDOSO: "#FFF1C7"}
COLORES_TXT = {VALORABLE: "#1E6B34", NO_VALORABLE: "#9B1C2C", DUDOSO: "#8A6100"}
TEXTO = "#1d1d1f"

COL = ["Nº", "Decisión", "Propuesta", "Denominación", "Entidad", "Horas", "ECTS", "H. comp.",
       "Puntos", "Materia", "Motivo / avisos", "Archivo", "Pág."]
C_N, C_DEC, C_PROP, C_DEN, C_ENT, C_H, C_ECTS, C_HC, C_PTS, C_MAT, C_MOT, C_ARCH, C_PAG = range(13)
EDITABLES = {C_DEN, C_ENT, C_H, C_ECTS, C_DEC}
ORDEN_ESTADO = {VALORABLE: 0, DUDOSO: 1, NO_VALORABLE: 2}
CLAVE_ORDEN = Qt.UserRole + 1  # valor con el que se ordena cada celda (números como números)
# Cada proceso empieza cargando la resolución con sus bases. Las pruebas de la lectura de cursos lo
# desactivan para centrarse en lo suyo (la carga de bases tiene sus propias pruebas).
EXIGIR_BASES = True

# Estilo común con el Anonimizador: fondo claro cálido, tarjetas blancas redondeadas, botón principal oscuro
ESTILO = """
* { color: #1d1d1f; }
QWidget { font-size: 13px; }
QMainWindow, QWidget#central, QDialog { background: #f5f5f3; }
QMessageBox { background: #ffffff; }
QToolBar { background: #f5f5f3; border: none; border-bottom: 1px solid #e5e5e0; spacing: 4px; padding: 4px 8px; }
QToolBar QToolButton { color: #1d1d1f; padding: 5px 10px; border-radius: 8px; }
QToolBar QToolButton:hover { background: #e9e9e5; }
QFrame#tarjeta { background: #ffffff; border: 1px solid #e5e5e0; border-radius: 12px; }
QLabel { background: transparent; }
QLabel#seccion { color: #6e6e73; font-size: 11px; font-weight: 600; letter-spacing: 0.6px; }
QLabel#resumenParam, QLabel#tenue { color: #6e6e73; }
QLabel#aviso { color: #8a5a00; background: #fff7e6; border-radius: 8px; padding: 8px 10px; font-size: 12px; }
QPushButton#estadoBaremo { border: none; border-radius: 8px; padding: 3px 10px; font-weight: 600; }
QPushButton#estadoBaremo[confirmado="false"] { color: #8A6100; background: #FFF1C7; }
QPushButton#estadoBaremo[confirmado="true"] { color: #1E6B34; background: #DFF2E1; }
QLabel#totales { font-size: 14px; padding: 6px 10px; background: #ffffff; border: 1px solid #e5e5e0; border-radius: 10px; }
QLineEdit, QPlainTextEdit, QDoubleSpinBox, QComboBox {
    background: #ffffff; color: #1d1d1f; border: 1px solid #dcdcd7; border-radius: 8px; padding: 4px 8px;
    selection-background-color: #d0d0cc; selection-color: #1d1d1f; }
QLineEdit:focus, QPlainTextEdit:focus, QDoubleSpinBox:focus, QComboBox:focus { border-color: #1d1d1f; }
QLineEdit:disabled, QPlainTextEdit:disabled { background: #f5f5f3; color: #8e8e93; }
QComboBox QAbstractItemView { background: #ffffff; color: #1d1d1f; selection-background-color: #ececea; selection-color: #1d1d1f; }
QPushButton, QToolButton#menuBoton { color: #1d1d1f; padding: 5px 12px; border-radius: 8px; border: 1px solid #dcdcd7; background: #ffffff; }
QPushButton:hover, QToolButton#menuBoton:hover { border-color: #a1a1a6; }
QPushButton:disabled, QToolButton#menuBoton:disabled { color: #a1a1a6; }
QToolButton#menuBoton::menu-indicator { subcontrol-position: right center; right: 6px; }
QToolButton#menuBoton { padding-right: 22px; }
QPushButton#primario { background: #1d1d1f; color: #ffffff; border: none; font-weight: 600; }
QPushButton#primario:hover { background: #3a3a3c; }
QPushButton#primario:disabled { background: #c7c7cc; color: #f2f2f7; }
QPushButton#enlace { border: none; background: transparent; color: #6e6e73; padding: 2px 4px; text-align: left; }
QPushButton#enlace:hover { color: #1d1d1f; }
QPushButton#autor { border: none; background: transparent; color: #8e8e93; font-size: 11px; padding: 2px 4px; }
QPushButton#autor:hover { color: #1d1d1f; text-decoration: underline; }
QPushButton#val { background: #DFF2E1; color: #1E6B34; border: 1px solid #A9D8B2; }
QPushButton#dud { background: #FFF1C7; color: #8A6100; border: 1px solid #EBD38A; }
QPushButton#nov { background: #F8DADD; color: #9B1C2C; border: 1px solid #E7A9B1; }
QFrame#drop { background: #ffffff; border: 1.5px dashed #c9c9c4; border-radius: 12px; }
QFrame#drop[activo="true"] { background: #fafaf7; border-color: #1d1d1f; }
QFrame#drop:disabled { background: #f5f5f3; }
QListWidget { background: #ffffff; border: 1px solid #e5e5e0; border-radius: 10px; padding: 4px; outline: 0; }
QListWidget::item { padding: 5px; border-radius: 6px; }
QListWidget::item:selected { background: #1d1d1f; color: #ffffff; }
QTableWidget { background: #ffffff; color: #1d1d1f; gridline-color: #ececea; border: 1px solid #e5e5e0; border-radius: 10px;
    selection-background-color: #d9e3f5; selection-color: #1d1d1f; outline: 0; }
QHeaderView::section { background: #ffffff; color: #6e6e73; border: none; border-bottom: 1px solid #ececea;
    border-right: 1px solid #f2f2ef; padding: 4px; font-weight: 600; }
QTabWidget::pane { border: 1px solid #e5e5e0; border-radius: 10px; background: #ffffff; top: -1px; }
QTabBar::tab { background: #f5f5f3; color: #6e6e73; padding: 5px 12px; border: none; margin-right: 2px;
    border-top-left-radius: 8px; border-top-right-radius: 8px; }
QTabBar::tab:selected { background: #ffffff; color: #1d1d1f; font-weight: 600; border: 1px solid #e5e5e0; border-bottom: none; }
QProgressBar { background: #e5e5e0; border: none; border-radius: 3px; max-height: 6px; }
QProgressBar::chunk { background: #1d1d1f; border-radius: 3px; }
QStatusBar { background: #f5f5f3; color: #6e6e73; }
QSplitter::handle { background: transparent; }
QCheckBox::indicator { width: 15px; height: 15px; border-radius: 4px; border: 1px solid #c7c7cc; background: #ffffff; }
QCheckBox::indicator:checked { background: #1d1d1f; border-color: #1d1d1f; }
QScrollBar:vertical { background: transparent; width: 10px; }
QScrollBar::handle:vertical { background: #d1d1cc; border-radius: 4px; min-height: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }
QMenu { background: #ffffff; border: 1px solid #e5e5e0; padding: 4px; }
QMenu::item { padding: 5px 18px; border-radius: 6px; }
QMenu::item:selected { background: #ececea; }
"""


# ----------------------------------------------------------------------------
# Cuadros de mensaje dibujados por Qt (el NSAlert nativo puede cerrar la app en macOS 27.0.x)
# ----------------------------------------------------------------------------
def _caja(parent, icono, texto, informativo=""):
    mb = QMessageBox(parent)
    mb.setOption(QMessageBox.Option.DontUseNativeDialog, True)
    mb.setWindowTitle(APP_NOMBRE)
    mb.setIcon(icono)
    mb.setText(texto)
    if informativo:
        mb.setInformativeText(informativo)
    return mb


def preguntar(parent, texto, informativo="") -> bool:
    mb = _caja(parent, QMessageBox.Question, texto, informativo)
    si = mb.addButton("Sí", QMessageBox.YesRole)
    mb.addButton("No", QMessageBox.NoRole)
    mb.setDefaultButton(si)
    mb.exec()
    return mb.clickedButton() is si


def informar(parent, texto, informativo=""):
    mb = _caja(parent, QMessageBox.Information, texto, informativo)
    mb.addButton("Aceptar", QMessageBox.AcceptRole)
    mb.exec()


def avisar(parent, texto, informativo=""):
    mb = _caja(parent, QMessageBox.Warning, texto, informativo)
    mb.addButton("Aceptar", QMessageBox.AcceptRole)
    mb.exec()


def ruta_datos():
    if sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support/ValoracionCursos")
    elif sys.platform == "win32":
        base = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "ValoracionCursos")
    else:
        base = os.path.expanduser("~/.valoracion_cursos")
    os.makedirs(base, exist_ok=True)
    return base


def carpeta_extractos():
    d = os.path.join(ruta_datos(), "extractos")
    os.makedirs(d, exist_ok=True)
    return d


def limpiar_extractos(dias=120):
    """Borra extractos antiguos (se regeneran al abrirlos si hace falta)."""
    limite = time.time() - dias * 86400
    base = carpeta_extractos()
    for sub in os.listdir(base):
        ruta = os.path.join(base, sub)
        try:
            if os.path.isdir(ruta) and os.path.getmtime(ruta) < limite:
                shutil.rmtree(ruta, ignore_errors=True)
        except OSError:
            pass


def fmt(v, dec=2):
    if v is None or v == "":
        return ""
    v = float(v)
    if v.is_integer():
        return str(int(v))
    return f"{v:.{dec}f}".rstrip("0").rstrip(".").replace(".", ",")


def parse_num(s):
    s = (s or "").strip().replace(",", ".")
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return "error"


def filtro_certificados():
    """Filtro del selector de archivos a partir de los formatos que la app sabe leer."""
    ext = sorted(motor.EXT_SOPORTADAS)
    patrones = " ".join(f"*{e} *{e.upper()}" for e in ext)
    return f"Certificados ({patrones});;Todos los archivos (*)"


# ----------------------------------------------------------------------------
class Trabajador(QThread):
    progreso = Signal(int, int, str, int, int)  # archivo (0..n-1), n, nombre, página, páginas
    terminado = Signal(list, list, str)        # cursos, errores, archivo cancelado a medias ("" si no)

    def __init__(self, rutas, cfg, aspirante):
        super().__init__()
        self.rutas, self.cfg, self.aspirante = rutas, cfg, aspirante
        self.cancelar = False

    def run(self):
        cursos, errores, a_medias = [], [], ""
        n = len(self.rutas)
        for i, r in enumerate(self.rutas):
            if self.cancelar:
                break
            nombre = os.path.basename(r)
            self.progreso.emit(i, n, nombre, 0, 0)
            try:
                nuevos = motor.analizar_archivo(
                    r, self.cfg, self.aspirante, lambda: self.cancelar,
                    lambda pag, tot, i=i, nombre=nombre: self.progreso.emit(i, n, nombre, pag, tot))
                motor.generar_extractos(nuevos, carpeta_extractos())
                cursos.extend(nuevos)
            except motor.Cancelado:
                a_medias = nombre  # nunca se añade un archivo leído a medias
                break
            except Exception as e:
                errores.append(f"{nombre}: {e}")
                traceback.print_exc()
        self.progreso.emit(n, n, "", 0, 0)
        self.terminado.emit(cursos, errores, a_medias)


class ItemOrdenable(QTableWidgetItem):
    """Celda que se ordena por su clave (números como números, decisiones por gravedad)."""

    def __lt__(self, otro):
        a, b = self.data(CLAVE_ORDEN), otro.data(CLAVE_ORDEN)
        if a is not None and b is not None:
            return a < b
        return super().__lt__(otro)


class DelegadoDecision(QStyledItemDelegate):
    def createEditor(self, parent, option, index):
        cb = QComboBox(parent)
        cb.addItems(ESTADOS)
        return cb

    def setEditorData(self, editor, index):
        editor.setCurrentText(index.data() or DUDOSO)
        QTimer.singleShot(0, editor.showPopup)

    def setModelData(self, editor, model, index):
        model.setData(index, editor.currentText())


class ZonaArrastre(QFrame):
    archivos = Signal(list)
    clic = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("drop")
        self.setAcceptDrops(True)
        self.setMinimumHeight(42)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 6, 10, 6)
        heic = ", HEIC" if ".heic" in motor.EXT_SOPORTADAS else ""
        lb = QLabel(f"Arrastra aquí los certificados del aspirante (PDF digitales o escaneados, JPG, PNG{heic}) "
                    "o carpetas enteras, o haz clic para seleccionarlos")
        lb.setWordWrap(True)
        lb.setAlignment(Qt.AlignCenter)
        lb.setObjectName("tenue")
        lay.addWidget(lb)
        self.setCursor(Qt.PointingHandCursor)

    def mousePressEvent(self, e):
        if self.isEnabled():
            self.clic.emit()

    def _activo(self, v):
        self.setProperty("activo", "true" if v else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
            self._activo(True)

    def dragLeaveEvent(self, e):
        self._activo(False)

    def dropEvent(self, e):
        self._activo(False)
        rutas = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        self.archivos.emit(rutas)


class DialogoClaves(QDialog):
    def __init__(self, cfg: Config, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Funciones de la plaza")
        self.resize(620, 420)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("<b>Palabras clave de las funciones de la plaza</b> (separadas por comas).<br>"
                             "Un curso que las contenga se considera relacionado aunque no encaje en las materias de las bases."))
        self.inc = QPlainTextEdit(cfg.claves_plaza)
        self.inc.setPlaceholderText("p. ej.: nóminas, seguridad social, selección de personal, provisión de puestos")
        lay.addWidget(self.inc)
        lay.addWidget(QLabel("<b>Materias ajenas a la plaza</b> (separadas por comas).<br>"
                             "Si aparecen en la denominación del curso se propone NO VALORABLE."))
        self.exc = QPlainTextEdit(cfg.claves_excluir)
        self.exc.setPlaceholderText("p. ej.: cocina, manipulador de alimentos, carretillero, peluquería")
        lay.addWidget(self.exc)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)


def _indice(lista, objeto):
    """Posición por identidad (las dataclass se comparan por contenido: dos iguales serían el mismo)."""
    return next(i for i, x in enumerate(lista) if x is objeto)


def _tarjeta():
    f = QFrame()
    f.setObjectName("tarjeta")
    return f


# ----------------------------------------------------------------------------
class Ventana(QMainWindow):
    def __init__(self, *, diagnostico=False):
        super().__init__()
        self.setWindowTitle(APP_NOMBRE)
        area = self.screen().availableGeometry()
        self.resize(min(1440, area.width() - 40), min(900, area.height() - 70))
        self._diagnostico = diagnostico
        self.settings = QSettings("RRHH", "ValoracionCursos")
        self.cfg = Config()
        self._cargar_cfg()
        self.aspirantes: list[Aspirante] = []
        self.actual: Aspirante | None = None
        self.ruta_proyecto = ""
        self._baremo = None          # baremo del proceso (se crea al necesitarlo, para no retrasar el arranque)
        self._extra_proyecto = {}    # datos del archivo que se conservan tal cual (conversión desde la 2.1.0)
        self._bases = None           # resolución con las bases del proceso (bases.documento.DocumentoBases)
        self._bloqueo = False
        self.trabajador = None
        self._cerrar_tras_lectura = False
        self.motor_ocr = None  # se averigua en segundo plano
        self._por_id = {}
        self._construir()
        self._autosave_timer = QTimer(self)
        self._autosave_timer.setSingleShot(True)
        self._autosave_timer.timeout.connect(self._autoguardar)
        self._timer_nombre = QTimer(self)
        self._timer_nombre.setSingleShot(True)
        self._timer_nombre.timeout.connect(self._reverificar_nombre)
        # Tareas de preparación aplazadas: la ventana se pinta primero
        if not diagnostico:
            QTimer.singleShot(150, self._recuperar)
            QTimer.singleShot(1500, self._comprobar_ocr)
            QTimer.singleShot(4000, limpiar_extractos)

    # ---------------- construcción
    def _construir(self):
        tb = QToolBar("Proyecto")
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.addToolBar(tb)
        self.acciones_proyecto = []
        for txt, fn, sc, tip in [
                ("Nuevo proyecto", self.nuevo_proyecto, QKeySequence.New, None),
                ("Abrir proyecto…", self.abrir_proyecto, QKeySequence.Open, None),
                ("Guardar proyecto", self.guardar_proyecto, QKeySequence.Save, None),
                (None, None, None, None),
                ("Baremo…", lambda: self.abrir_baremo(), "Ctrl+B",
                 "Bases del proceso, apartados, máximos, criterios y confirmación del baremo"),
                (None, None, None, None),
                ("Exportar todo (Excel)", self.exportar_todo, "Ctrl+Shift+E",
                 "Un Excel por cada aspirante y el resumen final, de una vez"),
                ("Carpeta de salida…", self.elegir_carpeta, None, None)]:
            if txt is None:
                tb.addSeparator()
                continue
            a = QAction(txt, self)
            if sc:
                a.setShortcut(sc)
            if tip:
                a.setToolTip(tip)
            a.triggered.connect(fn)
            tb.addAction(a)
            self.acciones_proyecto.append(a)
        # Menú de la aplicación en macOS: "Acerca de Valoración de Cursos"
        a_acerca = QAction(f"Acerca de {APP_NOMBRE}", self)
        a_acerca.setMenuRole(QAction.AboutRole)
        a_acerca.triggered.connect(lambda: QTimer.singleShot(0, self.acerca_de))
        self.menuBar().addMenu("Ayuda").addAction(a_acerca)

        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)
        raiz = QVBoxLayout(central)
        raiz.setContentsMargins(14, 10, 14, 6)
        raiz.setSpacing(8)

        # Aviso (p. ej. OCR de Windows sin español)
        self.lb_aviso = QLabel()
        self.lb_aviso.setObjectName("aviso")
        self.lb_aviso.setWordWrap(True)
        self.lb_aviso.hide()
        raiz.addWidget(self.lb_aviso)

        # Todo lo que se bloquea mientras se leen certificados
        self.contenido = QWidget()
        lc = QVBoxLayout(self.contenido)
        lc.setContentsMargins(0, 0, 0, 0)
        lc.setSpacing(8)
        raiz.addWidget(self.contenido, 1)

        # Paso previo de cada proceso: la resolución con las bases
        self.paso_bases = _tarjeta()
        lpb = QHBoxLayout(self.paso_bases)
        lpb.setContentsMargins(12, 8, 12, 8)
        lb = QLabel("Primer paso: carga la resolución con las bases del proceso. De ahí salen los apartados, "
                    "los máximos y las citas del baremo.")
        lb.setTextFormat(Qt.PlainText)
        lb.setWordWrap(True)
        lpb.addWidget(lb, 1)
        b = QPushButton("Cargar las bases…"); b.setObjectName("primario")
        b.clicked.connect(lambda: self.abrir_baremo(cargar_bases=True))
        lpb.addWidget(b)
        lc.addWidget(self.paso_bases)

        # Parámetros (plegables: se tocan una vez por proceso selectivo)
        tp = _tarjeta()
        ltp = QVBoxLayout(tp)
        ltp.setContentsMargins(12, 6, 12, 8)
        cab = QHBoxLayout()
        self.b_param = QPushButton()
        self.b_param.setObjectName("enlace")
        self.b_param.setCursor(Qt.PointingHandCursor)
        self.b_param.clicked.connect(lambda: self._mostrar_parametros(not self.panel_param.isVisible()))
        cab.addWidget(self.b_param)
        self.lb_resumen_param = QLabel()
        self.lb_resumen_param.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lb_resumen_param.setObjectName("resumenParam")
        cab.addWidget(self.lb_resumen_param, 1)
        self.b_estado_baremo = QPushButton()
        self.b_estado_baremo.setObjectName("estadoBaremo")
        self.b_estado_baremo.setCursor(Qt.PointingHandCursor)
        self.b_estado_baremo.setToolTip("Abrir la pantalla del baremo (Ctrl+B)")
        self.b_estado_baremo.clicked.connect(lambda: self.abrir_baremo())
        cab.addWidget(self.b_estado_baremo)
        ltp.addLayout(cab)
        self.panel_param = QWidget()
        g = QGridLayout(self.panel_param)
        g.setContentsMargins(0, 4, 0, 0)
        self.e_conv = QLineEdit(self.cfg.convocatoria)
        self.e_conv.setPlaceholderText("Convocatoria / plaza")
        self.s_valor = QDoubleSpinBox(); self.s_valor.setDecimals(4); self.s_valor.setRange(0, 100)
        self.s_valor.setSingleStep(0.001); self.s_valor.setValue(self.cfg.valor_hora); self.s_valor.setMinimumWidth(110)
        self.s_tope = QDoubleSpinBox(); self.s_tope.setDecimals(2); self.s_tope.setRange(0, 1000)
        self.s_tope.setValue(self.cfg.tope); self.s_tope.setSpecialValueText("Sin límite"); self.s_tope.setMinimumWidth(120)
        self.s_min = QDoubleSpinBox(); self.s_min.setDecimals(1); self.s_min.setRange(0, 1000)
        self.s_min.setValue(self.cfg.horas_minimas); self.s_min.setSpecialValueText("Sin mínimo"); self.s_min.setMinimumWidth(120)
        self.c_sep = QComboBox()
        self.c_sep.addItem("Automática", "auto")
        self.c_sep.addItem("Un curso por archivo", "archivo")
        self.c_sep.addItem("Un curso por página", "pagina")
        self.c_sep.setCurrentIndex(max(0, self.c_sep.findData(self.cfg.separacion)))
        self.ch_ocr = QCheckBox("Forzar OCR")
        self.ch_ocr.setChecked(self.cfg.forzar_ocr)
        self.ch_ocr.setToolTip("Útil para lotes de escaneos con capa de texto defectuosa. Más lento.")
        b_claves = QPushButton("Funciones de la plaza…")
        b_claves.clicked.connect(self.editar_claves)
        g.addWidget(QLabel("Convocatoria"), 0, 0); g.addWidget(self.e_conv, 0, 1, 1, 3)
        g.addWidget(QLabel("Puntos por hora"), 0, 4); g.addWidget(self.s_valor, 0, 5)
        g.addWidget(QLabel("Máximo"), 0, 6); g.addWidget(self.s_tope, 0, 7)
        g.addWidget(QLabel("Separación de PDF"), 1, 0); g.addWidget(self.c_sep, 1, 1)
        g.addWidget(self.ch_ocr, 1, 2)
        g.addWidget(b_claves, 1, 3)
        g.addWidget(QLabel("Mínimo de horas"), 1, 4); g.addWidget(self.s_min, 1, 5)
        self.lb_carpeta = QLabel()
        self.lb_carpeta.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lb_carpeta.setObjectName("tenue")
        g.addWidget(self.lb_carpeta, 1, 6, 1, 2)
        g.setColumnStretch(1, 2)
        ltp.addWidget(self.panel_param)
        lc.addWidget(tp)
        for w in (self.s_valor, self.s_tope, self.s_min):
            w.valueChanged.connect(self._param_cambiado)
        self.e_conv.textChanged.connect(self._param_cambiado)
        self.c_sep.currentIndexChanged.connect(self._param_cambiado)
        self.ch_ocr.toggled.connect(self._param_cambiado)
        self._pintar_carpeta()

        split = QSplitter(Qt.Horizontal)
        lc.addWidget(split, 1)

        # Panel aspirantes
        izq = QWidget(); li = QVBoxLayout(izq); li.setContentsMargins(0, 0, 8, 0)
        t = QLabel("ASPIRANTES"); t.setObjectName("seccion"); li.addWidget(t)
        self.lista = QListWidget()
        self.lista.setWordWrap(True)
        self.lista.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.lista.currentRowChanged.connect(self._sel_aspirante)
        li.addWidget(self.lista, 1)
        hb = QHBoxLayout()
        b = QPushButton("+ Nuevo"); b.setToolTip("Nuevo aspirante"); b.setObjectName("primario"); b.clicked.connect(self.nuevo_aspirante)
        hb.addWidget(b)
        b = QPushButton("Eliminar"); b.clicked.connect(self.eliminar_aspirante); hb.addWidget(b)
        li.addLayout(hb)
        self.lb_global = QLabel(); self.lb_global.setWordWrap(True); self.lb_global.setObjectName("tenue")
        li.addWidget(self.lb_global)
        split.addWidget(izq)

        # Panel aspirante actual
        der = QWidget(); ld = QVBoxLayout(der); ld.setContentsMargins(8, 0, 0, 0); ld.setSpacing(8)
        fa = QHBoxLayout()
        self.e_nombre = QLineEdit(); self.e_nombre.setPlaceholderText("Apellidos, Nombre del aspirante")
        self.e_dni = QLineEdit(); self.e_dni.setPlaceholderText("DNI/NIE"); self.e_dni.setMaximumWidth(140)
        self.e_nombre.textEdited.connect(self._datos_aspirante)
        self.e_dni.textEdited.connect(self._datos_aspirante)
        fa.addWidget(QLabel("Aspirante")); fa.addWidget(self.e_nombre, 1)
        fa.addWidget(QLabel("DNI/NIE")); fa.addWidget(self.e_dni)
        ld.addLayout(fa)

        self.drop = ZonaArrastre()
        self.drop.archivos.connect(self.anadir_rutas)
        self.drop.clic.connect(self.anadir_archivos)
        ld.addWidget(self.drop)

        hb = QHBoxLayout()
        hb.setSpacing(6)
        hb.addWidget(self._boton_menu("Añadir", [("Archivos…", self.anadir_archivos, None),
                                                 ("Carpeta…", self.anadir_carpeta, None),
                                                 ("Curso manual", self.curso_manual, None)]))
        hb.addWidget(self._boton_menu("Documento", [("Abrir las páginas del curso", self.abrir_documento, "Ctrl+Return"),
                                                    ("Abrir el original completo", self.abrir_original, None)]))
        hb.addWidget(self._boton_menu("Cursos", [("Reaplicar criterios", self.reaplicar, None),
                                                ("Eliminar curso", self.eliminar_cursos, None)]))
        hb.addStretch(1)
        self.ch_dudosos = QCheckBox("Solo dudosos")
        self.ch_dudosos.toggled.connect(lambda _: self._aplicar_filtro())
        hb.addWidget(self.ch_dudosos)
        b = QPushButton("Siguiente (F3)"); b.setToolTip("Ir al siguiente curso DUDOSO (F3)")
        b.clicked.connect(self.siguiente_dudoso); hb.addWidget(b)
        a = QAction(self); a.setShortcut("F3"); a.triggered.connect(self.siguiente_dudoso); self.addAction(a)
        sep = QFrame(); sep.setFrameShape(QFrame.VLine); sep.setStyleSheet("color:#e5e5e0"); hb.addWidget(sep)
        for txt, est, obj, tecla in [("Valorable", VALORABLE, "val", "V"), ("Dudoso", DUDOSO, "dud", "D"),
                                     ("No valorable", NO_VALORABLE, "nov", "N")]:
            b = QPushButton(txt); b.setObjectName(obj); b.setToolTip(f"Marcar los cursos seleccionados ({tecla})")
            b.clicked.connect(lambda _=False, e=est: self.marcar(e))
            hb.addWidget(b)
        ld.addLayout(hb)

        vs = QSplitter(Qt.Vertical)
        self.tabla = QTableWidget(0, len(COL))
        self.tabla.setHorizontalHeaderLabels(COL)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabla.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.tabla.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed |
                                   QAbstractItemView.SelectedClicked)
        self.tabla.setWordWrap(False)
        self.tabla.setItemDelegateForColumn(C_DEC, DelegadoDecision(self.tabla))
        h = self.tabla.horizontalHeader()
        anchos = {C_N: 38, C_DEC: 136, C_PROP: 124, C_DEN: 266, C_ENT: 184, C_H: 58, C_ECTS: 50, C_HC: 82,
                  C_PTS: 62, C_MAT: 200, C_MOT: 420, C_ARCH: 170, C_PAG: 44}
        for c, w in anchos.items():
            self.tabla.setColumnWidth(c, w)
        h.setStretchLastSection(False)
        h.setSortIndicator(C_N, Qt.AscendingOrder)
        self.tabla.setSortingEnabled(True)
        h.setToolTip("Clic en un encabezado para ordenar; «Nº» vuelve al orden de carga")
        # Atajos de decisión: sólo con la tabla activa (no interfieren al escribir)
        for tecla, est in (("V", VALORABLE), ("D", DUDOSO), ("N", NO_VALORABLE)):
            a = QAction(self.tabla); a.setShortcut(tecla); a.setShortcutContext(Qt.WidgetShortcut)
            a.triggered.connect(lambda _=False, e=est: self.marcar(e)); self.tabla.addAction(a)
        a = QAction(self.tabla); a.setShortcut("Ctrl+Return"); a.setShortcutContext(Qt.WidgetShortcut)
        a.triggered.connect(self.abrir_documento); self.tabla.addAction(a)
        self.tabla.itemChanged.connect(self._celda_cambiada)
        self.tabla.itemSelectionChanged.connect(self._sel_curso)
        self.tabla.doubleClicked.connect(self._doble_clic)
        vs.addWidget(self.tabla)

        det = QTabWidget()
        w1 = QWidget(); l1 = QVBoxLayout(w1)
        self.lb_det = QLabel(); self.lb_det.setWordWrap(True); self.lb_det.setTextFormat(Qt.RichText)
        self.lb_det.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.lb_det.setTextInteractionFlags(Qt.TextSelectableByMouse)
        sc = QScrollArea(); sc.setWidgetResizable(True); sc.setFrameShape(QFrame.NoFrame)
        sc.setWidget(self.lb_det)
        l1.addWidget(sc, 1)
        l1.addWidget(QLabel("Observaciones (se incluyen en el Excel):"))
        self.t_obs = QPlainTextEdit(); self.t_obs.setMaximumHeight(54)
        self.t_obs.textChanged.connect(self._obs_cambiada)
        l1.addWidget(self.t_obs)
        det.addTab(w1, "Detalle del curso")
        self.t_texto = QPlainTextEdit(); self.t_texto.setReadOnly(True)
        det.addTab(self.t_texto, "Texto leído del documento")
        vs.addWidget(det)
        vs.setSizes([620, 200])
        ld.addWidget(vs, 1)

        pie = QHBoxLayout()
        self.lb_tot = QLabel(); self.lb_tot.setObjectName("totales")
        self.lb_tot.setWordWrap(True)
        pie.addWidget(self.lb_tot, 1)
        b = QPushButton("Excel del aspirante"); b.setObjectName("primario")
        b.clicked.connect(self.exportar_aspirante)
        pie.addWidget(b)
        b = QPushButton("Excel resumen"); b.clicked.connect(self.exportar_resumen)
        pie.addWidget(b)
        ld.addLayout(pie)
        split.addWidget(der)
        split.setSizes([230, 1200])

        # Progreso de la lectura (dentro de la ventana, con página y Cancelar)
        self.panel_prog = _tarjeta()
        lp = QGridLayout(self.panel_prog)
        lp.setContentsMargins(14, 8, 14, 10)
        self.lb_prog = QLabel("Leyendo certificados…")
        self.lb_prog.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.barra = QProgressBar(); self.barra.setTextVisible(False); self.barra.setRange(0, 1000)
        self.b_cancelar = QPushButton("Cancelar")
        self.b_cancelar.clicked.connect(self.cancelar_lectura)
        lp.addWidget(self.lb_prog, 0, 0)
        lp.addWidget(self.b_cancelar, 0, 1, 2, 1)
        lp.addWidget(self.barra, 1, 0)
        lp.setColumnStretch(0, 1)
        self.panel_prog.hide()
        raiz.addWidget(self.panel_prog)

        # Pie con el crédito de autoría (como en el Anonimizador)
        pie2 = QHBoxLayout()
        pie2.setContentsMargins(0, 0, 0, 0)
        pie2.addStretch(1)
        b_cred = QPushButton(f"{APP_NOMBRE} {APP_VERSION} · Creado por {CREDITO}")
        b_cred.setObjectName("autor")
        b_cred.setCursor(Qt.PointingHandCursor)
        b_cred.setToolTip("Acerca de esta aplicación")
        b_cred.clicked.connect(self.acerca_de)
        pie2.addWidget(b_cred)
        raiz.addLayout(pie2)

        self.statusBar().showMessage("Crea un aspirante y arrastra sus certificados.")
        self._mostrar_parametros(self.settings.value("parametros_visibles", "false") == "true")
        self._activar_panel(False)
        self._pintar_estado_baremo()

    def _boton_menu(self, texto, opciones):
        b = QToolButton()
        b.setObjectName("menuBoton")
        b.setText(texto)
        b.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(b)
        for txt, fn, sc in opciones:
            a = m.addAction(txt)
            a.triggered.connect(fn)
            if sc:  # el atajo se muestra en el menú; lo atiende la acción de la tabla (evita atajos ambiguos)
                a.setShortcut(sc)
                a.setShortcutContext(Qt.WidgetShortcut)
        b.setMenu(m)
        return b

    def _mostrar_parametros(self, v):
        self.panel_param.setVisible(v)
        self.b_param.setText(("▾ " if v else "▸ ") + "Parámetros del proceso selectivo")
        if not self._diagnostico:
            self.settings.setValue("parametros_visibles", "true" if v else "false")
        self._pintar_resumen_param()

    def _pintar_resumen_param(self):
        if not hasattr(self, "lb_resumen_param"):
            return
        if not self.panel_param.isHidden():
            self.lb_resumen_param.setText("")
            return
        c = self.cfg
        partes = [c.convocatoria.strip() or "Sin convocatoria", f"{fmt(c.valor_hora, 4)} puntos/hora",
                  f"máximo {fmt(c.tope)}" if c.tope else "sin límite",
                  f"mínimo {fmt(c.horas_minimas)} h/curso" if c.horas_minimas else "sin mínimo de horas",
                  self.c_sep.currentText().split(" (")[0].lower()]
        self.lb_resumen_param.setText(" · ".join(partes))

    def _comprobar_ocr(self):
        """Averigua el motor de OCR en segundo plano (en Windows carga WinRT) y avisa si falta el español."""
        def trabajo():
            try:
                self.motor_ocr = motor.descripcion_ocr()
            except Exception:
                self.motor_ocr = "no disponible"
        hilo = threading.Thread(target=trabajo, daemon=True)
        hilo.start()

        def comprobar():
            if hilo.is_alive():
                QTimer.singleShot(300, comprobar)
            elif self.motor_ocr and ("SIN el idioma" in self.motor_ocr or self.motor_ocr.startswith("no disponible")):
                self.lb_aviso.setText("Motor de OCR " + self.motor_ocr + ".")
                self.lb_aviso.show()
        QTimer.singleShot(300, comprobar)

    def acerca_de(self):
        mb = _caja(self, QMessageBox.NoIcon, "")
        ico = QApplication.windowIcon()
        if not ico.isNull():
            mb.setIconPixmap(ico.pixmap(72, 72))
        mb.setTextFormat(Qt.RichText)
        mb.setText(f"<b style='font-size:15px'>{APP_NOMBRE}</b><br>"
                   f"<span style='color:#6e6e73'>Versión {APP_VERSION}</span>")
        ocr = html.escape(self.motor_ocr or "comprobando…")
        mb.setInformativeText(
            f"Valoración de la formación (cursos) en la fase de concurso de los procesos selectivos.<br><br>"
            f"Creado por <b>{AUTOR}</b><br>{AUTOR_CARGO}<br>{AUTOR_ENTIDAD}<br><br>"
            f"<span style='color:#6e6e73'>Motor de OCR: {ocr}<br>Todo se procesa en este equipo, sin conexión.</span>")
        mb.addButton("Aceptar", QMessageBox.AcceptRole)
        mb.setStyleSheet("QLabel { min-width: 380px; }")
        mb.exec()

    # ---------------- configuración
    def _cargar_cfg(self):
        raw = self.settings.value("config", "")
        if raw:
            try:
                d = json.loads(raw)
                for k, v in d.items():
                    if hasattr(self.cfg, k):
                        setattr(self.cfg, k, v)
            except Exception:
                pass

    def _guardar_cfg(self):
        self.settings.setValue("config", json.dumps(asdict(self.cfg), ensure_ascii=False))

    def _param_cambiado(self, *_):
        self.cfg.convocatoria = self.e_conv.text()
        self.cfg.valor_hora = self.s_valor.value()
        self.cfg.tope = self.s_tope.value()
        nuevo_min = self.s_min.value()
        cambia_min = nuevo_min != self.cfg.horas_minimas
        self.cfg.horas_minimas = nuevo_min
        self.cfg.separacion = self.c_sep.currentData()
        self.cfg.forzar_ocr = self.ch_ocr.isChecked()
        self._guardar_cfg()
        if cambia_min and self.actual:
            self.statusBar().showMessage("Horas mínimas cambiadas: pulsa «Reaplicar criterios» para actualizar las propuestas.", 6000)
        self._refrescar_puntos()
        self._pintar_resumen_param()
        self._programar_guardado()

    def editar_claves(self):
        d = DialogoClaves(self.cfg, self)
        if d.exec():
            self.cfg.claves_plaza = d.inc.toPlainText().strip()
            self.cfg.claves_excluir = d.exc.toPlainText().strip()
            self._guardar_cfg()
            if self.aspirantes and preguntar(self, "¿Reaplicar los criterios a todos los aspirantes ya cargados?",
                                             "Se conservan las decisiones que hayas corregido a mano."):
                cfg = self._cfg_analisis()
                for a in self.aspirantes:
                    a.cursos = [motor.reanalizar(c, cfg, a.nombre.strip()) for c in a.cursos]
                    motor.marcar_duplicados(a.cursos)
                self._pintar_tabla()
                self._pintar_lista()
                self._programar_guardado()

    def elegir_carpeta(self):
        d = QFileDialog.getExistingDirectory(self, "Carpeta donde guardar los Excel",
                                             self.cfg.carpeta_salida or os.path.expanduser("~/Documents"))
        if d:
            self.cfg.carpeta_salida = d
            self._guardar_cfg()
            self._pintar_carpeta()
        return bool(d)

    def _pintar_carpeta(self):
        c = self.cfg.carpeta_salida
        self.lb_carpeta.setText(("Salida: " + c) if c else "Salida: (se pedirá al exportar)")
        self.lb_carpeta.setToolTip(c)

    # ---------------- aspirantes
    def nuevo_aspirante(self):
        if self._faltan_bases():
            informar(self, "Antes de añadir aspirantes, carga la resolución con las bases del proceso.",
                     "Es el primer paso de cada proceso: de ella salen los apartados y los máximos del baremo.")
            return
        a = Aspirante(nombre="")
        self.aspirantes.append(a)
        self._pintar_lista()
        self.lista.setCurrentRow(len(self.aspirantes) - 1)
        self.e_nombre.setFocus()
        self._programar_guardado()

    def eliminar_aspirante(self):
        i = self.lista.currentRow()
        if i < 0:
            return
        a = self.aspirantes[i]
        if not preguntar(self, f"¿Eliminar a «{a.nombre.strip() or '(sin nombre)'}» y sus {len(a.cursos)} cursos?"):
            return
        del self.aspirantes[i]
        self.actual = None
        self._pintar_lista()
        self.lista.setCurrentRow(min(i, len(self.aspirantes) - 1))
        if not self.aspirantes:
            self._activar_panel(False)
            self._pintar_tabla()
        self._programar_guardado()

    def _sel_aspirante(self, i):
        if i < 0 or i >= len(self.aspirantes):
            self.actual = None
            self._activar_panel(False)
            return
        self.actual = self.aspirantes[i]
        self._activar_panel(True)
        self.e_nombre.setText(self.actual.nombre)
        self.e_dni.setText(self.actual.dni)
        for c in self.actual.cursos:
            motor.verificar_nombre(c, self.actual.nombre.strip(), self.cfg)
        self._pintar_tabla()

    def _datos_aspirante(self, *_):
        if not self.actual:
            return
        self.actual.nombre = self.e_nombre.text()
        self.actual.dni = self.e_dni.text()
        self._actualizar_item_lista()
        self._timer_nombre.start(500)
        self._programar_guardado()

    def _reverificar_nombre(self):
        if not self.actual:
            return
        cambios = False
        for c in self.actual.cursos:
            cambios |= motor.verificar_nombre(c, self.actual.nombre.strip(), self.cfg)
        if cambios:
            self._pintar_tabla(seleccion=[c.id for c in self._cursos_sel()])
            self._sel_curso()

    def _activar_panel(self, v):
        for w in (self.e_nombre, self.e_dni, self.tabla):
            w.setEnabled(v)
        if not v:
            self.e_nombre.clear(); self.e_dni.clear()
            self.lb_tot.setText("Sin aspirante seleccionado")

    def _texto_item(self, n, a):
        t = self._totales(a.cursos)
        txt = f"{n}. {a.nombre.strip() or '(sin nombre)'}\n    {fmt(t['final'], 4)} pts · {t['n']} cursos"
        if t["dudosos"]:
            txt += f"\n    {t['dudosos']} por revisar"
        return txt, t

    def _actualizar_item_lista(self):
        if not self.actual or not any(a is self.actual for a in self.aspirantes):
            return
        i = _indice(self.aspirantes, self.actual)
        it = self.lista.item(i)
        if it is None:
            return
        txt, t = self._texto_item(i + 1, self.actual)
        it.setText(txt)
        it.setForeground(QBrush(QColor(COLORES_TXT[DUDOSO] if t["dudosos"] else TEXTO)))
        self._pintar_global()

    def _pintar_global(self):
        tot_d = sum(self._totales(a.cursos)["dudosos"] for a in self.aspirantes)
        n = len(self.aspirantes)
        self.lb_global.setText(f"{n} {'aspirante' if n == 1 else 'aspirantes'} · {tot_d} por revisar")

    def _pintar_lista(self, mantener=False):
        fila = self.lista.currentRow()
        if mantener and any(a is self.actual for a in self.aspirantes) and self.lista.count() == len(self.aspirantes):
            # Actualización en el sitio: no altera la selección ni los campos que se están editando
            for n, a in enumerate(self.aspirantes, 1):
                txt, t = self._texto_item(n, a)
                it = self.lista.item(n - 1)
                it.setText(txt)
                it.setForeground(QBrush(QColor(COLORES_TXT[DUDOSO] if t["dudosos"] else TEXTO)))
            self._pintar_global()
            return
        self.lista.blockSignals(True)
        self.lista.clear()
        for n, a in enumerate(self.aspirantes, 1):
            txt, t = self._texto_item(n, a)
            it = QListWidgetItem(txt)
            it.setForeground(QBrush(QColor(COLORES_TXT[DUDOSO] if t["dudosos"] else TEXTO)))
            self.lista.addItem(it)
        if mantener and 0 <= fila < self.lista.count():
            self.lista.setCurrentRow(fila)
        self.lista.blockSignals(False)
        self._pintar_global()

    # ---------------- carga de archivos
    def _requiere_aspirante(self):
        if not self.actual:
            self.nuevo_aspirante()
        return self.actual

    def anadir_archivos(self):
        if not self._requiere_aspirante():
            return
        rutas, _ = QFileDialog.getOpenFileNames(
            self, "Certificados del aspirante", self.settings.value("ultima_carpeta", os.path.expanduser("~")),
            filtro_certificados())
        if rutas:
            self.settings.setValue("ultima_carpeta", os.path.dirname(rutas[0]))
            self.anadir_rutas(rutas)

    def anadir_carpeta(self):
        if not self._requiere_aspirante():
            return
        d = QFileDialog.getExistingDirectory(self, "Carpeta con los certificados del aspirante",
                                             self.settings.value("ultima_carpeta", os.path.expanduser("~")))
        if d:
            self.settings.setValue("ultima_carpeta", d)
            self.anadir_rutas([d])

    def anadir_rutas(self, rutas):
        if self.trabajador and self.trabajador.isRunning():
            informar(self, "Espera a que termine la lectura en curso.")
            return
        if not self._requiere_aspirante():
            return
        archivos, heic = [], []

        def considerar(ruta):
            nombre = os.path.basename(ruta)
            ext = os.path.splitext(nombre)[1].lower()
            if nombre.startswith("."):
                return
            if ext in motor.EXT_SOPORTADAS:
                archivos.append(ruta)
            elif ext in motor.EXT_HEIC:
                heic.append(nombre)

        for r in rutas:
            if os.path.isdir(r):
                for raiz, _, fs in os.walk(r):
                    for f in sorted(fs):
                        considerar(os.path.join(raiz, f))
            else:
                considerar(r)
        if heic:
            avisar(self, f"Se omiten {len(heic)} foto(s) HEIC: este formato sólo puede leerse en macOS.",
                   "Conviértelas a JPG (por ejemplo, abriéndolas y guardándolas como JPG) y vuelve a añadirlas.")
        if not archivos:
            if not heic:
                informar(self, "No hay archivos compatibles (PDF o imágenes).")
            return
        ya = {c.ruta for c in self.actual.cursos}
        rep = [a for a in archivos if os.path.abspath(a) in ya]
        if rep and not preguntar(self, f"{len(rep)} archivo(s) ya estaban cargados. ¿Volver a añadirlos?"):
            archivos = [a for a in archivos if os.path.abspath(a) not in ya]
            if not archivos:
                return
        self._procesar(archivos)

    def _procesar(self, archivos):
        self._param_cambiado()
        if motor.nombre_generico(self.actual.nombre):
            self.statusBar().showMessage("Consejo: escribe el nombre del aspirante; se comprobará en cada certificado.", 8000)
        cfg = self._cfg_analisis()
        asp = self.actual
        self._modo_lectura(True)
        self.lb_prog.setText(f"Leyendo {len(archivos)} archivo(s)…")
        self.barra.setValue(0)
        self.trabajador = Trabajador(archivos, cfg, asp.nombre.strip())
        self.trabajador.progreso.connect(self._progreso)
        self.trabajador.terminado.connect(lambda cursos, err, medias, a=asp: self._fin_proceso(a, cursos, err, medias))
        self.trabajador.start()

    def _modo_lectura(self, v):
        """Mientras se lee, el resto de la ventana queda bloqueado (pero se ve y se puede cancelar)."""
        self.contenido.setEnabled(not v)
        for a in self.acciones_proyecto:
            a.setEnabled(not v)
        self.drop.setVisible(not v)
        self.panel_prog.setVisible(v)
        self.b_cancelar.setEnabled(True)
        self.b_cancelar.setText("Cancelar")

    def _progreso(self, i, n, nombre, pag, tot):
        if not nombre:
            self.lb_prog.setText("Finalizando…")
            self.barra.setValue(1000)
            return
        fraccion = (i + (pag - 1) / tot) / n if tot else i / n
        self.barra.setValue(int(1000 * fraccion))
        txt = f"Leyendo archivo {i + 1} de {n}: «{nombre}»"
        if tot > 1:
            txt += f" · página {pag} de {tot}"
        self.lb_prog.setText(txt)

    def cancelar_lectura(self):
        if self.trabajador and self.trabajador.isRunning():
            self.trabajador.cancelar = True
            self.b_cancelar.setEnabled(False)
            self.b_cancelar.setText("Cancelando…")
            self.lb_prog.setText("Cancelando (se termina la página en curso)…")

    def _fin_proceso(self, asp, cursos, errores, a_medias=""):
        self._modo_lectura(False)
        if any(a is asp for a in self.aspirantes):  # (pudo eliminarse mientras tanto)
            asp.cursos.extend(cursos)
            motor.marcar_duplicados(asp.cursos)
        if asp is self.actual:
            self._pintar_tabla()
        self._pintar_lista(mantener=True)
        self._programar_guardado()
        t = self._totales(cursos)
        msg = (f"Leídos {len(cursos)} cursos: {t['valorables']} valorables, "
               f"{t['dudosos']} dudosos, {t['no']} no valorables.")
        if a_medias:
            msg = f"Lectura cancelada: «{a_medias}» no se ha añadido (quedó a medias). " + msg
        self.statusBar().showMessage(msg, 15000)
        if self._cerrar_tras_lectura:
            self._autoguardar()
            QTimer.singleShot(0, self.close)
            return
        if a_medias:
            informar(self, "Lectura cancelada.",
                     f"Se conservan los {len(cursos)} curso(s) de los archivos leídos completos. "
                     f"«{a_medias}» no se ha añadido porque quedó a medias: vuelve a añadirlo para leerlo entero.")
        if errores:
            avisar(self, "No se pudieron leer algunos archivos:", "\n".join(errores[:20]))

    def curso_manual(self):
        if not self._requiere_aspirante():
            return
        c = Curso(archivo="(manual)", denominacion="Nuevo curso", manual=True, editado=True,
                  motivos=["Curso añadido manualmente: indica horas y decisión"], propuesta_base=DUDOSO)
        self.actual.cursos.append(c)
        self._pintar_tabla(seleccion=[c.id])
        fila = self._fila_de_id(c.id)
        if fila is not None:
            self.tabla.editItem(self.tabla.item(fila, C_DEN))
        self._programar_guardado()

    def eliminar_cursos(self):
        cursos = self._cursos_sel()
        if not cursos or not self.actual:
            return
        if not preguntar(self, f"¿Eliminar {len(cursos)} curso(s)?"):
            return
        ids = {c.id for c in cursos}
        self.actual.cursos = [c for c in self.actual.cursos if c.id not in ids]
        motor.marcar_duplicados(self.actual.cursos)  # si se borra un original, su copia deja de ser duplicado
        self._pintar_tabla()
        self._pintar_lista(mantener=True)
        self._programar_guardado()

    def reaplicar(self):
        if not self.actual:
            return
        self._param_cambiado()
        sel = [c.id for c in self._cursos_sel()]
        cfg = self._cfg_analisis()
        self.actual.cursos = [motor.reanalizar(c, cfg, self.actual.nombre.strip()) for c in self.actual.cursos]
        motor.marcar_duplicados(self.actual.cursos)
        self._pintar_tabla(seleccion=sel)
        self._pintar_lista(mantener=True)
        self._programar_guardado()
        self.statusBar().showMessage("Criterios reaplicados (se conservan las correcciones manuales).", 6000)

    def _varios_en_archivo(self, c):
        return bool(self.actual) and sum(1 for x in self.actual.cursos if x.ruta == c.ruta) > 1

    def abrir_documento(self, *_):
        """Abre sólo las páginas del curso cuando el archivo contiene varios cursos."""
        c = self._curso_sel()
        if not c:
            if len(self._cursos_sel()) > 1:
                informar(self, "Selecciona un solo curso para abrir su documento.")
            return
        if not c.ruta or not os.path.exists(c.ruta):
            informar(self, "No se encuentra el archivo original:", c.ruta or "(curso manual)")
            return
        ruta = c.ruta
        if self._varios_en_archivo(c):
            if not (c.ruta_extracto and os.path.exists(c.ruta_extracto)):
                try:
                    c.ruta_extracto = motor.crear_extracto(c, carpeta_extractos())
                    self._programar_guardado()
                except Exception as e:
                    traceback.print_exc()
                    self.statusBar().showMessage(f"No se pudo separar el curso ({e}); se abre el original.", 8000)
            if c.ruta_extracto and os.path.exists(c.ruta_extracto):
                ruta = c.ruta_extracto
                self.statusBar().showMessage(f"Abriendo sólo las páginas {c.paginas} de {c.archivo}.", 6000)
        QDesktopServices.openUrl(QUrl.fromLocalFile(ruta))

    def abrir_original(self, *_):
        c = self._curso_sel()
        if c and c.ruta and os.path.exists(c.ruta):
            QDesktopServices.openUrl(QUrl.fromLocalFile(c.ruta))
        elif c:
            informar(self, "No se encuentra el archivo original:", c.ruta or "(curso manual)")

    def _doble_clic(self, idx):
        if idx.column() in (C_ARCH, C_PAG):
            self.abrir_documento()

    def marcar(self, estado):
        if not self.actual:
            return
        cursos = self._cursos_sel()
        for c in cursos:
            c.decision = estado
            c.decision_manual = True
        self._pintar_tabla(seleccion=[c.id for c in cursos])
        self._pintar_lista(mantener=True)
        self._programar_guardado()

    def siguiente_dudoso(self):
        """Selecciona el siguiente curso DUDOSO en el orden que se ve en la tabla (vuelve al principio)."""
        if not self.actual:
            return
        filas = [r for r in range(self.tabla.rowCount())
                 if not self.tabla.isRowHidden(r) and (c := self._curso_de_fila(r)) and c.decision == DUDOSO]
        if not filas:
            self.statusBar().showMessage("No quedan cursos dudosos en este aspirante.", 5000)
            return
        actual = self.tabla.currentRow()
        sig = next((r for r in filas if r > actual), filas[0])
        self.tabla.clearSelection()
        self.tabla.selectRow(sig)
        self.tabla.scrollToItem(self.tabla.item(sig, C_DEN))
        self.tabla.setFocus()

    # ---------------- tabla
    def _curso_de_fila(self, fila):
        it = self.tabla.item(fila, C_N)
        return self._por_id.get(it.data(Qt.UserRole)) if it else None

    def _fila_de_id(self, cid):
        for r in range(self.tabla.rowCount()):
            it = self.tabla.item(r, C_N)
            if it and it.data(Qt.UserRole) == cid:
                return r
        return None

    def _cursos_sel(self):
        if not self.actual:
            return []
        filas = sorted({i.row() for i in self.tabla.selectedIndexes()})
        return [c for c in (self._curso_de_fila(f) for f in filas) if c is not None]

    def _curso_sel(self):
        cs = self._cursos_sel()
        return cs[0] if len(cs) == 1 else None

    def _item(self, txt, editable=False, align=None, tip=None, orden=None):
        it = ItemOrdenable(txt)
        fl = Qt.ItemIsSelectable | Qt.ItemIsEnabled
        if editable:
            fl |= Qt.ItemIsEditable
        it.setFlags(fl)
        if align:
            it.setTextAlignment(align)
        if tip:
            it.setToolTip(tip)
        if orden is not None:
            it.setData(CLAVE_ORDEN, orden)
        return it

    def _pintar_tabla(self, seleccion=None):
        """Repinta la tabla. seleccion: identificadores de los cursos que deben quedar seleccionados."""
        self._bloqueo = True
        self.tabla.setSortingEnabled(False)
        self.tabla.setRowCount(0)
        self._por_id = {}
        if self.actual:
            self.tabla.setRowCount(len(self.actual.cursos))
            for r, c in enumerate(self.actual.cursos):
                self._por_id[c.id] = c
                self._pintar_fila(r, c)
        self.tabla.setSortingEnabled(True)  # aplica el orden elegido por el usuario
        self._aplicar_filtro()
        self._bloqueo = False
        if seleccion:
            sm = self.tabla.selectionModel()
            for cid in seleccion:
                f = self._fila_de_id(cid)
                if f is not None and not self.tabla.isRowHidden(f):
                    sm.select(self.tabla.model().index(f, 0), QItemSelectionModel.Select | QItemSelectionModel.Rows)
        self._refrescar_totales()
        self._sel_curso()

    def _aplicar_filtro(self):
        solo = self.ch_dudosos.isChecked()
        for r in range(self.tabla.rowCount()):
            c = self._curso_de_fila(r)
            self.tabla.setRowHidden(r, bool(solo and c and c.decision != DUDOSO))

    def _pintar_fila(self, r, c: Curso):
        der = Qt.AlignRight | Qt.AlignVCenter
        cen = Qt.AlignCenter
        mot = c.motivo_txt()
        n = r + 1  # posición en el orden de carga (la tabla se rellena en ese orden y después se ordena)
        num = lambda v: -1.0 if v is None else float(v)  # noqa: E731
        vals = [
            (C_N, self._item(str(n), align=der, orden=n)),
            (C_ARCH, self._item(c.archivo, tip=c.ruta + ("\n(leído por OCR)" if c.ocr else ""))),
            (C_PAG, self._item(c.paginas, align=cen, orden=(motor.paginas_a_indices(c.paginas) or [0])[0]
                               if c.paginas and c.paginas[0].isdigit() else -1)),
            (C_DEN, self._item(c.denominacion, True, tip=c.denominacion)),
            (C_ENT, self._item(c.entidad, True, tip=c.tipo_entidad)),
            (C_H, self._item(fmt(c.horas), True, der, orden=num(c.horas))),
            (C_ECTS, self._item(fmt(c.ects), True, der, orden=num(c.ects))),
            (C_HC, self._item(fmt(c.horas_computables), align=der, orden=num(c.horas_computables))),
            (C_MAT, self._item("; ".join(c.materias), tip="\n".join(c.materias))),
            (C_PROP, self._item(c.propuesta, align=cen, orden=ORDEN_ESTADO.get(c.propuesta, 3))),
            (C_DEC, self._item(c.decision, True, cen, orden=ORDEN_ESTADO.get(c.decision, 3))),
            (C_MOT, self._item(mot, tip=mot.replace(" | ", "\n"))),
            (C_PTS, self._item(fmt(self._puntos(c), 4), align=der,
                               orden=self._puntos(c))),
        ]
        vals[0][1].setData(Qt.UserRole, c.id)
        for col, it in vals:
            self.tabla.setItem(r, col, it)
        self.tabla.item(r, C_PROP).setForeground(QBrush(QColor(COLORES_TXT.get(c.propuesta, "#000"))))
        it = self.tabla.item(r, C_DEC)
        it.setBackground(QBrush(QColor(COLORES.get(c.decision, "#FFF"))))
        it.setForeground(QBrush(QColor(COLORES_TXT.get(c.decision, "#000"))))
        f = it.font(); f.setBold(True); it.setFont(f)
        if c.ocr:
            self.tabla.item(r, C_ARCH).setForeground(QBrush(QColor("#5B3FA0")))

    def _celda_cambiada(self, it):
        if self._bloqueo or not self.actual:
            return
        r, col = it.row(), it.column()
        c = self._curso_de_fila(r)
        if c is None:
            return
        txt = it.text().strip()
        datos = False
        if col == C_DEN:
            c.denominacion, datos = txt, True
        elif col == C_ENT:
            c.entidad, datos = txt, True
        elif col in (C_H, C_ECTS):
            v = parse_num(txt)
            if v == "error" or (v is not None and v < 0):
                avisar(self, "Introduce un número válido (o deja la celda vacía).")
            else:
                if col == C_H:
                    c.horas = v
                else:
                    c.ects = v
                datos = True
        elif col == C_DEC:
            t = txt.upper()
            if t in ESTADOS:
                c.decision, c.decision_manual = t, True
        if datos:
            c.editado = True
            cfg = self._cfg_analisis()
            c.recalcular_horas(motor.ects_horas(cfg))
            if not c.manual:
                # La propuesta se recalcula con los datos corregidos; la decisión sólo si no se fijó a mano
                i = _indice(self.actual.cursos, c)
                c = motor.reanalizar(c, cfg, self.actual.nombre.strip())
                self.actual.cursos[i] = c
                self._por_id[c.id] = c  # la fila apunta ya al curso nuevo (el repintado llega después)
                motor.marcar_duplicados(self.actual.cursos)
        # Se repinta después de salir de esta señal (la celda editada se sustituye)
        QTimer.singleShot(0, lambda cid=c.id: self._tras_edicion(cid))
        self._programar_guardado()

    def _tras_edicion(self, cid):
        self._pintar_tabla(seleccion=[cid])
        self._pintar_lista(mantener=True)

    def _sel_curso(self):
        c = self._curso_sel()
        self.t_obs.blockSignals(True)
        if not c:
            n = len(self._cursos_sel())
            self.lb_det.setText(f"<span style='color:#8e8e93'>{n} cursos seleccionados.</span>" if n > 1 else
                                "<span style='color:#8e8e93'>Selecciona un curso para ver el detalle. "
                                "Atajos con la tabla activa: V, D y N para decidir; F3, siguiente dudoso.</span>")
            self.t_texto.setPlainText("")
            self.t_obs.setPlainText("")
            self.t_obs.setEnabled(False)
            self.t_obs.blockSignals(False)
            return
        self.t_obs.setEnabled(True)
        self.t_obs.setPlainText(c.observaciones)
        self.t_obs.blockSignals(False)
        col = COLORES_TXT.get(c.decision, "#000")
        e = html.escape
        mot = "".join(f"<li>{e(m)}</li>" for m in c.motivos) or "<li>(sin motivos)</li>"
        al = "".join(f"<li>{e(m)}</li>" for m in c.alertas)
        h = (f"<b style='font-size:14px'>{e(c.denominacion)}</b><br>"
             f"<span style='color:#6e6e73'>{e(c.entidad or 'Entidad no identificada')} · {e(c.tipo_entidad)}</span><br>"
             f"Horas: <b>{fmt(c.horas) or '—'}</b> · ECTS: <b>{fmt(c.ects) or '—'}</b> · "
             f"Horas computables: <b>{fmt(c.horas_computables)}</b> · Puntos: <b>{fmt(self._puntos(c), 4)}</b><br>"
             f"Propuesta automática: <b style='color:{COLORES_TXT.get(c.propuesta)}'>{c.propuesta}</b> · "
             f"Decisión final: <b style='color:{col}'>{c.decision}</b>{' (fijada a mano)' if c.decision_manual else ''}"
             f"{' · datos corregidos a mano' if c.editado and not c.manual else ''}"
             f"<ul style='margin-top:4px'>{mot}</ul>")
        if al:
            h += f"<b style='color:#8A6100'>Avisos</b><ul>{al}</ul>"
        if c.ruta and self._varios_en_archivo(c):
            n = sum(1 for x in self.actual.cursos if x.ruta == c.ruta)
            h += (f"<span style='color:#6e6e73'>Documento: páginas {e(c.paginas)} de «{e(c.archivo)}» "
                  f"(archivo con {n} cursos; «Documento > Abrir las páginas del curso» muestra sólo estas)</span><br>")
        if c.materias:
            h += (f"<b>Materias:</b> {e('; '.join(c.materias))}<br>"
                  f"<span style='color:#8e8e93'>Claves: {e(', '.join(c.claves[:20]))}</span>")
        self.lb_det.setText(h)
        self.t_texto.setPlainText(c.texto or "(sin texto: curso manual o documento ilegible)")

    def _obs_cambiada(self):
        c = self._curso_sel()
        if c is not None:
            c.observaciones = self.t_obs.toPlainText()
            self._programar_guardado()

    def _refrescar_puntos(self):
        if not self.actual:
            self._pintar_lista(mantener=True)
            return
        self._bloqueo = True
        for r in range(self.tabla.rowCount()):
            c = self._curso_de_fila(r)
            it = self.tabla.item(r, C_PTS)
            if it and c:
                p = self._puntos(c)
                it.setText(fmt(p, 4))
                it.setData(CLAVE_ORDEN, p)
        self._bloqueo = False
        self._refrescar_totales()
        self._pintar_lista(mantener=True)

    def _refrescar_totales(self):
        if not self.actual:
            return
        t = self._totales(self.actual.cursos)
        tope = f" (tope {fmt(self.cfg.tope)})" if self.cfg.tope else ""
        self.lb_tot.setText(
            f"<b>{t['n']}</b> cursos · <span style='color:{COLORES_TXT[VALORABLE]}'><b>{t['valorables']}</b> valorables</span> · "
            f"<span style='color:{COLORES_TXT[DUDOSO]}'><b>{t['dudosos']}</b> dudosos</span> · "
            f"<span style='color:{COLORES_TXT[NO_VALORABLE]}'><b>{t['no']}</b> no valorables</span> · "
            f"Horas valoradas: <b>{fmt(t['horas'])}</b> · Puntos: <b>{fmt(t['bruto'], 4)}</b> → "
            f"<b style='font-size:15px'>{fmt(t['final'], 4)}</b>{tope}")

    # ---------------- exportación
    def _carpeta(self):
        if not self.cfg.carpeta_salida or not os.path.isdir(self.cfg.carpeta_salida):
            informar(self, "Elige la carpeta donde se guardarán los Excel.")
            if not self.elegir_carpeta():
                return None
        return self.cfg.carpeta_salida

    def _ruta_excel_aspirante(self, a, base):
        n = _indice(self.aspirantes, a) + 1
        nombre = a.nombre.strip() or f"Aspirante {n}"
        if a.dni.strip():
            nombre += f" ({a.dni.strip()})"
        return os.path.join(base, "Aspirantes", f"{excel.nombre_archivo_seguro(nombre)}.xlsx")

    def _exportar(self, trabajo):
        """Ejecuta una exportación avisando si el archivo está abierto en Excel. Devuelve True si va bien."""
        try:
            trabajo()
            return True
        except PermissionError as e:
            avisar(self, "No se puede escribir el archivo (¿está abierto en Excel?). Ciérralo y vuelve a exportar.",
                   str(getattr(e, "filename", "") or e))
        except OSError as e:
            avisar(self, "No se ha podido guardar el Excel.", str(e))
        return False

    def _cfg_excel(self):
        """Configuración para el Excel. Con el baremo sin confirmar se pregunta y el Excel sale marcado
        como borrador (no hay exportación definitiva hasta confirmar el baremo)."""
        if self.baremo.confirmado:
            return self.cfg
        if not preguntar(self, "El baremo está sin confirmar.",
                         "El Excel saldrá marcado como borrador. Para una exportación definitiva, confirma antes el "
                         "baremo en su pantalla (Ctrl+B). ¿Exportar el borrador?"):
            return None
        cfg = Config(**asdict(self.cfg))
        cfg.convocatoria = "BORRADOR (baremo sin confirmar). " + (cfg.convocatoria or "")
        return cfg

    def exportar_aspirante(self):
        if not self.actual:
            return
        self._param_cambiado()
        if not self.actual.cursos:
            informar(self, "Este aspirante no tiene cursos.")
            return
        t = self._totales(self.actual.cursos)
        if t["dudosos"] and not preguntar(self, f"Quedan {t['dudosos']} curso(s) DUDOSOS sin resolver (no computan).",
                                          "¿Exportar igualmente?"):
            return
        cfg_x = self._cfg_excel()
        if cfg_x is None:
            return
        base = self._carpeta()
        if not base:
            return
        ruta = self._ruta_excel_aspirante(self.actual, base)
        if not self._exportar(lambda: excel.exportar_aspirante(self.actual, cfg_x, ruta)):
            return
        self._autoguardar()
        self._ofrecer_abrir(ruta, f"Excel de «{self.actual.nombre.strip()}» guardado.\nPuntuación: {fmt(t['final'], 4)}")

    def exportar_resumen(self):
        self._param_cambiado()
        if not self.aspirantes:
            informar(self, "No hay aspirantes.")
            return
        dud = sum(self._totales(a.cursos)["dudosos"] for a in self.aspirantes)
        if dud and not preguntar(self, f"Hay {dud} curso(s) DUDOSOS sin resolver en total (no computan).",
                                 "¿Exportar igualmente?"):
            return
        cfg_x = self._cfg_excel()
        if cfg_x is None:
            return
        base = self._carpeta()
        if not base:
            return
        ruta = os.path.join(base, "Resumen valoración cursos.xlsx")
        if not self._exportar(lambda: excel.exportar_resumen(self.aspirantes, cfg_x, ruta)):
            return
        self._autoguardar()
        self._ofrecer_abrir(ruta, f"Resumen final guardado ({len(self.aspirantes)} aspirantes).")

    def exportar_todo(self):
        """Un Excel por aspirante (los que tienen cursos) y el resumen final, de una vez."""
        self._param_cambiado()
        if not self.aspirantes:
            informar(self, "No hay aspirantes.")
            return
        dud = sum(self._totales(a.cursos)["dudosos"] for a in self.aspirantes)
        if dud and not preguntar(self, f"Hay {dud} curso(s) DUDOSOS sin resolver en total (no computan).",
                                 "¿Exportar igualmente?"):
            return
        cfg_x = self._cfg_excel()
        if cfg_x is None:
            return
        base = self._carpeta()
        if not base:
            return
        hechos = 0
        for a in self.aspirantes:
            if a.cursos:
                ruta = self._ruta_excel_aspirante(a, base)
                if not self._exportar(lambda a=a, ruta=ruta: excel.exportar_aspirante(a, cfg_x, ruta)):
                    return
                hechos += 1
        ruta = os.path.join(base, "Resumen valoración cursos.xlsx")
        if not self._exportar(lambda: excel.exportar_resumen(self.aspirantes, cfg_x, ruta)):
            return
        self._autoguardar()
        self._ofrecer_abrir(ruta, f"Exportados {hechos} Excel de aspirantes (carpeta «Aspirantes») y el resumen final.")

    def _ofrecer_abrir(self, ruta, msg):
        mb = _caja(self, QMessageBox.Information, msg, ruta)
        b_abrir = mb.addButton("Abrir Excel", QMessageBox.AcceptRole)
        b_carp = mb.addButton("Mostrar carpeta", QMessageBox.ActionRole)
        mb.addButton("Cerrar", QMessageBox.RejectRole)
        mb.exec()
        if mb.clickedButton() is b_abrir:
            QDesktopServices.openUrl(QUrl.fromLocalFile(ruta))
        elif mb.clickedButton() is b_carp:
            QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(ruta)))

    # ---------------- baremo y puntuación (motor de baremo, sin dependencia de la interfaz)
    @property
    def baremo(self):
        """Baremo del proceso, con los parámetros de formación de la ventana ya aplicados."""
        if self._baremo is None:
            self._baremo = plantillas.solo_formacion()
        b = self._baremo
        if b.estado == bm.CONFIRMADO:
            # Confirmado: la ventana no cambia cifras; solo las palabras clave de la plaza (no puntúan)
            r = valorar.regla_formacion(b)
            if r is not None:
                r.condiciones["claves_plaza"] = self.cfg.claves_plaza or ""
                r.condiciones["claves_excluir"] = self.cfg.claves_excluir or ""
        else:
            plantillas.sincronizar_formacion(b, self.cfg)
        return b

    def _cfg_analisis(self):
        """Configuración con la que se leen los cursos: la de la ventana más materias y ECTS del baremo."""
        return valorar.config_analisis(self.cfg, self.baremo)

    def _faltan_bases(self) -> bool:
        """Proceso nuevo sin la resolución con las bases (los convertidos desde la 2.1.0 no la tienen)."""
        return EXIGIR_BASES and self._bases is None and "convertido_desde" not in self._extra_proyecto

    def _pintar_estado_baremo(self):
        self.paso_bases.setVisible(self._faltan_bases())
        if self._baremo is None:  # al abrir la ventana: baremo nuevo de formación (se crea al necesitarlo)
            self._poner_estado_baremo("Baremo sin confirmar", False)
            for w in (self.s_valor, self.s_tope, self.s_min):
                w.setEnabled(True)
                w.setToolTip("")
            return
        b = self.baremo
        self._poner_estado_baremo(bm.texto_estado(b), b.confirmado)
        # Con el baremo confirmado (o con varios apartados) las cifras de formación se cambian en el baremo
        r = valorar.regla_formacion(b)
        fijo = b.estado == bm.CONFIRMADO or r is None or len(list(b.recorrer())) > 1
        tip = ("Fijado por el baremo. Se cambia en la pantalla del baremo (Ctrl+B)." if r is not None
               else "Este baremo no tiene apartado de formación.")
        for w in (self.s_valor, self.s_tope, self.s_min):
            w.setEnabled(not fijo)
            w.setToolTip(tip if fijo else "")

    def _poner_estado_baremo(self, texto, confirmado):
        self.b_estado_baremo.setText(texto)
        self.b_estado_baremo.setProperty("confirmado", "true" if confirmado else "false")
        self.b_estado_baremo.style().unpolish(self.b_estado_baremo)
        self.b_estado_baremo.style().polish(self.b_estado_baremo)

    def _aplicar_baremo_a_ventana(self):
        """Lleva a los parámetros de la ventana las cifras de formación del baremo (valor, máximo, mínimo)."""
        b = self._baremo
        r = valorar.regla_formacion(b)
        if r is not None:
            ap = next(a for x in b.apartados for a in x.recorrer() if r in a.reglas)
            self.cfg.valor_hora = float(r.valor or 0)
            tope = ap.tope if ap.tope is not None else (b.total if len(list(b.recorrer())) == 1 else None)
            self.cfg.tope = float(tope or 0)
            self.cfg.horas_minimas = float(bm.dec(r.condiciones.get("horas_minimas")) or 0)
            self.cfg.claves_plaza = r.condiciones.get("claves_plaza", self.cfg.claves_plaza) or ""
            self.cfg.claves_excluir = r.condiciones.get("claves_excluir", self.cfg.claves_excluir) or ""
        if b.proceso and not self.cfg.convocatoria:
            self.cfg.convocatoria = b.proceso
        self._bloq_params(True)
        self.e_conv.setText(self.cfg.convocatoria); self.s_valor.setValue(self.cfg.valor_hora)
        self.s_tope.setValue(self.cfg.tope); self.s_min.setValue(self.cfg.horas_minimas)
        self._bloq_params(False)
        self._guardar_cfg()
        self._pintar_resumen_param()
        self._pintar_estado_baremo()

    def abrir_baremo(self, cargar_bases=False):
        """Pantalla del baremo. Al aceptar, el baremo revisado sustituye al de la ventana."""
        d = gui_baremo.DialogoBaremo(self.baremo, self._bases, self.aspirantes,
                                     exigir_bases=EXIGIR_BASES and "convertido_desde" not in self._extra_proyecto,
                                     parent=self)
        if cargar_bases:
            from PySide6.QtCore import QTimer as _T
            _T.singleShot(0, lambda: d.cargar_bases())
        if d.exec() != QDialog.Accepted:
            # Las bases cargadas se conservan aunque se cancele la revisión del baremo
            if d.bases is not None and d.bases is not self._bases:
                self._bases = d.bases
                self._pintar_estado_baremo()
                self._programar_guardado()
            return False
        self.aplicar_baremo(d.b, d.bases)
        if d.cambios:
            self.statusBar().showMessage(f"Baremo cambiado: cambia la puntuación de {len(d.cambios)} aspirante(s).", 8000)
        return True

    def aplicar_baremo(self, baremo, bases=None):
        anterior = self._baremo.to_dict() if self._baremo is not None else None
        self._baremo = baremo
        if bases is not None:
            self._bases = bases
        self._aplicar_baremo_a_ventana()
        self._refrescar_puntos()
        self._pintar_lista(mantener=True)
        self._programar_guardado()
        cambia_lectura = anterior is None or any(anterior.get(k) != baremo.to_dict().get(k)
                                                 for k in ("materias", "equivalencias"))
        if cambia_lectura and any(a.cursos for a in self.aspirantes):
            self.statusBar().showMessage("El baremo ha cambiado: pulsa «Reaplicar criterios» para actualizar las "
                                         "propuestas de los cursos ya leídos.", 8000)

    def _totales(self, cursos):
        return valorar.totales_formacion(cursos, self.baremo)

    def _puntos(self, c):
        return valorar.puntos_cursos([c], self.baremo)[c.id]

    # ---------------- proyecto
    def _datos_proyecto(self):
        extra = dict(self._extra_proyecto)
        if self._bases is not None:
            extra["bases"] = self._bases.to_dict()
        return proyecto.datos(APP_VERSION, asdict(self.cfg), self.baremo, self.aspirantes, extra)

    def _cargar_datos(self, d):
        d = proyecto.normalizar(d)  # formato 1 (2.1.0) a 2; un formato posterior lanza ProyectoPosterior
        self._baremo = bm.Baremo.from_dict(d["baremo"])
        self._extra_proyecto = {k: d[k] for k in ("convertido_desde",) if k in d}
        self._bases = doc_bases.DocumentoBases.from_dict(d["bases"]) if d.get("bases") else None
        for k, v in d.get("config", {}).items():
            if hasattr(self.cfg, k):
                setattr(self.cfg, k, v)
        self.aspirantes = [Aspirante.from_dict(x) for x in d.get("aspirantes", [])]
        self._bloq_params(True)
        self.e_conv.setText(self.cfg.convocatoria); self.s_valor.setValue(self.cfg.valor_hora)
        self.s_tope.setValue(self.cfg.tope); self.s_min.setValue(self.cfg.horas_minimas)
        self.c_sep.setCurrentIndex(max(0, self.c_sep.findData(self.cfg.separacion)))
        self.ch_ocr.setChecked(bool(self.cfg.forzar_ocr))
        self._bloq_params(False)
        self._pintar_carpeta()
        self._pintar_resumen_param()
        self._pintar_estado_baremo()
        self._pintar_lista()
        if self.aspirantes:
            self.lista.setCurrentRow(0)
        else:
            self._sel_aspirante(-1)

    def _bloq_params(self, v):
        for w in (self.e_conv, self.s_valor, self.s_tope, self.s_min, self.c_sep, self.ch_ocr):
            w.blockSignals(v)

    def _programar_guardado(self):
        self._autosave_timer.start(1500)

    def _poner_titulo(self):
        self.setWindowTitle(f"{APP_NOMBRE} · {os.path.basename(self.ruta_proyecto)}" if self.ruta_proyecto else APP_NOMBRE)

    @staticmethod
    def _escribir_json(ruta, datos, indent=None):
        """Escritura atómica: un cierre inesperado nunca deja el archivo a medias."""
        tmp = ruta + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=indent)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, ruta)

    def _autoguardar(self):
        if self._diagnostico:
            return
        datos = self._datos_proyecto()
        try:
            # El autoguardado recuerda además a qué proyecto pertenece (para recuperarlo enlazado)
            self._escribir_json(os.path.join(ruta_datos(), "autoguardado.json"),
                                dict(datos, ruta_proyecto=self.ruta_proyecto))
        except Exception:
            traceback.print_exc()
        if self.ruta_proyecto:
            try:
                self._escribir_json(self.ruta_proyecto, datos, indent=1)
            except Exception as e:
                traceback.print_exc()
                if not getattr(self, "_aviso_guardado", False):
                    self._aviso_guardado = True
                    avisar(self, f"No se pudo guardar el proyecto en\n{self.ruta_proyecto}",
                           f"{e}\n\nEl trabajo sigue guardándose automáticamente en la app.")

    def _confirmar_descartar(self) -> bool:
        """Antes de sustituir el trabajo actual: ofrece guardarlo si no está guardado en un proyecto."""
        if not self.aspirantes or self.ruta_proyecto:
            if self.ruta_proyecto:
                self._autoguardar()
            return True
        mb = _caja(self, QMessageBox.Question,
                   f"El trabajo actual ({len(self.aspirantes)} aspirante/s) no está guardado como proyecto.",
                   "¿Quieres guardarlo antes de continuar?")
        b_g = mb.addButton("Guardar…", QMessageBox.AcceptRole)
        b_d = mb.addButton("No guardar", QMessageBox.DestructiveRole)
        mb.addButton("Cancelar", QMessageBox.RejectRole)
        mb.exec()
        if mb.clickedButton() is b_g:
            self.guardar_proyecto()
            return bool(self.ruta_proyecto)
        return mb.clickedButton() is b_d

    def _recuperar(self):
        p = os.path.join(ruta_datos(), "autoguardado.json")
        anterior = os.path.join(ruta_datos(), "autoguardado.anterior.json")
        # Copia de seguridad del trabajo de la sesión anterior, antes de que nada lo sobrescriba
        try:
            if os.path.exists(p):
                with open(p, encoding="utf-8") as f:
                    json.load(f)  # sólo se copia si el autoguardado es válido
                shutil.copy2(p, anterior)
        except Exception:
            traceback.print_exc()
        if getattr(self, "_proyecto_abierto_externo", False):
            return
        d = None
        for ruta in (p, anterior):
            if os.path.exists(ruta):
                try:
                    with open(ruta, encoding="utf-8") as f:
                        d = json.load(f)
                    break
                except Exception:
                    traceback.print_exc()
        if not d or not d.get("aspirantes"):
            return
        try:
            d = proyecto.normalizar(d)
        except Exception:  # p. ej. autoguardado de una versión posterior: se aparta sin tocarlo
            traceback.print_exc()
            try:
                shutil.copy2(p, os.path.join(ruta_datos(), "autoguardado (no recuperado).json"))
            except Exception:
                pass
            return
        ruta_proy = d.get("ruta_proyecto") or ""
        texto = f"Hay un trabajo anterior con {len(d['aspirantes'])} aspirante(s)"
        texto += f" (proyecto «{os.path.basename(ruta_proy)}»)." if ruta_proy else "."
        if preguntar(self, texto, "¿Quieres continuarlo?"):
            self._cargar_datos(d)
            # Se recupera enlazado a su proyecto: lo que se haga a partir de ahora se guarda también allí
            if ruta_proy and os.path.isdir(os.path.dirname(ruta_proy)):
                self.ruta_proyecto = ruta_proy
                self._poner_titulo()

    def nuevo_proyecto(self):
        if not self._confirmar_descartar():
            return
        self.aspirantes, self.actual, self.ruta_proyecto = [], None, ""
        self._baremo, self._extra_proyecto, self._bases = None, {}, None
        self._pintar_estado_baremo()
        self._poner_titulo()
        self._pintar_lista()
        self._sel_aspirante(-1)
        self._pintar_tabla()
        self._autoguardar()

    def guardar_proyecto(self):
        if not self.ruta_proyecto:
            r, _ = QFileDialog.getSaveFileName(self, "Guardar proyecto", os.path.join(
                self.cfg.carpeta_salida or os.path.expanduser("~/Documents"), "Valoración cursos.vcursos"),
                "Proyecto de valoración (*.vcursos)")
            if not r:
                return
            if not r.endswith(".vcursos"):
                r += ".vcursos"
            self.ruta_proyecto = r
        self._aviso_guardado = False
        self._autoguardar()
        self._poner_titulo()
        self.statusBar().showMessage("Proyecto guardado: " + self.ruta_proyecto, 5000)

    def abrir_proyecto(self):
        if not self._confirmar_descartar():
            return
        r, _ = QFileDialog.getOpenFileName(self, "Abrir proyecto", self.cfg.carpeta_salida or os.path.expanduser("~/Documents"),
                                           "Proyecto de valoración (*.vcursos)")
        if r:
            self._abrir_proyecto_ruta(r)

    def abrir_externo(self, rutas):
        """Archivos abiertos desde Finder o el Explorador (doble clic, "Abrir con") o soltados sobre el icono."""
        rutas = [r for r in rutas if r and os.path.exists(r)]
        proyectos = [r for r in rutas if r.lower().endswith(".vcursos")]
        resto = [r for r in rutas if not r.lower().endswith(".vcursos")]
        if proyectos:
            self._proyecto_abierto_externo = True
            if self.trabajador and self.trabajador.isRunning():
                informar(self, "Espera a que termine la lectura en curso y vuelve a abrir el proyecto.")
                return
            mismo = os.path.abspath(proyectos[-1]) == os.path.abspath(self.ruta_proyecto or "")
            if not mismo and self._confirmar_descartar():
                self._abrir_proyecto_ruta(proyectos[-1])
        if resto:
            if self.trabajador and self.trabajador.isRunning():
                informar(self, "Espera a que termine la lectura en curso y vuelve a soltar los archivos.")
                return
            self.raise_(); self.activateWindow()
            self.anadir_rutas(resto)

    def _abrir_proyecto_ruta(self, r):
        try:
            d, copia = proyecto.leer(r)
        except proyecto.ProyectoPosterior as e:
            avisar(self, "No se ha abierto el proyecto.", str(e))
            return
        except Exception as e:
            avisar(self, "No se pudo abrir el proyecto.", str(e))
            return
        self.ruta_proyecto = r
        self._cargar_datos(d)
        self._poner_titulo()
        if copia:
            informar(self, "Este proyecto era de la versión 2.1.0 y se ha convertido al formato nuevo.",
                     f"Antes de convertirlo se ha guardado una copia intacta del original:\n{copia}\n\n"
                     "Los cursos, las decisiones, las horas y los puntos no cambian.")

    def closeEvent(self, e):
        if self.trabajador and self.trabajador.isRunning():
            if self._cerrar_tras_lectura or preguntar(
                    self, "Hay una lectura de certificados en curso.",
                    "¿Cancelarla y cerrar? Se conservan los archivos ya leídos completos."):
                self._cerrar_tras_lectura = True
                self.cancelar_lectura()  # al terminar la página en curso, la ventana se cierra sola
            e.ignore()
            return
        self._autoguardar()
        e.accept()


class AplicacionMac(QApplication):
    """Recoge los archivos que macOS entrega a la app (doble clic en Finder, icono del Dock)."""

    def __init__(self, argv):
        super().__init__(argv)
        self.ventana = None
        self._cola = []
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._entregar)

    def event(self, e):
        from PySide6.QtCore import QEvent
        if e.type() == QEvent.FileOpen:
            ruta = e.file() or e.url().toLocalFile()
            if ruta:
                self._cola.append(ruta)
                self._timer.start(300)  # macOS envía un evento por archivo: se agrupan
            return True
        return super().event(e)

    def _entregar(self):
        if self.ventana is None:
            self._timer.start(300)
            return
        rutas, self._cola = self._cola, []
        self.ventana.abrir_externo(rutas)


def _ruta_recurso(nombre):
    """Recursos junto al ejecutable (app compilada) o en la carpeta del proyecto."""
    bases = [getattr(sys, "_MEIPASS", ""), os.path.join(os.path.dirname(sys.executable), "..", "Resources"),
             os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
    for b in bases:
        r = os.path.join(b, nombre)
        if b and os.path.exists(r):
            return r
    return ""


def _instalar_traduccion(app):
    try:
        from PySide6.QtCore import QTranslator, QLibraryInfo, QLocale
        QLocale.setDefault(QLocale(QLocale.Spanish, QLocale.Spain))
        tr = QTranslator(app)
        if tr.load(QLocale(QLocale.Spanish, QLocale.Spain), "qtbase", "_",
                   QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
            app.installTranslator(tr)
            app._traductor = tr
    except Exception:
        pass


def main():
    app = AplicacionMac(sys.argv)
    app.setApplicationName(APP_NOMBRE)
    app.setApplicationVersion(APP_VERSION)
    ico = _ruta_recurso("icono.icns" if sys.platform == "darwin" else "icono.png")
    if ico:
        app.setWindowIcon(QIcon(ico))
    aplicar_tema(app)
    w = Ventana(diagnostico=bool(os.environ.get("VC_MEDIR_ARRANQUE")))
    app.ventana = w
    w.show()
    # Después de mostrar la ventana: traducción de los diálogos estándar (antes del primer diálogo)
    QTimer.singleShot(0, lambda: _instalar_traduccion(app))
    if os.environ.get("VC_MEDIR_ARRANQUE"):  # diagnóstico de rendimiento (no afecta al uso normal)
        def _marca():
            if os.environ.get("VC_MEDIR_ARRANQUE") == "2":
                pesados = [m for m in ("openpyxl", "pypdfium2", "PIL", "ocrmac", "objc", "winrt", "asyncio")
                           if m in sys.modules]
                print("MODULOS_CARGADOS", len(sys.modules), pesados, flush=True)
            print("VENTANA_LISTA", flush=True)
            archivo = os.environ.get("VC_MEDIR_ARCHIVO")  # app compilada sin consola
            if archivo:
                with open(archivo, "w", encoding="utf-8") as f:
                    f.write("VENTANA_LISTA\n")
            app.quit()
        QTimer.singleShot(0, _marca)
    # Archivos pasados por línea de órdenes (p. ej. "open -a", "Abrir con" en Windows)
    extra = [a for a in sys.argv[1:] if not a.startswith("-") and os.path.exists(a)]
    if extra:
        app._cola.extend(extra)
        app._timer.start(300)
    return app.exec()


def aplicar_tema(app):
    """Tema claro fijo: la interfaz se ve igual con el sistema en modo claro u oscuro."""
    try:  # Qt >= 6.8: ignorar el modo oscuro del sistema
        app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    except Exception:
        pass
    from PySide6.QtGui import QPalette
    pal = QPalette()
    for rol, col in [(QPalette.Window, "#f5f5f3"), (QPalette.WindowText, TEXTO), (QPalette.Base, "#FFFFFF"),
                     (QPalette.AlternateBase, "#fafaf8"), (QPalette.Text, TEXTO), (QPalette.Button, "#FFFFFF"),
                     (QPalette.ButtonText, TEXTO), (QPalette.Highlight, "#d9e3f5"),
                     (QPalette.HighlightedText, TEXTO), (QPalette.ToolTipBase, "#FFFFE8"),
                     (QPalette.ToolTipText, TEXTO), (QPalette.PlaceholderText, "#8e8e93")]:
        pal.setColor(rol, QColor(col))
    app.setPalette(pal)
    app.setStyleSheet(ESTILO)
