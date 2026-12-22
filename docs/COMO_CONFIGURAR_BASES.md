# Cómo configurar unas bases nuevas

Guía breve para empezar un proceso selectivo en Baremator. Se irá completando en cada fase.

## 1. Cargar la resolución

1. Pulsa **Nuevo proyecto**.
2. Pulsa **Cargar las bases…** en el aviso de arriba (o abre **Baremo**, con Ctrl+B) y elige el PDF de la resolución.
3. La app lee el texto de cada página. Si el PDF es escaneado, lo lee por OCR y lo avisa: revisa las cifras.

Hasta que cargues las bases no se pueden añadir aspirantes. Las bases quedan guardadas dentro del proyecto.

## 2. Configurar el baremo

Al cargar las bases, la app las lee y propone los apartados, los máximos y los valores. Cada cifra lleva la cita literal, el número de base y la página de donde sale. La app no inventa nada: lo que no sabe asociar lo deja en la pestaña **Avisos** como pendiente.

Si la lectura se queda corta tienes otros dos caminos:

* **Con una IA.** Pulsa **Copiar instrucciones para una IA**, pégalas en la IA que uses junto con el PDF de las bases y copia su respuesta completa. Después pulsa **Pegar la respuesta de la IA…**. La app comprueba cada cita y cada cifra contra las bases; si una sola no está en el documento, rechaza la respuesta entera y no toca nada. Sube a la IA solo las bases, nunca documentos de aspirantes.
* **A mano o desde otro baremo.** Con **Partir de** puedes empezar desde un baremo solo de formación, desde las bases de Biblioteca o Inserción, o desde un archivo `.baremo` que guardaste en otro proceso. Después cambia lo que haga falta.

## 3. Revisar

* En el árbol de la izquierda están el total del concurso, los apartados y sus reglas. Al pulsar cada uno ves a la derecha sus cifras y su cita.
* Si un apartado o una regla no está en su sitio, selecciónalo y pulsa **Mover a**: puedes meterlo dentro de otro apartado o sacarlo al primer nivel. Los puntos de lo que está dentro cuentan para el máximo del apartado que lo contiene.
* Si eliges contar los contratos en vigor hasta el fin del plazo de solicitudes, escribe la fecha en ese mismo criterio.
* **Avisos** muestra lo que no cuadra (por ejemplo, apartados cuyos máximos no suman el total). Los avisos no corrigen nada: decides tú.
* **Criterios no previstos**: lo que las bases no regulan (redondeo y, si hay experiencia, jornada parcial, solapes y otros). Elige el criterio y escríbelo como lo fija el tribunal. Algunos llevan el aviso «Cuestión con jurisprudencia».
* **Materias** y **Entidades admitidas**: las materias con sus palabras clave (la app las usa para proponer si un curso está relacionado) y las entidades que admiten las bases.

## 4. Confirmar

Pulsa **Confirmar el baremo**. Para confirmarlo tienen que estar fijados todos los criterios no previstos. Hasta entonces la ventana muestra «Baremo sin confirmar» y el Excel sale marcado como borrador.

Si cambias un baremo ya confirmado y hay aspirantes valorados, antes de aplicar el cambio la app te enseña a quién le cambia la puntuación y en cuánto. El baremo cambiado queda sin confirmar hasta que lo confirmes de nuevo.

Con **Guardar como .baremo…** te llevas el baremo para reutilizarlo en otro proceso. Al reutilizarlo, los criterios no previstos se vuelven a fijar, porque son de cada proceso.
