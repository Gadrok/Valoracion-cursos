# -*- mode: python ; coding: utf-8 -*-
# Receta de compilación para macOS (Apple Silicon). Modo carpeta (onedir) dentro del .app, sin UPX.
import os, sys
sys.path.insert(0, os.path.abspath("."))
from comun_spec import (APP_NOMBRE_EJECUTABLE, VERSION, OCULTOS_COMUNES, OCULTOS_MAC, EXCLUIDOS,
                        filtrar_datos)

a = Analysis(["app.py"], pathex=["."], binaries=[], datas=[("icono.icns", ".")],
             hiddenimports=OCULTOS_COMUNES + OCULTOS_MAC, hookspath=[], runtime_hooks=[],
             excludes=EXCLUIDOS + ["winrt"], noarchive=False, optimize=1)
a.datas = filtrar_datos(a.datas)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name=APP_NOMBRE_EJECUTABLE, debug=False,
          bootloader_ignore_signals=False, strip=False, upx=False, console=False, argv_emulation=False,
          target_arch="arm64", codesign_identity=None, entitlements_file=None)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name=APP_NOMBRE_EJECUTABLE)
app = BUNDLE(coll, name="Valoración Cursos.app", icon="icono.icns",
             bundle_identifier="es.rrhh.valoracioncursos",
             info_plist={
                 "CFBundleDisplayName": "Valoración Cursos",
                 "CFBundleName": "Valoración Cursos",
                 "CFBundleShortVersionString": VERSION,
                 "CFBundleVersion": VERSION,
                 "CFBundleDevelopmentRegion": "es",
                 "LSMinimumSystemVersion": "14.4",
                 "NSHighResolutionCapable": True,
                 "NSRequiresAquaSystemAppearance": True,
                 "LSApplicationCategoryType": "public.app-category.productivity",
                 "CFBundleDocumentTypes": [
                     {"CFBundleTypeName": "Proyecto de valoración de cursos",
                      "CFBundleTypeRole": "Editor", "LSHandlerRank": "Owner",
                      "CFBundleTypeIconFile": "icono.icns",
                      "LSItemContentTypes": ["es.rrhh.valoracioncursos.proyecto"]},
                     {"CFBundleTypeName": "Certificado (PDF o imagen)",
                      "CFBundleTypeRole": "Viewer", "LSHandlerRank": "Alternate",
                      "LSItemContentTypes": ["com.adobe.pdf", "public.jpeg", "public.png", "public.tiff",
                                             "public.heic", "public.heif"]},
                 ],
                 "UTExportedTypeDeclarations": [
                     {"UTTypeIdentifier": "es.rrhh.valoracioncursos.proyecto",
                      "UTTypeDescription": "Proyecto de valoración de cursos",
                      "UTTypeConformsTo": ["public.data", "public.content"],
                      "UTTypeIconFile": "icono.icns",
                      "UTTypeTagSpecification": {"public.filename-extension": ["vcursos"]}},
                 ],
                 "NSHumanReadableCopyright": "Creado por Fernando Jesús Hernández Ruiz, Técnico de Administración General, Ayuntamiento de Benalmádena",
             })
