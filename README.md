# Valoración de Cursos

Aplicación de escritorio (macOS y Windows) para valorar los cursos de formación presentados por los aspirantes en la fase de concurso de los procesos selectivos del Ayuntamiento de Benalmádena.

Creada por **Fernando Jesús Hernández Ruiz**, Técnico de Administración General, Ayuntamiento de Benalmádena.

Versión actual: **2.0.2**

## Qué hace

* Importa de forma masiva certificados en PDF (digitales o escaneados) e imágenes.
* Lee cada documento y, si hace falta, aplica OCR (Apple Vision en macOS, OCR integrado en Windows, Tesseract como respaldo).
* Separa los cursos contenidos en un mismo archivo y, al revisarlos, abre un extracto con solo las páginas de ese curso.
* Detecta horas, créditos ECTS (1 ECTS = 25 horas), entidad organizadora u homologadora, denominación y materia.
* Propone VALORABLE, NO VALORABLE o DUDOSO según las bases, indicando los motivos.
* Permite revisar y corregir cada curso y exporta un Excel por aspirante y un Excel resumen.
* Funciona en local: no envía ningún dato a Internet.

## Instalación

**macOS** (Mac con chip Apple, macOS 14.4 o posterior): descarga el proyecto, abre `instalador/macos/Instalar Valoración Cursos.applescript` en el Editor de Scripts (en los paquetes de entrega está en la raíz) y pulsa ▶. El instalador descarga Python 3.15.2 aislado, compila la app, la prueba, la firma en el propio Mac y la deja en Aplicaciones. Detalles en `instalador/macos/LEEME.txt`.

**Windows** (Windows 10 1809 o posterior, u 11, de 64 bits): genera el paquete con `python3 empaquetar.py` y ejecuta `Instalar Valoracion Cursos.cmd`. Detalles en `instalador/windows/LEEME.txt`.

## Estructura

| Ruta | Contenido |
|---|---|
| `app.py` | Punto de entrada y autoprueba (`--selftest`). |
| `valoracion/reglas.py` | Criterios de las bases: materias, entidades, titulaciones oficiales. |
| `valoracion/motor.py` | Lectura, OCR, separación de cursos, detección y clasificación. |
| `valoracion/excel.py` | Exportación a Excel. |
| `valoracion/gui.py` | Interfaz (PySide6). |
| `instalador/` | Instaladores de macOS y Windows. |
| `pruebas/` | Pruebas automáticas y certificados ficticios de prueba. |
| `empaquetar.py` | Genera los paquetes de entrega para macOS y Windows. |
| `docs/CONTEXTO_PROYECTO.md` | Documentación completa: criterios, arquitectura, historial de cambios y pendientes. |

## Pruebas

```
python pruebas/ejecutar_pruebas.py
bash pruebas/instalador_macos/simular.sh exito <ruta_a_python_3.15>
```

Los certificados de `pruebas/datos` son ficticios y se generan con `pruebas/generar.py` y `pruebas/generar_escaneados.py`.

## Requisitos de desarrollo

Python 3.15.2 (gestionado con uv), PySide6 6.12, pypdfium2, Pillow, openpyxl, ocrmac (macOS) o winrt (Windows) y PyInstaller. Dependencias exactas con huellas en `requirements-macos.lock` y `requirements-windows.lock`.
