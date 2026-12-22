# Valoración de Cursos 2.1.0: contexto completo del proyecto

Documento de traspaso para continuar el desarrollo en otro asistente. Recoge qué es la aplicación, cómo está construida, qué reglas aplica, todo lo que se ha cambiado hasta ahora, cómo se prueba y empaqueta, y qué queda pendiente.

## 1. Presentación

**Valoración de Cursos** es una aplicación de escritorio local (macOS y Windows) que ayuda al tribunal o a la Sección de Recursos Humanos a valorar los cursos de formación presentados por los aspirantes en la fase de concurso de los procesos selectivos del Ayuntamiento de Benalmádena.

* **Autor y titular:** Fernando Jesús Hernández Ruiz, Técnico de Administración General, Ayuntamiento de Benalmádena. Este crédito aparece en el pie de la ventana, en el diálogo "Acerca de", en el Info.plist de macOS y en la información de versión de Windows. Debe conservarse siempre.
* **Funcionamiento en una frase:** se crea un aspirante, se arrastran sus certificados (PDF digitales, PDF escaneados o imágenes), la app lee cada documento (con OCR si hace falta), separa los cursos, detecta horas o ECTS, entidad, denominación y materia, propone VALORABLE / NO VALORABLE / DUDOSO con motivos, el usuario revisa y corrige, y se exporta un Excel por aspirante y un Excel resumen.
* **Todo es local:** no envía nada a Internet. El OCR es el del propio sistema operativo.
* **Versión actual:** 2.1.0 (diciembre de 2026). Equivalencia con la 1.6 comprobada (con las mejoras de criterios de la 2.1.0 registradas y explicadas en `pruebas/cambios_2.1.0.json`).

## 2. Funcionalidades

1. **Proyectos con varios aspirantes.** Lista lateral de aspirantes; cada uno con sus cursos. Proyecto guardable en archivo `.vcursos` (JSON), con autoguardado automático 1,5 segundos después de cada cambio, copia de seguridad del autoguardado anterior y recuperación al abrir tras un cierre inesperado. Doble clic en un `.vcursos` lo abre (asociación de tipo de archivo en macOS y Windows).
2. **Importación masiva:** arrastrar y soltar archivos o carpetas, o botones "Añadir archivos/carpeta". Formatos: PDF, JPG, PNG, TIFF, BMP, GIF, WEBP y HEIC/HEIF (HEIC/HEIF solo en macOS).
3. **Lectura de documentos:**
   * PDF digital: capa de texto con pypdfium2.
   * OCR solo cuando hace falta: texto de la página con menos de 15 caracteres, una imagen escaneada que cubre al menos el 25 % de la página o una capa de texto basura. Opción "Forzar OCR".
   * Motor OCR: macOS usa Apple Vision (ocrmac, idiomas es-ES y en-US, nivel "accurate"); Windows usa el OCR integrado de Windows (Windows.Media.Ocr mediante pywinrt, idioma es-ES o, en su defecto, los del perfil del usuario); en ambos, Tesseract como respaldo si está instalado.
   * Prueba de giros (90/180/270) en escaneados torcidos; detección de páginas en blanco para no perder tiempo en giros.
4. **Separación de cursos dentro de un archivo** (modo auto / por archivo / por página): un PDF con 40 certificados se divide en 40 cursos. Usa el nombre del aspirante y patrones de anverso/reverso/anexo para no partir el reverso de un diploma como curso independiente.
5. **Extractos para revisión:** si un archivo contiene varios cursos, al abrir un curso concreto se abre un PDF extracto solo con sus páginas (en la carpeta de datos de la app; se limpian los de más de 120 días). Botón aparte "Abrir original" para el archivo completo.
6. **Comprobación del nombre del aspirante:** avisa si el certificado no contiene el nombre del aspirante (comprobación en vivo al escribir el nombre; desactivable).
7. **Detección automática** de horas (incluye "20 h", "20 horas", números en letra, separadores de miles, sin confundir horas del reloj ni fechas), ECTS (1 ECTS = 25 h), créditos sin indicar ECTS (pasa a dudoso), entidad organizadora u homologadora, denominación del curso y materias.
8. **Clasificación con motivos** (ver apartado 3) y alertas (duplicados probables, lectura OCR de baja calidad, duración superior a 600 h, nombre no encontrado).
9. **Revisión manual:** cambiar la decisión, editar horas, denominación y entidad (reevalúa al editar), observaciones por curso, curso manual, eliminar cursos, "Reaplicar criterios" conservando decisiones manuales y observaciones.
10. **Parámetros:** valor por hora (por defecto 0,01 puntos), tope de puntuación (0 = sin tope), horas mínimas por curso (0 = sin mínimo), palabras clave adicionales de la plaza y palabras clave de materias ajenas (proponen NO VALORABLE).
11. **Exportación a Excel** (openpyxl): un Excel por aspirante y un Excel resumen cuya hoja "Resumen" enlaza con fórmulas a la hoja de cada aspirante; hoja de criterios; fuente Book Antiqua 11; texto justificado; metadatos del archivo vaciados (sin autor ni creador); saneado de caracteres ilegales y de textos que empiezan por "=".
12. **Interfaz:** PySide6 (Qt 6.12), tema claro forzado (en modo oscuro de macOS la interfaz se veía mal), traducción de Qt al español, icono propio, botón de créditos.

## 3. Criterios de valoración (bases del proceso)

Aplicados en `valoracion/reglas.py` y `valoracion/motor.py` (funciones `detectar_entidad` y `clasificar`):

* Se valoran cursos convocados u homologados por el **Ayuntamiento de Benalmádena**, **centros oficiales** o **Administraciones Públicas**.
* También los de **Colegios Profesionales** y **organizaciones sindicales integrantes del AFEDAP** (CCOO, UGT, CSIF, CIG, ELA), realizados y acreditados por ellas, sin necesidad de homologación. Otros sindicatos: DUDOSO.
* **Universidades** públicas y privadas con valoración en **créditos ECTS** (1 ECTS = 25 horas). Universidad sin ECTS: DUDOSO (solo valorable si es pública).
* **Sin horas no se valora** (NO VALORABLE), salvo documento ilegible o créditos sin ECTS (DUDOSO).
* **No se valoran cursos para obtener una titulación oficial** (grados, másteres oficiales, etc.). Se detectan negaciones del tipo "no constituye título oficial". Mención débil: DUDOSO.
* **Entidad privada** sin homologación: NO VALORABLE. Entidad privada que menciona a una Administración sin constar convocatoria u homologación: DUDOSO.
* **Relación con la plaza:** materias enumeradas en las bases (16, con palabras clave de peso 2 y 1; una materia se considera relacionada al alcanzar 2 puntos; "Idiomas" no cuenta con indicios débiles solo en el título):
  1. Conocimientos digitales/informáticos
  2. Conocimiento de la Organización Municipal
  3. Conocimiento de técnicas de organización
  4. Idiomas
  5. Liderazgo y motivación de personas
  6. Detectar y resolver problemas
  7. Habilidades sociales y comunicación
  8. Iniciativa
  9. Motivación laboral
  10. Coordinación y trabajo en equipo
  11. Resistencia a la tensión
  12. Igualdad
  13. Gobierno Abierto
  14. Organizativas
  15. Enfoque a la Calidad
  16. Seguridad y salud

  Sin materia identificada: DUDOSO. Coincidencia con "palabras clave de materias ajenas": NO VALORABLE.
* **Regla de decisión:** cualquier motivo de exclusión da NO VALORABLE; si no, cualquier duda da DUDOSO; si no, VALORABLE. La propuesta automática se guarda aparte de la decisión manual.

## 4. Arquitectura y archivos

| Archivo | Contenido |
|---|---|
| `valoracion/__init__.py` | Única fuente del número de versión (`__version__`). |
| `app.py` | Punto de entrada. `--selftest` comprueba OCR (imagen generada), PDF digital incrustado (25 h, Igualdad), metadatos del Excel y construcción de la ventana. |
| `valoracion/reglas.py` | Materias y palabras clave, patrones de entidades, titulación oficial, textos de criterios. |
| `valoracion/motor.py` | Dataclasses `Curso`, `Config`, `Aspirante`; extracción de páginas y OCR por plataforma; segmentación; detección de horas, ECTS, entidad, título y materias; clasificación; duplicados; totales y puntos; extractos PDF. |
| `valoracion/excel.py` | Exportación a Excel por aspirante y resumen. |
| `valoracion/gui.py` | Interfaz Qt completa (ventana, tabla de cursos, panel de detalle, autoguardado, apertura de documentos, Acerca de). `APP_VERSION` y constantes de autoría. |
| `comun_spec.py` | Configuración común de PyInstaller: versión, módulos ocultos, exclusiones, filtrado de traducciones Qt. |
| `ValoracionCursos.spec` | Compilación macOS (bundle `Valoración Cursos.app`, id `es.rrhh.valoracioncursos`, arm64, macOS 14.4 o posterior, tipos de documento, crédito). |
| `ValoracionCursos-windows.spec` | Compilación Windows (icono .ico, información de versión, excluye ocrmac). |
| `requirements.txt`, `requirements-macos.lock`, `requirements-windows.lock` | Dependencias por rangos y bloqueos con huellas SHA-256 por plataforma. |
| `pyproject.toml`, `.python-version` | Python 3.15.2 exacto (requires-python ">=3.15,<3.16"). |
| `instalador/macos/` | `Instalar Valoración Cursos.applescript` (se abre en el Editor de Scripts y se ejecuta con ▶), `instalar.sh` (todo el proceso), `progreso.js` (ventana de progreso Cocoa en JXA), `permisos.entitlements`, `LEEME.txt`. |
| `instalador/windows/` | `instalar.ps1` (ventana WinForms de progreso), `desinstalar.ps1`, `LEEME.txt`. El `.cmd` de arranque lo genera `empaquetar.py`. |
| `empaquetar.py` | Genera los dos ZIP de entrega para macOS y Windows (con la app precompilada o desde código). |
| `.github/workflows/compilar.yml` | Compilación, autoprueba, empaquetado y creación de Release en GitHub Actions (`macos-15` y `windows-latest`). |
| `pruebas/` | Pruebas automáticas y datos de prueba (ver apartado 7). |

**Pila técnica:** Python 3.15.2 (con importaciones diferidas `lazy import` del PEP 810, solo a nivel de módulo), PySide6-Essentials 6.12, pypdfium2 5.15.2, Pillow 13, openpyxl 3.1.5, ocrmac 1.0.1 (macOS), winrt 4.2.1 (Windows), pytesseract (respaldo), PyInstaller 6.22.3 en modo onedir sin UPX, uv 0.13.10 para gestionar Python y dependencias.

**Datos del usuario:** macOS `~/Library/Application Support/ValoracionCursos`; Windows `%APPDATA%\ValoracionCursos` (configuración, autoguardado, extractos). Registros del instalador de macOS en `~/Library/Logs/ValoracionCursos`.

## 5. Instalación

### macOS (Mac con chip Apple, macOS 14.4 o posterior)
1. Descomprimir el ZIP.
2. Doble clic en `Instalar Valoración Cursos.applescript` (se abre en el Editor de Scripts) y pulsar ▶ Ejecutar; confirmar "Instalar".
3. El ZIP de la publicación ya contiene la app. El instalador comprueba el equipo, prepara una copia, la firma localmente, verifica OCR, PDF, Excel y ventana, instala en Aplicaciones y repite la autoprueba. Genera el DMG junto al instalador o en Descargas y ofrece abrir la app. No necesita Internet. Solo se compila si se usa el paquete de código.
4. La app instaladora sin notarizar dio el aviso «está dañado» en la 2.0.2. Se mantiene el Editor de Scripts y su ventana de progreso. La firma local no equivale a notarización. El ensayo automatizado de la instalación no reproduce los permisos ni los avisos al descargar en Safari.

### Windows (Windows 10 1809 o posterior, u 11, de 64 bits)
`Instalar Valoracion Cursos.cmd` lanza PowerShell oculto con ventana de progreso; instala en `%LOCALAPPDATA%\Programs`, crea acceso en el menú Inicio, asocia `.vcursos`, añade entrada de desinstalación y genera un ZIP portátil. Sin permisos de administrador. Registro en `%LOCALAPPDATA%\ValoracionCursos\Logs`.

## 6. Historial de cambios

### Serie 1.x (hasta la 1.6, solo macOS)
* Primera versión: importación masiva, detección de horas y ECTS, clasificación según las bases, Excel por aspirante y resumen, app de macOS.
* Lectura de PDF escaneados e imágenes con OCR (requisito expreso desde el principio).
* Corrección de la lista de materias: la lista correcta es la de 16 materias del apartado 3 (se añadieron Idiomas y Gobierno Abierto; se quitaron Orientación Laboral, Metodología Didáctica, Fomento del Empleo, Intermediación Laboral y Creación de Empresas).
* Modo oscuro: la interfaz se veía mal; se fuerza tema claro.
* Campo de nombre del aspirante que no dejaba escribir espacios (el repintado de la lista reescribía el texto); corregido.
* Certificados con el nombre visible que no se detectaban y horas no leídas; mejoras de OCR y detección.
* Reversos de diplomas separados como cursos distintos; segmentación por nombre del aspirante y anexos.
* Aviso de nombre no encontrado desfasado; verificación en vivo.
* Botón de créditos del autor.
* Instalación como app nativa de macOS (Aplicaciones y .dmg).
* Revisión exhaustiva de errores, entre otros: menciones a Benalmádena que no eran del Ayuntamiento, títulos de ponentes confundidos con titulación oficial, negaciones de título oficial, "20 h", separadores de miles, entidad privada que cita un Ayuntamiento, pérdida de datos del proyecto, guardado atómico, caracteres ilegales y textos con "=" en Excel, PDF ilegible o protegido (fila DUDOSO en lugar de error), observaciones perdidas al reaplicar, horas editadas sin reevaluar, aviso de duplicado desfasado, zona de arrastre desactivada, escape de HTML, cierre durante el OCR, detección del cierre de la app.
* OCR: el detector de páginas en blanco saltaba páginas con poco texto; ahora siempre se hace OCR y el detector solo evita probar giros. Las páginas digitales cortas ya no pasan por OCR innecesariamente.
* Extractos por curso para archivos con varios cursos (petición de revisar un curso concreto sin abrir un PDF de 40 cursos).

### Versión 2.0 (modernización)
* Python 3.15.2 gestionado con uv, dependencias actualizadas y bloqueadas con huellas.
* Arranque más rápido: importaciones diferidas (PEP 810), la ventana se muestra antes de cualquier preparación, PyInstaller onedir sin UPX, exclusión de módulos no usados, solo traducciones Qt en español. Medición (mediana de 3 series de 7 aperturas, equipo de pruebas): app compilada 263 a 192 ms (menos 27 %), desde código fuente 255 a 157 ms (menos 38 %), módulos cargados al abrir 374 a 162 (menos 57 %).
* Primera versión para Windows, con OCR integrado de Windows.
* Instalador de macOS sin Terminal con ventana de progreso, cancelación, registro, sustitución atómica, autoprueba, firma local y .dmg.
* Compatibilidad revisada con macOS 27.
* Pruebas de equivalencia con la 1.6 (22 certificados, totales y celdas de Excel idénticos).

### Versión 2.0.1
* El instalador de macOS fallaba sin dejar registro: el ejecutable principal del instalador era un script sin firma. Se sustituyó por un lanzador nativo firmado. (Esta vía quedó superada por la 2.0.2.)
* Windows sin cambios; versión igualada.

### Versión 2.0.2
* El instalador de macOS mostraba "está dañado y no se puede abrir" (Gatekeeper con app descargada no notarizada en chip Apple). Se elimina la app instaladora y se sustituye por `Instalar Valoración Cursos.applescript`, que se ejecuta desde el Editor de Scripts; `instalar.sh` pasa a ejecutarse desde `instalador/macos/` dentro de la carpeta del proyecto y quita la marca de cuarentena antes de compilar.
* LEEME de macOS reescrito con los pasos nuevos; LEEME de Windows y título de la ventana del instalador actualizados a 2.0.2.
* La aplicación en sí no cambia respecto a la 2.0.

### Versión 2.9.3 (prueba de Baremator 3.0, fase 2; sin publicar)
* Corrige la lectura de bases con una titulación dentro de Formación (el máximo del concurso lo confirma), añade «Mover a» y el criterio de contrato en vigor hasta el fin del plazo de solicitudes, que es el que aplica el Ayuntamiento.

### Versión 2.9.2 (prueba de Baremator 3.0, fase 2; sin publicar)
* Compilación de prueba de la fase 2 de Baremator 3.0 (diseño en `docs/DISENO_3.0.md`): motor de baremo, proyecto en formato 2 con conversión desde la 2.1.0 y pantalla del baremo con la carga de las bases. No es la versión publicada: la 2.1.0 sigue siendo la actual hasta la 3.0.0.

### Versión 2.1.0 (actual)
* **Fuente única de versión:** `valoracion/__init__.py` (`__version__`), leída por `pyproject.toml`, `comun_spec.py`, `valoracion/gui.py`, `empaquetar.py`, los instaladores y verificada por `pruebas/test_version.py`.
* **Instaladores con app precompilada y ventana renovada:**
  * Windows: ventana WinForms al estilo del Anonimizador (bienvenida con créditos, casilla de acceso en escritorio, proceso trabajador aparte sin congelarse, barra de progreso, cancelar, «Ver registro» y aviso final), desbloqueo automático (`Unblock-File`), asociación `.vcursos`, desinstalación desde Configuración > Aplicaciones y modos paquete/código (`-SoloCompilar`, `-SinVentana`).
  * macOS: se mantiene el lanzamiento mediante `Instalar Valoración Cursos.applescript` con bienvenida renovada y créditos, ventana `progreso.js` con aviso final («Abrir Valoración Cursos», «Mostrar .dmg», «Ver registro»), y `instalar.sh` con soporte para app precompilada en ZIP (sin Internet) o compilación desde código.
  * Flujo `.github/workflows/compilar.yml`: compila en `macos-15` y `windows-latest`, pasa la autoprueba, mide el arranque, empaqueta con `ditto`/`zipfile`, verifica los ZIP descomprimiéndolos y publicando Release.
* **Motor y fiabilidad:** cancelación de PDF sin añadir cursos parciales y con aviso; progreso por página; límite del OCR de Windows ajustado a 2.600 px; cierre de imágenes tras leer; enlace al `.vcursos` conservado al recuperar autoguardado; recálculo de duplicados al eliminar cursos; diálogos Qt (`DontUseNativeDialog`) en lugar de nativos; tanteo previo a media resolución de los giros en OCR; fórmula dinámica en la columna «Observación» del Excel resumen.
* **Criterios y tribunal:** corrección de horarios confundidos con duración («de 9 a 14 horas») y menciones al Ayuntamiento en el puesto del alumno; duración en minutos; «en colaboración con», discrepancias entre ECTS y horas y sumas de teoría y práctica sin total explícito pasan a DUDOSO; detección de posibles duplicados aproximados; filtro «Solo dudosos», botón y atajo F3 «Siguiente dudoso», atajos V / D / N, tabla ordenable, botón «Exportar todo» y motor OCR en «Acerca de».
* **Interfaz:** estilo unificado con el Anonimizador (fondo claro cálido, tarjetas redondeadas, parámetros plegables, acciones agrupadas y progreso integrado).

## 7. Pruebas

* `python pruebas/ejecutar_pruebas.py` (con el Python 3.15 del proyecto y `QT_QPA_PLATFORM=offscreen` si no hay pantalla) ejecuta:
  * Equivalencia con la 1.6: vuelca los resultados de los 22 certificados de `pruebas/datos` y los compara con `referencia_v1.6.json` (tolerante con pequeñas diferencias de OCR en macOS y Windows).
  * Las pruebas de interfaz, novedades y versión verifican la recuperación, cancelación, edición, duplicados, exportación y codificación de los instaladores.
  * `test_extractos.py`: PDF de 40 cursos, separación y extractos.
  * `test_ocr_plataformas.py`: simula las API de Windows y de Apple con sus firmas reales para comprobar que cada plataforma usa su motor (requiere Tesseract).
* Se comparan 22 certificados con la referencia intacta. Las 24 observaciones del Excel resumen se evalúan con formulas en dos configuraciones. Los diez casos adicionales de cambios_2.1.0.json documentan los resultados anteriores y los aprobados. Al añadir manualmente 5 h en la simulación de reanálisis, el curso de la UMA pasa a DUDOSO por contradecir 15 ECTS y el máster oficial conserva la exclusión con un aviso por contradecir 60 ECTS. No cambian las propuestas iniciales de la referencia. Se comprueba que editar el título no resuelve una duda de duración.
* La simulación en Linux se lanza con «bash pruebas/instalador_macos/simular.sh escenario ruta_a_python». Los escenarios son exito, paquete, fallo_autoprueba, fallo_instalada, fallo_primera, cancelar e incompleto. El simulador comprueba también el estado final y devuelve error si es incorrecto.
* Medidas en Linux con Python 3.15.2 y Tesseract 5.5.6, de la 2.0.2 a la 2.1.0. Arranque desde código con Qt sin pantalla (mediana de siete procesos) de 238 a 238 ms en la revisión final (249 ms en una revisión intermedia). Lote digital de 40 cursos de 98 a 99 ms. El mismo lote de 54 páginas rasterizado a 200 ppp con inclinación y desenfoque de 38,6 a 30,2 s. Se mantienen los 40 cursos, las páginas y el reparto de decisiones (23 valorables, 9 no valorables y 8 dudosos). Se hicieron 96 llamadas en ambos casos. El ahorro procede de reducir la resolución de los giros de prueba. Estas medidas no predicen los tiempos del OCR nativo.

* Las siete simulaciones y la batería local completa pasaron el 21 de diciembre de 2026. La ventana se revisó con Qt sin pantalla a 1280 × 720, con los parámetros abiertos y cerrados. Al cambiar el nombre se recalculan los avisos de todos los cursos.
* En GitHub Actions (ejecución 50823197764) se instalaron los ZIP en macOS 15 arm64 y Windows. Ocho imágenes con Apple Vision tardaron 10,40 s en serie y 11,16 s con cuatro hilos. Windows tardó 0,52 y 0,24 s respectivamente con el idioma del perfil. Se mantiene la lectura secuencial hasta comprobar el efecto en un lote completo y el consumo de memoria.

## 8. Empaquetado y entrega

La versión de ejecución se cambia solo en valoracion/__init__.py. El historial y los casos de regresión conservan los números históricos. «python3 empaquetar.py entrega» genera paquetes de código. Para la entrega se usan los argumentos de aplicación precompilada del flujo compilar.yml. Cada sistema extrae su ZIP y comprueba la instalación. El flujo de etiquetas valida que la etiqueta corresponda a la versión y requiere los dos ZIP antes de crear la publicación.

Lecciones de la 2.1.0

* No mezclar UV_MANAGED_PYTHON y UV_PYTHON_PREFERENCE. Los instaladores aíslan la configuración de uv.
* La autoprueba necesita el argumento --selftest antes de la ruta del informe. Una ejecución normal abre la interfaz y puede dejar el proceso esperando. La ventana de diagnóstico debe omitir recuperación, limpieza y autoguardado.
* En Windows, leer el original como UTF-8 con BOM opcional y escribir exactamente una marca BOM y saltos CRLF. Un resultado de OCR correcto puede proceder del idioma del perfil si falta el español.
* El archivo .vcursos y la copia de recuperación se guardan por separado. Los proyectos y los extractos de prueba deben usar directorios temporales.

## 9. Pendiente y comprobación manual

* En un Mac con chip Apple, descargar el ZIP por navegador, comprobar permisos del Editor de Scripts, progreso, apertura de la app y creación del DMG. La firma Developer ID y la notarización quedan pendientes.
* En Windows del trabajo, probar la bienvenida, la casilla de escritorio, el aviso de OCR, el doble clic en un proyecto y la desinstalación desde Configuración. Las políticas del equipo pueden limitar PowerShell.
* En ambos equipos, actualizar con una copia del proyecto, cancelar a mitad de un PDF, recuperar el trabajo y abrir los Excel en Microsoft Excel. El ensayo del OCR en paralelo usa imágenes de prueba y no activa la concurrencia en la lectura normal.

## 10. Preferencias del usuario (obligatorias)

* Hablar siempre en español, también en nombres de archivos, rótulos y descripciones.
* No usar rayas ni guiones como signo de puntuación o para incisos: usar paréntesis.
* Documentos generados en Book Antiqua 11, texto justificado.
* Archivos entregados sin metadatos que los asocien a una IA (autor, creador, productor, XMP).
* Instaladores utilizables sin Terminal.
* En apps con versión para macOS y Windows, si se cambia algo, entregar al final siempre los dos paquetes actualizados.
* Mantener el crédito: "Fernando Jesús Hernández Ruiz, Técnico de Administración General, Ayuntamiento de Benalmádena".
* Respuestas técnicas, directas y orientadas a resultados; antes de dar algo por bueno, probarlo.
