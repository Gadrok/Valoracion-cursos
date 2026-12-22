# -*- coding: utf-8 -*-
"""Pantalla del baremo: bases del proceso, configuración, revisión y confirmación.

Los tres caminos (lectura de las bases por reglas, respuesta de una IA externa, a mano o desde un
baremo guardado) acaban aquí, en la misma revisión: árbol de apartados y reglas con su cita, avisos,
cifras pendientes y criterios que las bases no regulan. El baremo solo se confirma desde aquí.

Creado por Fernando Jesús Hernández Ruiz, Técnico de Administración General, Ayuntamiento de Benalmádena.
"""
from __future__ import annotations

import datetime as _dt
import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton,
    QScrollArea, QSizePolicy, QSpinBox, QSplitter, QStackedWidget, QTableWidget, QTableWidgetItem, QTabWidget, QToolButton,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget, QMenu,
)

from . import gui as _g
from .baremo import comprobaciones, criterios as crit, impacto as imp, modelo as bm, plantillas
from .baremo.calculo import es
from .bases import documento, ia, lectura, propuesta

NOMBRE_TIPO = {"formacion": "Formación", "experiencia": "Experiencia profesional", "titulacion": "Titulaciones",
               "procesos": "Procesos selectivos superados", "otros": "Otros méritos"}
NOMBRE_FORMA = {bm.POR_UNIDAD: "Por unidad de tiempo (hora, día, mes, año)", bm.POR_ELEMENTO: "Por cada mérito",
                bm.POR_TRAMOS: "Por tramos de duración", bm.POR_TABLA: "Según una tabla de valores"}
NOMBRE_UNIDAD = {"hora": "Hora", "dia": "Día", "mes": "Mes", "anio": "Año", "elemento": "Mérito"}
NOMBRE_SELECCION = {bm.TODOS: "Todos los méritos", bm.MEJOR: "Solo el de más puntos", bm.N_MEJORES: "Los N de más puntos"}
PLANTILLAS = [("solo_formacion", "Baremo solo de formación"), ("biblioteca", "Bases de Auxiliar de Biblioteca (C1)"),
              ("insercion", "Bases de Técnico de acompañamiento a la inserción (C1)")]


def hoy() -> str:
    return _dt.date.today().strftime("%d/%m/%Y")


texto_estado = bm.texto_estado


def _num(v) -> str:
    return "" if v is None else es(v)


def _cita_txt(c: bm.Cita) -> str:
    return c.resumen() if not c.vacia() else "sin cita"


def _formulario(w) -> QFormLayout:
    """Formulario con los campos a todo el ancho (en macOS, por defecto, se quedan estrechos y centrados)."""
    f = QFormLayout(w)
    f.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
    f.setFormAlignment(Qt.AlignLeft | Qt.AlignTop)
    f.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    return f


class CampoCifra(QLineEdit):
    """Cifra con coma decimal. Vacío = sin cifra. Marca en rojo lo que no es una cifra."""

    def __init__(self, marcador="", parent=None):
        super().__init__(parent)
        self.setPlaceholderText(marcador)
        self.setMaximumWidth(140)

    def poner(self, v):
        self.blockSignals(True)
        self.setText(_num(v))
        self.setStyleSheet("")
        self.blockSignals(False)

    def valor(self):
        """(ok, Decimal o None)."""
        try:
            v = bm.dec(self.text().strip())
        except bm.ErrorBaremo:
            self.setStyleSheet("border-color: #9B1C2C;")
            return False, None
        self.setStyleSheet("")
        return True, v


class EditorCita(QWidget):
    """Texto literal, número de base y página."""

    def __init__(self, al_cambiar, parent=None):
        super().__init__(parent)
        lay = _formulario(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.texto = QPlainTextEdit()
        self.texto.setMaximumHeight(70)
        self.texto.setPlaceholderText("Texto literal de las bases")
        fila = QHBoxLayout()
        self.base = QLineEdit(); self.base.setPlaceholderText("6.2"); self.base.setMaximumWidth(90)
        self.pagina = QSpinBox(); self.pagina.setRange(0, 9999); self.pagina.setSpecialValueText("sin página")
        fila.addWidget(QLabel("Base")); fila.addWidget(self.base); fila.addWidget(QLabel("Página"))
        fila.addWidget(self.pagina); fila.addStretch(1)
        lay.addRow("Cita de las bases", self.texto)
        lay.addRow("", fila)
        self.texto.textChanged.connect(al_cambiar)
        self.base.editingFinished.connect(al_cambiar)
        self.pagina.valueChanged.connect(al_cambiar)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)  # sin huecos en el formulario

    def poner(self, c: bm.Cita):
        for w in (self.texto, self.base, self.pagina):
            w.blockSignals(True)
        self.texto.setPlainText(c.texto)
        self.base.setText(c.base)
        self.pagina.setValue(c.pagina or 0)
        for w in (self.texto, self.base, self.pagina):
            w.blockSignals(False)

    def leer(self) -> bm.Cita:
        return bm.Cita(texto=self.texto.toPlainText().strip(), base=self.base.text().strip(),
                       pagina=self.pagina.value() or None)


class DialogoImpacto(QDialog):
    """Quién cambia de puntuación con el baremo nuevo y en cuánto."""

    def __init__(self, cambios, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Cambio de baremo")
        self.resize(640, 420)
        lay = QVBoxLayout(self)
        lb = QLabel(f"El baremo ya estaba confirmado. Con el nuevo cambia la puntuación de {len(cambios)} "
                    f"aspirante{'s' if len(cambios) != 1 else ''}:")
        lb.setWordWrap(True)
        lay.addWidget(lb)
        t = QTableWidget(len(cambios), 4)
        t.setHorizontalHeaderLabels(["Aspirante", "Antes", "Después", "Diferencia"])
        t.verticalHeader().setVisible(False)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        for i, c in enumerate(cambios):
            dif = c.diferencia
            for j, txt in enumerate((c.aspirante, es(c.antes), es(c.despues), ("+" if dif > 0 else "") + es(dif))):
                it = QTableWidgetItem(txt)
                if j:
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                t.setItem(i, j, it)
        t.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        lay.addWidget(t, 1)
        lb = QLabel("Si aplicas el cambio, el baremo queda sin confirmar hasta que lo confirmes de nuevo.")
        lb.setObjectName("tenue"); lb.setWordWrap(True)
        lay.addWidget(lb)
        bb = QDialogButtonBox()
        bb.addButton("Aplicar el cambio", QDialogButtonBox.AcceptRole)
        bb.addButton("Volver al baremo", QDialogButtonBox.RejectRole)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)


class DialogoRespuestaIA(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Respuesta de la IA")
        self.resize(720, 520)
        lay = QVBoxLayout(self)
        lb = QLabel("Pega aquí la respuesta completa de la IA. Se comprobará cada cita y cada cifra contra las "
                    "bases cargadas; si alguna no está en el documento, la respuesta se rechaza entera.")
        lb.setWordWrap(True)
        lay.addWidget(lb)
        self.texto = QPlainTextEdit()
        self.texto.setFont(QFont("Menlo" if os.name != "nt" else "Consolas", 11))
        portapapeles = QApplication.clipboard().text() or ""
        if "{" in portapapeles and "apartados" in portapapeles:
            self.texto.setPlainText(portapapeles)
        lay.addWidget(self.texto, 1)
        bb = QDialogButtonBox()
        bb.addButton("Comprobar e importar", QDialogButtonBox.AcceptRole)
        bb.addButton("Cancelar", QDialogButtonBox.RejectRole)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)


class DialogoBaremo(QDialog):
    """Revisión y confirmación del baremo. Trabaja sobre una copia: el de la ventana no cambia hasta aceptar.

    exigir_bases: en procesos nuevos no se confirma sin la resolución con las bases cargada (los
    proyectos convertidos desde la 2.1.0 no la tienen)."""

    def __init__(self, baremo: bm.Baremo, bases, aspirantes=(), exigir_bases=True, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Baremo del proceso")
        area = self.screen().availableGeometry()
        self.resize(min(1240, area.width() - 60), min(860, area.height() - 80))
        self.original = baremo
        self.b = bm.Baremo.from_dict(baremo.to_dict())
        self.bases = bases
        self.aspirantes = list(aspirantes)
        self.exigir_bases = exigir_bases
        self.informe = None          # avisos y pendientes de la última lectura o importación
        self._pintando = False
        self._sel = None             # ("raiz"|"apartado"|"regla", objeto, contenedor)
        self.cambios = []            # aspirantes cuya puntuación cambia (si el baremo ya estaba confirmado)
        self._construir()
        self._pintar_todo()

    # ---------------- construcción
    def _construir(self):
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(14, 12, 14, 10)
        raiz.setSpacing(8)
        cab = QHBoxLayout()
        t = QLabel("Baremo del proceso"); t.setStyleSheet("font-size: 16px; font-weight: 600;")
        cab.addWidget(t)
        self.lb_estado = QLabel(); cab.addWidget(self.lb_estado)
        cab.addStretch(1)
        raiz.addLayout(cab)

        # Paso 1: las bases
        t1 = _g._tarjeta(); l1 = QHBoxLayout(t1); l1.setContentsMargins(12, 8, 12, 8)
        c1 = QVBoxLayout()
        s = QLabel("1. RESOLUCIÓN CON LAS BASES"); s.setObjectName("seccion"); c1.addWidget(s)
        self.lb_bases = QLabel(); self.lb_bases.setWordWrap(True); c1.addWidget(self.lb_bases)
        l1.addLayout(c1, 1)
        self.b_cargar = QPushButton("Cargar las bases…")
        self.b_cargar.clicked.connect(lambda: self.cargar_bases())
        l1.addWidget(self.b_cargar)
        raiz.addWidget(t1)

        # Paso 2: configurar
        t2 = _g._tarjeta(); l2 = QVBoxLayout(t2); l2.setContentsMargins(12, 8, 12, 8)
        s = QLabel("2. CONFIGURAR EL BAREMO"); s.setObjectName("seccion"); l2.addWidget(s)
        fila = QHBoxLayout()
        self.b_leer = QPushButton("Leer las bases"); self.b_leer.clicked.connect(lambda: self.leer_bases())
        self.b_leer.setToolTip("Propone apartados, máximos y valores a partir del texto de las bases. No inventa cifras: "
                               "lo que no encuentra queda pendiente.")
        self.b_ia = QPushButton("Copiar instrucciones para una IA"); self.b_ia.clicked.connect(self.copiar_instrucciones)
        self.b_pegar = QPushButton("Pegar la respuesta de la IA…"); self.b_pegar.clicked.connect(lambda: self.importar_ia())
        partir = QToolButton(); partir.setObjectName("menuBoton"); partir.setText("Partir de")
        partir.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(partir)
        for clave, nombre in PLANTILLAS:
            m.addAction(nombre).triggered.connect(lambda _=False, k=clave: self.partir_de(k))
        m.addSeparator()
        m.addAction("Un archivo .baremo…").triggered.connect(lambda: self.partir_de("archivo"))
        partir.setMenu(m)
        b_guardar = QPushButton("Guardar como .baremo…"); b_guardar.clicked.connect(lambda: self.guardar_archivo())
        for w in (self.b_leer, self.b_ia, self.b_pegar, partir):
            fila.addWidget(w)
        fila.addStretch(1)
        fila.addWidget(b_guardar)
        l2.addLayout(fila)
        lb = QLabel(ia.AVISO_PRIVACIDAD); lb.setObjectName("tenue"); lb.setWordWrap(True)
        l2.addWidget(lb)
        raiz.addWidget(t2)

        # Revisión: árbol y editor
        vs = QSplitter(Qt.Vertical)
        hs = QSplitter(Qt.Horizontal)
        izq = QWidget(); li = QVBoxLayout(izq); li.setContentsMargins(0, 0, 6, 0)
        s = QLabel("3. REVISAR"); s.setObjectName("seccion"); li.addWidget(s)
        self.arbol = QTreeWidget()
        self.arbol.setHeaderLabels(["Apartado o regla", "Puntos", "Máximo", "Cita"])
        self.arbol.header().setSectionResizeMode(0, QHeaderView.Stretch)
        h = self.arbol.header()
        h.setStretchLastSection(False)
        for col, ancho in ((1, 110), (2, 72), (3, 130)):
            h.setSectionResizeMode(col, QHeaderView.Fixed)
            self.arbol.setColumnWidth(col, ancho)
        self.arbol.currentItemChanged.connect(lambda *_: self._sel_arbol())
        li.addWidget(self.arbol, 1)
        fb = QHBoxLayout()
        for txt, fn in (("+ Apartado", self.anadir_apartado), ("+ Subapartado", self.anadir_subapartado),
                        ("+ Regla", self.anadir_regla), ("Eliminar", self.eliminar)):
            b = QPushButton(txt); b.clicked.connect(fn); fb.addWidget(b)
        self.b_mover = QToolButton(); self.b_mover.setObjectName("menuBoton"); self.b_mover.setText("Mover a")
        self.b_mover.setPopupMode(QToolButton.InstantPopup)
        self.b_mover.setToolTip("Pone el apartado o la regla dentro de otro apartado, o saca el apartado al primer nivel")
        self.m_mover = QMenu(self.b_mover)
        self.m_mover.aboutToShow.connect(self._pintar_menu_mover)
        self.b_mover.setMenu(self.m_mover)
        fb.addWidget(self.b_mover)
        fb.addStretch(1)
        li.addLayout(fb)
        hs.addWidget(izq)
        self.pila = QStackedWidget()
        self.pila.addWidget(self._editor_raiz())
        self.pila.addWidget(self._editor_apartado())
        self.pila.addWidget(self._editor_regla())
        sc = QScrollArea(); sc.setWidgetResizable(True); sc.setFrameShape(QFrame.NoFrame); sc.setWidget(self.pila)
        hs.addWidget(sc)
        hs.setSizes([640, 560])
        vs.addWidget(hs)

        self.pestanas = QTabWidget()
        self.l_avisos = QListWidget(); self.l_avisos.setWordWrap(True)
        self.pestanas.addTab(self.l_avisos, "Avisos")
        self.w_criterios = QWidget(); self.lay_criterios = QVBoxLayout(self.w_criterios)
        sc = QScrollArea(); sc.setWidgetResizable(True); sc.setFrameShape(QFrame.NoFrame); sc.setWidget(self.w_criterios)
        self.pestanas.addTab(sc, "Criterios no previstos")
        self.pestanas.addTab(self._tabla_materias(), "Materias")
        self.pestanas.addTab(self._tabla_entidades(), "Entidades admitidas")
        vs.addWidget(self.pestanas)
        vs.setSizes([520, 230])
        raiz.addWidget(vs, 1)

        bb = QHBoxLayout()
        self.lb_pie = QLabel(); self.lb_pie.setObjectName("tenue"); self.lb_pie.setWordWrap(True)
        bb.addWidget(self.lb_pie, 1)
        b = QPushButton("Cancelar"); b.clicked.connect(self.reject); bb.addWidget(b)
        b = QPushButton("Guardar sin confirmar"); b.clicked.connect(lambda: self.aceptar(confirmar=False)); bb.addWidget(b)
        self.b_confirmar = QPushButton("Confirmar el baremo"); self.b_confirmar.setObjectName("primario")
        self.b_confirmar.clicked.connect(lambda: self.aceptar(confirmar=True))
        bb.addWidget(self.b_confirmar)
        raiz.addLayout(bb)

    def _editor_raiz(self):
        w = QWidget(); f = _formulario(w)
        self.r_nombre = QLineEdit(); self.r_proceso = QLineEdit()
        self.r_total = CampoCifra("sin máximo")
        fp = QHBoxLayout()
        self.r_pct = CampoCifra("%"); self.r_pct_de = CampoCifra("de")
        fp.addWidget(self.r_pct); fp.addWidget(QLabel("% de")); fp.addWidget(self.r_pct_de); fp.addStretch(1)
        self.r_cita = EditorCita(self._cambio_raiz)
        self.r_fecha = QLineEdit(); self.r_fecha.setPlaceholderText("dd/mm/aaaa o fin del plazo de presentación")
        self.r_fecha_cita = EditorCita(self._cambio_raiz)
        self.r_plazo = QLineEdit(); self.r_plazo.setPlaceholderText("dd/mm/aaaa"); self.r_plazo.setMaximumWidth(140)
        self.r_decimales = QSpinBox(); self.r_decimales.setRange(0, 10)
        self.r_equiv = QTableWidget(0, 2)
        self.r_equiv.setHorizontalHeaderLabels(["Crédito o unidad", "Horas que equivale"])
        self.r_equiv.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.r_equiv.verticalHeader().setVisible(False)
        self.r_equiv.setMaximumHeight(110)
        fe = QHBoxLayout()
        b = QPushButton("+ Equivalencia"); b.clicked.connect(lambda: self._fila_tabla(self.r_equiv, ["", ""]))
        fe.addWidget(b)
        b = QPushButton("Quitar"); b.clicked.connect(lambda: self._quitar_fila(self.r_equiv, self._cambio_raiz)); fe.addWidget(b)
        fe.addStretch(1)
        f.addRow("Nombre del baremo", self.r_nombre)
        f.addRow("Proceso selectivo", self.r_proceso)
        f.addRow("Máximo del concurso", self.r_total)
        f.addRow("Máximo en porcentaje", fp)
        f.addRow(self.r_cita)
        f.addRow("Fecha de referencia de los méritos", self.r_fecha)
        f.addRow(self.r_fecha_cita)
        f.addRow("Fin del plazo de solicitudes", self.r_plazo)
        f.addRow("Decimales de la puntuación", self.r_decimales)
        f.addRow("Equivalencias en horas", self.r_equiv)
        f.addRow("", fe)
        for x in (self.r_nombre, self.r_proceso, self.r_total, self.r_pct, self.r_pct_de, self.r_fecha):
            x.editingFinished.connect(self._cambio_raiz)
        self.r_plazo.editingFinished.connect(lambda: self._cambio_plazo(self.r_plazo))
        self.r_decimales.valueChanged.connect(self._cambio_raiz)
        self.r_equiv.itemChanged.connect(lambda *_: self._cambio_raiz())
        return w

    def _editor_apartado(self):
        w = QWidget(); f = _formulario(w)
        self.a_nombre = QLineEdit()
        self.a_tipo = QComboBox()
        for k in bm.TIPOS_MERITO:
            self.a_tipo.addItem(NOMBRE_TIPO[k], k)
        self.a_tope = CampoCifra("sin máximo")
        self.a_cita = EditorCita(self._cambio_apartado)
        f.addRow("Nombre", self.a_nombre)
        f.addRow("Tipo de mérito", self.a_tipo)
        f.addRow("Máximo del apartado", self.a_tope)
        f.addRow(self.a_cita)
        self.a_nombre.editingFinished.connect(self._cambio_apartado)
        self.a_tope.editingFinished.connect(self._cambio_apartado)
        self.a_tipo.currentIndexChanged.connect(self._cambio_apartado)
        return w

    def _editor_regla(self):
        w = QWidget(); f = _formulario(w)
        self.g_nombre = QLineEdit()
        self.g_forma = QComboBox()
        for k in bm.FORMAS:
            self.g_forma.addItem(NOMBRE_FORMA[k], k)
        self.g_unidad = QComboBox()
        for k in bm.UNIDADES:
            self.g_unidad.addItem(NOMBRE_UNIDAD[k], k)
        self.g_valor = CampoCifra("puntos")
        fs = QHBoxLayout()
        self.g_sel = QComboBox()
        for k, n in NOMBRE_SELECCION.items():
            self.g_sel.addItem(n, k)
        self.g_n = QSpinBox(); self.g_n.setRange(0, 999); self.g_n.setSpecialValueText("N")
        fs.addWidget(self.g_sel); fs.addWidget(self.g_n); fs.addStretch(1)
        self.g_max = QSpinBox(); self.g_max.setRange(0, 999); self.g_max.setSpecialValueText("sin límite")
        self.g_max.setMaximumWidth(140)
        self.g_tope = CampoCifra("sin máximo")
        self.g_minimo = CampoCifra("sin mínimo")
        fb = QHBoxLayout()
        self.g_bloque = CampoCifra("sin bloques"); self.g_restos = QCheckBox("Sumar los restos de méritos distintos")
        fb.addWidget(self.g_bloque); fb.addWidget(self.g_restos); fb.addStretch(1)
        self.g_fraccion = CampoCifra("no")
        self.g_excluir = CampoCifra("nada")
        self.g_cita = EditorCita(self._cambio_regla)
        self.g_filas = QTableWidget(0, 3)
        self.g_filas.verticalHeader().setVisible(False)
        self.g_filas.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.g_filas.setMinimumHeight(140)
        ff = QHBoxLayout()
        b = QPushButton("+ Fila"); b.clicked.connect(lambda: self._fila_tabla(self.g_filas, ["", "", ""])); ff.addWidget(b)
        b = QPushButton("Quitar fila"); b.clicked.connect(lambda: self._quitar_fila(self.g_filas, self._cambio_regla))
        ff.addWidget(b)
        ff.addStretch(1)
        self.w_filas = QWidget(); lf = QVBoxLayout(self.w_filas); lf.setContentsMargins(0, 0, 0, 0)
        lf.addWidget(self.g_filas); lf.addLayout(ff)
        self.lb_minimo = QLabel("Mínimo por mérito")
        f.addRow("Nombre", self.g_nombre)
        f.addRow("Forma de puntuar", self.g_forma)
        f.addRow("Unidad", self.g_unidad)
        f.addRow("Puntos", self.g_valor)
        f.addRow(self.w_filas)
        f.addRow("Qué méritos cuentan", fs)
        f.addRow("Máximo de méritos", self.g_max)
        f.addRow("Máximo de la regla", self.g_tope)
        f.addRow(self.lb_minimo, self.g_minimo)
        f.addRow("Bloques completos de", fb)
        f.addRow("Fracción superior a (unidad)", self.g_fraccion)
        f.addRow("Tiempo inicial que no puntúa", self.g_excluir)
        f.addRow(self.g_cita)
        self.lb_coef = QLabel(); self.lb_coef.setObjectName("tenue"); self.lb_coef.setWordWrap(True)
        f.addRow(self.lb_coef)
        for x in (self.g_nombre, self.g_valor, self.g_tope, self.g_minimo, self.g_bloque, self.g_fraccion, self.g_excluir):
            x.editingFinished.connect(self._cambio_regla)
        for x in (self.g_forma, self.g_unidad, self.g_sel):
            x.currentIndexChanged.connect(self._cambio_regla)
        for x in (self.g_n, self.g_max):
            x.valueChanged.connect(self._cambio_regla)
        self.g_restos.toggled.connect(self._cambio_regla)
        self.g_filas.itemChanged.connect(lambda *_: self._cambio_regla())
        return w

    def _tabla_materias(self):
        w = QWidget(); lay = QVBoxLayout(w)
        lb = QLabel("Materias relacionadas con la plaza y palabras clave con las que la app propone si un curso "
                    "está relacionado (separadas por comas). Las fuertes bastan solas; las débiles necesitan otra.")
        lb.setObjectName("tenue"); lb.setWordWrap(True); lay.addWidget(lb)
        self.t_mat = QTableWidget(0, 3)
        self.t_mat.setHorizontalHeaderLabels(["Materia", "Palabras clave fuertes", "Palabras clave débiles"])
        self.t_mat.verticalHeader().setVisible(False)
        self.t_mat.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.t_mat.itemChanged.connect(lambda *_: self._cambio_materias())
        lay.addWidget(self.t_mat, 1)
        fb = QHBoxLayout()
        b = QPushButton("+ Materia"); b.clicked.connect(lambda: self._fila_tabla(self.t_mat, ["", "", ""])); fb.addWidget(b)
        b = QPushButton("Quitar"); b.clicked.connect(lambda: self._quitar_fila(self.t_mat, self._cambio_materias))
        fb.addWidget(b); fb.addStretch(1)
        lay.addLayout(fb)
        return w

    def _tabla_entidades(self):
        w = QWidget(); lay = QVBoxLayout(w)
        lb = QLabel("Entidades cuyos cursos admiten las bases, con su cita literal.")
        lb.setObjectName("tenue"); lb.setWordWrap(True); lay.addWidget(lb)
        self.t_ent = QTableWidget(0, 4)
        self.t_ent.setHorizontalHeaderLabels(["Entidad", "Cita de las bases", "Base", "Página"])
        self.t_ent.verticalHeader().setVisible(False)
        h = self.t_ent.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch); h.setSectionResizeMode(1, QHeaderView.Stretch)
        self.t_ent.setColumnWidth(2, 60); self.t_ent.setColumnWidth(3, 60)
        self.t_ent.itemChanged.connect(lambda *_: self._cambio_entidades())
        lay.addWidget(self.t_ent, 1)
        fb = QHBoxLayout()
        b = QPushButton("+ Entidad"); b.clicked.connect(lambda: self._fila_tabla(self.t_ent, ["", "", "", ""])); fb.addWidget(b)
        b = QPushButton("Quitar"); b.clicked.connect(lambda: self._quitar_fila(self.t_ent, self._cambio_entidades))
        fb.addWidget(b); fb.addStretch(1)
        lay.addLayout(fb)
        return w

    @staticmethod
    def _fila_tabla(t: QTableWidget, valores):
        t.blockSignals(True)
        r = t.rowCount()
        t.insertRow(r)
        for j, v in enumerate(valores):
            t.setItem(r, j, QTableWidgetItem(v))
        t.blockSignals(False)
        t.setCurrentCell(r, 0)

    @staticmethod
    def _quitar_fila(t: QTableWidget, despues=None):
        filas = sorted({i.row() for i in t.selectedIndexes()} or ({t.currentRow()} if t.currentRow() >= 0 else set()),
                       reverse=True)
        t.blockSignals(True)
        for r in filas:
            t.removeRow(r)
        t.blockSignals(False)
        if filas and despues:
            despues()

    @staticmethod
    def _celda(t: QTableWidget, r, c) -> str:
        it = t.item(r, c)
        return it.text().strip() if it else ""

    # ---------------- pintado
    def _pintar_todo(self, seleccionar=None):
        self._pintando = True
        crit.completar(self.b)
        self._pintar_bases()
        self._pintar_arbol(seleccionar)
        self._pintar_materias()
        self._pintar_entidades()
        self._pintando = False
        self._pintar_criterios()
        self._refrescar()

    def _pintar_bases(self):
        if self.bases is None:
            self.lb_bases.setText("Aún no se ha cargado la resolución con las bases del proceso. Es el primer paso: "
                                  "de ahí salen los apartados, los máximos y las citas.")
            self.b_cargar.setText("Cargar las bases…")
        else:
            self.lb_bases.setText(f"{self.bases.resumen()}. Cargadas el {self.bases.fecha}. "
                                  f"Huella {self.bases.huella[:12]}.")
            self.b_cargar.setText("Cambiar las bases…")
        hay = self.bases is not None
        for b in (self.b_leer, self.b_ia, self.b_pegar):
            b.setEnabled(hay)

    def _texto_regla(self, r: bm.Regla) -> str:
        if r.forma == bm.POR_TABLA:
            return f"tabla ({len(r.tabla)} filas)"
        if r.forma == bm.POR_TRAMOS:
            return f"tramos ({len(r.tramos)})"
        if r.valor is None:
            return "falta la cifra"
        u = "" if r.forma == bm.POR_ELEMENTO else f" por {bm.NOMBRE_UNIDAD.get(r.unidad, r.unidad)}"
        return f"{_num(r.valor)}{u}"

    def _item_apartado(self, a: bm.Apartado, contenedor, padre):
        it = QTreeWidgetItem(padre, [a.nombre or "(sin nombre)", "", _num(a.tope), _cita_txt(a.cita)])
        it.setToolTip(0, f"{a.nombre} ({NOMBRE_TIPO.get(a.tipo, a.tipo)})")
        f = it.font(0); f.setBold(True); it.setFont(0, f)
        it.setData(0, Qt.UserRole, ("apartado", a, contenedor))
        for r in a.reglas:
            ir = QTreeWidgetItem(it, [r.nombre or "(regla sin nombre)", self._texto_regla(r), _num(r.tope),
                                      _cita_txt(r.cita)])
            ir.setData(0, Qt.UserRole, ("regla", r, a))
            ir.setToolTip(0, r.nombre)
        for h in a.apartados:
            self._item_apartado(h, a.apartados, it)
        return it

    def _pintar_arbol(self, seleccionar=None):
        self.arbol.blockSignals(True)
        self.arbol.clear()
        b = self.b
        txt = "Total del concurso"
        if b.tope_porcentaje is not None:
            txt += f" (máximo {_num(b.tope_porcentaje)} %)"
        top = QTreeWidgetItem(self.arbol, [txt, "", _num(b.total), _cita_txt(b.cita)])
        f = top.font(0); f.setBold(True); top.setFont(0, f)
        top.setData(0, Qt.UserRole, ("raiz", b, None))
        objetivo = top
        for a in b.apartados:
            self._item_apartado(a, b.apartados, top)
        self.arbol.expandAll()
        if seleccionar is not None:
            it = self._buscar_item(seleccionar)
            objetivo = it or top
        self.arbol.blockSignals(False)
        self.arbol.setCurrentItem(objetivo)
        self._sel_arbol()

    def _buscar_item(self, obj):
        pila = [self.arbol.topLevelItem(i) for i in range(self.arbol.topLevelItemCount())]
        while pila:
            it = pila.pop()
            d = it.data(0, Qt.UserRole)
            if d and d[1] is obj:
                return it
            pila.extend(it.child(i) for i in range(it.childCount()))
        return None

    def _actualizar_item(self):
        it = self.arbol.currentItem()
        if it is None or self._sel is None:
            return
        tipo, o, _ = self._sel
        if tipo == "raiz":
            it.setText(2, _num(o.total)); it.setText(3, _cita_txt(o.cita))
        elif tipo == "apartado":
            it.setText(0, o.nombre or "(sin nombre)")
            it.setText(2, _num(o.tope)); it.setText(3, _cita_txt(o.cita))
        else:
            it.setText(0, o.nombre or "(regla sin nombre)"); it.setText(1, self._texto_regla(o))
            it.setText(2, _num(o.tope)); it.setText(3, _cita_txt(o.cita))

    def _sel_arbol(self):
        it = self.arbol.currentItem()
        self._sel = it.data(0, Qt.UserRole) if it else None
        if not self._sel:
            return
        self._pintando = True
        tipo, o, _ = self._sel
        if tipo == "raiz":
            self.pila.setCurrentIndex(0)
            self.r_nombre.setText(o.nombre); self.r_proceso.setText(o.proceso)
            self.r_total.poner(o.total); self.r_pct.poner(o.tope_porcentaje); self.r_pct_de.poner(o.tope_porcentaje_de)
            self.r_cita.poner(o.cita); self.r_fecha.setText(o.fecha_referencia)
            self.r_fecha_cita.poner(o.fecha_referencia_cita)
            self.r_plazo.setText(o.fecha_fin_plazo); self.r_plazo.setStyleSheet("")
            self.r_decimales.setValue(o.redondeo.decimales)
            self.r_equiv.blockSignals(True)
            self.r_equiv.setRowCount(0)
            for k, v in o.equivalencias.items():
                self._fila_tabla(self.r_equiv, [k.upper() if len(k) <= 4 else k, _num(v["factor"])])
            self.r_equiv.blockSignals(False)
        elif tipo == "apartado":
            self.pila.setCurrentIndex(1)
            self.a_nombre.setText(o.nombre)
            self.a_tipo.setCurrentIndex(max(0, self.a_tipo.findData(o.tipo)))
            self.a_tope.poner(o.tope)
            self.a_cita.poner(o.cita)
        else:
            self.pila.setCurrentIndex(2)
            self._pintar_regla(o)
        self._pintando = False

    def _es_formacion(self, r: bm.Regla) -> bool:
        return r.id == plantillas.ID_REGLA_FORMACION

    def _pintar_regla(self, r: bm.Regla):
        self.g_nombre.setText(r.nombre)
        self.g_forma.setCurrentIndex(max(0, self.g_forma.findData(r.forma)))
        self.g_unidad.setCurrentIndex(max(0, self.g_unidad.findData(r.unidad)))
        self.g_valor.poner(r.valor)
        self.g_sel.setCurrentIndex(max(0, self.g_sel.findData(r.seleccion)))
        self.g_n.setValue(r.n_mejores or 0)
        self.g_max.setValue(r.max_elementos or 0)
        self.g_tope.poner(r.tope)
        if self._es_formacion(r):
            self.lb_minimo.setText("Mínimo de horas por curso")
            self.g_minimo.poner(bm.dec(r.condiciones.get("horas_minimas")) or None)
        else:
            self.lb_minimo.setText("Mínimo por mérito")
            self.g_minimo.poner(r.minimo)
        self.g_bloque.poner(r.bloque)
        self.g_restos.setChecked(r.acumular_restos)
        self.g_fraccion.poner(r.fraccion_superior)
        self.g_excluir.poner(r.excluir_inicial)
        self.g_cita.poner(r.cita)
        self.g_filas.blockSignals(True)
        self.g_filas.setRowCount(0)
        if r.forma == bm.POR_TRAMOS:
            self.g_filas.setColumnCount(3)
            self.g_filas.setHorizontalHeaderLabels(["Desde (incluido)", "Hasta (incluido)", "Puntos"])
            for t in r.tramos:
                self._fila_tabla(self.g_filas, [_num(t.desde), _num(t.hasta), _num(t.valor)])
        else:
            self.g_filas.setColumnCount(3)
            self.g_filas.setHorizontalHeaderLabels(["Mérito", "Puntos", "Cita de las bases"])
            for v in r.tabla:
                self._fila_tabla(self.g_filas, [v.nombre, _num(v.valor), v.cita.texto])
        self.g_filas.blockSignals(False)
        self.w_filas.setVisible(r.forma in (bm.POR_TABLA, bm.POR_TRAMOS))
        self.g_valor.setEnabled(r.forma in (bm.POR_UNIDAD, bm.POR_ELEMENTO))
        self.g_n.setVisible(r.seleccion == bm.N_MEJORES)
        self.lb_coef.setText(f"Coeficientes: {len(r.coeficientes)} (se conservan tal como vienen del baremo)."
                             if r.coeficientes else "")

    def _pintar_materias(self):
        self.t_mat.blockSignals(True)
        self.t_mat.setRowCount(0)
        for x in self.b.materias:
            self._fila_tabla(self.t_mat, [x.get("nombre", ""), ", ".join(x.get("fuertes") or []),
                                          ", ".join(x.get("debiles") or [])])
        self.t_mat.blockSignals(False)

    def _pintar_entidades(self):
        self.t_ent.blockSignals(True)
        self.t_ent.setRowCount(0)
        for x in self.b.entidades:
            c = bm.Cita.from_dict(x.get("cita"))
            self._fila_tabla(self.t_ent, [x.get("nombre", ""), c.texto, c.base, str(c.pagina or "")])
        self.t_ent.blockSignals(False)

    def _pintar_criterios(self):
        while self.lay_criterios.count():
            it = self.lay_criterios.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        necesarios = set(crit.necesarios(self.b))
        for c in self.b.criterios:
            if c.clave not in necesarios:
                continue
            caja = _g._tarjeta(); lc = QVBoxLayout(caja); lc.setContentsMargins(10, 6, 10, 8)
            t = QLabel(f"<b>{c.pregunta}</b> · <span style='color:#6e6e73'>{crit.NO_PREVISTO}</span>")
            lc.addWidget(t)
            if c.aviso:
                av = QLabel(c.aviso + "."); av.setObjectName("aviso"); av.setWordWrap(True); lc.addWidget(av)
            fila = QHBoxLayout()
            cb = QComboBox(); cb.addItem("Pendiente de fijar", None)
            for o in crit.opciones(c):
                cb.addItem(o["nombre"], o["clave"])
            cb.setCurrentIndex(max(0, cb.findData(c.decision)) if c.decision else 0)
            tx = QLineEdit(c.texto); tx.setPlaceholderText("Criterio tal como lo fija el tribunal")
            fila.addWidget(cb); fila.addWidget(tx, 1)
            lc.addLayout(fila)
            if c.clave == "contrato_en_vigor":
                self.w_plazo = QWidget(); lp = QHBoxLayout(self.w_plazo); lp.setContentsMargins(0, 0, 0, 0)
                self.c_plazo = QLineEdit(self.b.fecha_fin_plazo); self.c_plazo.setPlaceholderText("dd/mm/aaaa")
                self.c_plazo.setMaximumWidth(140)
                self.c_plazo.editingFinished.connect(lambda e=self.c_plazo: self._cambio_plazo(e))
                lp.addWidget(QLabel("Último día para presentar solicitudes")); lp.addWidget(self.c_plazo); lp.addStretch(1)
                self.w_plazo.setVisible(c.decision == "fin_plazo")
                lc.addWidget(self.w_plazo)
            if c.fecha:
                f = QLabel(f"Fijado el {c.fecha}."); f.setObjectName("tenue"); lc.addWidget(f)
            cb.currentIndexChanged.connect(lambda _=0, c=c, cb=cb, tx=tx: self._cambio_criterio(c, cb, tx))
            tx.editingFinished.connect(lambda c=c, cb=cb, tx=tx: self._cambio_criterio(c, cb, tx))
            self.lay_criterios.addWidget(caja)
        self.lay_criterios.addStretch(1)

    def _refrescar(self):
        """Estado, avisos y contadores (tras cualquier cambio)."""
        self.lb_estado.setText(texto_estado(self.b))
        color = ("#1E6B34", "#DFF2E1") if self.b.confirmado else ("#8A6100", "#FFF1C7")
        self.lb_estado.setStyleSheet(f"color:{color[0]}; background:{color[1]}; border-radius:8px; padding:3px 10px;")
        self.l_avisos.clear()
        avisos = comprobaciones.comprobar(self.b)
        n = 0
        if self.informe is not None:
            for p in self.informe.pendientes:
                it = QListWidgetItem("Pendiente: " + p); it.setForeground(Qt.darkYellow); self.l_avisos.addItem(it); n += 1
            for a in self.informe.avisos:
                self.l_avisos.addItem("Comprobación de las bases: " + a); n += 1
        for a in avisos:
            pref = "Aviso: " if a.grave else "Recomendación: "
            donde = a.donde if a.donde and a.donde != "criterios" and a.donde not in a.texto else ""
            self.l_avisos.addItem(pref + a.texto + (f" ({donde})" if donde else ""))
            n += 1
        self.pestanas.setTabText(0, f"Avisos ({n})" if n else "Avisos")
        pend = crit.pendientes(self.b)
        self.pestanas.setTabText(1, f"Criterios no previstos ({len(pend)} pendientes)" if pend else "Criterios no previstos")
        partes = [f"{len(list(self.b.recorrer()))} apartados", f"{sum(len(a.reglas) for a in self.b.recorrer())} reglas"]
        if self.b.origen:
            partes.append(f"Origen: {self.b.origen}")
        self.lb_pie.setText(" · ".join(partes) + ". Los avisos no corrigen nada: decide tú.")

    # ---------------- cambios desde los editores
    def _cambio_raiz(self, *_):
        if self._pintando or not self._sel or self._sel[0] != "raiz":
            return
        b = self.b
        b.nombre = self.r_nombre.text().strip()
        b.proceso = self.r_proceso.text().strip()
        for campo, attr in ((self.r_total, "total"), (self.r_pct, "tope_porcentaje"), (self.r_pct_de, "tope_porcentaje_de")):
            ok, v = campo.valor()
            if ok:
                setattr(b, attr, v)
        b.cita = self.r_cita.leer()
        b.fecha_referencia = self.r_fecha.text().strip()
        b.fecha_referencia_cita = self.r_fecha_cita.leer()
        b.redondeo.decimales = self.r_decimales.value()
        equiv = {}
        for r in range(self.r_equiv.rowCount()):
            k, h = self._celda(self.r_equiv, r, 0), self._celda(self.r_equiv, r, 1)
            try:
                f = bm.dec(h)
            except bm.ErrorBaremo:
                f = None
            if k and f:
                equiv[k.lower().replace(" ", "_")] = {"unidad": "hora", "factor": f}
        b.equivalencias = equiv
        self._actualizar_item()
        self._refrescar()

    def _cambio_apartado(self, *_):
        if self._pintando or not self._sel or self._sel[0] != "apartado":
            return
        a = self._sel[1]
        a.nombre = self.a_nombre.text().strip()
        a.tipo = self.a_tipo.currentData()
        ok, v = self.a_tope.valor()
        if ok:
            a.tope = v
        a.cita = self.a_cita.leer()
        self._actualizar_item()
        crit.completar(self.b)
        self._pintar_criterios()
        self._refrescar()

    def _cambio_regla(self, *_):
        if self._pintando or not self._sel or self._sel[0] != "regla":
            return
        r = self._sel[1]
        forma_antes = r.forma
        r.nombre = self.g_nombre.text().strip()
        r.forma = self.g_forma.currentData()
        r.unidad = self.g_unidad.currentData()
        r.seleccion = self.g_sel.currentData()
        r.n_mejores = self.g_n.value() or None
        r.max_elementos = self.g_max.value() or None
        for campo, attr in ((self.g_valor, "valor"), (self.g_tope, "tope"), (self.g_bloque, "bloque"),
                            (self.g_fraccion, "fraccion_superior"), (self.g_excluir, "excluir_inicial")):
            ok, v = campo.valor()
            if ok:
                setattr(r, attr, v)
        ok, v = self.g_minimo.valor()
        if ok:
            if self._es_formacion(r):
                r.condiciones["horas_minimas"] = format(v or 0, "f")
            else:
                r.minimo = v
        r.acumular_restos = self.g_restos.isChecked()
        r.cita = self.g_cita.leer()
        if forma_antes == r.forma:
            self._leer_filas(r)
        self._actualizar_item()
        if forma_antes != r.forma or self.g_n.isVisible() != (r.seleccion == bm.N_MEJORES):
            self._pintando = True
            self._pintar_regla(r)
            self._pintando = False
        self._refrescar()

    def _leer_filas(self, r: bm.Regla):
        t = self.g_filas
        if r.forma == bm.POR_TRAMOS:
            tramos = []
            for i in range(t.rowCount()):
                try:
                    d, h, v = (bm.dec(self._celda(t, i, j)) for j in range(3))
                except bm.ErrorBaremo:
                    continue
                if v is not None:
                    cita = r.tramos[i].cita if i < len(r.tramos) else bm.Cita()
                    tramos.append(bm.Tramo(desde=d, hasta=h, valor=v, cita=cita))
            r.tramos = tramos
        elif r.forma == bm.POR_TABLA:
            filas = []
            for i in range(t.rowCount()):
                nombre = self._celda(t, i, 0)
                try:
                    v = bm.dec(self._celda(t, i, 1))
                except bm.ErrorBaremo:
                    v = None
                if not nombre or v is None:
                    continue
                antes = r.tabla[i] if i < len(r.tabla) else None
                cita = bm.Cita(texto=self._celda(t, i, 2), base=antes.cita.base if antes else r.cita.base,
                               pagina=antes.cita.pagina if antes else r.cita.pagina)
                clave = antes.clave if antes else f"fila_{i + 1}"
                filas.append(bm.ValorTabla(clave=clave, nombre=nombre, valor=v, cita=cita))
            r.tabla = filas

    def _cambio_materias(self):
        if self._pintando:
            return
        antes = {x.get("nombre"): x for x in self.b.materias}
        nuevas = []
        for i in range(self.t_mat.rowCount()):
            nombre = self._celda(self.t_mat, i, 0)
            if not nombre:
                continue
            x = dict(antes.get(nombre) or {"clave": nombre, "solo_titulo_debiles": False})
            x["nombre"] = nombre
            x["fuertes"] = [p.strip() for p in self._celda(self.t_mat, i, 1).split(",") if p.strip()]
            x["debiles"] = [p.strip() for p in self._celda(self.t_mat, i, 2).split(",") if p.strip()]
            nuevas.append(x)
        self.b.materias = nuevas
        self._refrescar()

    def _cambio_entidades(self):
        if self._pintando:
            return
        ents = []
        for i in range(self.t_ent.rowCount()):
            nombre = self._celda(self.t_ent, i, 0)
            if not nombre:
                continue
            pag = self._celda(self.t_ent, i, 3)
            antes = self.b.entidades[i] if i < len(self.b.entidades) else {}
            ents.append(dict(antes, nombre=nombre, clave=antes.get("clave") or nombre.lower()[:40],
                             cita=bm.Cita(texto=self._celda(self.t_ent, i, 1), base=self._celda(self.t_ent, i, 2),
                                          pagina=int(pag) if pag.isdigit() else None).to_dict()))
        self.b.entidades = ents
        self._refrescar()

    def _cambio_plazo(self, campo: QLineEdit):
        """Fecha de fin del plazo, escrita a mano en los datos generales o en su criterio (es la misma)."""
        if self._pintando:
            return
        texto = campo.text().strip()
        fecha = bm.leer_fecha(texto)
        self.b.fecha_fin_plazo = fecha.strftime("%d/%m/%Y") if fecha else ""
        for e in (self.r_plazo, getattr(self, "c_plazo", None)):
            if e is not None and (fecha or e is not campo):
                e.setText(self.b.fecha_fin_plazo)
                e.setStyleSheet("")
        if texto and not fecha:
            campo.setStyleSheet("border-color: #9B1C2C;")
        self._refrescar()

    def _cambio_criterio(self, c: bm.Criterio, cb: QComboBox, tx: QLineEdit):
        op = cb.currentData()
        if c.clave == "contrato_en_vigor":
            self.w_plazo.setVisible(op == "fin_plazo")
        if op is None:
            c.decision, c.fecha = None, ""
            c.texto = tx.text().strip()
        else:
            crit.decidir(self.b, c.clave, op, tx.text().strip(), c.fecha or hoy())
        self._refrescar()

    # ---------------- estructura
    def _apartado_sel(self):
        if not self._sel:
            return None
        tipo, o, cont = self._sel
        return o if tipo == "apartado" else (cont if tipo == "regla" else None)

    def anadir_apartado(self):
        a = bm.Apartado(nombre="Apartado nuevo")
        self.b.apartados.append(a)
        crit.completar(self.b)
        self._pintar_todo(seleccionar=a)

    def anadir_subapartado(self):
        padre = self._apartado_sel()
        if padre is None:
            _g.informar(self, "Selecciona antes el apartado que contendrá el subapartado.")
            return
        a = bm.Apartado(nombre="Subapartado nuevo", tipo=padre.tipo)
        padre.apartados.append(a)
        self._pintar_todo(seleccionar=a)

    def anadir_regla(self):
        a = self._apartado_sel()
        if a is None:
            _g.informar(self, "Selecciona antes el apartado al que pertenece la regla.")
            return
        r = bm.Regla(nombre="Regla nueva", unidad="hora" if a.tipo == "formacion" else
                     ("dia" if a.tipo == "experiencia" else "elemento"),
                     forma=bm.POR_UNIDAD if a.tipo in ("formacion", "experiencia") else bm.POR_ELEMENTO)
        if a.tipo == "formacion" and not any(x.id == plantillas.ID_REGLA_FORMACION
                                              for ap in self.b.recorrer() for x in ap.reglas):
            r.id = plantillas.ID_REGLA_FORMACION
            r.nombre = "Cursos de formación"
            r.condiciones = {"horas_minimas": "0", "claves_plaza": "", "claves_excluir": ""}
        a.reglas.append(r)
        self._pintar_todo(seleccionar=r)

    def destinos(self) -> list:
        """[(texto, apartado o None)] a los que se puede mover lo seleccionado (None = primer nivel)."""
        if not self._sel or self._sel[0] == "raiz":
            return []
        tipo, o, cont = self._sel
        propios = {id(x) for x in o.recorrer()} if tipo == "apartado" else set()
        out = []
        if tipo == "apartado" and cont is not self.b.apartados:
            out.append(("Primer nivel del concurso", None))

        def bajar(aps, nivel):
            for a in aps:
                if id(a) in propios:
                    continue
                ya = a.apartados is cont if tipo == "apartado" else a is cont
                if not ya:
                    out.append(("    " * nivel + f"Dentro de «{a.nombre or '(sin nombre)'}»", a))
                bajar(a.apartados, nivel + 1)
        bajar(self.b.apartados, 0)
        return out

    def _pintar_menu_mover(self):
        self.m_mover.clear()
        destinos = self.destinos()
        if not destinos:
            self.m_mover.addAction("Selecciona antes un apartado o una regla").setEnabled(False)
        for txt, a in destinos:
            self.m_mover.addAction(txt.replace("&", "&&")).triggered.connect(lambda _=False, a=a: self.mover(a))

    def mover(self, destino) -> bool:
        """Mueve el apartado (con todo lo que contiene) o la regla seleccionada. destino None = primer nivel."""
        if not any(a is destino for _, a in self.destinos()):
            return False
        tipo, o, cont = self._sel
        lista = cont if tipo == "apartado" else cont.reglas
        pos = next(i for i, x in enumerate(self.b.apartados)
                   if any(o is y or any(o is r for r in y.reglas) for y in x.recorrer()))
        del lista[next(i for i, x in enumerate(lista) if x is o)]
        if destino is None:
            self.b.apartados.insert(pos + 1, o)  # justo después del apartado del que sale
        else:
            (destino.apartados if tipo == "apartado" else destino.reglas).append(o)
        self._pintar_todo(seleccionar=o)
        return True

    def eliminar(self):
        if not self._sel or self._sel[0] == "raiz":
            return
        tipo, o, cont = self._sel
        nombre = o.nombre or "(sin nombre)"
        if not _g.preguntar(self, f"¿Eliminar «{nombre}» del baremo?",
                            "Solo cambia el baremo que estás revisando. Puedes cancelar al salir."):
            return
        if tipo == "apartado":
            cont.remove(o)
        else:
            cont.reglas.remove(o)
        self._pintar_todo()

    # ---------------- caminos
    def _sustituir(self, nuevo: bm.Baremo, informe=None, preguntar_antes=True) -> bool:
        if preguntar_antes and (self.b.apartados and self.b.origen != "Baremo nuevo de formación"):
            if not _g.preguntar(self, "¿Sustituir el baremo que estás revisando?",
                                "El baremo de la ventana no cambia hasta que guardes o confirmes aquí."):
                return False
        nuevo.id = self.b.id
        if not nuevo.proceso:
            nuevo.proceso = self.b.proceso
        self.b = nuevo
        self.informe = informe
        self._pintar_todo()
        return True

    def cargar_bases(self, ruta=None) -> bool:
        if ruta is None:
            ruta, _ = QFileDialog.getOpenFileName(self, "Resolución con las bases del proceso", "",
                                                  "PDF (*.pdf);;Todos los archivos (*)")
            if not ruta:
                return False
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            doc = documento.cargar(ruta)
        except documento.ErrorBases as e:
            QApplication.restoreOverrideCursor()
            _g.avisar(self, "No se han podido cargar las bases.", str(e))
            return False
        finally:
            if QApplication.overrideCursor():
                QApplication.restoreOverrideCursor()
        if self.bases is not None and self.bases.huella != doc.huella:
            if not _g.preguntar(self, "¿Sustituir las bases cargadas por este documento?",
                                f"Ahora: {self.bases.archivo}. Nuevo: {doc.archivo}. Las citas del baremo se "
                                f"comprobarán contra el documento nuevo."):
                return False
        self.bases = doc
        self._pintar_bases()
        vacio = self.b.origen in ("", "Baremo nuevo de formación") and not self.b.confirmado
        if vacio:
            self.leer_bases(preguntar_antes=False)
        return True

    def leer_bases(self, preguntar_antes=True) -> bool:
        if self.bases is None:
            return False
        try:
            b, inf = lectura.proponer(self.bases)
        except propuesta.PropuestaRechazada as e:
            _g.avisar(self, "No se ha podido proponer el baremo a partir de las bases.",
                      "\n".join(e.errores[:12]) + "\n\nConfigúralo a mano, desde un baremo guardado o con una IA.")
            return False
        if not self._sustituir(b, inf, preguntar_antes):
            return False
        n = len(inf.pendientes)
        _g.informar(self, "Baremo propuesto a partir de las bases.",
                    f"Revisa cada apartado con su cita. {inf.citas_comprobadas} citas y {inf.cifras_comprobadas} "
                    f"cifras comprobadas en el documento."
                    + (f" Hay {n} cosa{'s' if n != 1 else ''} pendiente{'s' if n != 1 else ''} de completar a mano: "
                       f"están en la pestaña Avisos." if n else ""))
        return True

    def copiar_instrucciones(self):
        QApplication.clipboard().setText(ia.instrucciones())
        _g.informar(self, "Instrucciones copiadas.",
                    "Pégalas en la IA que quieras junto con el PDF de las bases y copia su respuesta completa. "
                    "Después pulsa «Pegar la respuesta de la IA».\n\n" + ia.AVISO_PRIVACIDAD)

    def importar_ia(self, texto=None) -> bool:
        if self.bases is None:
            return False
        if texto is None:
            d = DialogoRespuestaIA(self)
            if d.exec() != QDialog.Accepted:
                return False
            texto = d.texto.toPlainText()
        try:
            b, inf = ia.importar(texto, self.bases)
        except propuesta.PropuestaRechazada as e:
            n = len(e.errores)
            _g.avisar(self, "Respuesta rechazada: no coincide con las bases.",
                      f"{n} problema{'s' if n != 1 else ''}. El baremo no se ha tocado.\n\n" + "\n".join(e.errores[:12])
                      + ("\n…" if n > 12 else ""))
            return False
        return self._sustituir(b, inf)

    def partir_de(self, clave, ruta=None) -> bool:
        if clave == "archivo":
            if ruta is None:
                ruta, _ = QFileDialog.getOpenFileName(self, "Abrir un baremo guardado", "",
                                                      f"Baremo (*{bm.EXTENSION});;Todos los archivos (*)")
                if not ruta:
                    return False
            try:
                b = bm.cargar(ruta).copia()
            except (bm.ErrorBaremo, OSError, ValueError) as e:
                _g.avisar(self, "No se ha podido abrir el baremo.", str(e))
                return False
            b.origen = f"Baremo guardado ({os.path.basename(ruta)})"
        else:
            b = plantillas.PLANTILLAS[clave]().copia()
            b.origen = dict(PLANTILLAS).get(clave, clave)
        return self._sustituir(b, None)

    def guardar_archivo(self, ruta=None) -> str:
        if ruta is None:
            nombre = (self.b.nombre or "baremo").replace("/", "-")
            ruta, _ = QFileDialog.getSaveFileName(self, "Guardar el baremo", nombre + bm.EXTENSION,
                                                  f"Baremo (*{bm.EXTENSION})")
            if not ruta:
                return ""
        try:
            return bm.guardar(self.b, ruta) or ruta
        except OSError as e:
            _g.avisar(self, "No se ha podido guardar el baremo.", str(e))
            return ""

    # ---------------- salida
    def _comprobar_citas(self) -> list:
        """Citas del baremo que no están en las bases cargadas (al confirmar)."""
        if self.bases is None:
            return []
        from .bases import verificar as v
        malas = []

        def mirar(c: bm.Cita, donde):
            if c.texto and not v.paginas_con(self.bases, c.texto):
                malas.append(donde)
        mirar(self.b.cita, "Total del concurso")
        for a in self.b.recorrer():
            mirar(a.cita, f"Apartado «{a.nombre}»")
            for r in a.reglas:
                mirar(r.cita, f"Regla «{r.nombre}»")
        return malas

    def aceptar(self, confirmar: bool, preguntar=True) -> bool:
        b = self.b
        if confirmar:
            if self.exigir_bases and self.bases is None:
                _g.avisar(self, "Carga antes la resolución con las bases del proceso.",
                          "El baremo se confirma contra las bases: es el primer paso de cada proceso.")
                return False
            pend = crit.pendientes(b)
            if pend:
                self.pestanas.setCurrentIndex(1)
                _g.avisar(self, "Fija antes los criterios no previstos en las bases.",
                          "\n".join(f"· {c.pregunta}" for c in pend))
                return False
            if crit.falta_fecha_plazo(b):
                self.pestanas.setCurrentIndex(1)
                _g.avisar(self, "Falta la fecha de fin del plazo de solicitudes.",
                          "Escríbela (dd/mm/aaaa) en el criterio «Contrato en vigor».")
                return False
            graves = [a for a in comprobaciones.comprobar(b) if a.grave]
            malas = self._comprobar_citas()
            if preguntar and (graves or malas):
                txt = [a.texto for a in graves[:8]] + [f"{d}: la cita no está en las bases." for d in malas[:8]]
                if not _g.preguntar(self, f"Hay {len(graves) + len(malas)} avisos. ¿Confirmar el baremo igualmente?",
                                    "\n".join(f"· {t}" for t in txt)):
                    self.pestanas.setCurrentIndex(0)
                    return False
        if self.original.confirmado and imp.hay_cambio_de_puntos(self.original, b):
            cambios = imp.impacto(self.original, b, self.aspirantes)
            if cambios and preguntar and DialogoImpacto(cambios, self).exec() != QDialog.Accepted:
                return False
            self.cambios = cambios
        if confirmar:
            b.confirmar(hoy(), "Confirmado por el tribunal en la pantalla del baremo.")
        elif b.estado == bm.CONFIRMADO and not b.confirmado:
            b.estado = bm.BORRADOR
        self.accept()
        return True
