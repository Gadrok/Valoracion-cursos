"""Versión única: el número sólo se escribe en valoracion/__init__.py y todo lo demás lo lee de ahí."""
import os, re, sys
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from valoracion import __version__
import comun_spec

fallos = []
def ok(cond, txt):
    print(("OK   " if cond else "FALLO") + " " + txt)
    if not cond:
        fallos.append(txt)

ok(re.fullmatch(r"\d+\.\d+\.\d+", __version__) is not None, f"formato de la versión: {__version__}")
ok(comun_spec.VERSION == __version__, f"la compilación (comun_spec) usa {comun_spec.VERSION}")

# Archivos que nunca deben llevar un número de versión escrito a mano
SIN_VERSION = ["empaquetar.py", "instalador/macos/instalar.sh", "instalador/macos/progreso.js",
               "instalador/macos/Instalar Valoración Cursos.applescript", "instalador/windows/instalar.ps1",
               "instalador/windows/desinstalar.ps1", "instalador/macos/LEEME.txt", "instalador/windows/LEEME.txt",
               ".github/workflows/compilar.yml", "pruebas/instalador_macos/simular.sh"]
VERSION_FIJA = re.compile(r"(?<![\d.])[1-9]\.\d+\.\d+(?![\d.])")
PERMITIDAS = {"0.13.10", "3.15.2"}  # uv y Python, no la app
for rel in SIN_VERSION:
    ruta = os.path.join(RAIZ, rel)
    if not os.path.exists(ruta):
        ok(False, f"{rel} existe")
        continue
    texto = open(ruta, encoding="utf-8-sig").read()
    if rel.endswith("LEEME.txt"):  # el historial de novedades sí cita versiones anteriores
        texto = texto.split("NOVEDADES")[0]
    fijas = sorted(set(VERSION_FIJA.findall(texto)) - PERMITIDAS)
    ok(not fijas, f"{rel}: sin versión escrita a mano {fijas or ''}")

readme = open(os.path.join(RAIZ, "README.md"), encoding="utf-8").read()
ok("/releases/latest" in readme, "README enlaza la última versión sin duplicar el número")
ctx = open(os.path.join(RAIZ, "docs", "CONTEXTO_PROYECTO.md"), encoding="utf-8").read()
ok(__version__ in ctx, "docs/CONTEXTO_PROYECTO.md recoge la versión actual en el historial")

# PowerShell 5.1 necesita exactamente un BOM. Validar los bytes del ZIP final.
import tempfile, zipfile, codecs
import empaquetar
with tempfile.TemporaryDirectory() as carpeta:
    app = os.path.join(carpeta, "app")
    os.mkdir(app)
    with zipfile.ZipFile(empaquetar.windows(carpeta, app)) as paquete:
        for nombre in paquete.namelist():
            if nombre.endswith(("/instalador/instalar.ps1", "/instalador/desinstalar.ps1")):
                contenido = paquete.read(nombre)
                ok(contenido.startswith(codecs.BOM_UTF8 + b"#requires") and
                   b"\n" not in contenido.replace(b"\r\n", b""), f"{nombre} con un BOM y CRLF")
            if nombre.endswith("instalador/VERSION"):
                ok(paquete.read(nombre).decode().strip() == __version__, "versión del ZIP de Windows")

print("\nRESULTADO:", "TODO CORRECTO" if not fallos else f"{len(fallos)} FALLO(S)")
sys.exit(1 if fallos else 0)
