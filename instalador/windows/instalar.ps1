#requires -version 5.1
<#
  Valoración de Cursos · instalador para Windows (sin consola ni administrador)

  Autor: Fernando Jesús Hernández Ruiz, Técnico de Administración General,
         Ayuntamiento de Benalmádena.

  Se abre con doble clic en "Instalar Valoracion Cursos.cmd".
  Dos modos automáticos:
   · PAQUETE (ZIP de la versión): trae la app ya compilada y probada en GitHub
     (instalador\app\Valoracion Cursos\). Desbloquea los archivos (SmartScreen), pasa la
     autoprueba y el OCR de este Windows, la instala en %LOCALAPPDATA%\Programs, crea los
     accesos, asocia .vcursos y registra la desinstalación. Sin Internet y en segundos.
   · CÓDIGO (carpeta del proyecto): descarga uv y Python 3.15 aislados, instala dependencias
     con huellas verificadas, compila con PyInstaller, pasa la autoprueba e instala igual.

  Ajustes y autoguardado: %APPDATA%\ValoracionCursos (se conservan).
  Registro: %LOCALAPPDATA%\ValoracionCursos\Logs\ultima-instalacion.log

  Uso avanzado:  instalar.ps1 [-SoloCompilar] [-SinVentana] [-Escritorio] [-Desinstalar]
#>
[CmdletBinding()]
param(
    [switch]$Trabajador,
    [string]$Progreso,
    [string]$Registro,
    [string]$Cancelar,
    [switch]$SoloCompilar,
    [switch]$SinVentana,
    [switch]$Escritorio,
    [switch]$Desinstalar
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
Set-StrictMode -Version 2

$DIR_INST = $PSScriptRoot
$YO = $PSCommandPath
$APP = 'Valoración Cursos'
$CARPETA_APP = 'Valoracion Cursos'
$EJECUTABLE = 'Valoracion Cursos.exe'
$AUTOR = 'Fernando Jesús Hernández Ruiz, Técnico de Administración General, Ayuntamiento de Benalmádena'
$UV_VERSION = '0.13.10'
$CLAVE_DESINSTALAR = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ValoracionCursos'
$DESTINO_BASE = Join-Path $env:LOCALAPPDATA 'Programs'
$DESTINO = Join-Path $DESTINO_BASE $CARPETA_APP
$LOGS = Join-Path $env:LOCALAPPDATA 'ValoracionCursos\Logs'
$ACCESO_MENU = Join-Path ([Environment]::GetFolderPath('Programs')) "$APP.lnk"
$ACCESO_ESCRITORIO = Join-Path ([Environment]::GetFolderPath('Desktop')) "$APP.lnk"
$INVARIANTE = [Globalization.CultureInfo]::InvariantCulture

# Localiza la carpeta del proyecto (con app.py) y la del paquete (un nivel por encima de instalador\)
$PROYECTO = ''
$d = $DIR_INST
for ($i = 0; $i -lt 4; $i++) {
    if ((Test-Path -LiteralPath (Join-Path $d 'app.py')) -and (Test-Path -LiteralPath (Join-Path $d 'valoracion'))) {
        $PROYECTO = $d
        break
    }
    $padre = Split-Path -Parent $d
    if (-not $padre -or $padre -eq $d) { break }
    $d = $padre
}
$RAIZ_PAQUETE = if ($PROYECTO) { $PROYECTO } else { Split-Path -Parent $DIR_INST }
$APP_PRE = Join-Path $DIR_INST "app\$CARPETA_APP"
$ES_PAQUETE = (-not $SoloCompilar) -and (Test-Path -LiteralPath (Join-Path $APP_PRE $EJECUTABLE))

function Leer-Version {
    $verFile = Join-Path $DIR_INST 'VERSION'
    if (Test-Path -LiteralPath $verFile) {
        $v = ([IO.File]::ReadAllText($verFile)).Trim()
        if ($v) { return $v }
    }
    if ($PROYECTO) {
        $init = Join-Path $PROYECTO 'valoracion\__init__.py'
        if (Test-Path -LiteralPath $init) {
            $m = Select-String -LiteralPath $init -Pattern '__version__\s*=\s*"([^"]+)"' | Select-Object -First 1
            if ($m) { return $m.Matches[0].Groups[1].Value }
        }
    }
    return ''
}
$VERSION = Leer-Version

function Ruta-Icono {
    foreach ($c in @((Join-Path $DIR_INST 'icono.ico'), (Join-Path $RAIZ_PAQUETE 'icono.ico'))) {
        if ($c -and (Test-Path -LiteralPath $c)) { return $c }
    }
    return ''
}

# =====================================================================================
#  Desinstalación (también disponible con -Desinstalar)
# =====================================================================================
function Quitar-Instalacion {
    Get-Process -Name 'Valoracion Cursos' -ErrorAction SilentlyContinue | ForEach-Object {
        Fallar 'Guarda el trabajo y cierra Valoración Cursos antes de continuar.'
    }
    foreach ($ruta in @($ACCESO_MENU, $ACCESO_ESCRITORIO)) {
        if (Test-Path -LiteralPath $ruta) { Remove-Item -LiteralPath $ruta -Force }
    }
    foreach ($k in @('HKCU:\Software\Classes\.vcursos', 'HKCU:\Software\Classes\ValoracionCursos.Proyecto', $CLAVE_DESINSTALAR)) {
        if (Test-Path $k) { Remove-Item $k -Recurse -Force }
    }
    if (Test-Path -LiteralPath $DESTINO) { Remove-Item -LiteralPath $DESTINO -Recurse -Force }
}

# =====================================================================================
#  TRABAJADOR: hace el trabajo en segundo plano y escribe el progreso en un archivo
#  Protocolo:  PASO|n|total|texto   FIN|OK|ruta|avisos   FIN|ERROR|mensaje   FIN|CANCELADO
# =====================================================================================
$script:paso = 0
$script:total = if ($ES_PAQUETE) { 5 } elseif ($SoloCompilar) { 7 } else { 10 }
$script:avisos = New-Object System.Collections.Generic.List[string]
$script:retirada = $false      # la versión anterior se ha apartado a .anterior
$script:colocada = $false      # la nueva versión se ha colocado en $DESTINO
$script:terminada = $false     # instalación verificada y completada
$script:Trabajo = $RAIZ_PAQUETE

function Limpiar([string]$t) { return (($t -replace '[\r\n|]+', ' ').Trim()) }
function Progreso([string]$linea) {
    if ($Progreso) { [IO.File]::AppendAllText($Progreso, $linea + "`r`n", [Text.Encoding]::UTF8) }
}
function Log([string]$t) {
    if ($Registro) { [IO.File]::AppendAllText($Registro, $t + "`r`n", [Text.Encoding]::UTF8) }
    if ($SinVentana) { Write-Host $t }
}
function Paso([string]$t) {
    $script:paso++
    Progreso "PASO|$($script:paso)|$($script:total)|$t"
    Log ''
    Log ("[{0}/{1}] {2}   ({3:HH:mm:ss})" -f $script:paso, $script:total, $t, (Get-Date))
}
function Ok([string]$t) { Log "    OK  $t" }
function Aviso([string]$t) { Log "    !   $t"; $script:avisos.Add($t) }
function Fallar([string]$t) { throw (New-Object System.ApplicationException $t) }
function Comprobar-Cancelacion {
    if ($Cancelar -and (Test-Path -LiteralPath $Cancelar)) { throw (New-Object System.OperationCanceledException 'cancelado') }
}
function Citar([string]$a) {
    if ($a -eq '') { return '""' }
    if ($a -notmatch '[\s"]') { return $a }
    return '"' + ($a -replace '(\\*)"', '$1$1\"' -replace '(\\+)$', '$1$1') + '"'
}

function Ejecutar {
    param([string]$Programa, [string[]]$Argumentos, [string]$SiFalla, [switch]$SinComprobar)
    Comprobar-Cancelacion
    $linea = ($Argumentos | ForEach-Object { Citar $_ }) -join ' '
    Log "    > $(Split-Path $Programa -Leaf) $linea"
    $tmp = Join-Path $env:TEMP ('vc-' + [guid]::NewGuid().ToString('N'))
    $wd = if (Test-Path -LiteralPath $script:Trabajo) { $script:Trabajo } else { $env:TEMP }
    $opciones = @{}
    if ($linea) { $opciones.ArgumentList = $linea }
    $p = Start-Process -FilePath $Programa @opciones -WorkingDirectory $wd -NoNewWindow `
        -PassThru -RedirectStandardOutput "$tmp.out" -RedirectStandardError "$tmp.err"
    $null = $p.Handle   # necesario en PowerShell 5.1 para poder leer ExitCode al terminar
    $cancelado = $false
    while (-not $p.WaitForExit(400)) {
        if ($Cancelar -and (Test-Path -LiteralPath $Cancelar)) {
            & taskkill.exe /T /F /PID $p.Id 2>&1 | Out-Null
            $p.WaitForExit()
            $cancelado = $true
            break
        }
    }
    $salida = ''; $errores = ''
    foreach ($f in @("$tmp.out", "$tmp.err")) {
        if (Test-Path -LiteralPath $f) {
            $texto = [IO.File]::ReadAllText($f)
            if ($f -like '*.out') { $salida = $texto } else { $errores = $texto }
            if ($texto.Trim()) { Log (($texto.TrimEnd() -split "`r?`n" | ForEach-Object { "      $_" }) -join "`r`n") }
            Remove-Item -LiteralPath $f -Force -ErrorAction SilentlyContinue
        }
    }
    if ($cancelado) { throw (New-Object System.OperationCanceledException 'cancelado') }
    if (-not $SinComprobar -and $p.ExitCode -ne 0) {
        Log "    (código de salida $($p.ExitCode))"
        $motivo = (($errores + "`n" + $salida) -split "`r?`n" | Where-Object { $_ -match '^\s*error' } | Select-Object -First 1)
        if ($motivo) { Fallar ("$SiFalla (" + $motivo.Trim() + ')') } else { Fallar $SiFalla }
    }
    return $salida
}

function Restaurar {
    # Deja el equipo como estaba antes de empezar: nunca una instalación a medias.
    $nueva = "$DESTINO.instalando"
    $anterior = "$DESTINO.anterior"
    try {
        if ($script:retirada -and -not $script:terminada -and (Test-Path -LiteralPath $anterior)) {
            if (Test-Path -LiteralPath $DESTINO) { Remove-Item -LiteralPath $DESTINO -Recurse -Force }
            Move-Item -LiteralPath $anterior -Destination $DESTINO
            Log '    Versión anterior restaurada.'
        } elseif (-not $script:retirada -and -not $script:terminada -and $script:colocada -and (Test-Path -LiteralPath $DESTINO)) {
            Remove-Item -LiteralPath $DESTINO -Recurse -Force
            foreach ($ruta in @($ACCESO_MENU, $ACCESO_ESCRITORIO)) {
                if (Test-Path -LiteralPath $ruta) { Remove-Item -LiteralPath $ruta -Force }
            }
            foreach ($k in @('HKCU:\Software\Classes\.vcursos', 'HKCU:\Software\Classes\ValoracionCursos.Proyecto', $CLAVE_DESINSTALAR)) {
                if (Test-Path $k) { Remove-Item $k -Recurse -Force }
            }
            Log '    Retirada la instalación incompleta.'
        }
        if (Test-Path -LiteralPath $nueva) { Remove-Item -LiteralPath $nueva -Recurse -Force }
    } catch {
        Log "    No se ha podido restaurar del todo: $($_.Exception.Message)"
    }
}

function Crear-Acceso([string]$ruta, [string]$exe) {
    $shell = New-Object -ComObject WScript.Shell
    $acceso = $shell.CreateShortcut($ruta)
    $acceso.TargetPath = $exe
    $acceso.WorkingDirectory = Split-Path $exe
    $acceso.IconLocation = "$exe,0"
    $acceso.Description = "$APP $VERSION. $AUTOR"
    $acceso.Save()
}

function Desbloquear-Archivos([string]$carpeta) {
    # Quita la marca de descarga de Internet (SmartScreen) de los archivos extraídos del ZIP
    try {
        Get-ChildItem -LiteralPath $carpeta -Recurse -File -ErrorAction SilentlyContinue |
            Unblock-File -ErrorAction SilentlyContinue
    } catch { }
}

function Comprobar-Autoprueba([string]$ejecutableExe, [string]$informe, [string]$etiqueta) {
    if (Test-Path -LiteralPath $informe) { Remove-Item -LiteralPath $informe -Force }
    $env:QT_QPA_PLATFORM = 'offscreen'
    try {
        Comprobar-Cancelacion
        $linea = '--selftest ' + (Citar $informe)
        $reloj = [Diagnostics.Stopwatch]::StartNew()
        $p = Start-Process -FilePath $ejecutableExe -ArgumentList $linea -WorkingDirectory (Split-Path $ejecutableExe) `
            -NoNewWindow -PassThru
        $null = $p.Handle
        while (-not $p.WaitForExit(300)) {
            if ($reloj.Elapsed.TotalSeconds -ge 120) {
                $p.Kill()
                $p.WaitForExit()
                Fallar "La $etiqueta no terminó en dos minutos."
            }
            if ($Cancelar -and (Test-Path -LiteralPath $Cancelar)) {
                & taskkill.exe /T /F /PID $p.Id 2>&1 | Out-Null
                $p.WaitForExit()
                throw (New-Object System.OperationCanceledException 'cancelado')
            }
        }
        $codigo = $p.ExitCode
    } finally {
        Remove-Item Env:\QT_QPA_PLATFORM -ErrorAction SilentlyContinue
    }
    $texto = if (Test-Path -LiteralPath $informe) { [IO.File]::ReadAllText($informe, [Text.Encoding]::UTF8) } else { '' }
    if ($texto.Trim()) {
        Log (($texto.TrimEnd() -split "`r?`n" | ForEach-Object { "      $_" }) -join "`r`n")
    }
    if ($codigo -eq 2 -and $texto -match 'SELFTEST OK') {
        Aviso 'Windows no tiene el OCR en español: los escaneados se leen peor. Instálalo en Configuración > Hora e idioma > Idioma y región > Español (España) > Opciones de idioma > Reconocimiento óptico de caracteres.'
    } elseif ($codigo -ne 0 -or $texto -notmatch 'SELFTEST OK') {
        $motivo = ($texto -split "`r?`n" | Where-Object { $_ -match 'FALLO|Error' } | Select-Object -First 1)
        if (-not $motivo) { $motivo = "código $codigo" }
        Fallar "La $etiqueta ha fallado: $motivo"
    }
}

function Descargar-Uv([string]$carpeta) {
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $base = "https://github.com/astral-sh/uv/releases/download/$UV_VERSION/uv-x86_64-pc-windows-msvc.zip"
    New-Item -ItemType Directory -Force -Path $carpeta | Out-Null
    $zip = Join-Path $carpeta 'uv.zip'
    $sha = Join-Path $carpeta 'uv.zip.sha256'
    try {
        Invoke-WebRequest -UseBasicParsing -Uri $base -OutFile $zip
        Invoke-WebRequest -UseBasicParsing -Uri "$base.sha256" -OutFile $sha
    } catch { Fallar 'No se ha podido descargar uv. Comprueba la conexión a Internet.' }
    $esperado = (([IO.File]::ReadAllText($sha)).Trim() -split '\s+')[0]
    $obtenido = (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash
    if ($obtenido.ToUpper() -ne $esperado.ToUpper()) { Fallar "La huella de uv no coincide ($obtenido): descarga alterada o incompleta." }
    Expand-Archive -LiteralPath $zip -DestinationPath $carpeta -Force
    Remove-Item -LiteralPath $zip, $sha -Force
}

function Instalar {
    # -- 1. Equipo -------------------------------------------------------------------------
    Paso 'Comprobando el equipo'
    $so = [Environment]::OSVersion.Version
    if ($so.Major -lt 10 -or $so.Build -lt 17763) { Fallar 'Hace falta Windows 10 (versión 1809) o posterior.' }
    if (-not [Environment]::Is64BitOperatingSystem) { Fallar 'Hace falta Windows de 64 bits.' }
    $arq = if ($env:PROCESSOR_ARCHITEW6432) { $env:PROCESSOR_ARCHITEW6432 } else { $env:PROCESSOR_ARCHITECTURE }
    $espacioMin = if ($ES_PAQUETE) { 500MB } else { 3GB }
    $libre = try { (New-Object IO.DriveInfo ([IO.Path]::GetPathRoot($RAIZ_PAQUETE))).AvailableFreeSpace } catch { 10GB }
    if ($libre -lt $espacioMin) {
        $reqTxt = if ($ES_PAQUETE) { '500 MB' } else { '3 GB' }
        Fallar ("Hace falta al menos $reqTxt libres en el disco (hay {0:N1} GB)." -f ($libre / 1GB))
    }
    $nombreSo = try { (Get-CimInstance Win32_OperatingSystem).Caption } catch { 'Windows' }
    Ok ("{0} (compilación {1}) · {2} · {3:N0} GB libres" -f $nombreSo, $so.Build, $arq, ($libre / 1GB))

    if (-not $SoloCompilar) {
        $sueltas = @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('MyDocuments'), $env:USERPROFILE,
            (Join-Path $env:USERPROFILE 'Downloads'), [IO.Path]::GetPathRoot($RAIZ_PAQUETE)) | ForEach-Object { $_.TrimEnd('\') }
        if ($sueltas -contains $RAIZ_PAQUETE.TrimEnd('\')) {
            Fallar "Los archivos del ZIP están sueltos en $RAIZ_PAQUETE. Crea una carpeta propia (por ejemplo C:\ValoracionCursos), mueve dentro todo lo del ZIP y vuelve a abrir el instalador desde ahí."
        }
    }

    if ($ES_PAQUETE) { Desbloquear-Archivos $APP_PRE }
    New-Item -ItemType Directory -Force -Path $LOGS | Out-Null

    if ($ES_PAQUETE) {
        # ==================== MODO PAQUETE: app precompilada en GitHub ====================
        $CARPETA = $APP_PRE
        $EXE = Join-Path $CARPETA $EJECUTABLE
        if (-not (Test-Path -LiteralPath $EXE)) {
            Fallar 'El paquete está incompleto. Descomprime el ZIP entero (clic derecho > Extraer todo) y vuelve a intentarlo.'
        }
        $tam = (Get-ChildItem -LiteralPath $CARPETA -Recurse -File | Measure-Object -Property Length -Sum).Sum
        Ok ("Paquete precompilado ({0:N0} MB)" -f ($tam / 1MB))

        Paso 'Comprobando la aplicación y el OCR de este equipo'
        $informe = Join-Path $LOGS 'autoprueba-paquete.txt'
        Comprobar-Autoprueba $EXE $informe 'autoprueba de la aplicación'
        Ok 'Autoprueba superada'
    } else {
        # ==================== MODO CÓDIGO: compilación en este equipo ====================
        if (-not $PROYECTO) {
            Fallar 'No encuentro el proyecto ni la aplicación compilada. Descomprime el ZIP completo (clic derecho > Extraer todo) y vuelve a abrir el instalador.'
        }
        $script:Trabajo = $PROYECTO
        $prueba = Join-Path $PROYECTO '.prueba_escritura'
        try { Set-Content -Path $prueba -Value '1' -ErrorAction Stop; Remove-Item $prueba -Force }
        catch {
            $script:Trabajo = Join-Path $env:LOCALAPPDATA 'ValoracionCursos\compilacion'
            New-Item -ItemType Directory -Force -Path $script:Trabajo | Out-Null
            foreach ($e in @('app.py', 'valoracion', 'comun_spec.py', 'ValoracionCursos-windows.spec', 'requirements.txt',
                             'requirements-windows.lock', 'pyproject.toml', '.python-version', 'icono.ico', 'icono.png')) {
                Copy-Item -Path (Join-Path $PROYECTO $e) -Destination $script:Trabajo -Recurse -Force
            }
        }
        Set-Location -LiteralPath $script:Trabajo
        Ok "Proyecto en $($script:Trabajo)"
        if ($script:Trabajo -match 'OneDrive') { Aviso 'La carpeta está dentro de OneDrive: conviene moverla fuera para no sincronizar las herramientas de compilación.' }

        $herramientas = Join-Path $script:Trabajo '.herramientas'
        New-Item -ItemType Directory -Force -Path $herramientas | Out-Null
        $env:UV_PYTHON_INSTALL_DIR = Join-Path $herramientas 'python'
        $env:UV_CACHE_DIR = Join-Path $herramientas 'cache'
        $env:UV_MANAGED_PYTHON = '1'
        $env:UV_NO_CONFIG = '1'
        $env:UV_NO_PROGRESS = '1'
        $env:UV_LINK_MODE = 'copy'
        foreach ($v in @('VIRTUAL_ENV', 'PYTHONHOME', 'PYTHONPATH', 'UV_PYTHON_PREFERENCE', 'UV_SYSTEM_PYTHON', 'UV_PYTHON')) {
            Remove-Item "Env:\$v" -ErrorAction SilentlyContinue
        }
        $env:PYTHONUTF8 = '1'
        $env:PYTHONIOENCODING = 'utf-8'

        $carpetaUv = Join-Path $herramientas "uv-$UV_VERSION"
        $UV = Join-Path $carpetaUv 'uv.exe'
        Paso "Descargando uv $UV_VERSION (gestor de Python)"
        if (-not (Test-Path -LiteralPath $UV)) { Descargar-Uv $carpetaUv }
        if (-not (Test-Path -LiteralPath $UV)) { Fallar 'uv no se ha instalado correctamente.' }
        Ok ((Ejecutar $UV @('--version') 'uv no funciona.').Trim())

        $PY_VERSION = ([IO.File]::ReadAllText((Join-Path $script:Trabajo '.python-version'))).Trim()
        Paso "Descargando Python $PY_VERSION"
        $null = Ejecutar $UV @('python', 'install', '--no-bin', '--no-registry', $PY_VERSION) "No se ha podido descargar Python $PY_VERSION. Comprueba la conexión a Internet."
        $venv = Join-Path $script:Trabajo '.venv'
        $PY = Join-Path $venv 'Scripts\python.exe'
        if (Test-Path -LiteralPath $PY) {
            $actual = (Ejecutar $PY @('-c', 'import sys; print(sys.version.split()[0])') '' -SinComprobar).Trim()
            if ($actual -ne $PY_VERSION) { Remove-Item -LiteralPath $venv -Recurse -Force }
        }
        if (-not (Test-Path -LiteralPath $PY)) {
            $null = Ejecutar $UV @('venv', '--python', $PY_VERSION, '.venv') 'No se pudo preparar el entorno de Python.'
        }
        Ok ((Ejecutar $PY @('--version') 'Python no funciona.').Trim())

        Paso 'Instalando librerías (versiones exactas y verificadas)'
        $null = Ejecutar $UV @('pip', 'install', '--python', $PY, '--require-hashes', '-r', 'requirements-windows.lock') 'No se han podido instalar las librerías (revisa la conexión a Internet).'
        Ok 'Librerías instaladas'

        $comp = Join-Path $script:Trabajo '.compilacion'
        New-Item -ItemType Directory -Force -Path $comp | Out-Null
        Paso 'Comprobando el código fuente'
        $infCodigo = Join-Path $comp 'autoprueba-codigo.txt'
        if (Test-Path -LiteralPath $infCodigo) { Remove-Item -LiteralPath $infCodigo -Force }
        $env:QT_QPA_PLATFORM = 'offscreen'
        try {
            $null = Ejecutar $PY @('app.py', '--selftest', $infCodigo) '' -SinComprobar
        } finally { Remove-Item Env:\QT_QPA_PLATFORM -ErrorAction SilentlyContinue }
        $txtCod = if (Test-Path -LiteralPath $infCodigo) { [IO.File]::ReadAllText($infCodigo, [Text.Encoding]::UTF8) } else { '' }
        if ($txtCod -notmatch 'SELFTEST OK') {
            $motivo = ($txtCod -split "`r?`n" | Where-Object { $_ -match 'FALLO|Error' } | Select-Object -First 1)
            Fallar ("La comprobación del código ha fallado: " + $(if ($motivo) { $motivo } else { 'sin respuesta' }))
        }
        Ok 'Código comprobado'

        Paso "Compilando $APP $VERSION (unos minutos)"
        foreach ($d in @('build', 'dist')) {
            $r = Join-Path $comp $d
            if (Test-Path -LiteralPath $r) { Remove-Item -LiteralPath $r -Recurse -Force }
        }
        $null = Ejecutar $PY @('-m', 'PyInstaller', '--noconfirm', '--clean', '--log-level', 'WARN',
            '--distpath', (Join-Path $comp 'dist'), '--workpath', (Join-Path $comp 'build'),
            'ValoracionCursos-windows.spec') 'La compilación ha fallado.'
        $CARPETA = Join-Path $comp "dist\$CARPETA_APP"
        $EXE = Join-Path $CARPETA $EJECUTABLE
        if (-not (Test-Path -LiteralPath $EXE)) { Fallar "No se ha generado $EJECUTABLE." }
        $tam = (Get-ChildItem -LiteralPath $CARPETA -Recurse -File | Measure-Object -Property Length -Sum).Sum
        Ok ("App generada ({0:N0} MB)" -f ($tam / 1MB))

        Paso 'Autoprueba de la app compilada'
        $informe = Join-Path $comp 'autoprueba.txt'
        Comprobar-Autoprueba $EXE $informe 'autoprueba de la app compilada'

        # Medición de arranque (2 aperturas; la segunda refleja el arranque en caliente)
        $arrLog = Join-Path $comp 'arranque.txt'
        $arrTmp = Join-Path $comp 'arranque.tmp'
        '' | Out-File -FilePath $arrLog -Encoding UTF8
        foreach ($i in 1..2) {
            if (Test-Path -LiteralPath $arrTmp) { Remove-Item -LiteralPath $arrTmp -Force }
            $env:QT_QPA_PLATFORM = 'offscreen'
            $env:VC_MEDIR_ARRANQUE = '2'
            $env:VC_MEDIR_ARCHIVO = $arrTmp
            $t0 = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
            $null = Ejecutar $EXE @() 'Error al medir el arranque.'
            if (-not (Test-Path -LiteralPath $arrTmp)) { Fallar 'La ventana no llegó a abrirse.' }
            $dt = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() - $t0
            Add-Content -Path $arrLog -Value ("ARRANQUE_MS={0:F1}" -f $dt) -Encoding UTF8
        }
        Remove-Item Env:\QT_QPA_PLATFORM, Env:\VC_MEDIR_ARRANQUE, Env:\VC_MEDIR_ARCHIVO -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath $arrTmp -Force -ErrorAction SilentlyContinue
        Ok 'Autoprueba superada'

        if ($SoloCompilar) {
            Progreso "FIN|OK|$EXE|$(Limpiar ($script:avisos -join ' / '))"
            return
        }
    }

    # -- Instalación atómica en %LOCALAPPDATA%\Programs -----------------------------------------
    Paso 'Instalando en Programas'
    Comprobar-Cancelacion
    Get-Process -Name 'Valoracion Cursos' -ErrorAction SilentlyContinue | ForEach-Object {
        Fallar 'Guarda el trabajo y cierra Valoración Cursos antes de continuar.'
    }
    $nueva = "$DESTINO.instalando"
    $anterior = "$DESTINO.anterior"
    New-Item -ItemType Directory -Force -Path $DESTINO_BASE | Out-Null
    foreach ($d in @($nueva, $anterior)) { if (Test-Path -LiteralPath $d) { Remove-Item -LiteralPath $d -Recurse -Force } }
    Copy-Item -LiteralPath $CARPETA -Destination $nueva -Recurse
    Comprobar-Cancelacion
    $desinstOrigen = Join-Path $DIR_INST 'desinstalar.ps1'
    if (Test-Path -LiteralPath $desinstOrigen) {
        Copy-Item -LiteralPath $desinstOrigen -Destination (Join-Path $nueva 'desinstalar.ps1') -Force
    }
    if (Test-Path -LiteralPath $DESTINO) {
        Move-Item -LiteralPath $DESTINO -Destination $anterior
        $script:retirada = $true
    }
    Move-Item -LiteralPath $nueva -Destination $DESTINO
    $script:colocada = $true
    $EXE_INSTALADO = Join-Path $DESTINO $EJECUTABLE

    $infInst = Join-Path $LOGS 'autoprueba-instalada.txt'
    Comprobar-Autoprueba $EXE_INSTALADO $infInst 'comprobación de la app instalada'
    Ok "$DESTINO (tus ajustes y proyectos se conservan)"

    # -- Accesos, asociación .vcursos y Configuración > Aplicaciones ------------------------------
    Paso 'Creando accesos y registrando la app'
    Comprobar-Cancelacion
    Progreso 'BLOQUEO'
    Crear-Acceso $ACCESO_MENU $EXE_INSTALADO
    Ok 'Acceso en el menú Inicio'
    if ($Escritorio -or (Test-Path -LiteralPath $ACCESO_ESCRITORIO)) {
        Crear-Acceso $ACCESO_ESCRITORIO $EXE_INSTALADO
        Ok 'Acceso en el escritorio'
    }
    $clases = 'HKCU:\Software\Classes'
    New-Item -Path "$clases\.vcursos" -Force | Out-Null
    Set-ItemProperty -Path "$clases\.vcursos" -Name '(default)' -Value 'ValoracionCursos.Proyecto'
    New-Item -Path "$clases\ValoracionCursos.Proyecto\shell\open\command" -Force | Out-Null
    Set-ItemProperty -Path "$clases\ValoracionCursos.Proyecto" -Name '(default)' -Value 'Proyecto de valoración de cursos'
    New-Item -Path "$clases\ValoracionCursos.Proyecto\DefaultIcon" -Force | Out-Null
    Set-ItemProperty -Path "$clases\ValoracionCursos.Proyecto\DefaultIcon" -Name '(default)' -Value "`"$EXE_INSTALADO`",0"
    Set-ItemProperty -Path "$clases\ValoracionCursos.Proyecto\shell\open\command" -Name '(default)' -Value "`"$EXE_INSTALADO`" `"%1`""
    Ok 'Asociación de proyectos .vcursos'

    New-Item -Path $CLAVE_DESINSTALAR -Force | Out-Null
    $valores = @{
        DisplayName     = $APP
        DisplayVersion  = $VERSION
        DisplayIcon     = "$EXE_INSTALADO,0"
        Publisher       = $AUTOR
        Comments        = "Autor: $AUTOR"
        InstallLocation = $DESTINO
        UninstallString = "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$DESTINO\desinstalar.ps1`""
    }
    foreach ($k in $valores.Keys) { New-ItemProperty -Path $CLAVE_DESINSTALAR -Name $k -Value $valores[$k] -PropertyType String -Force | Out-Null }
    foreach ($k in @('NoModify', 'NoRepair')) { New-ItemProperty -Path $CLAVE_DESINSTALAR -Name $k -Value 1 -PropertyType DWord -Force | Out-Null }
    New-ItemProperty -Path $CLAVE_DESINSTALAR -Name 'EstimatedSize' -Value ([int]($tam / 1KB)) -PropertyType DWord -Force | Out-Null
    $script:terminada = $true
    if (Test-Path -LiteralPath $anterior) { Remove-Item -LiteralPath $anterior -Recurse -Force -ErrorAction SilentlyContinue }
    Ok 'Registrada en Configuración > Aplicaciones'

    # -- Paquete portátil para compartir ----------------------------------------------------------
    Paso 'Creando el paquete portátil para compartir'
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $zip = Join-Path $script:Trabajo "$CARPETA_APP $VERSION (Windows, portable).zip"
    if (Test-Path -LiteralPath $zip) { Remove-Item -LiteralPath $zip -Force }
    try {
        [IO.Compression.ZipFile]::CreateFromDirectory($CARPETA, $zip, [IO.Compression.CompressionLevel]::Optimal, $true)
        Ok (Split-Path $zip -Leaf)
    } catch {
        Aviso "No se pudo crear el paquete portátil: $($_.Exception.Message)"
    }
    if ($script:avisos.Count) { Log ("    Avisos: " + ($script:avisos -join ' / ')) }
    Progreso "FIN|OK|$EXE_INSTALADO|$(Limpiar ($script:avisos -join ' / '))"
}

function Iniciar-Trabajador {
    if (-not $Registro) {
        New-Item -ItemType Directory -Force -Path $LOGS | Out-Null
        $script:Registro = Join-Path $LOGS ('instalacion-{0:yyyyMMdd-HHmmss}.log' -f (Get-Date))
    }
    Log "$APP $VERSION · instalación para Windows · $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
    Log ("Modo: " + $(if ($ES_PAQUETE) { 'paquete precompilado' } else { 'código fuente' }))
    Log "Autor: $AUTOR"
    $codigo = 0
    try {
        $null = Instalar
    } catch [System.OperationCanceledException] {
        $null = Restaurar
        Log ''
        Log 'Instalación cancelada. La versión instalada no se ha modificado.'
        Progreso 'FIN|CANCELADO'
        $codigo = 2
    } catch {
        $e = $_
        $mensaje = if ($e.Exception -is [System.ApplicationException]) { $e.Exception.Message }
                   else { "Error inesperado en la línea $($e.InvocationInfo.ScriptLineNumber): $($e.Exception.Message)" }
        Log ''
        Log "ERROR: $mensaje"
        if (-not ($e.Exception -is [System.ApplicationException])) {
            Log ($e | Out-String)
            Log $e.ScriptStackTrace
        }
        $null = Restaurar
        Progreso "FIN|ERROR|$(Limpiar $mensaje)"
        $codigo = 1
    } finally {
        try { Copy-Item -LiteralPath $Registro -Destination (Join-Path (Split-Path $Registro) 'ultima-instalacion.log') -Force } catch { }
        try { Get-ChildItem -LiteralPath (Split-Path $Registro) -Filter 'instalacion-*.log' | Sort-Object LastWriteTime -Descending | Select-Object -Skip 10 | Remove-Item -Force } catch { }
    }
    return $codigo
}

# =====================================================================================
#  VENTANA: bienvenida con créditos, acceso en escritorio, progreso, cancelar y registro
# =====================================================================================
function Mostrar-Ventana {
    Add-Type -AssemblyName System.Windows.Forms, System.Drawing
    try {
        Add-Type -Namespace ValoracionCursos -Name Ppp -MemberDefinition '[DllImport("user32.dll")] public static extern bool SetProcessDPIAware();'
        [ValoracionCursos.Ppp]::SetProcessDPIAware() | Out-Null
    } catch { }
    [System.Windows.Forms.Application]::EnableVisualStyles()

    New-Item -ItemType Directory -Force -Path $LOGS | Out-Null
    $marca = '{0:yyyyMMdd-HHmmss}' -f (Get-Date)
    $estado = @{
        Registro = Join-Path $LOGS "instalacion-$marca.log"
        Progreso = Join-Path $env:TEMP "vc-progreso-$marca.txt"
        Cancelar = Join-Path $env:TEMP "vc-cancelar-$marca"
        Proceso = $null; Inicio = $null; Fin = $false; Leidas = 0; SalidaDetectada = $false; Exe = ''; Aviso = $null
    }

    $fuente = New-Object System.Drawing.Font('Segoe UI', 9.5)
    $form = New-Object System.Windows.Forms.Form
    $form.Text = "Instalar $APP" + $(if ($VERSION) { " $VERSION" } else { '' })
    $form.Font = $fuente
    $form.AutoScaleMode = 'Dpi'
    $form.ClientSize = New-Object System.Drawing.Size(560, 340)
    $form.FormBorderStyle = 'FixedDialog'
    $form.MaximizeBox = $false
    $form.StartPosition = 'CenterScreen'
    $ico = Ruta-Icono
    if ($ico) { $form.Icon = New-Object System.Drawing.Icon $ico }

    $titulo = New-Object System.Windows.Forms.Label
    $titulo.Text = $APP
    $titulo.Font = New-Object System.Drawing.Font('Segoe UI Semibold', 16)
    $titulo.SetBounds(24, 18, 510, 34)
    $creditos = New-Object System.Windows.Forms.Label
    $creditos.Text = $(if ($VERSION) { "Versión $VERSION`r`n" } else { '' }) + "Autor: Fernando Jesús Hernández Ruiz`r`nTécnico de Administración General, Ayuntamiento de Benalmádena"
    $creditos.ForeColor = [System.Drawing.Color]::DimGray
    $creditos.SetBounds(26, 54, 510, 54)
    $texto = New-Object System.Windows.Forms.Label
    if ($ES_PAQUETE) {
        $texto.Text = "Se instalará la aplicación en tu usuario (sin permisos de administrador ni conexión a Internet), se comprobará el OCR de este equipo y se asociarán los proyectos .vcursos.`r`n`r`nTus ajustes y trabajos guardados se conservan."
    } else {
        $texto.Text = "Se descargará Python 3.15 dentro de esta carpeta, se compilará la app, se comprobará (también el OCR de este equipo) y se instalará en tu usuario, sin permisos de administrador. La primera vez tarda unos minutos; las siguientes, menos.`r`n`r`nTus ajustes y trabajos guardados se conservan."
    }
    $texto.SetBounds(26, 116, 510, 96)
    $casilla = New-Object System.Windows.Forms.CheckBox
    $casilla.Text = 'Crear también un acceso en el escritorio'
    $casilla.Checked = $true
    $casilla.SetBounds(26, 218, 400, 24)
    $barra = New-Object System.Windows.Forms.ProgressBar
    $barra.SetBounds(26, 220, 508, 22)
    $barra.Visible = $false
    $detalle = New-Object System.Windows.Forms.Label
    $detalle.ForeColor = [System.Drawing.Color]::DimGray
    $detalle.SetBounds(26, 248, 508, 22)
    $boton = New-Object System.Windows.Forms.Button
    $boton.Text = 'Instalar'
    $boton.SetBounds(424, 290, 110, 32)
    $secundario = New-Object System.Windows.Forms.Button
    $secundario.Text = 'Cancelar'
    $secundario.SetBounds(304, 290, 110, 32)
    $form.Controls.AddRange(@($titulo, $creditos, $texto, $casilla, $barra, $detalle, $boton, $secundario))
    $form.AcceptButton = $boton

    if (-not $ES_PAQUETE -and $RAIZ_PAQUETE -match 'OneDrive') {
        $texto.Text += "`r`nAviso: esta carpeta está en OneDrive; mejor muévela fuera (por ejemplo a C:\ValoracionCursos)."
    }

    $temporizador = New-Object System.Windows.Forms.Timer
    $temporizador.Interval = 400

    $notificar = {
        param([string]$titular, [string]$mensaje, [string]$tipo)
        try {
            $aviso = New-Object System.Windows.Forms.NotifyIcon
            $aviso.Icon = if ($form.Icon) { $form.Icon } else { [System.Drawing.SystemIcons]::Information }
            $aviso.Visible = $true
            $aviso.ShowBalloonTip(8000, $titular, $mensaje, $tipo)
            $estado.Aviso = $aviso
        } catch { }
    }

    $terminar = {
        param([string]$linea)
        $estado.Fin = $true
        $temporizador.Stop()
        $barra.Style = 'Continuous'
        $secundario.Text = 'Ver registro'
        $secundario.Enabled = $true
        $boton.Enabled = $true
        $partes = $linea -split '\|'
        switch ($partes[1]) {
            'OK' {
                $barra.Value = $barra.Maximum
                $estado.Exe = $partes[2]
                $avisos = if ($partes.Count -gt 3) { $partes[3] } else { '' }
                $texto.Text = "Instalación terminada.`r`n`r`n$APP está en el menú Inicio y los archivos .vcursos quedan asociados." + $(if ($avisos) { "`r`n`r`nAvisos: $avisos" } else { '' })
                $detalle.Text = ''
                $boton.Text = 'Cerrar'
                & $notificar "$APP $VERSION instalado" 'Ya puedes usarlo desde el menú Inicio.' 'Info'
                if (-not $SoloCompilar -and (Test-Path -LiteralPath $estado.Exe)) { Start-Process -FilePath $estado.Exe }
            }
            'CANCELADO' {
                $texto.Text = 'Instalación cancelada. La versión instalada no se ha modificado.'
                $detalle.Text = ''
                $boton.Text = 'Cerrar'
            }
            default {
                $mensaje = if ($partes.Count -gt 2) { $partes[2] } else { 'El instalador se ha detenido de forma inesperada.' }
                $texto.ForeColor = [System.Drawing.Color]::Firebrick
                $texto.Text = "No se ha podido instalar.`r`n`r`n$mensaje`r`n`r`nNo se ha cambiado nada en tu equipo."
                $detalle.Text = "Registro: $($estado.Registro)"
                $boton.Text = 'Cerrar'
                $secundario.Text = 'Ver registro'
                $secundario.Visible = $true
                & $notificar "No se ha podido instalar $APP" $mensaje 'Error'
            }
        }
    }

    $temporizador.Add_Tick({
        $lineas = @()
        try {
            if (Test-Path -LiteralPath $estado.Progreso) {
                $fs = [IO.File]::Open($estado.Progreso, 'Open', 'Read', 'ReadWrite')
                $lector = New-Object IO.StreamReader($fs, [Text.Encoding]::UTF8)
                $lineas = @($lector.ReadToEnd() -split "`r?`n" | Where-Object { $_ })
                $lector.Close()
            }
        } catch { return }
        for ($i = $estado.Leidas; $i -lt $lineas.Count; $i++) {
            $l = $lineas[$i]
            if ($l.StartsWith('PASO|')) {
                $p = $l -split '\|', 4
                $barra.Maximum = [int]$p[2] * 10
                $barra.Value = [Math]::Min($barra.Maximum, ([int]$p[1] - 1) * 10)
                $texto.Text = "Paso $($p[1]) de $($p[2]): $($p[3])"
            } elseif ($l -eq 'BLOQUEO') {
                $secundario.Enabled = $false
            } elseif ($l.StartsWith('FIN|')) {
                $estado.Leidas = $lineas.Count
                & $terminar $l
                return
            }
        }
        $estado.Leidas = $lineas.Count
        $transcurrido = (Get-Date) - $estado.Inicio
        $detalle.Text = ('Tiempo transcurrido: {0:m\:ss}' -f $transcurrido)
        if ($estado.Proceso.HasExited -and -not $estado.Fin) {
            if (-not $estado.SalidaDetectada) { $estado.SalidaDetectada = $true; return }
            if (-not $estado.Fin) { & $terminar 'FIN|ERROR|El instalador se ha detenido de forma inesperada.' }
        }
    })

    $empezar = {
        $casilla.Visible = $false
        $barra.Visible = $true
        $boton.Enabled = $false
        $texto.Text = 'Preparando…'
        $estado.Inicio = Get-Date
        $argumentos = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$YO`" -Trabajador " +
            "-Progreso `"$($estado.Progreso)`" -Registro `"$($estado.Registro)`" -Cancelar `"$($estado.Cancelar)`""
        if ($casilla.Checked) { $argumentos += ' -Escritorio' }
        if ($SoloCompilar) { $argumentos += ' -SoloCompilar' }
        $estado.Proceso = Start-Process -FilePath 'powershell.exe' -ArgumentList $argumentos -WindowStyle Hidden -PassThru
        $temporizador.Start()
    }

    $pedirCancelar = {
        $r = [System.Windows.Forms.MessageBox]::Show($form, '¿Cancelar la instalación? La versión instalada no se modificará.', $APP, 'YesNo', 'Question')
        if ($r -eq 'Yes') {
            New-Item -ItemType File -Force -Path $estado.Cancelar | Out-Null
            $secundario.Enabled = $false
            $texto.Text = 'Cancelando…'
        }
    }

    $boton.Add_Click({
        if ($estado.Proceso -eq $null) {
            $abierta = Get-Process -Name 'Valoracion Cursos' -ErrorAction SilentlyContinue
            if ($abierta -and -not $SoloCompilar) {
                $r = [System.Windows.Forms.MessageBox]::Show($form, "$APP está abierto. ¿Lo cierro para poder actualizarlo?", $APP, 'YesNo', 'Question')
                if ($r -ne 'Yes') { return }
                $abierta | ForEach-Object { $null = $_.CloseMainWindow() }
                $texto.Text = 'Cuando hayas guardado y cerrado la aplicación, vuelve a pulsar Instalar.'
                return
            }
            & $empezar
        } else {
            $form.Close()
        }
    })
    $secundario.Add_Click({
        if ($estado.Proceso -eq $null) { $form.Close() }
        elseif ($estado.Fin) { Start-Process -FilePath 'notepad.exe' -ArgumentList "`"$($estado.Registro)`"" }
        else { & $pedirCancelar }
    })
    $form.Add_FormClosing({
        param($s, $e)
        if ($estado.Proceso -ne $null -and -not $estado.Fin) {
            $e.Cancel = $true
            if ($secundario.Enabled -and -not (Test-Path -LiteralPath $estado.Cancelar)) { & $pedirCancelar }
        }
    })
    $form.Add_FormClosed({
        if ($estado.Aviso) { $estado.Aviso.Dispose() }
        Remove-Item -LiteralPath $estado.Progreso, $estado.Cancelar -Force -ErrorAction SilentlyContinue
    })

    [void]$form.ShowDialog()
}

# =====================================================================================
if ($Desinstalar) {
    Quitar-Instalacion
    Write-Host "$APP desinstalado. Tus ajustes y proyectos guardados se conservan."
    exit 0
}
if ($Trabajador -or $SinVentana) {
    exit (Iniciar-Trabajador)
}
Mostrar-Ventana
