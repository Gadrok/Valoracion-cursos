# -*- coding: utf-8 -*-
"""Configurar el baremo con ayuda de una IA externa, sin que la app se conecte a nada.

La app no envía nada a Internet: copia unas instrucciones al portapapeles, el tribunal las pega en
la IA que quiera junto con el PDF de las bases (solo las bases, nunca documentos de aspirantes) y
pega aquí la respuesta. La respuesta se verifica contra el texto de las bases cargadas: si una cita
no está en el documento o una cifra no está en su cita, se rechaza entera.
"""
from __future__ import annotations

from . import propuesta as pr

AVISO_PRIVACIDAD = ("Sube a la IA solo el PDF de las bases, que es un documento público. No subas nunca "
                    "solicitudes, vidas laborales, certificados ni ningún otro documento de aspirantes.")

INSTRUCCIONES = """Te adjunto la resolución con las bases de un proceso selectivo. Necesito el baremo de la fase de concurso en el formato JSON que te indico al final, para importarlo en una aplicación que comprobará cada cita y cada cifra contra el PDF.

Reglas obligatorias:
1. Copia las citas literalmente, palabra por palabra, tal como aparecen en el PDF. No resumas ni corrijas erratas.
2. Cada cifra (puntos, máximos, horas, mínimos) debe aparecer escrita dentro de su propia cita. Si una cifra no está escrita en las bases, no la pongas.
3. No conviertas unidades ni hagas cálculos. Si las bases dicen «36 meses» y la regla puntúa por día, no escribas 1095: explícalo en "pendientes".
4. Si algo no está claro o las bases no lo regulan (jornada parcial, solapamientos, redondeo, si los méritos de una tabla se suman o solo cuenta el mayor), no lo decidas: escríbelo en "pendientes".
5. "pagina" es el número de página del PDF (la primera página es la 1). "base" es el número de la base o apartado, por ejemplo "6.2".
6. Tipos de apartado: formacion, experiencia, titulacion, procesos (procesos selectivos superados) u otros.
7. Formas de puntuar: "unidad" (puntos por hora, día, mes o año), "elemento" (puntos por cada mérito, como cada proceso superado), "tabla" (puntos según el tipo de mérito, como Máster 2 puntos) o "tramos" (puntos según la duración, como de 20 a 40 horas 0,10 puntos).
8. Unidades: hora, dia, mes, anio o elemento.
9. Si las bases ponen un mérito dentro de otro apartado (por ejemplo, «Otra titulación, máximo 1 punto» dentro de los 14 puntos de Formación), ponlo en la lista "apartados" de ese apartado y no como un apartado más. Comprueba que los máximos del primer nivel suman el total; si no suman, dilo en "pendientes".
10. Responde solo con el JSON, sin texto antes ni después.

Formato:
{
  "formato": "baremator-propuesta-1",
  "proceso": "denominación de la plaza o bolsa",
  "total": {"puntos": "35", "cita": {"texto": "cita literal", "base": "6.2", "pagina": 7}},
  "fecha_referencia": {"texto": "fecha a la que se refieren los méritos", "cita": {"texto": "...", "base": "...", "pagina": 3}},
  "equivalencias": [{"de": "ects", "horas": "25", "cita": {"texto": "...", "base": "...", "pagina": 7}}],
  "apartados": [
    {"nombre": "Formación", "tipo": "formacion", "tope": "12",
     "cita": {"texto": "...", "base": "6.2", "pagina": 7},
     "reglas": [
       {"nombre": "Cursos de formación", "forma": "unidad", "unidad": "hora", "valor": "0,018",
        "minimo": null, "max_elementos": null, "seleccion": "todos",
        "cita": {"texto": "...", "base": "6.2", "pagina": 7}},
       {"nombre": "Titulaciones", "forma": "tabla", "unidad": "elemento", "seleccion": "mejor",
        "tabla": [{"nombre": "Máster", "valor": "2", "cita": {"texto": "...", "base": "6.2", "pagina": 8}}],
        "cita": {"texto": "...", "base": "6.2", "pagina": 8}}
     ],
     "apartados": []}
  ],
  "pendientes": ["Lo que las bases no aclaran o no regulan"]
}
"""


def instrucciones() -> str:
    return INSTRUCCIONES


def importar(texto: str, doc):
    """Verifica la respuesta de la IA contra las bases y devuelve (baremo, informe).
    Lanza propuesta.PropuestaRechazada con la lista de errores si algo no cuadra."""
    return pr.construir(pr.leer_json(texto), doc, "Respuesta de una IA externa, verificada contra las bases")
