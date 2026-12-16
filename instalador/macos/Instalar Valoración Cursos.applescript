-- INSTALAR VALORACIÓN CURSOS (macOS)
--
-- Pulsa el botón ▶ (Ejecutar) de la barra de esta ventana para instalar la aplicación.
-- No hace falta Terminal. La instalación continúa en segundo plano con su propia ventana de
-- progreso; puedes cerrar esta ventana del Editor de Scripts cuando aparezca.
--
-- Por qué un script y no una app: macOS bloquea ("está dañado") cualquier app descargada que no
-- esté notarizada por Apple. Un script abierto en el Editor de Scripts no es una app y no pasa
-- por ese bloqueo. La aplicación que se instala se compila y se firma en este Mac.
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
	try
		do shell script "test -f " & quoted form of guion & " && test -f " & quoted form of (carpeta & "/app.py")
	on error
		display alert "Faltan archivos del instalador" message "Descomprime de nuevo el ZIP completo y abre este archivo desde la carpeta descomprimida." as warning
		return
	end try
	set respuesta to display dialog "Se va a instalar Valoración Cursos en la carpeta Aplicaciones." & return & return & "La primera vez tarda unos minutos y descarga unos 300 MB. Se abrirá una ventana con el progreso y, al terminar, la app se abrirá sola. Tus ajustes y datos se conservan." buttons {"Cancelar", "Instalar"} default button "Instalar" cancel button "Cancelar" with title "Instalar Valoración Cursos" with icon note
	-- La instalación se ejecuta en segundo plano: esta ventana puede cerrarse
	do shell script "nohup /bin/bash " & quoted form of guion & " >/dev/null 2>&1 &"
end run
