#requires -version 5.1
# Desinstalador de "Valoración Cursos" (Windows). Conserva los ajustes y los proyectos del usuario
# (%APPDATA%\ValoracionCursos) por si se vuelve a instalar.
# Creado por Fernando Jesús Hernández Ruiz, Técnico de Administración General, Ayuntamiento de Benalmádena.
Add-Type -AssemblyName System.Windows.Forms
$AppNombre = 'Valoración Cursos'
$r = [System.Windows.Forms.MessageBox]::Show("¿Desinstalar $AppNombre?`n`nTus ajustes y proyectos guardados se conservan.",
                                             "Desinstalar $AppNombre", 'YesNo', 'Question')
if ($r -ne 'Yes') { exit 0 }
$destino = Join-Path $env:LOCALAPPDATA 'Programs\Valoracion Cursos'
if ((Split-Path -Parent $PSCommandPath) -ne $destino) { exit 1 }
Get-Process -Name 'Valoracion Cursos' -ErrorAction SilentlyContinue | ForEach-Object {
    $null = $_.CloseMainWindow()
    if (-not $_.WaitForExit(10000)) {
        [System.Windows.Forms.MessageBox]::Show("Guarda el trabajo y cierra la aplicación antes de desinstalar.") | Out-Null
        exit 1
    }
}
foreach ($acceso in @(
    (Join-Path ([Environment]::GetFolderPath('Programs')) "$AppNombre.lnk"),
    (Join-Path ([Environment]::GetFolderPath('Desktop')) "$AppNombre.lnk")
)) {
    Remove-Item -LiteralPath $acceso -Force -ErrorAction SilentlyContinue
}
foreach ($k in @('HKCU:\Software\Classes\.vcursos', 'HKCU:\Software\Classes\ValoracionCursos.Proyecto',
                 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ValoracionCursos')) {
    Remove-Item $k -Recurse -Force -ErrorAction SilentlyContinue
}
Set-Location $env:TEMP
# La carpeta del programa se borra al terminar este script (no puede borrarse a sí misma mientras se ejecuta)
Start-Process -FilePath 'cmd.exe' -ArgumentList "/c timeout /t 2 /nobreak >nul & rmdir /s /q `"$destino`"" -WindowStyle Hidden
[System.Windows.Forms.MessageBox]::Show("$AppNombre se ha desinstalado.", "Desinstalar $AppNombre", 'OK', 'Information') | Out-Null
