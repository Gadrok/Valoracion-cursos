#requires -version 5.1
# =============================================================================
#  Instalador de "Valoración Cursos" para Windows 10/11 (x64), sin consola.
#  Lo lanza "Instalar Valoracion Cursos.cmd" con doble clic.
#
#  Pasos: uv y Python aislados dentro de la carpeta del proyecto, dependencias con
#  versiones exactas, compilación (PyInstaller, modo carpeta), autoprueba, instalación
#  en %LOCALAPPDATA%\Programs (sin tocar ajustes ni datos), acceso en el menú Inicio,
#  asociación de proyectos .vcursos, entrada en "Aplicaciones instaladas", ZIP portátil
#  para reinstalar o compartir, aviso al terminar y apertura de la app.
#  Si algo falla: mensaje claro, registro en %LOCALAPPDATA%\ValoracionCursos\Logs y la
#  versión instalada anterior queda intacta.
# =============================================================================
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$AppNombre    = 'Valoración Cursos'
$Ejecutable   = 'Valoracion Cursos.exe'
$CarpetaApp   = 'Valoracion Cursos'
$UvVersion    = '0.13.10'
$Proyecto     = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
$Destino      = Join-Path $env:LOCALAPPDATA "Programs\$CarpetaApp"
$DatosDir     = Join-Path $env:LOCALAPPDATA 'ValoracionCursos'
$LogDir       = Join-Path $DatosDir 'Logs'
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$Log = Join-Path $LogDir ("instalacion-{0}.log" -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
Get-ChildItem $LogDir -Filter 'instalacion-*.log' | Sort-Object LastWriteTime -Descending |
    Select-Object -Skip 10 | Remove-Item -Force -ErrorAction SilentlyContinue

function Registrar([string]$texto) {
    Add-Content -Path $Log -Value ("[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $texto) -Encoding UTF8
}
Registrar "== Instalación de $AppNombre · $(Get-Date) =="
Registrar ("Windows {0} · PowerShell {1}" -f [Environment]::OSVersion.Version, $PSVersionTable.PSVersion)

# --- Ventana de progreso -------------------------------------------------------------------
$form = New-Object System.Windows.Forms.Form
$form.Text = "Instalar $AppNombre"
$form.ClientSize = New-Object System.Drawing.Size(560, 200)
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false
$form.StartPosition = 'CenterScreen'
$form.Font = New-Object System.Drawing.Font('Segoe UI', 9.5)
$icono = Join-Path $Proyecto 'icono.ico'
if (Test-Path $icono) { $form.Icon = New-Object System.Drawing.Icon($icono) }

$lblTitulo = New-Object System.Windows.Forms.Label
$lblTitulo.Text = "Instalando $AppNombre 2.0.2"
$lblTitulo.Font = New-Object System.Drawing.Font('Segoe UI', 12, [System.Drawing.FontStyle]::Bold)
$lblTitulo.SetBounds(24, 18, 512, 26)
$lblMsg = New-Object System.Windows.Forms.Label
$lblMsg.Text = 'Preparando la instalación…'
$lblMsg.SetBounds(24, 52, 512, 22)
$barra = New-Object System.Windows.Forms.ProgressBar
$barra.Minimum = 0; $barra.Maximum = 100; $barra.Value = 1
$barra.SetBounds(24, 82, 512, 22)
$lblPie = New-Object System.Windows.Forms.Label
$lblPie.Text = 'La primera instalación tarda unos minutos. Puedes seguir usando el ordenador.'
$lblPie.ForeColor = [System.Drawing.Color]::DimGray
$lblPie.SetBounds(24, 124, 390, 40)
$btnCancelar = New-Object System.Windows.Forms.Button
$btnCancelar.Text = 'Cancelar'
$btnCancelar.SetBounds(436, 150, 100, 30)
$form.Controls.AddRange(@($lblTitulo, $lblMsg, $barra, $lblPie, $btnCancelar))

$script:Cancelado = $false
$script:Terminado = $false
$script:SinCancelar = $false
$btnCancelar.Add_Click({
    $script:Cancelado = $true
    $btnCancelar.Enabled = $false
    $btnCancelar.Text = 'Cancelando…'
})
# Cerrar la ventana equivale a cancelar (salvo en la fase final, que no debe interrumpirse)
$form.Add_FormClosing({
    if (-not $script:Terminado) {
        $_.Cancel = $true
        if (-not $script:SinCancelar) { $script:Cancelado = $true; $btnCancelar.Enabled = $false; $btnCancelar.Text = 'Cancelando…' }
    }
})
$form.Show()
[System.Windows.Forms.Application]::DoEvents()

$script:UltimoMsg = ''
function Estado([int]$pct, [string]$msg) {
    $barra.Value = [Math]::Max(0, [Math]::Min(100, $pct))
    $lblMsg.Text = $msg
    if ($msg -ne $script:UltimoMsg) { Registrar "$pct % · $msg"; $script:UltimoMsg = $msg }
    [System.Windows.Forms.Application]::DoEvents()
}

function ComprobarCancelar { if ($script:Cancelado) { throw 'CANCELADO' } }

function Citar([string]$a) { if ($a -match '[\s"]') { '"' + ($a -replace '"', '\"') + '"' } else { $a } }

# Ejecuta un programa sin ventana, avanza la barra y atiende "Cancelar". Devuelve el código de salida.
function Ejecutar([int]$ini, [int]$fin, [string]$msg, [string]$exe, [string[]]$argumentos) {
    Registrar ("> {0} {1}" -f $exe, ($argumentos -join ' '))
    $salida = [IO.Path]::GetTempFileName(); $errores = [IO.Path]::GetTempFileName()
    $lineaArgs = ($argumentos | ForEach-Object { Citar $_ }) -join ' '
    $p = Start-Process -FilePath $exe -ArgumentList $lineaArgs -WindowStyle Hidden -PassThru `
         -RedirectStandardOutput $salida -RedirectStandardError $errores -WorkingDirectory $script:Trabajo
    $null = $p.Handle   # imprescindible para que ExitCode esté disponible al terminar
    $t0 = Get-Date
    while (-not $p.HasExited) {
        if ($script:Cancelado) {
            try { & taskkill.exe /PID $p.Id /T /F | Out-Null } catch { }
            throw 'CANCELADO'
        }
        $seg = ((Get-Date) - $t0).TotalSeconds
        $pct = $ini + ($fin - $ini) * (1 - [Math]::Exp(-$seg / 45.0)) * 0.95
        Estado ([int]$pct) $msg
        Start-Sleep -Milliseconds 200
    }
    $p.WaitForExit()
    Get-Content $salida, $errores -ErrorAction SilentlyContinue | Add-Content -Path $Log -Encoding UTF8
    Remove-Item $salida, $errores -Force -ErrorAction SilentlyContinue
    return $p.ExitCode
}

function Avisar([string]$texto) {
    try {
        $n = New-Object System.Windows.Forms.NotifyIcon
        $n.Icon = if (Test-Path $icono) { New-Object System.Drawing.Icon($icono) } else { [System.Drawing.SystemIcons]::Information }
        $n.Visible = $true
        $n.ShowBalloonTip(8000, $AppNombre, $texto, [System.Windows.Forms.ToolTipIcon]::Info)
        Start-Sleep -Seconds 4
        $n.Dispose()
    } catch { }
}

function Fallo([string]$mensaje) { throw "FALLO|$mensaje" }

$script:Fase = 'la preparación'
$script:Trabajo = $Proyecto
$nuevoTmp = "$Destino.nuevo"; $anteriorTmp = "$Destino.anterior"

try {
    # --- Requisitos ---------------------------------------------------------------------------
    $script:Fase = 'la comprobación de requisitos'
    Estado 2 'Comprobando requisitos…'
    if (-not [Environment]::Is64BitOperatingSystem) { Fallo 'Se necesita Windows de 64 bits.' }
    if ([Environment]::OSVersion.Version.Build -lt 17763) { Fallo 'Se necesita Windows 10 (versión 1809) o posterior.' }
    if (-not (Test-Path (Join-Path $Proyecto 'app.py')) -or -not (Test-Path (Join-Path $Proyecto 'valoracion'))) {
        Fallo 'No se encuentra el código de la aplicación. Descomprime primero el ZIP completo y ejecuta el instalador desde la carpeta descomprimida.'
    }
    try { Invoke-WebRequest -Uri 'https://pypi.org/simple/pip/' -Method Head -UseBasicParsing -TimeoutSec 15 | Out-Null }
    catch { Fallo 'No hay conexión a Internet. La primera instalación necesita descargar Python y las librerías (unos 300 MB).' }

    # --- Carpeta de trabajo (la del proyecto; si no se puede escribir en ella, una copia) ------
    $script:Fase = 'la preparación de la carpeta de trabajo'
    $prueba = Join-Path $Proyecto '.prueba_escritura'
    try { Set-Content -Path $prueba -Value '1' -ErrorAction Stop; Remove-Item $prueba -Force }
    catch {
        $script:Trabajo = Join-Path $DatosDir 'compilacion'
        New-Item -ItemType Directory -Force -Path $script:Trabajo | Out-Null
        foreach ($e in @('app.py', 'valoracion', 'comun_spec.py', 'ValoracionCursos-windows.spec', 'requirements.txt',
                         'requirements-windows.lock', 'pyproject.toml', '.python-version', 'icono.ico', 'icono.png')) {
            Copy-Item -Path (Join-Path $Proyecto $e) -Destination $script:Trabajo -Recurse -Force
        }
    }
    Registrar "Carpeta de trabajo: $($script:Trabajo)"
    $unidad = (Get-Item $script:Trabajo).PSDrive
    if ($unidad.Free -lt 3GB) { Fallo 'No hay espacio suficiente en el disco (se necesitan unos 3 GB libres).' }
    $herr = Join-Path $script:Trabajo '.herramientas'
    $comp = Join-Path $script:Trabajo '.compilacion'
    New-Item -ItemType Directory -Force -Path (Join-Path $herr 'bin'), $comp | Out-Null
    $env:UV_PYTHON_INSTALL_DIR = Join-Path $herr 'python'
    $env:UV_CACHE_DIR = Join-Path $herr 'cache'
    $env:UV_PYTHON_PREFERENCE = 'only-managed'
    $env:UV_NO_CONFIG = '1'; $env:UV_NO_PROGRESS = '1'; $env:UV_LINK_MODE = 'copy'; $env:PYTHONUTF8 = '1'
    $pyVersion = (Get-Content (Join-Path $script:Trabajo '.python-version') -Raw).Trim()
    $versionApp = ((Select-String -Path (Join-Path $script:Trabajo 'pyproject.toml') -Pattern '^version = "(.+)"').Matches[0].Groups[1].Value)

    # --- 1. uv --------------------------------------------------------------------------------------
    $script:Fase = 'la descarga de uv'
    $uv = Join-Path $herr 'bin\uv.exe'
    $uvActual = ''
    if (Test-Path $uv) { try { $uvActual = ((& $uv --version) -split ' ')[1] } catch { } }
    if ($uvActual -ne $UvVersion) {
        Estado 5 "Descargando el gestor de Python (uv $UvVersion)…"
        $url = "https://github.com/astral-sh/uv/releases/download/$UvVersion/uv-x86_64-pc-windows-msvc.zip"
        $tmp = Join-Path ([IO.Path]::GetTempPath()) ("vc_uv_" + [Guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Path $tmp | Out-Null
        try {
            Invoke-WebRequest -Uri $url -OutFile (Join-Path $tmp 'uv.zip') -UseBasicParsing
            Invoke-WebRequest -Uri "$url.sha256" -OutFile (Join-Path $tmp 'uv.sha256') -UseBasicParsing
        } catch { Fallo 'No se pudo descargar uv. Revisa la conexión a Internet.' }
        $esperada = ((Get-Content (Join-Path $tmp 'uv.sha256') -Raw).Trim() -split '\s+')[0]
        $real = (Get-FileHash (Join-Path $tmp 'uv.zip') -Algorithm SHA256).Hash
        if ($esperada.ToUpper() -ne $real.ToUpper()) { Fallo 'La descarga de uv está dañada (no coincide su huella SHA-256).' }
        Expand-Archive -Path (Join-Path $tmp 'uv.zip') -DestinationPath $tmp -Force
        $uvExe = Get-ChildItem $tmp -Recurse -Filter 'uv.exe' | Select-Object -First 1
        Copy-Item $uvExe.FullName $uv -Force
        Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
    }
    ComprobarCancelar

    # --- 2. Python aislado ----------------------------------------------------------------------------
    $script:Fase = "la descarga de Python $pyVersion"
    if ((Ejecutar 10 28 "Descargando Python $pyVersion (aislado, solo para esta app)…" $uv @('python', 'install', $pyVersion)) -ne 0) {
        Fallo "No se pudo descargar Python $pyVersion."
    }
    $venv = Join-Path $script:Trabajo '.venv'
    $py = Join-Path $venv 'Scripts\python.exe'
    $pyActual = ''
    if (Test-Path $py) { try { $pyActual = (& $py -c 'import platform;print(platform.python_version())') } catch { } }
    if ($pyActual -ne $pyVersion) {
        if (Test-Path $venv) { Remove-Item $venv -Recurse -Force }
        if ((Ejecutar 28 30 'Preparando el entorno de Python…' $uv @('venv', '--python', $pyVersion, $venv)) -ne 0) {
            Fallo 'No se pudo crear el entorno de Python.'
        }
    }
    ComprobarCancelar

    # --- 3. Dependencias (versiones exactas con huella) -----------------------------------------------
    $script:Fase = 'la instalación de las librerías'
    if ((Ejecutar 30 55 'Instalando las librerías (Qt, PDF, OCR de Windows, Excel)…' $uv @('pip', 'install', '--python', $py, '--require-hashes', '-r', (Join-Path $script:Trabajo 'requirements-windows.lock'))) -ne 0) {
        Fallo 'No se pudieron instalar las librerías. Revisa la conexión a Internet.'
    }
    ComprobarCancelar

    # --- 4. Compilación ---------------------------------------------------------------------------------
    $script:Fase = 'la compilación'
    foreach ($d in @('build', 'dist')) { $r = Join-Path $comp $d; if (Test-Path $r) { Remove-Item $r -Recurse -Force } }
    if ((Ejecutar 56 80 'Compilando la aplicación…' $py @('-m', 'PyInstaller', '--noconfirm', '--clean', '--log-level', 'WARN',
            '--distpath', (Join-Path $comp 'dist'), '--workpath', (Join-Path $comp 'build'), 'ValoracionCursos-windows.spec')) -ne 0) {
        Fallo 'La compilación ha fallado.'
    }
    $appNueva = Join-Path $comp "dist\$CarpetaApp"
    if (-not (Test-Path (Join-Path $appNueva $Ejecutable))) { Fallo 'La compilación no ha generado la aplicación.' }
    ComprobarCancelar

    # --- 5. Autoprueba ----------------------------------------------------------------------------------
    $script:Fase = 'la autoprueba'
    Estado 81 'Comprobando que todo funciona (OCR de Windows, PDF, Excel y ventana)…'
    $env:QT_QPA_PLATFORM = 'offscreen'
    $codigo = Ejecutar 81 84 'Comprobando que todo funciona (OCR de Windows, PDF, Excel y ventana)…' (Join-Path $appNueva $Ejecutable) @('--selftest')
    Remove-Item Env:\QT_QPA_PLATFORM
    $avisoOcr = $false
    if ($codigo -eq 2) { $avisoOcr = $true; Registrar 'Aviso: el OCR de Windows no está disponible (paquete de idioma).' }
    elseif ($codigo -ne 0) { Fallo 'La autoprueba de la aplicación ha fallado.' }
    ComprobarCancelar

    # --- 6. Instalación (sustitución atómica) ------------------------------------------------------------
    $script:Fase = 'la instalación'
    $script:SinCancelar = $true
    $btnCancelar.Enabled = $false
    Estado 86 'Instalando…'
    Copy-Item (Join-Path $Proyecto 'instalador\desinstalar.ps1') (Join-Path $appNueva 'desinstalar.ps1') -Force
    Get-Process -Name ([IO.Path]::GetFileNameWithoutExtension($Ejecutable)) -ErrorAction SilentlyContinue | ForEach-Object {
        $_.CloseMainWindow() | Out-Null
        if (-not $_.WaitForExit(15000)) { $_.Kill() }
    }
    foreach ($r in @($nuevoTmp, $anteriorTmp)) { if (Test-Path $r) { Remove-Item $r -Recurse -Force } }
    New-Item -ItemType Directory -Force -Path (Split-Path $Destino) | Out-Null
    Copy-Item $appNueva $nuevoTmp -Recurse -Force
    if (Test-Path $Destino) { Rename-Item $Destino (Split-Path $anteriorTmp -Leaf) }
    Rename-Item $nuevoTmp (Split-Path $Destino -Leaf)
    if (Test-Path $anteriorTmp) { Remove-Item $anteriorTmp -Recurse -Force }
    $exeFinal = Join-Path $Destino $Ejecutable

    # --- 7. Menú Inicio, asociación .vcursos y "Aplicaciones instaladas" ---------------------------------
    Estado 92 'Registrando la app en el menú Inicio…'
    $wsh = New-Object -ComObject WScript.Shell
    $acceso = $wsh.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Programs')) "$AppNombre.lnk"))
    $acceso.TargetPath = $exeFinal
    $acceso.WorkingDirectory = $Destino
    $acceso.IconLocation = "$exeFinal,0"
    $acceso.Description = 'Valoración de cursos en procesos selectivos. Creado por Fernando Jesús Hernández Ruiz, Técnico de Administración General, Ayuntamiento de Benalmádena'
    $acceso.Save()
    $clases = 'HKCU:\Software\Classes'
    New-Item -Path "$clases\.vcursos" -Force | Out-Null
    Set-ItemProperty -Path "$clases\.vcursos" -Name '(default)' -Value 'ValoracionCursos.Proyecto'
    New-Item -Path "$clases\ValoracionCursos.Proyecto\shell\open\command" -Force | Out-Null
    Set-ItemProperty -Path "$clases\ValoracionCursos.Proyecto" -Name '(default)' -Value 'Proyecto de valoración de cursos'
    New-Item -Path "$clases\ValoracionCursos.Proyecto\DefaultIcon" -Force | Out-Null
    Set-ItemProperty -Path "$clases\ValoracionCursos.Proyecto\DefaultIcon" -Name '(default)' -Value "`"$exeFinal`",0"
    Set-ItemProperty -Path "$clases\ValoracionCursos.Proyecto\shell\open\command" -Name '(default)' -Value "`"$exeFinal`" `"%1`""
    $desinst = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ValoracionCursos'
    New-Item -Path $desinst -Force | Out-Null
    $valores = @{
        DisplayName = $AppNombre; DisplayVersion = $versionApp; DisplayIcon = "$exeFinal,0"
        Publisher = 'Fernando Jesús Hernández Ruiz, Técnico de Administración General, Ayuntamiento de Benalmádena'
        InstallLocation = $Destino
        UninstallString = "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$Destino\desinstalar.ps1`""
    }
    foreach ($k in $valores.Keys) { Set-ItemProperty -Path $desinst -Name $k -Value $valores[$k] }
    Set-ItemProperty -Path $desinst -Name 'NoModify' -Value 1 -Type DWord
    Set-ItemProperty -Path $desinst -Name 'NoRepair' -Value 1 -Type DWord

    # --- 8. ZIP portátil para reinstalar o compartir --------------------------------------------------------
    $script:Fase = 'la creación del ZIP portátil'
    Estado 95 'Creando el paquete para reinstalar o compartir…'
    $zipPortatil = Join-Path $script:Trabajo "Valoracion Cursos $versionApp (Windows, portable).zip"
    try {
        if (Test-Path $zipPortatil) { Remove-Item $zipPortatil -Force }
        Compress-Archive -Path $appNueva -DestinationPath $zipPortatil -CompressionLevel Optimal
    } catch { Registrar "Aviso: no se pudo crear el ZIP portátil ($_)."; $zipPortatil = '' }

    # --- 9. Fin ---------------------------------------------------------------------------------------------------
    $script:Terminado = $true
    Estado 100 'Instalación completada. Abriendo Valoración Cursos…'
    Registrar "Instalada en: $Destino · ZIP: $zipPortatil"
    Start-Process -FilePath $exeFinal -WorkingDirectory $Destino
    $texto = "Instalación completada (versión $versionApp). Está en el menú Inicio."
    if ($avisoOcr) { $texto += ' Aviso: para leer documentos escaneados instala el idioma Español en Configuración > Hora e idioma.' }
    Avisar $texto
    Registrar '== Fin correcto =='
    $form.Close()
    exit 0
}
catch {
    $script:Terminado = $true
    $msg = "$_"
    Registrar "ERROR en $($script:Fase): $msg"
    Registrar ($_.ScriptStackTrace)
    # Restaurar la versión anterior si el fallo llegó en mitad de la sustitución
    try {
        if ((Test-Path $anteriorTmp) -and -not (Test-Path $Destino)) { Rename-Item $anteriorTmp (Split-Path $Destino -Leaf); Registrar 'Versión anterior restaurada.' }
        if (Test-Path $nuevoTmp) { Remove-Item $nuevoTmp -Recurse -Force }
    } catch { Registrar "No se pudo restaurar: $_" }
    $form.Hide()
    if ($msg -eq 'CANCELADO') {
        Avisar 'Instalación cancelada. No se ha cambiado nada.'
    } else {
        if ($msg.StartsWith('FALLO|')) { $explicacion = $msg.Substring(6) }
        else { $explicacion = "Se ha producido un error inesperado durante $($script:Fase)." }
        $r = [System.Windows.Forms.MessageBox]::Show(
            "$explicacion`n`nLa versión que tuvieras instalada sigue funcionando.`n`n¿Quieres ver el registro con el detalle?",
            "No se ha podido instalar $AppNombre", 'YesNo', 'Error')
        if ($r -eq 'Yes') { Start-Process notepad.exe -ArgumentList "`"$Log`"" }
    }
    $form.Close()
    exit 1
}
