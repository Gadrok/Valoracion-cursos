"""Genera los ZIP de entrega (macOS y Windows) a partir de esta carpeta o de una app precompilada."""
import argparse, os, shutil, stat, subprocess, sys, zipfile

RAIZ = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RAIZ)
from valoracion import __version__ as VERSION

COMUNES = ["app.py", "valoracion", "comun_spec.py", "requirements.txt", "pyproject.toml", ".python-version", "icono.png"]
PRUEBAS = ["datos", "referencia_v1.6.json", "ejecutar_pruebas.py", "volcar_resultados.py", "test_completo.py",
           "test_extractos.py", "test_ocr_plataformas.py", "test_version.py", "test_novedades.py",
           "cambios_2.1.0.json", "generar.py", "generar_escaneados.py"]
IGNORAR = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store")


def copiar(origen, destino):
    if os.path.isdir(origen):
        shutil.copytree(origen, destino, symlinks=True, ignore=IGNORAR, dirs_exist_ok=True)
    else:
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        shutil.copy2(origen, destino)


def copiar_app_mac(origen, destino):
    """En macOS usa ditto para conservar exactamente enlaces simbólicos y metadatos del .app."""
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    if os.path.exists(destino):
        shutil.rmtree(destino)
    if sys.platform == "darwin" and shutil.which("ditto"):
        subprocess.run(["ditto", origen, destino], check=True)
    else:
        shutil.copytree(origen, destino, symlinks=True)


def texto_windows(origen, destino, bom=True):
    s = open(origen, encoding="utf-8-sig").read().replace("\r\n", "\n").replace("\n", "\r\n")
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    with open(destino, "w", encoding="utf-8-sig" if bom else "utf-8", newline="") as f:
        f.write(s)


def escribir_version(destino, crlf=False):
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    with open(destino, "w", encoding="ascii", newline="") as f:
        f.write(VERSION + ("\r\n" if crlf else "\n"))


def comprimir(carpeta, zip_destino):
    """Comprime preservando enlaces simbólicos en macOS (ditto) y permisos de ejecución en el resto."""
    if os.path.exists(zip_destino):
        os.remove(zip_destino)
    if sys.platform == "darwin" and shutil.which("ditto"):
        subprocess.run(["ditto", "-c", "-k", "--keepParent", carpeta, zip_destino], check=True)
        return
    base = os.path.dirname(carpeta)
    with zipfile.ZipFile(zip_destino, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for raiz, dirs, archivos in os.walk(carpeta):
            dirs.sort()
            for nombre in sorted(dirs) + sorted(archivos):
                ruta = os.path.join(raiz, nombre)
                arc = os.path.relpath(ruta, base)
                info = zipfile.ZipInfo.from_file(ruta, arc)
                modo = os.lstat(ruta).st_mode
                info.external_attr = (stat.S_IMODE(modo) | (stat.S_IFDIR if os.path.isdir(ruta) else stat.S_IFREG)) << 16
                info.create_system = 3  # Unix: conserva permisos de ejecución
                if os.path.isdir(ruta):
                    z.writestr(info, b"")
                elif nombre in archivos:
                    info.compress_type = zipfile.ZIP_DEFLATED
                    with open(ruta, "rb") as fh:
                        z.writestr(info, fh.read())


def macos(salida, app_mac=None):
    nombre = f"Valoracion Cursos {VERSION} (macOS)"
    d = os.path.join(salida, nombre)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d, exist_ok=True)
    copiar(os.path.join(RAIZ, "instalador", "macos", "LEEME.txt"), os.path.join(d, "LEEME.txt"))
    for f in ("instalar.sh", "progreso.js", "permisos.entitlements"):
        copiar(os.path.join(RAIZ, "instalador", "macos", f), os.path.join(d, "instalador", "macos", f))
    copiar(os.path.join(RAIZ, "icono.icns"), os.path.join(d, "instalador", "macos", "icono.icns"))
    escribir_version(os.path.join(d, "instalador", "macos", "VERSION"))
    # Script de texto que se abre en el Editor de Scripts y se ejecuta con ▶ (no es una app,
    # así que Gatekeeper no lo bloquea aunque venga de Internet sin notarizar)
    copiar(os.path.join(RAIZ, "instalador", "macos", "Instalar Valoración Cursos.applescript"),
           os.path.join(d, "Instalar Valoración Cursos.applescript"))
    if app_mac:
        copiar_app_mac(app_mac, os.path.join(d, "instalador", "macos", "app", "Valoración Cursos.app"))
    else:
        for f in COMUNES + ["ValoracionCursos.spec", "requirements-macos.lock", "icono.icns"]:
            copiar(os.path.join(RAIZ, f), os.path.join(d, f))
        for f in PRUEBAS + ["instalador_macos"]:
            copiar(os.path.join(RAIZ, "pruebas", f), os.path.join(d, "pruebas", f))
        os.chmod(os.path.join(d, "pruebas", "instalador_macos", "simular.sh"), 0o755)
    os.chmod(os.path.join(d, "instalador", "macos", "instalar.sh"), 0o755)
    z = os.path.join(salida, f"{nombre}.zip")
    comprimir(d, z)
    return z


def windows(salida, app_win=None):
    nombre = f"Valoracion Cursos {VERSION} (Windows)"
    d = os.path.join(salida, nombre)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d, exist_ok=True)
    texto_windows(os.path.join(RAIZ, "instalador", "windows", "LEEME.txt"), os.path.join(d, "LEEME.txt"))
    for f in ("instalar.ps1", "desinstalar.ps1"):  # PowerShell 5.1 necesita UTF-8 con BOM para las tildes
        texto_windows(os.path.join(RAIZ, "instalador", "windows", f), os.path.join(d, "instalador", f))
    copiar(os.path.join(RAIZ, "icono.ico"), os.path.join(d, "instalador", "icono.ico"))
    escribir_version(os.path.join(d, "instalador", "VERSION"), crlf=True)
    with open(os.path.join(d, "Instalar Valoracion Cursos.cmd"), "w", encoding="ascii", newline="") as fh:
        fh.write(
            "@echo off\r\n"
            "rem Valoracion de Cursos: instalador para Windows (sin consola ni administrador).\r\n"
            "rem Creado por Fernando Jesus Hernandez Ruiz, Tecnico de Administracion General, Ayuntamiento de Benalmadena.\r\n"
            "if not exist \"%~dp0instalador\\instalar.ps1\" (\r\n"
            "  echo.\r\n"
            "  echo  Primero descomprime el ZIP completo: clic derecho, \"Extraer todo\".\r\n"
            "  echo  Despues abre \"Instalar Valoracion Cursos.cmd\" desde la carpeta extraida.\r\n"
            "  echo.\r\n"
            "  pause\r\n"
            "  exit /b 1\r\n"
            ")\r\n"
            "start \"\" powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden "
            "-File \"%~dp0instalador\\instalar.ps1\"\r\n"
        )
    if app_win:
        copiar(app_win, os.path.join(d, "instalador", "app", "Valoracion Cursos"))
    else:
        for f in COMUNES + ["ValoracionCursos-windows.spec", "requirements-windows.lock", "icono.ico"]:
            copiar(os.path.join(RAIZ, f), os.path.join(d, f))
        for f in PRUEBAS:
            copiar(os.path.join(RAIZ, "pruebas", f), os.path.join(d, "pruebas", f))
    z = os.path.join(salida, f"{nombre}.zip")
    comprimir(d, z)
    return z


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Empaqueta Valoración de Cursos para macOS y Windows.")
    ap.add_argument("salida", nargs="?", default=os.path.join(RAIZ, "entrega"))
    ap.add_argument("--plataforma", choices=["macos", "windows", "ambas"], default="ambas")
    ap.add_argument("--app-mac", help="Ruta a Valoración Cursos.app precompilada (macOS)")
    ap.add_argument("--app-win", help="Ruta a la carpeta Valoracion Cursos precompilada (Windows)")
    args = ap.parse_args()
    os.makedirs(args.salida, exist_ok=True)
    generados = []
    if args.plataforma in ("macos", "ambas"):
        generados.append(macos(args.salida, args.app_mac))
    if args.plataforma in ("windows", "ambas"):
        generados.append(windows(args.salida, args.app_win))
    for z in generados:
        print(z, f"{os.path.getsize(z) / 1e6:.1f} MB")
