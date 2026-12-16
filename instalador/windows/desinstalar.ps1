#requires -version 5.1
# Desinstalador de "Valoración Cursos" (Windows). Conserva los ajustes y los datos del usuario
# (%APPDATA%\ValoracionCursos) por si se vuelve a instalar.
Add-Type -AssemblyName System.Windows.Forms
$AppNombre = 'Valoración Cursos'
$r = [System.Windows.Forms.MessageBox]::Show("¿Desinstalar $AppNombre?`n`nTus ajustes y proyectos guardados se conservan.",
                                             "Desinstalar $AppNombre", 'YesNo', 'Question')
if ($r -ne 'Yes') { exit 0 }
$destino = Split-Path -Parent $PSCommandPath
Get-Process -Name 'Valoracion Cursos' -ErrorAction SilentlyContinue | ForEach-Object { $_.CloseMainWindow() | Out-Null; if (-not $_.WaitForExit(10000)) { $_.Kill() } }
Remove-Item (Join-Path ([Environment]::GetFolderPath('Programs')) "$AppNombre.lnk") -Force -ErrorAction SilentlyContinue
foreach ($k in @('HKCU:\Software\Classes\.vcursos', 'HKCU:\Software\Classes\ValoracionCursos.Proyecto',
                 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ValoracionCursos')) {
    Remove-Item $k -Recurse -Force -ErrorAction SilentlyContinue
}
# La carpeta del programa se borra al terminar este script (no puede borrarse a sí misma mientras se ejecuta)
Start-Process -FilePath 'cmd.exe' -ArgumentList "/c timeout /t 2 /nobreak >nul & rmdir /s /q `"$destino`"" -WindowStyle Hidden
[System.Windows.Forms.MessageBox]::Show("$AppNombre se ha desinstalado.", "Desinstalar $AppNombre", 'OK', 'Information') | Out-Null
