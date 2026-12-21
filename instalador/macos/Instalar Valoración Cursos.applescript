-- INSTALAR VALORACIÓN CURSOS (macOS)
--
-- Pulsa el botón ▶ (Ejecutar) de la barra de esta ventana para instalar la aplicación.
-- No hace falta Terminal. La instalación continúa en segundo plano con su propia ventana de
-- progreso; puedes cerrar esta ventana del Editor de Scripts cuando aparezca.
--
-- Por qué un script y no una app: macOS bloquea ("está dañado") cualquier app descargada que no
-- esté notarizada por Apple. Un script abierto en el Editor de Scripts no es una app y no pasa
-- por ese bloqueo. La aplicación se prepara y firma en tu propio Mac.
--
-- Creado por Fernando Jesús Hernández Ruiz, Técnico de Administración General, Ayuntamiento de Benalmádena.

on run
	set rutaDocumento to missing value
	try
		tell application "Script Editor" to set rutaDocumento to path of front document
	end try
	if rutaDocumento is missing value or rutaDocumento is "" then
		display alert "No se encuentra la carpeta del instalador" message "Abre este archivo con doble clic desde la carpeta descomprimida del ZIP y pulsa ▶ de nuevo." as warning
		return
	end if
	set carpeta to do shell script "dirname " & quoted form of rutaDocumento
	set guion to carpeta & "/instalador/macos/instalar.sh"
	set appPre to carpeta & "/instalador/macos/app/Valoración Cursos.app"
	set codigoApp to carpeta & "/app.py"
	set hayPrecompilada to false
	try
		do shell script "test -f " & quoted form of guion
	on error
		display alert "Faltan archivos del instalador" message "Descomprime de nuevo el ZIP completo y abre este archivo desde la carpeta descomprimida." as warning
		return
	end try
	try
		do shell script "test -d " & quoted form of appPre
		set hayPrecompilada to true
	on error
		try
			do shell script "test -f " & quoted form of codigoApp
		on error
			display alert "Faltan archivos del instalador" message "Descomprime de nuevo el ZIP completo y abre este archivo desde la carpeta descomprimida." as warning
			return
		end try
	end try

	set versionApp to ""
	try
		set versionApp to do shell script "if [ -f " & quoted form of (carpeta & "/instalador/macos/VERSION") & " ]; then tr -d '[:space:]' < " & quoted form of (carpeta & "/instalador/macos/VERSION") & "; elif [ -f " & quoted form of (carpeta & "/valoracion/__init__.py") & " ]; then sed -n 's/^__version__ = \"\\(.*\\)\"/\\1/p' " & quoted form of (carpeta & "/valoracion/__init__.py") & " | head -1; fi"
	end try
	set tituloVer to "Valoración Cursos"
	if versionApp is not "" then set tituloVer to tituloVer & " " & versionApp

	if hayPrecompilada then
		set detalleModo to "Tarda menos de un minuto y no necesita conexión a Internet. Se abrirá una ventana con el progreso y tus ajustes y datos se conservan."
	else
		set detalleModo to "La primera vez tarda unos minutos y descarga unos 300 MB para compilar la aplicación. Se abrirá una ventana con el progreso y tus ajustes y datos se conservan."
	end if

	set creditos to "Creado por Fernando Jesús Hernández Ruiz, Técnico de Administración General, Ayuntamiento de Benalmádena."
	set respuesta to display dialog "Se va a instalar " & tituloVer & " en la carpeta Aplicaciones." & return & return & detalleModo & return & return & creditos buttons {"Cancelar", "Instalar"} default button "Instalar" cancel button "Cancelar" with title ("Instalar " & tituloVer) with icon note
	-- La instalación se ejecuta en segundo plano: esta ventana puede cerrarse
	do shell script "nohup /bin/bash " & quoted form of guion & " >/dev/null 2>&1 &"
end run
