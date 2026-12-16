# -*- mode: python ; coding: utf-8 -*-
# Receta de compilación para Windows 10/11 (x64). Modo carpeta (onedir), sin UPX.
import os, sys
sys.path.insert(0, os.path.abspath("."))
from comun_spec import (APP_NOMBRE_EJECUTABLE, VERSION, OCULTOS_COMUNES, OCULTOS_WIN, EXCLUIDOS,
                        filtrar_datos)
info = None
if sys.platform == "win32":  # la ficha de versión del .exe sólo puede generarse en Windows
    from PyInstaller.utils.win32.versioninfo import (VSVersionInfo, FixedFileInfo, StringFileInfo, StringTable,
                                                     StringStruct, VarFileInfo, VarStruct)

    v = tuple(int(x) for x in VERSION.split(".")) + (0,)
    info = VSVersionInfo(
        ffi=FixedFileInfo(filevers=v, prodvers=v),
        kids=[StringFileInfo([StringTable("0C0A04B0", [
            StringStruct("CompanyName", "Ayuntamiento de Benalmádena"),
            StringStruct("FileDescription", "Valoración de Cursos"),
            StringStruct("FileVersion", VERSION),
            StringStruct("InternalName", "Valoracion Cursos"),
            StringStruct("LegalCopyright", "Creado por Fernando Jesús Hernández Ruiz, Técnico de Administración General, Ayuntamiento de Benalmádena"),
            StringStruct("OriginalFilename", "Valoracion Cursos.exe"),
            StringStruct("ProductName", "Valoración de Cursos"),
            StringStruct("ProductVersion", VERSION)])]),
              VarFileInfo([VarStruct("Translation", [0x0C0A, 1200])])])

a = Analysis(["app.py"], pathex=["."], binaries=[], datas=[("icono.png", "."), ("icono.ico", ".")],
             hiddenimports=OCULTOS_COMUNES + OCULTOS_WIN, hookspath=[], runtime_hooks=[],
             excludes=EXCLUIDOS + ["ocrmac", "objc", "Vision", "Quartz", "AppKit", "Foundation"],
             noarchive=False, optimize=1)
a.datas = filtrar_datos(a.datas)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name=APP_NOMBRE_EJECUTABLE, debug=False,
          bootloader_ignore_signals=False, strip=False, upx=False, console=False, icon="icono.ico",
          version=info)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name=APP_NOMBRE_EJECUTABLE)
