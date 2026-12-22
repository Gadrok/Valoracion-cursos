# Baremator 3.0: diseño (fase 0)

Baremator nace de Valoración de Cursos: este repositorio conserva todo su historial y la parte de formación es la de la 2.1.0. Punto de partida comprobado el 21/12/2026 sobre `fernandojhr93/Valoracion-cursos` (2.1.0, commit da66c3d): la batería completa pasa en Linux con Python 3.15.2 y Tesseract 5.5.6 (22 certificados idénticos a la referencia 1.6, interfaz, novedades, extractos, OCR por sistema y versión). Arranque de referencia desde código: mediana de 235 ms en 9 aperturas, 178 módulos cargados al mostrar la ventana y ninguna librería pesada.

## 1. Idea general

El baremo deja de estar en el código y pasa a ser un dato del proceso. Lo que hoy es un curso pasa a ser un **mérito** de un apartado (el curso es un tipo de mérito más). El motor no conoce la interfaz: la interfaz solo muestra y recoge decisiones.

**Paso previo obligatorio en cada proceso:** se carga la resolución con las bases (PDF digital o escaneado; Word no, porque no tiene páginas fijas a las que remitir las citas). La app localiza la fase de concurso y propone los apartados, que se revisan y confirman uno a uno con el texto al lado. Si la lectura falla o se queda corta, los apartados se completan a mano o partiendo de un baremo guardado, pero cada cifra sigue enlazada a su cita de la resolución cargada. Del documento se guardan su huella, su texto por páginas y su ruta, para poder comprobar siempre las citas. Los proyectos de la 2.1.0 no tienen bases cargadas y se marcan así.

Recorrido de un documento: **soltar → reparto por tipo → analizador del tipo → méritos con propuesta y motivos → decisión del tribunal → cálculo con el baremo → resultados**. Cada punto lleva su rastro: documento, página, regla, cita literal de la base y criterio aplicado.

## 2. Módulos

| Módulo | Contenido |
|---|---|
| `valoracion/baremo/` | Modelo (baremo, apartados anidables, reglas, criterios, citas), archivo `.baremo` (JSON), cálculo con decimales exactos, comprobaciones y baremos guardados de partida (solo formación, Biblioteca e Inserción). Policía queda fuera del alcance. |
| `valoracion/meritos.py` | Mérito común: propuesta, decisión, motivos, alertas, observaciones, origen y rastro. `Curso` se conserva tal cual. |
| `valoracion/motor.py` | Lectura y OCR actuales sin cambiar su comportamiento; se añade la posición de cada palabra (pypdfium2 da las coordenadas de cada carácter; Tesseract, Apple Vision y el OCR de Windows dan recuadros). |
| `valoracion/analizadores/` | Reparto de documentos, cursos (la lógica actual), vida laboral, certificados de servicios y contratos, títulos, procesos superados, otros méritos. |
| `valoracion/experiencia.py` | Periodos, emparejamiento con documentos, cómputo por días y criterios. |
| `valoracion/bases/` | Documento de bases (texto por página y huella), lectura por reglas, instrucciones para IA externa e importación. Los dos caminos producen el mismo formato de propuesta (`propuesta.py`), que se verifica igual: cada cita en el documento y cada cifra en su cita, o se rechaza entera. |
| `valoracion/proyecto.py` | Formato 2, conversión desde el 1 con copia previa, aviso ante versiones posteriores, valoraciones congeladas. |
| `valoracion/exportar/` | Excel (el actual ampliado), Word (generador propio sin dependencias), listado de publicación (Word y PDF con Qt) y datos abiertos (JSON con esquema documentado). El listado muestra nombre y apellidos con cuatro cifras del DNI. Por defecto, de la cuarta a la séptima (***4567**), que es la orientación de la AEPD de 2019 y la forma confirmada que usa el Ayuntamiento en los procesos selectivos. Las posiciones se pueden cambiar por proceso. |
| `valoracion/gui.py` y `valoracion/gui_*.py` | La ventana actual, con cada pantalla nueva en su propio archivo (`gui_baremo.py`: bases, configuración, revisión y confirmación del baremo; después, pestañas por apartado y línea de tiempo). |

## 3. El baremo

* **Apartado:** nombre, tope (cifra o porcentaje de otra cifra, como el 45 % de la oposición), apartados hijos y reglas.
* **Regla:** forma de puntuar (por unidad de tiempo o duración, por elemento, por tramos o por tabla; las formas generales del encargo se mantienen y se prueban con baremos ficticios), valor, número máximo de elementos, selección (todos, el mejor o los N mejores), bloques completos con o sin acumulación de restos, fracciones ("año o fracción superior a seis meses"), coeficientes con su condición ("un tercio si solo asistencia"), tiempo inicial excluido como requisito y condiciones (ámbito, categoría, grupo, materia, entidad).
* **Del proceso:** equivalencias (ECTS 25 h, créditos sanitarios 10 h y otras), materias con sus palabras clave (las 16 actuales como lista inicial), entidades admitidas, fecha de referencia, redondeo (valor inicial: 4 decimales y solo al final, como la 2.1.0) y equivalencias de denominación de puestos.
* **Citas:** cada apartado, regla y criterio guarda el texto literal, el número de base y la página.
* **Criterios no previstos:** catálogo de cuestiones (jornada parcial, solapes, excedencias, vacaciones no disfrutadas, contrato en vigor, meses y años, restos, redondeo, fecha de referencia). Mientras una esté pendiente, los méritos a los que afecta van a DUDOSO "no previsto en las bases" y no hay exportación definitiva. Al decidirla queda escrita con su fecha y sale en el Excel. Junto a jornada parcial y excedencias aparece el aviso de jurisprudencia.
* **Comprobaciones (solo avisan):** suma de topes distinta del total, topes inalcanzables, tramos con huecos o solapados, criterios necesarios sin decidir.
* **Estados:** borrador o confirmado. Si se cambia un baremo confirmado con aspirantes valorados, se recalcula aparte y se muestra a quién afecta y cuánto antes de aceptar.

## 4. Cálculo

Decimales exactos (`decimal`). Una sola función produce el desglose (mérito, regla, apartado, tope del apartado, tope global, total) y de ese desglose salen la pantalla, el Word y los datos. El Excel lleva fórmulas que reproducen el desglose; las pruebas lo recalculan y comprueban que coincide con la pantalla.

## 5. Compatibilidad con la 2.1.0

Al abrir un `.vcursos` de la versión 1 se guarda antes una copia intacta junto al original. El baremo "Formación" se crea con el valor por hora, el tope, las horas mínimas, las palabras clave y las 16 materias del proyecto. Cursos, decisiones manuales y observaciones pasan sin cambios. `motor.Config`, `motor.totales` y las funciones actuales de Excel se mantienen para que las pruebas existentes sigan pasando sin tocarlas. La 2.1.0 calculaba en coma flotante y, con algunos valores por hora (0,025, 0,015, 0,0125 o 0,005) y horas con decimales, su cuarta cifra decimal puede diferir de la exacta (por ejemplo 55,5727 en lugar de 55,5728, que es lo que muestra Excel). Por eso el proyecto convertido conserva exactamente el cálculo de la 2.1.0 (modo «compatible_2_1_0», comprobado con 20.000 casos aleatorios), y los baremos nuevos calculan con decimales exactos y redondeo de 0,00005 hacia arriba. El baremo convertido queda confirmado: son los parámetros que ya se aplicaban. Un archivo de una versión posterior se avisa y no se abre ni se modifica.

## 6. Experiencia profesional

Vida laboral leída como tabla por la posición de las palabras, con páginas múltiples, líneas partidas, contratos en vigor y líneas que no son trabajo. Cada línea es un periodo; se empareja con el certificado, contrato o certificado de empresa por empresa (nombre normalizado y código de cuenta) y fechas. Cómputo con fechas reales y ambos extremos incluidos, contraste con los totales del informe y aviso si no cuadran. El grupo de cotización solo sirve de contraste. Una lectura con poca seguridad va a DUDOSO.

## 7. Control

Pruebas de aceptación A a F automatizadas con datos ficticios, sin los casos de Policía. El arranque se mide en cada fase frente a los 235 ms de partida. En la interfaz no aparece ningún botón de una función que aún no exista.

## 8. Estado por fases

* **Fase 1 (PR #2):** motor de baremo, formato 2 del proyecto y formación como un apartado más. Proyectos de la 2.1.0 idénticos.
* **Fase 2:** pantalla del baremo (Ctrl+B), separada de la valoración.
  * Proceso nuevo: hasta cargar la resolución con las bases no se pueden añadir aspirantes. Las bases se guardan en el proyecto (huella y texto de cada página).
  * Tres caminos que acaban en la misma revisión: lectura de las bases por reglas, respuesta de una IA externa (la app solo copia las instrucciones al portapapeles; no se conecta a nada) y a mano o desde un baremo guardado o de partida.
  * Todo se verifica contra las bases: una cita que no está en el documento o una cifra que no está en su cita se rechaza. Lo que no se puede asociar con seguridad queda como pendiente.
  * El baremo queda «sin confirmar» hasta confirmarlo, y para confirmarlo hay que fijar los criterios no previstos. Sin confirmar, el Excel sale marcado como borrador.
  * Con el baremo confirmado, las cifras de formación solo se cambian en la pantalla del baremo. Si se cambia un baremo confirmado con aspirantes valorados, antes se muestra a quién afecta y cuánto.
  * El lector de cursos usa las materias y las horas del crédito ECTS del baremo. Las palabras clave de la plaza no forman parte de la huella del baremo: orientan la propuesta pero no puntúan.
  * Prueba F con unas bases ficticias (`pruebas/bases/bases_ficticias.pdf`). Arranque: mismos 179 módulos; 241 ms frente a 235 ms de la fase 1 en el mismo equipo.
