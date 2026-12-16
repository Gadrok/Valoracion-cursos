"""Genera los dos ZIP de entrega (macOS y Windows) a partir de esta carpeta."""
import os, plistlib, shutil, stat, sys, zipfile

RAIZ = os.path.dirname(os.path.abspath(__file__))
SALIDA = sys.argv[1] if len(sys.argv) > 1 else os.path.join(RAIZ, "entrega")
VERSION = "2.0.2"
CREDITO = "Creado por Fernando Jesús Hernández Ruiz, Técnico de Administración General, Ayuntamiento de Benalmádena"
COMUNES = ["app.py", "valoracion", "comun_spec.py", "requirements.txt", "pyproject.toml", ".python-version", "icono.png"]
PRUEBAS = ["datos", "referencia_v1.6.json", "ejecutar_pruebas.py", "volcar_resultados.py", "test_completo.py",
           "test_extractos.py", "test_ocr_plataformas.py", "generar.py", "generar_escaneados.py"]
IGNORAR = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store")


def copiar(origen, destino):
    if os.path.isdir(origen):
        shutil.copytree(origen, destino, ignore=IGNORAR, dirs_exist_ok=True)
    else:
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        shutil.copy2(origen, destino)


def texto_windows(origen, destino, bom=True):
    s = open(origen, encoding="utf-8").read().replace("\r\n", "\n").replace("\n", "\r\n")
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    with open(destino, "w", encoding="utf-8-sig" if bom else "utf-8", newline="") as f:
        f.write(s)


def comprimir(carpeta, zip_destino):
    base = os.path.dirname(carpeta)
    with zipfile.ZipFile(zip_destino, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for raiz, dirs, archivos in os.walk(carpeta):
            dirs.sort()
            for nombre in sorted(dirs) + sorted(archivos):
                ruta = os.path.join(raiz, nombre)
                arc = os.path.relpath(ruta, base)
                info = zipfile.ZipInfo.from_file(ruta, arc)
                modo = os.stat(ruta).st_mode
                info.external_attr = (stat.S_IMODE(modo) | (stat.S_IFDIR if os.path.isdir(ruta) else stat.S_IFREG)) << 16
                info.create_system = 3  # Unix: conserva permisos de ejecución
                if os.path.isdir(ruta):
                    z.writestr(info, b"")
                elif nombre in archivos:
                    info.compress_type = zipfile.ZIP_DEFLATED
                    with open(ruta, "rb") as fh:
                        z.writestr(info, fh.read())


def macos():
    nombre = "Valoracion Cursos 2.0.2 (macOS)"
    d = os.path.join(SALIDA, nombre)
    shutil.rmtree(d, ignore_errors=True)
    fuentes = COMUNES + ["ValoracionCursos.spec", "requirements-macos.lock", "icono.icns"]
    for f in fuentes:
        copiar(os.path.join(RAIZ, f), os.path.join(d, f))
    copiar(os.path.join(RAIZ, "instalador", "macos", "LEEME.txt"), os.path.join(d, "LEEME.txt"))
    for f in ("instalar.sh", "progreso.js", "permisos.entitlements"):
        copiar(os.path.join(RAIZ, "instalador", "macos", f), os.path.join(d, "instalador", "macos", f))
    for f in PRUEBAS + ["instalador_macos"]:
        copiar(os.path.join(RAIZ, "pruebas", f), os.path.join(d, "pruebas", f))
    # Instalador: script de texto que se abre en el Editor de Scripts y se ejecuta con ▶ (no es una app,
    # así que Gatekeeper no lo bloquea aunque venga de Internet sin notarizar)
    copiar(os.path.join(RAIZ, "instalador", "macos", "Instalar Valoración Cursos.applescript"),
           os.path.join(d, "Instalar Valoración Cursos.applescript"))
    for ejecutable in (os.path.join(d, "instalador", "macos", "instalar.sh"),
                       os.path.join(d, "pruebas", "instalador_macos", "simular.sh")):
        os.chmod(ejecutable, 0o755)
    z = os.path.join(SALIDA, "Valoracion Cursos 2.0.2 (macOS).zip")
    comprimir(d, z)
    return z


def windows():
    nombre = "Valoracion Cursos 2.0.2 (Windows)"
    d = os.path.join(SALIDA, nombre)
    shutil.rmtree(d, ignore_errors=True)
    for f in COMUNES + ["ValoracionCursos-windows.spec", "requirements-windows.lock", "icono.ico"]:
        copiar(os.path.join(RAIZ, f), os.path.join(d, f))
    for f in PRUEBAS:
        copiar(os.path.join(RAIZ, "pruebas", f), os.path.join(d, "pruebas", f))
    texto_windows(os.path.join(RAIZ, "instalador", "windows", "LEEME.txt"), os.path.join(d, "LEEME.txt"))
    for f in ("instalar.ps1", "desinstalar.ps1"):  # PowerShell 5.1 necesita UTF-8 con BOM para las tildes
        texto_windows(os.path.join(RAIZ, "instalador", "windows", f), os.path.join(d, "instalador", f))
    with open(os.path.join(d, "Instalar Valoracion Cursos.cmd"), "w", encoding="ascii", newline="") as fh:
        fh.write("@echo off\r\n"
                 "rem Instalador de Valoracion Cursos 2.0 para Windows: abre la ventana de instalacion sin consola.\r\n"
                 "start \"\" powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden "
                 "-File \"%~dp0instalador\\instalar.ps1\"\r\n")
    z = os.path.join(SALIDA, "Valoracion Cursos 2.0.2 (Windows).zip")
    comprimir(d, z)
    return z


if __name__ == "__main__":
    os.makedirs(SALIDA, exist_ok=True)
    for z in (macos(), windows()):
        print(z, f"{os.path.getsize(z) / 1e6:.1f} MB")
