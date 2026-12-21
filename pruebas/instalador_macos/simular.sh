#!/bin/bash
# Prueba del instalador de macOS en Linux: se ejecuta el instalar.sh REAL sustituyendo sólo las
# herramientas exclusivas de macOS (osascript, codesign, hdiutil, ditto…) por simulaciones que
# registran lo que reciben. La autoprueba de la app es real (Python 3.15 del entorno de pruebas).
# Uso: simular.sh <escenario: exito|paquete|fallo_autoprueba|fallo_instalada|fallo_primera|cancelar|incompleto> <python_315_con_dependencias>
set -u
ESC="$1"; PYREAL="$2"
AQUI="$(cd "$(dirname "$0")" && pwd)"
PROYECTO="$(cd "$AQUI/../.." && pwd)"
VERSION_APP="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$PROYECTO/valoracion/__init__.py" | head -1)"
RAIZ="$(mktemp -d /tmp/vc_sim_XXXX)"
STUB="$RAIZ/stubs"; mkdir -p "$STUB" "$RAIZ/home/Applications"
REG="$RAIZ/llamadas.log"; : > "$REG"
export HOME="$RAIZ/home" TMPDIR="$RAIZ/tmp"; mkdir -p "$TMPDIR"

# --- Proyecto + instalador tal como irán en el ZIP descomprimido ---
BASE="$RAIZ/Descargas/Valoracion Cursos $VERSION_APP (macOS)"
mkdir -p "$BASE/instalador/macos"
cp "$PROYECTO/instalador/macos/instalar.sh" "$PROYECTO/instalador/macos/progreso.js" "$BASE/instalador/macos/"
cp "$PROYECTO/instalador/macos/Instalar Valoración Cursos.applescript" "$BASE/"
if [[ "$ESC" = paquete || "$ESC" = fallo_instalada || "$ESC" = fallo_primera ]]; then
    # Paquete de entrega: trae la app precompilada (sin código fuente ni dependencias de compilación)
    printf '%s\n' "$VERSION_APP" > "$BASE/instalador/macos/VERSION"
    cp "$PROYECTO/icono.icns" "$BASE/instalador/macos/"
    m="$BASE/instalador/macos/app/Valoración Cursos.app/Contents/MacOS"
    mkdir -p "$m"
    printf '#!/bin/bash\nif [[ "$SIM_FALLO" = instalada && "$0" = "$HOME/Applications/"* ]]; then exit 1; fi\n[ "$SIM_FALLO" = autoprueba ] && { echo "SELFTEST FALLO: simulado"; exit 1; }\ncd "%s" && exec "%s" app.py "$@"\n' "$PROYECTO" "$PYREAL" > "$m/Valoracion Cursos"
    chmod +x "$m/Valoracion Cursos"
else
    for f in app.py valoracion comun_spec.py ValoracionCursos.spec requirements.txt requirements-macos.lock pyproject.toml .python-version icono.icns icono.png; do
        cp -R "$PROYECTO/$f" "$BASE/"
    done
    [ "$ESC" = "incompleto" ] && rm -f "$BASE/app.py"
fi
# Versión anterior instalada (debe sustituirse sólo si todo va bien)
if [ "$ESC" != fallo_primera ]; then
mkdir -p "$HOME/Applications/Valoración Cursos.app/Contents"; echo "1.6" > "$HOME/Applications/Valoración Cursos.app/VERSION_ANTERIOR"
fi

# --- Simulaciones de herramientas de macOS ---
mk() { printf '#!/bin/bash\n%s\n' "$2" > "$STUB/$1"; chmod +x "$STUB/$1"; }
TESS_BIN="$(command -v tesseract 2>/dev/null || true)"
[ -n "$TESS_BIN" ] && ln -s "$TESS_BIN" "$STUB/tesseract"
mk uname 'if [ "${1:-}" = "-m" ]; then echo arm64; else /bin/uname "$@"; fi'
mk sw_vers 'if [ "${1:-}" = "-productVersion" ]; then echo 27.1; else printf "ProductName:\tmacOS\nProductVersion:\t27.1\n"; fi'
mk codesign "echo \"codesign \$*\" >> '$REG'"
mk xattr "echo \"xattr \$*\" >> '$REG'"
mk mdimport "echo \"mdimport \$*\" >> '$REG'"
mk open "echo \"open \$*\" >> '$REG'"
mk ditto 'args=(); for a in "$@"; do case "$a" in --noqtn) ;; *) args+=("$a");; esac; done; mkdir -p "$(dirname "${args[1]}")"; cp -R "${args[0]}" "${args[1]}"'
mk rsync 'args=(); salta=0; for a in "$@"; do if [ $salta = 1 ]; then salta=0; continue; fi; case "$a" in --exclude) salta=1;; -*) ;; *) args+=("$a");; esac; done; mkdir -p "${args[1]}"; cp -a "${args[0]}". "${args[1]}"'
mk hdiutil "echo \"hdiutil \$*\" >> '$REG'; for a in \"\$@\"; do last=\"\$a\"; done; echo DMG > \"\$last\""
# curl: comprobación de red, descarga de uv (paquete simulado) y su huella
cat > "$STUB/curl" <<EOF
#!/bin/bash
echo "curl \$*" >> '$REG'
out=""; prev=""; for a in "\$@"; do [ "\$prev" = "-o" ] && out="\$a"; prev="\$a"; done
case "\$out" in
  *uv.tar.gz) d=\$(mktemp -d); mkdir -p "\$d/uv-aarch64-apple-darwin"; cp '$STUB/uv_simulado' "\$d/uv-aarch64-apple-darwin/uv"; tar -czf "\$out" -C "\$d" uv-aarch64-apple-darwin ;;
  *uv.sha256) sha256sum "\$(dirname "\$out")/uv.tar.gz" | awk '{print \$1"  uv-aarch64-apple-darwin.tar.gz"}' > "\$out" ;;
esac
exit 0
EOF
chmod +x "$STUB/curl"
# uv simulado: crea el entorno con un python que delega en el Python 3.15 real de pruebas
cat > "$STUB/uv_simulado" <<EOF
#!/bin/bash
echo "uv \$*" >> '$REG'
case "\$1" in
  --version) echo "uv 0.13.10";;
  python) sleep 2;;
  venv) d="\${@: -1}"; mkdir -p "\$d/bin"; cat > "\$d/bin/python" <<'PY'
#!/bin/bash
if [ "\$1" = "-m" ] && [ "\$2" = "PyInstaller" ]; then
  dist=""; prev=""; for a in "\$@"; do [ "\$prev" = "--distpath" ] && dist="\$a"; prev="\$a"; done
  m="\$dist/Valoración Cursos.app/Contents/MacOS"; mkdir -p "\$m"
  printf '#!/bin/bash\n[ "\$SIM_FALLO" = autoprueba ] && { echo "SELFTEST FALLO: simulado"; exit 1; }\ncd "%s" && exec "%s" app.py "\$@"\n' "\$PWD" "PYREAL" > "\$m/Valoracion Cursos"
  sed -i "s|PYREAL|\$SIM_PYREAL|" "\$m/Valoracion Cursos"; chmod +x "\$m/Valoracion Cursos"; sleep 2; exit 0
fi
exec "\$SIM_PYREAL" "\$@"
PY
  chmod +x "\$d/bin/python";;
  pip) sleep 3; [ "\$SIM_FALLO" = pip ] && exit 1; exit 0;;
esac
EOF
chmod +x "$STUB/uv_simulado"
# osascript: ventana de progreso simulada (lee el archivo de estado) y diálogos/avisos registrados
cat > "$STUB/osascript" <<EOF
#!/bin/bash
if [ "\$1" = "-l" ]; then
  est="\$4"; vistos=""
  while true; do
    l="\$(cat "\$est" 2>/dev/null)"
    if [ -n "\$l" ] && [ "\$l" != "\$vistos" ]; then echo "VENTANA \$l" >> '$REG'; vistos="\$l"; fi
    if [ -n "\${SIM_CANCELAR_EN:-}" ] && [[ "\$l" == *"\$SIM_CANCELAR_EN"* ]]; then echo 1 > "\$est.cancelar"; fi
    case "\$l" in FIN*|ERROR*|CANCELADO*|SALIR*) break;; esac
    sleep 0.2
  done; exit 0
fi
if [ "\$1" = "-" ]; then shift; echo "APPLESCRIPT \$* :: \$(cat | tr '\n' ' ' | cut -c1-120)" >> '$REG'; exit 0; fi
echo "osascript \$*" >> '$REG'
EOF
chmod +x "$STUB/osascript"

export VC_INSTALADOR_PRUEBA="$STUB" SIM_PYREAL="$PYREAL" SIM_FALLO="" SIM_CANCELAR_EN="" QT_QPA_PLATFORM=offscreen
case "$ESC" in
  fallo_autoprueba) SIM_FALLO=autoprueba;;
  fallo_instalada|fallo_primera) SIM_FALLO=instalada;;
  cancelar) SIM_CANCELAR_EN="Instalando las librerías";;
esac
export SIM_FALLO SIM_CANCELAR_EN
# El script del Editor de Scripts hace: nohup /bin/bash instalador/macos/instalar.sh & (se reproduce aquí en primer plano)
/bin/bash "$BASE/instalador/macos/instalar.sh"; CODIGO=$?

echo "ESCENARIO=$ESC"
echo "CODIGO=$CODIGO"
echo "RAIZ=$RAIZ"
APP_FINAL="$HOME/Applications/Valoración Cursos.app"
echo "APP_ANTERIOR_INTACTA=$([ -f "$APP_FINAL/VERSION_ANTERIOR" ] && echo si || echo no)"
echo "APP_NUEVA_INSTALADA=$([ -x "$APP_FINAL/Contents/MacOS/Valoracion Cursos" ] && echo si || echo no)"
echo "RESTOS_TEMPORALES=$(ls -A "$HOME/Applications" | grep -c '^\.')"
echo "DMG=$(find "$RAIZ" -name '*.dmg' | head -1)"
echo "REGISTRO=$(ls "$HOME/Library/Logs/ValoracionCursos/" 2>/dev/null | head -1)"
echo "--- ventana:"; grep '^VENTANA' "$REG" | cut -c1-120
echo "--- avisos y diálogos:"; grep -E '^APPLESCRIPT|^open|^osascript -e|^codesign' "$REG" | cut -c1-160

# Comprobaciones automáticas. Un escenario fallido debe devolver error al lanzador.
set -e
case "$ESC" in
  exito|paquete)
    test "$CODIGO" = 0
    test -x "$APP_FINAL/Contents/MacOS/Valoracion Cursos"
    test ! -f "$APP_FINAL/VERSION_ANTERIOR"
    test -s "$BASE/Valoración Cursos $VERSION_APP.dmg"
    grep -q '^VENTANA FIN' "$REG"
    ;;
  fallo_primera)
    test "$CODIGO" != 0
    test ! -d "$APP_FINAL"
    grep -q 'ERROR en la comprobación de la app instalada' "$HOME"/Library/Logs/ValoracionCursos/instalacion-*.log
    ;;
  cancelar|incompleto|fallo_autoprueba|fallo_instalada)
    test "$CODIGO" != 0
    test -f "$APP_FINAL/VERSION_ANTERIOR"
    if [ "$ESC" = cancelar ]; then grep -q '^VENTANA CANCELADO' "$REG"; else grep -q '^VENTANA ERROR' "$REG"; fi
    if [ "$ESC" = fallo_instalada ]; then grep -q 'Versión anterior restaurada' "$HOME"/Library/Logs/ValoracionCursos/instalacion-*.log; fi
    ;;
  *) exit 2 ;;
esac
test -z "$(ls -A "$HOME/Applications" | grep '^\.')"
if [ "$ESC" = paquete ]; then ! grep -Eq '^(curl|uv) ' "$REG" || exit 1; fi
echo "CORRECTO $ESC"
