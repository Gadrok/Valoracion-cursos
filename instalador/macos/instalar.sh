#!/bin/bash
# =============================================================================
#  Instalador de "Valoración Cursos" para macOS (Apple Silicon), sin Terminal.
#  Lo lanza "Instalar Valoración Cursos.applescript" (botón ▶ del Editor de Scripts), que no es
#  una app y por tanto no lo bloquea Gatekeeper aunque venga de Internet sin notarizar.
#
#  Pasos: uv y Python aislados dentro de la carpeta del proyecto, dependencias con
#  versiones exactas, compilación (PyInstaller, modo carpeta), autoprueba, firma local,
#  instalación en Aplicaciones (sin tocar ajustes ni datos), registro en Launchpad y
#  Spotlight, .dmg para reinstalar o compartir, notificación y apertura de la app.
#  Si algo falla: mensaje claro, registro en ~/Library/Logs/ValoracionCursos y la
#  versión instalada anterior queda intacta.
# =============================================================================
set -uo pipefail
export LANG="es_ES.UTF-8" PYTHONUTF8=1
locale -a 2>/dev/null | grep -qi "^es_ES.UTF-\?8$" && export LC_ALL="es_ES.UTF-8" || export LC_ALL="C.UTF-8"
# PATH fijo del sistema (VC_INSTALADOR_PRUEBA solo se usa en las pruebas automáticas del instalador)
export PATH="${VC_INSTALADOR_PRUEBA:+$VC_INSTALADOR_PRUEBA:}/usr/bin:/bin:/usr/sbin:/sbin"

APP_NOMBRE="Valoración Cursos"
APP_BUNDLE="Valoración Cursos.app"
EJECUTABLE="Valoracion Cursos"
BUNDLE_ID="es.rrhh.valoracioncursos"
UV_VERSION="0.13.10"

# --- Rutas del propio instalador -------------------------------------------------
# RECURSOS: carpeta de este script (con progreso.js e icono.icns).
# PROYECTO: la carpeta del proyecto, la primera que contenga app.py subiendo desde aquí.
RECURSOS="$(cd "$(dirname "$0")" && pwd)"
PROYECTO=""
d="$RECURSOS"
for _ in 1 2 3 4; do
    if [ -f "$d/app.py" ] && [ -d "$d/valoracion" ]; then PROYECTO="$d"; break; fi
    d="$(dirname "$d")"
done

# --- Registro ----------------------------------------------------------------------
LOGDIR="$HOME/Library/Logs/ValoracionCursos"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/instalacion-$(date +%Y%m%d-%H%M%S).log"
ls -1t "$LOGDIR"/instalacion-*.log 2>/dev/null | tail -n +11 | while read -r viejo; do rm -f "$viejo"; done
exec >>"$LOG" 2>&1
echo "== Instalación de $APP_NOMBRE · $(date) =="
sw_vers 2>/dev/null; uname -m; echo "Instalador: $RECURSOS · Proyecto: ${PROYECTO:-no encontrado}"

# --- Estado compartido con la ventana de progreso ----------------------------------
ESTADO="$(mktemp "${TMPDIR:-/tmp}/vc_instalador.XXXXXX")" || exit 1
CANCELAR="$ESTADO.cancelar"
rm -f "$CANCELAR"
VENTANA_PID=""
VENTANA_COMPROBADA=0
FASE="la preparación"
NUEVO_TMP=""; ANTERIOR_TMP=""; DEST=""

ULTIMO_MSG=""
estado() {  # estado <porcentaje> <mensaje>
    printf '%s|%s\n' "$1" "$2" > "$ESTADO.tmp" && mv -f "$ESTADO.tmp" "$ESTADO"
    if [ "$2" != "$ULTIMO_MSG" ]; then
        ULTIMO_MSG="$2"
        echo "[$(date +%H:%M:%S)] $1 % · $2"
        # Sin ventana (no se pudo abrir): un aviso discreto en cada paso
        if [ "$VENTANA_COMPROBADA" = 1 ] && { [ -z "$VENTANA_PID" ] || ! kill -0 "$VENTANA_PID" 2>/dev/null; }; then
            notificar "$2"
        fi
    fi
}

notificar() {
    osascript - "$1" <<'OSA' >/dev/null 2>&1
on run argv
    display notification (item 1 of argv) with title "Valoración Cursos"
end run
OSA
}

dialogo_error() {  # dialogo_error <mensaje>
    osascript - "$1" "$LOG" <<'OSA' >/dev/null 2>&1
on run argv
    set msg to item 1 of argv
    set registro to item 2 of argv
    set r to display alert "No se ha podido instalar Valoración Cursos" message msg & return & return & "La versión que tuvieras instalada sigue funcionando. El detalle está en el registro." as critical buttons {"Ver registro", "Cerrar"} default button "Cerrar"
    if button returned of r is "Ver registro" then do shell script "open -e " & quoted form of registro
end run
OSA
}

limpiar() {
    [ -n "$NUEVO_TMP" ] && [ -d "$NUEVO_TMP" ] && rm -rf "$NUEVO_TMP"
    [ -n "${BLOQUEO_DIR:-}" ] && rmdir "$BLOQUEO_DIR" 2>/dev/null
    rm -f "$ESTADO" "$ESTADO.tmp" "$CANCELAR"
}

fallo() {  # fallo <mensaje comprensible>
    echo "ERROR en $FASE: $1"
    # Si el fallo llega en mitad de la sustitución, se restaura la versión anterior
    if [ -n "$ANTERIOR_TMP" ] && [ -d "$ANTERIOR_TMP" ] && [ ! -d "$DEST/$APP_BUNDLE" ]; then
        mv "$ANTERIOR_TMP" "$DEST/$APP_BUNDLE" && echo "Versión anterior restaurada."
    fi
    printf 'ERROR|%s\n' "$1" > "$ESTADO"
    sleep 0.6
    [ -n "$VENTANA_PID" ] && kill "$VENTANA_PID" 2>/dev/null
    if [ -f "$CANCELAR" ]; then
        notificar "Instalación cancelada. No se ha cambiado nada."
    else
        dialogo_error "$1"
    fi
    limpiar
    exit 1
}

# ejecutar <pct_inicio> <pct_fin> <mensaje> <orden...>
# Ejecuta una orden larga en segundo plano, avanza la barra poco a poco y atiende "Cancelar".
ejecutar() {
    local ini="$1" fin="$2" msg="$3"; shift 3
    echo "\$ $*"
    "$@" &
    local pid=$! t=0 pct
    while kill -0 "$pid" 2>/dev/null; do
        if [ -f "$CANCELAR" ]; then
            kill "$pid" 2>/dev/null; pkill -P "$pid" 2>/dev/null; wait "$pid" 2>/dev/null
            fallo "Instalación cancelada."
        fi
        sleep 1; t=$((t + 1))
        # avance asintótico dentro del tramo (nunca llega al final hasta que termina)
        pct=$(awk -v a="$ini" -v b="$fin" -v t="$t" 'BEGIN{printf "%.0f", a + (b - a) * (1 - exp(-t / 45.0)) * 0.95}')
        estado "$pct" "$msg"
    done
    wait "$pid"
}

comprobar_cancelar() { [ -f "$CANCELAR" ] && fallo "Instalación cancelada."; return 0; }

# --- Una sola instalación a la vez ---------------------------------------------------
BLOQUEO_DIR="${TMPDIR:-/tmp}/valoracion_cursos_instalando.lock"
if ! mkdir "$BLOQUEO_DIR" 2>/dev/null; then
    if [ -n "$(find "$BLOQUEO_DIR" -maxdepth 0 -mmin +60 2>/dev/null)" ]; then
        rmdir "$BLOQUEO_DIR"; mkdir "$BLOQUEO_DIR"
    else
        BLOQUEO_DIR=""
        notificar "Ya hay una instalación en curso."
        exit 0
    fi
fi
trap 'limpiar' EXIT

# --- Ventana de progreso -----------------------------------------------------------------
estado 1 "Preparando la instalación…"
ICONO="$RECURSOS/icono.icns"; [ -f "$ICONO" ] || ICONO="${PROYECTO:-$RECURSOS}/icono.icns"
osascript -l JavaScript "$RECURSOS/progreso.js" "$ESTADO" "$ICONO" "Instalar $APP_NOMBRE" >/dev/null 2>>"$LOG" &
VENTANA_PID=$!
sleep 1.5
kill -0 "$VENTANA_PID" 2>/dev/null || { echo "Aviso: la ventana de progreso no se pudo abrir; se usarán notificaciones."; VENTANA_PID=""; notificar "Instalando $APP_NOMBRE. Te avisaré al terminar."; }
VENTANA_COMPROBADA=1

# --- Requisitos -----------------------------------------------------------------------------
FASE="la comprobación de requisitos"
[ "$(uname -m)" = "arm64" ] || fallo "Esta versión necesita un Mac con chip Apple (M1 o posterior)."
MACOS_VER="$(sw_vers -productVersion)"
MACOS_MAYOR="$(echo "$MACOS_VER" | cut -d. -f1)"; MACOS_MENOR="$(echo "$MACOS_VER" | cut -d. -f2)"
if [ "${MACOS_MAYOR:-0}" -lt 14 ] || { [ "$MACOS_MAYOR" -eq 14 ] && [ "${MACOS_MENOR:-0}" -lt 4 ]; }; then
    fallo "Se necesita macOS 14.4 Sonoma o posterior (este Mac tiene $MACOS_VER)."
fi
curl -sSfI --max-time 15 https://pypi.org/simple/pip/ >/dev/null || fallo "No hay conexión a Internet. La primera instalación necesita descargar Python y las librerías (unos 300 MB)."

# --- Carpeta de trabajo ------------------------------------------------------------------
# La carpeta del proyecto (donde está este instalador). Si no se puede escribir en ella (p. ej.
# una carpeta de red de solo lectura), se trabaja con una copia en ~/Library/Application Support.
FASE="la preparación de la carpeta de trabajo"
[ -n "$PROYECTO" ] || fallo "No se encuentra el código de la aplicación. Descomprime de nuevo el ZIP completo y abre el instalador desde la carpeta descomprimida."
# Lo descargado de Internet lleva la marca de cuarentena; se quita para que no pase a la app compilada
xattr -dr com.apple.quarantine "$PROYECTO" 2>/dev/null || true
if [ -w "$PROYECTO" ]; then
    TRABAJO="$PROYECTO"
else
    TRABAJO="$HOME/Library/Application Support/ValoracionCursos/compilacion"
    mkdir -p "$TRABAJO"
    rsync -a --delete --exclude ".herramientas" --exclude ".venv" --exclude ".compilacion" --exclude "*.dmg" \
        "$PROYECTO/" "$TRABAJO/" || fallo "No se pudo preparar la carpeta de trabajo."
fi
echo "Carpeta de trabajo: $TRABAJO"
cd "$TRABAJO" || fallo "No se puede acceder a la carpeta de trabajo."
LIBRE_KB="$(df -k "$TRABAJO" | awk 'NR==2{print $4}')"
[ "${LIBRE_KB:-0}" -ge 3000000 ] || fallo "No hay espacio suficiente en el disco (se necesitan unos 3 GB libres)."
HERR="$TRABAJO/.herramientas"
COMP="$TRABAJO/.compilacion"
mkdir -p "$HERR/bin" "$COMP"
export UV_PYTHON_INSTALL_DIR="$HERR/python" UV_CACHE_DIR="$HERR/cache" UV_PYTHON_PREFERENCE=only-managed \
       UV_NO_CONFIG=1 UV_NO_PROGRESS=1 UV_LINK_MODE=copy
PY_VERSION="$(tr -d '[:space:]' < "$TRABAJO/.python-version")"
VERSION_APP="$(sed -n 's/^version = "\(.*\)"/\1/p' "$TRABAJO/pyproject.toml" | head -1)"

# --- 1. uv -------------------------------------------------------------------------------------
FASE="la descarga de uv"
UV="$HERR/bin/uv"
if ! [ -x "$UV" ] || [ "$("$UV" --version 2>/dev/null | awk '{print $2}')" != "$UV_VERSION" ]; then
    estado 5 "Descargando el gestor de Python (uv $UV_VERSION)…"
    URL="https://github.com/astral-sh/uv/releases/download/$UV_VERSION/uv-aarch64-apple-darwin.tar.gz"
    T="$(mktemp -d)"
    curl -fsSL --retry 3 -o "$T/uv.tar.gz" "$URL" && curl -fsSL --retry 3 -o "$T/uv.sha256" "$URL.sha256" \
        || fallo "No se pudo descargar uv. Revisa la conexión a Internet."
    ( cd "$T" && shasum -a 256 -c <(awk '{print $1"  uv.tar.gz"}' uv.sha256) ) || fallo "La descarga de uv está dañada (no coincide su huella SHA-256)."
    tar -xzf "$T/uv.tar.gz" -C "$T" && cp "$T"/uv-aarch64-apple-darwin/uv "$UV" && chmod +x "$UV" || fallo "No se pudo preparar uv."
    rm -rf "$T"
fi
comprobar_cancelar

# --- 2. Python aislado ---------------------------------------------------------------------------
FASE="la descarga de Python $PY_VERSION"
ejecutar 10 28 "Descargando Python $PY_VERSION (aislado, solo para esta app)…" \
    "$UV" python install "$PY_VERSION" || fallo "No se pudo descargar Python $PY_VERSION."
VENV="$TRABAJO/.venv"
if ! [ -x "$VENV/bin/python" ] || [ "$("$VENV/bin/python" -c 'import platform;print(platform.python_version())' 2>/dev/null)" != "$PY_VERSION" ]; then
    rm -rf "$VENV"
    "$UV" venv --python "$PY_VERSION" "$VENV" || fallo "No se pudo crear el entorno de Python."
fi
comprobar_cancelar

# --- 3. Dependencias (versiones exactas con huella) ---------------------------------------------------
FASE="la instalación de las librerías"
ejecutar 30 55 "Instalando las librerías (Qt, PDF, OCR de Apple, Excel)…" \
    "$UV" pip install --python "$VENV/bin/python" --require-hashes -r "$TRABAJO/requirements-macos.lock" \
    || fallo "No se pudieron instalar las librerías. Revisa la conexión a Internet."
comprobar_cancelar

# --- 4. Compilación ----------------------------------------------------------------------------------
FASE="la compilación"
rm -rf "$COMP/build" "$COMP/dist"
ejecutar 56 80 "Compilando la aplicación…" \
    "$VENV/bin/python" -m PyInstaller --noconfirm --clean --log-level WARN \
    --distpath "$COMP/dist" --workpath "$COMP/build" ValoracionCursos.spec || fallo "La compilación ha fallado."
APP_NUEVA="$COMP/dist/$APP_BUNDLE"
[ -x "$APP_NUEVA/Contents/MacOS/$EJECUTABLE" ] || fallo "La compilación no ha generado la aplicación."
comprobar_cancelar

# --- 5. Autoprueba ----------------------------------------------------------------------------------------
FASE="la autoprueba"
estado 81 "Comprobando que todo funciona (OCR de Apple, PDF, Excel y ventana)…"
QT_QPA_PLATFORM=offscreen "$APP_NUEVA/Contents/MacOS/$EJECUTABLE" --selftest || fallo "La autoprueba de la aplicación ha fallado."
comprobar_cancelar

# --- 6. Firma local (ad hoc) -------------------------------------------------------------------------------
FASE="la firma"
estado 85 "Firmando la aplicación en este Mac…"
xattr -cr "$APP_NUEVA"
codesign --force --deep --sign - "$APP_NUEVA" || fallo "No se pudo firmar la aplicación."
codesign --verify --deep --strict "$APP_NUEVA" || echo "Aviso: la verificación estricta de la firma informa de incidencias (la app ya ha superado la autoprueba)."

# --- 7. Instalación en Aplicaciones (sustitución atómica) -----------------------------------------------
FASE="la instalación en Aplicaciones"
printf 'BLOQUEO|%s\n' "Instalando en Aplicaciones…" > "$ESTADO"
echo "[$(date +%H:%M:%S)] Instalando en Aplicaciones"
DEST="/Applications"
if ! [ -w "$DEST" ]; then DEST="$HOME/Applications"; mkdir -p "$DEST"; fi
# Cerrar la app si está abierta (guarda su trabajo al cerrarse)
osascript -e "if application id \"$BUNDLE_ID\" is running then tell application id \"$BUNDLE_ID\" to quit" >/dev/null 2>&1
for _ in $(seq 1 15); do pgrep -f "Cursos.app/Contents/MacOS/$EJECUTABLE" >/dev/null || break; sleep 1; done
pkill -f "Cursos.app/Contents/MacOS/$EJECUTABLE" 2>/dev/null
NUEVO_TMP="$DEST/.Valoracion Cursos.nuevo.app"
ANTERIOR_TMP="$DEST/.Valoracion Cursos.anterior.app"
rm -rf "$NUEVO_TMP" "$ANTERIOR_TMP"
ditto "$APP_NUEVA" "$NUEVO_TMP" || fallo "No se pudo copiar la aplicación a $DEST."
if [ -d "$DEST/$APP_BUNDLE" ]; then
    mv "$DEST/$APP_BUNDLE" "$ANTERIOR_TMP" || fallo "No se pudo sustituir la versión anterior (¿está abierta?)."
fi
mv "$NUEVO_TMP" "$DEST/$APP_BUNDLE" || fallo "No se pudo colocar la nueva versión en $DEST."
NUEVO_TMP=""
rm -rf "$ANTERIOR_TMP"; ANTERIOR_TMP=""
# Copia antigua en la carpeta personal (versiones 1.x)
if [ "$DEST" = "/Applications" ] && [ -d "$HOME/Applications/$APP_BUNDLE" ]; then
    rm -rf "$HOME/Applications/$APP_BUNDLE" && echo "Eliminada la copia antigua de ~/Applications."
fi
FINAL="$DEST/$APP_BUNDLE"
touch "$FINAL"

# --- 8. Launchpad y Spotlight ---------------------------------------------------------------------------------
estado 92 "Registrando la app en Launchpad y Spotlight…"
LSREG="/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"
[ -x "$LSREG" ] && "$LSREG" -f "$FINAL"
mdimport "$FINAL" 2>/dev/null

# --- 9. Instalador .dmg para reinstalar o compartir --------------------------------------------------------
FASE="la creación del .dmg"
estado 95 "Creando el instalador .dmg para reinstalar o compartir…"
DMG="$TRABAJO/Valoración Cursos $VERSION_APP.dmg"
DMG_DIR="$(mktemp -d)/Valoración Cursos"
mkdir -p "$DMG_DIR"
ditto "$APP_NUEVA" "$DMG_DIR/$APP_BUNDLE"
ln -s /Applications "$DMG_DIR/Aplicaciones"
rm -f "$DMG"
if ! hdiutil create -quiet -volname "Valoración Cursos $VERSION_APP" -srcfolder "$DMG_DIR" -ov -format UDZO "$DMG"; then
    echo "Aviso: no se pudo crear el .dmg (la app sí está instalada)."; DMG=""
fi
rm -rf "$(dirname "$DMG_DIR")"

# --- 10. Fin -------------------------------------------------------------------------------------------------------
FASE="el final"
echo "Instalada en: $FINAL · dmg: ${DMG:-ninguno}"
printf 'FIN|%s\n' "Instalación completada. Abriendo Valoración Cursos…" > "$ESTADO"
notificar "Instalación completada (versión $VERSION_APP). Ya está en Aplicaciones y en Launchpad."
open "$FINAL"
# Dar tiempo a la ventana para mostrar "completada" (como mucho 10 s; nunca se queda esperando)
for _ in $(seq 1 20); do
    { [ -n "$VENTANA_PID" ] && kill -0 "$VENTANA_PID" 2>/dev/null; } || break
    sleep 0.5
done
[ -n "$VENTANA_PID" ] && kill "$VENTANA_PID" 2>/dev/null
echo "== Fin correcto · $(date) =="
exit 0
