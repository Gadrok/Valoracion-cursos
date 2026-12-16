# -*- coding: utf-8 -*-
"""Interfaz gráfica: valoración de cursos aspirante por aspirante."""
from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict

lazy import html
lazy import shutil
lazy import time
lazy import traceback

from PySide6.QtCore import Qt, QThread, Signal, QUrl, QSettings, QTimer, QSize
from PySide6.QtGui import QAction, QColor, QDesktopServices, QKeySequence, QBrush, QFont, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
    QFileDialog, QFormLayout, QFrame, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QPlainTextEdit, QProgressDialog, QPushButton,
    QSpinBox, QSplitter, QStyledItemDelegate, QTableWidget, QTableWidgetItem, QToolBar, QVBoxLayout, QWidget,
    QTabWidget, QSizePolicy,
)

from . import motor
lazy from . import excel  # openpyxl (≈110 ms) sólo se carga al exportar el primer Excel
from .motor import VALORABLE, NO_VALORABLE, DUDOSO, ESTADOS, Aspirante, Config, Curso

APP_NOMBRE = "Valoración de Cursos"
APP_VERSION = "2.0.2"
AUTOR = "Fernando Jesús Hernández Ruiz"
AUTOR_CARGO = "Técnico de Administración General"
AUTOR_ENTIDAD = "Ayuntamiento de Benalmádena"
COLORES = {VALORABLE: "#DFF2E1", NO_VALORABLE: "#F8DADD", DUDOSO: "#FFF1C7"}
COLORES_TXT = {VALORABLE: "#1E6B34", NO_VALORABLE: "#9B1C2C", DUDOSO: "#8A6100"}

COL = ["Nº", "Decisión", "Propuesta", "Denominación", "Entidad", "Horas", "ECTS", "H. comp.",
       "Puntos", "Materia", "Motivo / avisos", "Archivo", "Pág."]
C_N, C_DEC, C_PROP, C_DEN, C_ENT, C_H, C_ECTS, C_HC, C_PTS, C_MAT, C_MOT, C_ARCH, C_PAG = range(13)
EDITABLES = {C_DEN, C_ENT, C_H, C_ECTS, C_DEC}

ESTILO = """
* { color: #1D2430; }
QMainWindow, QWidget#central, QDialog, QMessageBox { background: #FFFFFF; }
QWidget { font-size: 13px; }
QToolBar { background: #F3F5F8; border: none; border-bottom: 1px solid #DDE1E6; spacing: 6px; padding: 4px; }
QToolBar QToolButton { color: #1D2430; padding: 4px 10px; border-radius: 5px; }
QToolBar QToolButton:hover { background: #E4E9F0; }
QGroupBox { background: #FFFFFF; border: 1px solid #D0D4DA; border-radius: 8px; margin-top: 12px; padding: 10px 8px 8px 8px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; color: #44505F; font-weight: 600; }
QLabel { background: transparent; }
QLineEdit, QPlainTextEdit {
    background: #FFFFFF; color: #1D2430; border: 1px solid #C3C8CF; border-radius: 5px; padding: 3px 6px;
    selection-background-color: #2B4C85; selection-color: #FFFFFF; }
QLineEdit:focus, QPlainTextEdit:focus { border: 1px solid #2B4C85; }
QLineEdit:disabled, QPlainTextEdit:disabled { background: #F3F5F8; color: #8A94A3; }
QComboBox QAbstractItemView { background: #FFFFFF; color: #1D2430; selection-background-color: #2B4C85; selection-color: #FFFFFF; }
QPushButton { color: #1D2430; padding: 5px 12px; border-radius: 6px; border: 1px solid #C3C8CF; background: #FAFBFC; }
QPushButton:hover { background: #EEF2F7; }
QPushButton:disabled { color: #9AA3AF; }
QPushButton#primario { background: #1F3864; color: #FFFFFF; border: none; font-weight: 600; }
QPushButton#primario:hover { background: #2B4C85; }
QPushButton#credito { background: transparent; border: none; color: #44505F; font-size: 12px; padding: 4px 8px; }
QPushButton#credito:hover { color: #1F3864; text-decoration: underline; background: transparent; }
QPushButton#val { background: #DFF2E1; color: #1E6B34; border: 1px solid #A9D8B2; }
QPushButton#dud { background: #FFF1C7; color: #8A6100; border: 1px solid #EBD38A; }
QPushButton#nov { background: #F8DADD; color: #9B1C2C; border: 1px solid #E7A9B1; }
QFrame#drop { border: 2px dashed #9AA6B6; border-radius: 10px; background: #F6F8FB; }
QFrame#drop[activo="true"] { border-color: #1F3864; background: #E8EEF8; }
QLabel#totales { font-size: 14px; padding: 6px 10px; background: #F1F4F8; border-radius: 6px; }
QListWidget { background: #FFFFFF; border: 1px solid #D0D4DA; border-radius: 6px; }
QListWidget::item { padding: 4px; }
QListWidget::item:selected { background: #2B4C85; color: #FFFFFF; }
QTableWidget { background: #FFFFFF; color: #1D2430; gridline-color: #E3E6EA; border: 1px solid #D0D4DA;
    selection-background-color: #2B4C85; selection-color: #FFFFFF; }
QHeaderView::section { background: #F1F4F8; color: #1D2430; border: none; border-right: 1px solid #DDE1E6;
    border-bottom: 1px solid #DDE1E6; padding: 4px; font-weight: 600; }
QTabWidget::pane { border: 1px solid #D0D4DA; border-radius: 6px; background: #FFFFFF; }
QTabBar::tab { background: #F1F4F8; color: #1D2430; padding: 5px 12px; border: 1px solid #D0D4DA; border-bottom: none;
    border-top-left-radius: 5px; border-top-right-radius: 5px; }
QTabBar::tab:selected { background: #FFFFFF; font-weight: 600; }
QStatusBar { background: #F3F5F8; color: #44505F; }
QProgressDialog, QProgressBar { color: #1D2430; }
QSplitter::handle { background: #E9ECF0; }
"""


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


# ----------------------------------------------------------------------------
class Trabajador(QThread):
    progreso = Signal(int, str)
    terminado = Signal(list, list)

    def __init__(self, rutas, cfg, aspirante):
        super().__init__()
        self.rutas, self.cfg, self.aspirante = rutas, cfg, aspirante
        self.cancelar = False

    def run(self):
        cursos, errores = [], []
        for i, r in enumerate(self.rutas):
            if self.cancelar:
                break
            self.progreso.emit(i, os.path.basename(r))
            try:
                nuevos = motor.analizar_archivo(r, self.cfg, self.aspirante, lambda: self.cancelar)
                motor.generar_extractos(nuevos, carpeta_extractos())
                cursos.extend(nuevos)
            except Exception as e:
                errores.append(f"{os.path.basename(r)}: {e}")
                traceback.print_exc()
        self.progreso.emit(len(self.rutas), "")
        self.terminado.emit(cursos, errores)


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
        self.setMinimumHeight(64)
        lay = QVBoxLayout(self)
        lb = QLabel("Arrastra aquí los certificados del aspirante (PDF digitales o escaneados, JPG, PNG, HEIC)\n"
                    "o haz clic para seleccionarlos. También puedes arrastrar carpetas.")
        lb.setAlignment(Qt.AlignCenter)
        lb.setStyleSheet("color:#5B6675;")
        lay.addWidget(lb)
        self.setCursor(Qt.PointingHandCursor)

    def mousePressEvent(self, e):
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


# ----------------------------------------------------------------------------
class Ventana(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NOMBRE)
        self.resize(1440, 900)
        self.settings = QSettings("RRHH", "ValoracionCursos")
        self.cfg = Config()
        self._cargar_cfg()
        self.aspirantes: list[Aspirante] = []
        self.actual: Aspirante | None = None
        self.ruta_proyecto = ""
        self._bloqueo = False
        self.trabajador = None
        self._construir()
        self._autosave_timer = QTimer(self)
        self._autosave_timer.setSingleShot(True)
        self._autosave_timer.timeout.connect(self._autoguardar)
        self._timer_nombre = QTimer(self)
        self._timer_nombre.setSingleShot(True)
        self._timer_nombre.timeout.connect(self._reverificar_nombre)
        # Tareas de preparación aplazadas: la ventana se pinta primero
        QTimer.singleShot(150, self._recuperar)
        QTimer.singleShot(4000, limpiar_extractos)

    # ---------------- construcción
    def _construir(self):
        tb = QToolBar("Proyecto")
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.addToolBar(tb)
        for txt, fn, sc in [("Nuevo proyecto", self.nuevo_proyecto, QKeySequence.New),
                            ("Abrir proyecto…", self.abrir_proyecto, QKeySequence.Open),
                            ("Guardar proyecto", self.guardar_proyecto, QKeySequence.Save),
                            (None, None, None),
                            ("Carpeta de salida…", self.elegir_carpeta, None),
                            ("Exportar resumen final (Excel)", self.exportar_resumen, None)]:
            if txt is None:
                tb.addSeparator()
                continue
            a = QAction(txt, self)
            if sc:
                a.setShortcut(sc)
            a.triggered.connect(fn)
            tb.addAction(a)
        # Crédito de autoría (a la derecha de la barra)
        esp = QWidget(); esp.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        tb.addWidget(esp)
        b_cred = QPushButton(f"Creado por {AUTOR} · {AUTOR_CARGO} · {AUTOR_ENTIDAD}")
        b_cred.setObjectName("credito")
        b_cred.setCursor(Qt.PointingHandCursor)
        b_cred.setToolTip("Acerca de esta aplicación")
        b_cred.clicked.connect(self.acerca_de)
        tb.addWidget(b_cred)
        # Menú de la aplicación en macOS: "Acerca de Valoración Cursos"
        a_acerca = QAction("Acerca de Valoración Cursos", self)
        a_acerca.setMenuRole(QAction.AboutRole)
        a_acerca.triggered.connect(lambda: QTimer.singleShot(0, self.acerca_de))
        self.menuBar().addMenu("Ayuda").addAction(a_acerca)

        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)
        raiz = QVBoxLayout(central)
        raiz.setContentsMargins(12, 8, 12, 8)

        # Parámetros
        gp = QGroupBox("Parámetros del proceso selectivo")
        g = QGridLayout(gp)
        self.e_conv = QLineEdit(self.cfg.convocatoria)
        self.e_conv.setPlaceholderText("Convocatoria / plaza")
        self.s_valor = QDoubleSpinBox(); self.s_valor.setDecimals(4); self.s_valor.setRange(0, 100)
        self.s_valor.setSingleStep(0.001); self.s_valor.setValue(self.cfg.valor_hora)
        for _w in (self.s_valor,): _w.setMinimumWidth(110)
        self.s_tope = QDoubleSpinBox(); self.s_tope.setDecimals(2); self.s_tope.setRange(0, 1000)
        self.s_tope.setValue(self.cfg.tope); self.s_tope.setSpecialValueText("Sin límite"); self.s_tope.setMinimumWidth(120)
        self.s_min = QDoubleSpinBox(); self.s_min.setDecimals(1); self.s_min.setRange(0, 1000)
        self.s_min.setValue(self.cfg.horas_minimas); self.s_min.setSpecialValueText("Sin mínimo"); self.s_min.setMinimumWidth(120)
        self.c_sep = QComboBox()
        self.c_sep.addItem("Automática (detecta varios certificados en un PDF)", "auto")
        self.c_sep.addItem("Un curso por archivo", "archivo")
        self.c_sep.addItem("Un curso por página", "pagina")
        self.c_sep.setCurrentIndex(max(0, self.c_sep.findData(self.cfg.separacion)))
        self.ch_ocr = QCheckBox("Forzar OCR en todas las páginas")
        self.ch_ocr.setChecked(self.cfg.forzar_ocr)
        self.ch_ocr.setToolTip("Útil para lotes de escaneos con capa de texto defectuosa. Más lento.")
        b_claves = QPushButton("Funciones de la plaza…")
        b_claves.clicked.connect(self.editar_claves)
        g.addWidget(QLabel("Convocatoria"), 0, 0); g.addWidget(self.e_conv, 0, 1, 1, 3)
        g.addWidget(QLabel("Puntos por hora"), 0, 4); g.addWidget(self.s_valor, 0, 5)
        g.addWidget(QLabel("Puntuación máxima"), 0, 6); g.addWidget(self.s_tope, 0, 7)
        g.addWidget(QLabel("Separación de PDF"), 1, 0); g.addWidget(self.c_sep, 1, 1)
        g.addWidget(self.ch_ocr, 1, 2)
        g.addWidget(b_claves, 1, 3)
        g.addWidget(QLabel("Horas mínimas por curso"), 1, 4); g.addWidget(self.s_min, 1, 5)
        self.lb_carpeta = QLabel()
        self.lb_carpeta.setStyleSheet("color:#5B6675;")
        g.addWidget(self.lb_carpeta, 1, 6, 1, 2)
        g.setColumnStretch(1, 2)
        raiz.addWidget(gp)
        for w in (self.s_valor, self.s_tope, self.s_min):
            w.valueChanged.connect(self._param_cambiado)
        self.e_conv.textChanged.connect(self._param_cambiado)
        self.c_sep.currentIndexChanged.connect(self._param_cambiado)
        self.ch_ocr.toggled.connect(self._param_cambiado)
        self._pintar_carpeta()

        split = QSplitter(Qt.Horizontal)
        raiz.addWidget(split, 1)

        # Panel aspirantes
        izq = QWidget(); li = QVBoxLayout(izq); li.setContentsMargins(0, 0, 6, 0)
        li.addWidget(QLabel("<b>Aspirantes</b>"))
        self.lista = QListWidget()
        self.lista.currentRowChanged.connect(self._sel_aspirante)
        li.addWidget(self.lista, 1)
        hb = QHBoxLayout()
        b = QPushButton("+ Nuevo aspirante"); b.setObjectName("primario"); b.clicked.connect(self.nuevo_aspirante)
        hb.addWidget(b)
        b = QPushButton("Eliminar"); b.clicked.connect(self.eliminar_aspirante); hb.addWidget(b)
        li.addLayout(hb)
        self.lb_global = QLabel(); self.lb_global.setWordWrap(True); self.lb_global.setStyleSheet("color:#44505F;")
        li.addWidget(self.lb_global)
        split.addWidget(izq)

        # Panel aspirante actual
        der = QWidget(); ld = QVBoxLayout(der); ld.setContentsMargins(6, 0, 0, 0)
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
        for txt, fn in [("Añadir archivos…", self.anadir_archivos), ("Añadir carpeta…", self.anadir_carpeta),
                        ("Curso manual", self.curso_manual), ("Eliminar curso", self.eliminar_cursos),
                        ("Reaplicar criterios", self.reaplicar), ("Abrir documento", self.abrir_documento),
                        ("Original completo", self.abrir_original)]:
            b = QPushButton(txt); b.clicked.connect(fn); hb.addWidget(b)
        hb.addStretch(1)
        hb.addWidget(QLabel("Marcar selección:"))
        for txt, est, obj in [("Valorable", VALORABLE, "val"), ("Dudoso", DUDOSO, "dud"), ("No valorable", NO_VALORABLE, "nov")]:
            b = QPushButton(txt); b.setObjectName(obj); b.clicked.connect(lambda _=False, e=est: self.marcar(e))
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
        self.tabla.setAlternatingRowColors(False)
        self.tabla.setItemDelegateForColumn(C_DEC, DelegadoDecision(self.tabla))
        h = self.tabla.horizontalHeader()
        anchos = {C_N: 34, C_DEC: 112, C_PROP: 116, C_DEN: 310, C_ENT: 210, C_H: 54, C_ECTS: 48, C_HC: 62,
                  C_PTS: 62, C_MAT: 200, C_MOT: 420, C_ARCH: 170, C_PAG: 44}
        for c, w in anchos.items():
            self.tabla.setColumnWidth(c, w)
        h.setStretchLastSection(False)
        self.tabla.itemChanged.connect(self._celda_cambiada)
        self.tabla.itemSelectionChanged.connect(self._sel_curso)
        self.tabla.doubleClicked.connect(self._doble_clic)
        vs.addWidget(self.tabla)

        det = QTabWidget()
        w1 = QWidget(); l1 = QVBoxLayout(w1)
        self.lb_det = QLabel(); self.lb_det.setWordWrap(True); self.lb_det.setTextFormat(Qt.RichText)
        self.lb_det.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.lb_det.setTextInteractionFlags(Qt.TextSelectableByMouse)
        from PySide6.QtWidgets import QScrollArea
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
        vs.setSizes([620, 190])
        ld.addWidget(vs, 1)

        pie = QHBoxLayout()
        self.lb_tot = QLabel(); self.lb_tot.setObjectName("totales")
        pie.addWidget(self.lb_tot, 1)
        b = QPushButton("Guardar y exportar Excel del aspirante"); b.setObjectName("primario")
        b.clicked.connect(self.exportar_aspirante)
        pie.addWidget(b)
        b = QPushButton("Exportar resumen final"); b.clicked.connect(self.exportar_resumen)
        pie.addWidget(b)
        ld.addLayout(pie)
        split.addWidget(der)
        split.setSizes([260, 1180])
        self.statusBar().showMessage("Crea un aspirante y arrastra sus certificados.")
        self._activar_panel(False)

    def acerca_de(self):
        mb = QMessageBox(self)
        mb.setWindowTitle("Acerca de " + APP_NOMBRE)
        ico = QApplication.windowIcon()
        if not ico.isNull():
            mb.setIconPixmap(ico.pixmap(72, 72))
        mb.setTextFormat(Qt.RichText)
        mb.setText(f"<b style='font-size:15px'>{APP_NOMBRE}</b><br>"
                   f"<span style='color:#5B6675'>Versión {APP_VERSION}</span>")
        mb.setInformativeText(
            f"Valoración de la formación (cursos) en la fase de concurso de los procesos selectivos.<br><br>"
            f"Creado por <b>{AUTOR}</b><br>{AUTOR_CARGO}<br>{AUTOR_ENTIDAD}")
        mb.setStandardButtons(QMessageBox.Ok)
        mb.setStyleSheet("QLabel { min-width: 360px; }")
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
        self._programar_guardado()

    def editar_claves(self):
        d = DialogoClaves(self.cfg, self)
        if d.exec():
            self.cfg.claves_plaza = d.inc.toPlainText().strip()
            self.cfg.claves_excluir = d.exc.toPlainText().strip()
            self._guardar_cfg()
            if self.aspirantes and QMessageBox.question(
                    self, APP_NOMBRE, "¿Reaplicar los criterios a todos los aspirantes ya cargados?\n"
                                      "Se conservan las decisiones que hayas corregido a mano.") == QMessageBox.Yes:
                for a in self.aspirantes:
                    a.cursos = [motor.reanalizar(c, self.cfg, a.nombre.strip()) for c in a.cursos]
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
        if QMessageBox.question(self, APP_NOMBRE, f"¿Eliminar a «{a.nombre}» y sus {len(a.cursos)} cursos?") != QMessageBox.Yes:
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
        cambios = [i for i, c in enumerate(self.actual.cursos)
                   if motor.verificar_nombre(c, self.actual.nombre.strip(), self.cfg)]
        if cambios:
            self._bloqueo = True
            for i in cambios:
                self._pintar_fila(i, self.actual.cursos[i])
            self._bloqueo = False
            self._sel_curso()

    def _activar_panel(self, v):
        for w in (self.e_nombre, self.e_dni, self.tabla):
            w.setEnabled(v)
        if not v:
            self.e_nombre.clear(); self.e_dni.clear()
            self.lb_tot.setText("Sin aspirante seleccionado")

    def _texto_item(self, n, a):
        t = motor.totales(a.cursos, self.cfg)
        txt = f"{n}. {a.nombre.strip() or '(sin nombre)'}\n    {fmt(t['final'], 4)} pts · {t['n']} cursos"
        if t["dudosos"]:
            txt += f" · {t['dudosos']} dudosos"
        return txt, t

    def _actualizar_item_lista(self):
        if not self.actual or self.actual not in self.aspirantes:
            return
        i = self.aspirantes.index(self.actual)
        it = self.lista.item(i)
        if it is None:
            return
        txt, t = self._texto_item(i + 1, self.actual)
        it.setText(txt)
        it.setForeground(QBrush(QColor(COLORES_TXT[DUDOSO] if t["dudosos"] else "#1D2430")))
        self._pintar_global()

    def _pintar_global(self):
        tot_d = sum(motor.totales(a.cursos, self.cfg)["dudosos"] for a in self.aspirantes)
        self.lb_global.setText(f"{len(self.aspirantes)} aspirantes · {tot_d} cursos dudosos pendientes")

    def _pintar_lista(self, mantener=False):
        fila = self.lista.currentRow()
        if mantener and self.actual in self.aspirantes and self.lista.count() == len(self.aspirantes):
            # Actualización en el sitio: no altera la selección ni los campos que se están editando
            for n, a in enumerate(self.aspirantes, 1):
                txt, t = self._texto_item(n, a)
                it = self.lista.item(n - 1)
                it.setText(txt)
                it.setForeground(QBrush(QColor(COLORES_TXT[DUDOSO] if t["dudosos"] else "#1D2430")))
            self._pintar_global()
            return
        self.lista.blockSignals(True)
        self.lista.clear()
        for n, a in enumerate(self.aspirantes, 1):
            txt, t = self._texto_item(n, a)
            it = QListWidgetItem(txt)
            it.setForeground(QBrush(QColor(COLORES_TXT[DUDOSO] if t["dudosos"] else "#1D2430")))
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
            "Certificados (*.pdf *.PDF *.jpg *.jpeg *.png *.tif *.tiff *.heic *.HEIC *.JPG *.PNG);;Todos (*)")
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
        if not self._requiere_aspirante():
            return
        archivos = []
        for r in rutas:
            if os.path.isdir(r):
                for raiz, _, fs in os.walk(r):
                    for f in sorted(fs):
                        if os.path.splitext(f)[1].lower() in motor.EXT_SOPORTADAS and not f.startswith("."):
                            archivos.append(os.path.join(raiz, f))
            elif os.path.splitext(r)[1].lower() in motor.EXT_SOPORTADAS:
                archivos.append(r)
        if not archivos:
            QMessageBox.information(self, APP_NOMBRE, "No hay archivos compatibles (PDF o imágenes).")
            return
        ya = {c.ruta for c in self.actual.cursos}
        rep = [a for a in archivos if os.path.abspath(a) in ya]
        if rep and QMessageBox.question(self, APP_NOMBRE, f"{len(rep)} archivo(s) ya estaban cargados. ¿Volver a añadirlos?") != QMessageBox.Yes:
            archivos = [a for a in archivos if os.path.abspath(a) not in ya]
            if not archivos:
                return
        self._procesar(archivos)

    def _procesar(self, archivos):
        self._param_cambiado()
        if motor.nombre_generico(self.actual.nombre):
            self.statusBar().showMessage("Consejo: escribe el nombre del aspirante; se comprobará en cada certificado.", 8000)
        cfg = Config(**asdict(self.cfg))
        self.dlg = QProgressDialog("Leyendo certificados…", "Cancelar", 0, len(archivos), self)
        self.dlg.setWindowTitle(APP_NOMBRE)
        self.dlg.setWindowModality(Qt.WindowModal)
        self.dlg.setMinimumDuration(0)
        self.dlg.setMinimumWidth(460)
        self.dlg.setValue(0)
        asp = self.actual
        self.trabajador = Trabajador(archivos, cfg, asp.nombre.strip())
        self.trabajador.progreso.connect(lambda i, n: (self.dlg.setValue(i),
                                                       self.dlg.setLabelText(f"Leyendo ({i + 1}/{len(archivos)}): {n}" if n else "Finalizando…")))
        self.dlg.canceled.connect(lambda: setattr(self.trabajador, "cancelar", True))
        self.trabajador.terminado.connect(lambda cursos, err, a=asp: self._fin_proceso(a, cursos, err))
        self.trabajador.start()

    def _fin_proceso(self, asp, cursos, errores):
        self.dlg.close()
        asp.cursos.extend(cursos)
        motor.marcar_duplicados(asp.cursos)
        if asp is self.actual:
            self._pintar_tabla()
        self._pintar_lista(mantener=True)
        self._programar_guardado()
        t = motor.totales(cursos, self.cfg)
        self.statusBar().showMessage(f"Leídos {len(cursos)} cursos: {t['valorables']} valorables, "
                                     f"{t['dudosos']} dudosos, {t['no']} no valorables.", 10000)
        if errores:
            QMessageBox.warning(self, APP_NOMBRE, "No se pudieron leer algunos archivos:\n\n" + "\n".join(errores[:20]))

    def curso_manual(self):
        if not self._requiere_aspirante():
            return
        c = Curso(archivo="(manual)", denominacion="Nuevo curso", manual=True, editado=True,
                  motivos=["Curso añadido manualmente: indica horas y decisión"], propuesta_base=DUDOSO)
        self.actual.cursos.append(c)
        self._pintar_tabla()
        self.tabla.selectRow(len(self.actual.cursos) - 1)
        self.tabla.editItem(self.tabla.item(len(self.actual.cursos) - 1, C_DEN))
        self._programar_guardado()

    def eliminar_cursos(self):
        filas = sorted({i.row() for i in self.tabla.selectedIndexes()}, reverse=True)
        if not filas or not self.actual:
            return
        if QMessageBox.question(self, APP_NOMBRE, f"¿Eliminar {len(filas)} curso(s)?") != QMessageBox.Yes:
            return
        for f in filas:
            del self.actual.cursos[f]
        self._pintar_tabla()
        self._pintar_lista(mantener=True)
        self._programar_guardado()

    def reaplicar(self):
        if not self.actual:
            return
        self._param_cambiado()
        self.actual.cursos = [motor.reanalizar(c, self.cfg, self.actual.nombre.strip()) for c in self.actual.cursos]
        motor.marcar_duplicados(self.actual.cursos)
        self._pintar_tabla()
        self._pintar_lista(mantener=True)
        self._programar_guardado()
        self.statusBar().showMessage("Criterios reaplicados (se conservan las correcciones manuales).", 6000)

    def _varios_en_archivo(self, c):
        return bool(self.actual) and sum(1 for x in self.actual.cursos if x.ruta == c.ruta) > 1

    def abrir_documento(self, *_):
        """Abre sólo las páginas del curso cuando el archivo contiene varios cursos."""
        c = self._curso_sel()
        if not c:
            filas = {i.row() for i in self.tabla.selectedIndexes()}
            if len(filas) > 1:
                QMessageBox.information(self, APP_NOMBRE, "Selecciona un solo curso para abrir su documento.")
            return
        if not c.ruta or not os.path.exists(c.ruta):
            QMessageBox.information(self, APP_NOMBRE, "No se encuentra el archivo original:\n" + (c.ruta or "(curso manual)"))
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
            QMessageBox.information(self, APP_NOMBRE, "No se encuentra el archivo original:\n" + (c.ruta or "(curso manual)"))

    def _doble_clic(self, idx):
        if idx.column() in (C_ARCH, C_PAG):
            self.abrir_documento()

    def marcar(self, estado):
        if not self.actual:
            return
        filas = sorted({i.row() for i in self.tabla.selectedIndexes()})
        for f in filas:
            c = self.actual.cursos[f]
            c.decision = estado
            c.decision_manual = True
        self._pintar_tabla(seleccion=filas)
        self._pintar_lista(mantener=True)
        self._programar_guardado()

    # ---------------- tabla
    def _curso_sel(self):
        if not self.actual:
            return None
        filas = sorted({i.row() for i in self.tabla.selectedIndexes()})
        if len(filas) == 1 and filas[0] < len(self.actual.cursos):
            return self.actual.cursos[filas[0]]
        return None

    def _item(self, txt, editable=False, align=None, tip=None):
        it = QTableWidgetItem(txt)
        fl = Qt.ItemIsSelectable | Qt.ItemIsEnabled
        if editable:
            fl |= Qt.ItemIsEditable
        it.setFlags(fl)
        if align:
            it.setTextAlignment(align)
        if tip:
            it.setToolTip(tip)
        return it

    def _pintar_tabla(self, seleccion=None):
        self._bloqueo = True
        self.tabla.setRowCount(0)
        if self.actual:
            self.tabla.setRowCount(len(self.actual.cursos))
            for r, c in enumerate(self.actual.cursos):
                self._pintar_fila(r, c)
        self._bloqueo = False
        if seleccion:
            from PySide6.QtCore import QItemSelectionModel
            sm = self.tabla.selectionModel()
            for f in seleccion:
                if f < self.tabla.rowCount():
                    sm.select(self.tabla.model().index(f, 0),
                              QItemSelectionModel.Select | QItemSelectionModel.Rows)
        self._refrescar_totales()

    def _pintar_fila(self, r, c: Curso):
        der = Qt.AlignRight | Qt.AlignVCenter
        cen = Qt.AlignCenter
        mot = c.motivo_txt()
        vals = [
            (C_N, self._item(str(r + 1), align=der)),
            (C_ARCH, self._item(c.archivo, tip=c.ruta + ("\n(leído por OCR)" if c.ocr else ""))),
            (C_PAG, self._item(c.paginas, align=cen)),
            (C_DEN, self._item(c.denominacion, True, tip=c.denominacion)),
            (C_ENT, self._item(c.entidad, True, tip=c.tipo_entidad)),
            (C_H, self._item(fmt(c.horas), True, der)),
            (C_ECTS, self._item(fmt(c.ects), True, der)),
            (C_HC, self._item(fmt(c.horas_computables), align=der)),
            (C_MAT, self._item("; ".join(c.materias), tip="\n".join(c.materias))),
            (C_PROP, self._item(c.propuesta, align=cen)),
            (C_DEC, self._item(c.decision, True, cen)),
            (C_MOT, self._item(mot, tip=mot.replace(" | ", "\n"))),
            (C_PTS, self._item(fmt(motor.puntos_curso(c, self.cfg), 4), align=der)),
        ]
        for col, it in vals:
            self.tabla.setItem(r, col, it)
        for col in (C_PROP,):
            self.tabla.item(r, col).setForeground(QBrush(QColor(COLORES_TXT.get(c.propuesta, "#000"))))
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
        if r >= len(self.actual.cursos):
            return
        c = self.actual.cursos[r]
        txt = it.text().strip()
        datos = False
        if col == C_DEN:
            c.denominacion, datos = txt, True
        elif col == C_ENT:
            c.entidad, datos = txt, True
        elif col in (C_H, C_ECTS):
            v = parse_num(txt)
            if v == "error" or (v is not None and v < 0):
                QMessageBox.warning(self, APP_NOMBRE, "Introduce un número válido (o deja la celda vacía).")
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
            c.recalcular_horas()
            if not c.manual:
                # La propuesta se recalcula con los datos corregidos; la decisión sólo si no se fijó a mano
                c = motor.reanalizar(c, self.cfg, self.actual.nombre.strip())
                self.actual.cursos[r] = c
                motor.marcar_duplicados(self.actual.cursos)
        self._bloqueo = True
        self._pintar_fila(r, c)
        self._bloqueo = False
        self._refrescar_totales()
        self._pintar_lista(mantener=True)
        self._sel_curso()
        self._programar_guardado()

    def _sel_curso(self):
        c = self._curso_sel()
        self.t_obs.blockSignals(True)
        if not c:
            self.lb_det.setText("<span style='color:#7A8594'>Selecciona un curso para ver el detalle.</span>")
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
                f"<span style='color:#5B6675'>{e(c.entidad or 'Entidad no identificada')} · {e(c.tipo_entidad)}</span><br>"
                f"Horas: <b>{fmt(c.horas) or '—'}</b> · ECTS: <b>{fmt(c.ects) or '—'}</b> · "
                f"Horas computables: <b>{fmt(c.horas_computables)}</b> · Puntos: <b>{fmt(motor.puntos_curso(c, self.cfg), 4)}</b><br>"
                f"Propuesta automática: <b style='color:{COLORES_TXT.get(c.propuesta)}'>{c.propuesta}</b> · "
                f"Decisión final: <b style='color:{col}'>{c.decision}</b>{' (fijada a mano)' if c.decision_manual else ''}"
                f"{' · datos corregidos a mano' if c.editado and not c.manual else ''}"
                f"<ul style='margin-top:4px'>{mot}</ul>")
        if al:
            h += f"<b style='color:#8A6100'>Avisos</b><ul>{al}</ul>"
        if c.ruta and self._varios_en_archivo(c):
            n = sum(1 for x in self.actual.cursos if x.ruta == c.ruta)
            h += (f"<span style='color:#5B6675'>Documento: páginas {e(c.paginas)} de «{e(c.archivo)}» "
                  f"(archivo con {n} cursos; «Abrir documento» muestra sólo estas páginas)</span><br>")
        if c.materias:
            h += (f"<b>Materias:</b> {e('; '.join(c.materias))}<br>"
                  f"<span style='color:#7A8594'>Claves: {e(', '.join(c.claves[:20]))}</span>")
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
        for r, c in enumerate(self.actual.cursos):
            it = self.tabla.item(r, C_PTS)
            if it:
                it.setText(fmt(motor.puntos_curso(c, self.cfg), 4))
        self._bloqueo = False
        self._refrescar_totales()
        self._pintar_lista(mantener=True)

    def _refrescar_totales(self):
        if not self.actual:
            return
        t = motor.totales(self.actual.cursos, self.cfg)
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
            QMessageBox.information(self, APP_NOMBRE, "Elige la carpeta donde se guardarán los Excel.")
            if not self.elegir_carpeta():
                return None
        return self.cfg.carpeta_salida

    def exportar_aspirante(self):
        if not self.actual:
            return
        self._param_cambiado()
        if not self.actual.cursos:
            QMessageBox.information(self, APP_NOMBRE, "Este aspirante no tiene cursos.")
            return
        t = motor.totales(self.actual.cursos, self.cfg)
        if t["dudosos"] and QMessageBox.question(
                self, APP_NOMBRE, f"Quedan {t['dudosos']} curso(s) DUDOSOS sin resolver (no computan).\n¿Exportar igualmente?") != QMessageBox.Yes:
            return
        base = self._carpeta()
        if not base:
            return
        n = self.aspirantes.index(self.actual) + 1
        nombre = self.actual.nombre.strip() or f"Aspirante {n}"
        if self.actual.dni.strip():
            nombre += f" ({self.actual.dni.strip()})"
        ruta = os.path.join(base, "Aspirantes", f"{excel.nombre_archivo_seguro(nombre)}.xlsx")
        try:
            excel.exportar_aspirante(self.actual, self.cfg, ruta)
        except PermissionError:
            QMessageBox.warning(self, APP_NOMBRE, "No se puede escribir el archivo (¿está abierto en Excel?).\n" + ruta)
            return
        self._autoguardar()
        self._ofrecer_abrir(ruta, f"Excel de «{self.actual.nombre}» guardado.\nPuntuación: {fmt(t['final'], 4)}")

    def exportar_resumen(self):
        self._param_cambiado()
        if not self.aspirantes:
            QMessageBox.information(self, APP_NOMBRE, "No hay aspirantes.")
            return
        dud = sum(motor.totales(a.cursos, self.cfg)["dudosos"] for a in self.aspirantes)
        if dud and QMessageBox.question(self, APP_NOMBRE, f"Hay {dud} curso(s) DUDOSOS sin resolver en total (no computan).\n¿Exportar igualmente?") != QMessageBox.Yes:
            return
        base = self._carpeta()
        if not base:
            return
        ruta = os.path.join(base, "Resumen valoración cursos.xlsx")
        try:
            excel.exportar_resumen(self.aspirantes, self.cfg, ruta)
        except PermissionError:
            QMessageBox.warning(self, APP_NOMBRE, "No se puede escribir el archivo (¿está abierto en Excel?).\n" + ruta)
            return
        self._autoguardar()
        self._ofrecer_abrir(ruta, f"Resumen final guardado ({len(self.aspirantes)} aspirantes).")

    def _ofrecer_abrir(self, ruta, msg):
        mb = QMessageBox(self)
        mb.setWindowTitle(APP_NOMBRE)
        mb.setText(msg + "\n\n" + ruta)
        b_abrir = mb.addButton("Abrir Excel", QMessageBox.AcceptRole)
        b_carp = mb.addButton("Mostrar carpeta", QMessageBox.ActionRole)
        mb.addButton("Cerrar", QMessageBox.RejectRole)
        mb.exec()
        if mb.clickedButton() is b_abrir:
            QDesktopServices.openUrl(QUrl.fromLocalFile(ruta))
        elif mb.clickedButton() is b_carp:
            QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(ruta)))

    # ---------------- proyecto
    def _datos_proyecto(self):
        return {"version": 1, "config": asdict(self.cfg), "aspirantes": [a.to_dict() for a in self.aspirantes]}

    def _cargar_datos(self, d):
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
        datos = self._datos_proyecto()
        try:
            self._escribir_json(os.path.join(ruta_datos(), "autoguardado.json"), datos)
        except Exception:
            traceback.print_exc()
        if self.ruta_proyecto:
            try:
                self._escribir_json(self.ruta_proyecto, datos, indent=1)
            except Exception as e:
                traceback.print_exc()
                if not getattr(self, "_aviso_guardado", False):
                    self._aviso_guardado = True
                    QMessageBox.warning(self, APP_NOMBRE, f"No se pudo guardar el proyecto en\n{self.ruta_proyecto}\n\n{e}\n\n"
                                                          "El trabajo sigue guardándose automáticamente en la app.")

    def _confirmar_descartar(self) -> bool:
        """Antes de sustituir el trabajo actual: ofrece guardarlo si no está guardado en un proyecto."""
        if not self.aspirantes or self.ruta_proyecto:
            if self.ruta_proyecto:
                self._autoguardar()
            return True
        mb = QMessageBox(self)
        mb.setWindowTitle(APP_NOMBRE)
        mb.setText(f"El trabajo actual ({len(self.aspirantes)} aspirante/s) no está guardado como proyecto.")
        mb.setInformativeText("¿Quieres guardarlo antes de continuar?")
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
        if not d:
            return
        if not d.get("aspirantes"):
            return
        r = QMessageBox.question(self, APP_NOMBRE,
                                 f"Hay un trabajo anterior con {len(d['aspirantes'])} aspirante(s).\n¿Quieres continuarlo?")
        if r == QMessageBox.Yes:
            self._cargar_datos(d)

    def nuevo_proyecto(self):
        if not self._confirmar_descartar():
            return
        self.aspirantes, self.actual, self.ruta_proyecto = [], None, ""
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
        self.setWindowTitle(f"{APP_NOMBRE} · {os.path.basename(self.ruta_proyecto)}")
        self.statusBar().showMessage("Proyecto guardado: " + self.ruta_proyecto, 5000)

    def abrir_proyecto(self):
        if not self._confirmar_descartar():
            return
        r, _ = QFileDialog.getOpenFileName(self, "Abrir proyecto", self.cfg.carpeta_salida or os.path.expanduser("~/Documents"),
                                           "Proyecto de valoración (*.vcursos)")
        if r:
            self._abrir_proyecto_ruta(r)

    def abrir_externo(self, rutas):
        """Archivos abiertos desde Finder (doble clic, "Abrir con") o soltados sobre el icono del Dock."""
        rutas = [r for r in rutas if r and os.path.exists(r)]
        proyectos = [r for r in rutas if r.lower().endswith(".vcursos")]
        resto = [r for r in rutas if not r.lower().endswith(".vcursos")]
        if proyectos:
            self._proyecto_abierto_externo = True
            mismo = os.path.abspath(proyectos[-1]) == os.path.abspath(self.ruta_proyecto or "")
            if not mismo and self._confirmar_descartar():
                self._abrir_proyecto_ruta(proyectos[-1])
        if resto:
            if self.trabajador and self.trabajador.isRunning():
                QMessageBox.information(self, APP_NOMBRE, "Espera a que termine la lectura en curso y vuelve a soltar los archivos.")
                return
            self.raise_(); self.activateWindow()
            self.anadir_rutas(resto)

    def _abrir_proyecto_ruta(self, r):
        try:
            with open(r, encoding="utf-8") as f:
                d = json.load(f)
        except Exception as e:
            QMessageBox.warning(self, APP_NOMBRE, f"No se pudo abrir el proyecto: {e}")
            return
        self.ruta_proyecto = r
        self._cargar_datos(d)
        self.setWindowTitle(f"{APP_NOMBRE} · {os.path.basename(r)}")

    def closeEvent(self, e):
        self._autoguardar()
        if self.trabajador and self.trabajador.isRunning():
            self.trabajador.cancelar = True
            self.trabajador.wait(20000)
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
    w = Ventana()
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
            app.quit()
        QTimer.singleShot(0, _marca)
    # Archivos pasados por línea de órdenes (p. ej. "open -a", "Abrir con" en Windows)
    extra = [a for a in sys.argv[1:] if not a.startswith("-") and os.path.exists(a)]
    if extra:
        app._cola.extend(extra)
        app._timer.start(300)
    return app.exec()


def aplicar_tema(app):
    """Tema claro fijo: la interfaz se ve igual con el Mac en modo claro u oscuro."""
    try:  # Qt >= 6.8: ignorar el modo oscuro del sistema
        app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    except Exception:
        pass
    from PySide6.QtGui import QPalette
    pal = QPalette()
    for rol, col in [(QPalette.Window, "#FFFFFF"), (QPalette.WindowText, "#1D2430"), (QPalette.Base, "#FFFFFF"),
                     (QPalette.AlternateBase, "#F6F8FB"), (QPalette.Text, "#1D2430"), (QPalette.Button, "#FAFBFC"),
                     (QPalette.ButtonText, "#1D2430"), (QPalette.Highlight, "#2B4C85"),
                     (QPalette.HighlightedText, "#FFFFFF"), (QPalette.ToolTipBase, "#FFFFE8"),
                     (QPalette.ToolTipText, "#1D2430"), (QPalette.PlaceholderText, "#8A94A3")]:
        pal.setColor(rol, QColor(col))
    app.setPalette(pal)
    app.setStyleSheet(ESTILO)
