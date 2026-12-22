# -*- coding: utf-8 -*-
"""Ajustes compartidos por las recetas de PyInstaller de macOS y Windows."""
import re
import sys

APP_NOMBRE_EJECUTABLE = "Valoracion Cursos"


def _leer_version():
    """Número de versión desde valoracion/__init__.py (única fuente)."""
    with open("valoracion/__init__.py", encoding="utf-8") as f:
        return re.search(r'^__version__ = "([^"]+)"', f.read(), re.M).group(1)


VERSION = _leer_version()

# Librerías que la app carga de forma diferida (lazy import): se declaran también aquí por seguridad
OCULTOS_COMUNES = ["valoracion", "valoracion.gui", "valoracion.motor", "valoracion.excel", "valoracion.reglas",
                   # Baremator 3.0 (se importan de forma aplazada: hay que declararlos)
                   "valoracion.estados", "valoracion.proyecto", "valoracion.valorar", "valoracion.gui_baremo",
                   "valoracion.baremo", "valoracion.baremo.modelo", "valoracion.baremo.calculo",
                   "valoracion.baremo.criterios", "valoracion.baremo.comprobaciones", "valoracion.baremo.plantillas",
                   "valoracion.baremo.impacto", "valoracion.bases", "valoracion.bases.documento",
                   "valoracion.bases.verificar", "valoracion.bases.propuesta", "valoracion.bases.lectura",
                   "valoracion.bases.ia", "fractions", "decimal", "hashlib", "unicodedata", "uuid",
                   "openpyxl", "pypdfium2", "pypdfium2.raw", "pypdfium2_raw", "PIL.Image", "PIL.ImageOps",
                   "PIL.ImageDraw", "PIL.ImageFont", "PIL.PngImagePlugin", "PIL.JpegImagePlugin",
                   "PIL.TiffImagePlugin", "PIL.BmpImagePlugin", "PIL.GifImagePlugin", "PIL.WebPImagePlugin",
                   "asyncio", "io", "subprocess", "tempfile", "html", "shutil", "traceback", "time", "zipfile"]
OCULTOS_MAC = ["ocrmac", "ocrmac.ocrmac", "Vision", "Quartz", "objc", "Foundation", "AppKit", "CoreFoundation"]
OCULTOS_WIN = ["winrt.runtime", "winrt.windows.media.ocr", "winrt.windows.globalization",
               "winrt.windows.graphics.imaging", "winrt.windows.storage.streams",
               "winrt.windows.foundation", "winrt.windows.foundation.collections"]

# Módulos que la app no usa: fuera del paquete (menos peso y menos archivos que abrir al arrancar)
EXCLUIDOS = ["multiprocessing", "tkinter", "_tkinter", "turtle", "idlelib", "unittest", "doctest", "pydoc", "pdb", "lib2to3",
             "xmlrpc", "sqlite3", "curses", "pytest", "IPython", "matplotlib", "numpy", "scipy", "pandas",
             "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets",
             "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtMultimedia",
             "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets", "PySide6.QtSql", "PySide6.QtPdf",
             "PySide6.QtSvg", "PySide6.QtDBus", "PySide6.QtTest", "PySide6.QtXml", "PySide6.QtConcurrent",
             "PySide6.QtPrintSupport", "PySide6.QtDesigner", "PySide6.QtUiTools", "PySide6.QtHelp"]


def filtrar_datos(datos):
    """Conserva sólo la traducción española de Qt (las demás ocupan varios MB y no se usan)."""
    salida = []
    for entrada in datos:
        destino = entrada[0].replace("\\", "/")
        if "/translations/" in destino and destino.endswith(".qm"):
            nombre = destino.rsplit("/", 1)[-1]
            if not (nombre.startswith("qtbase_es") or nombre.startswith("qt_es")):
                continue
        salida.append(entrada)
    return salida
