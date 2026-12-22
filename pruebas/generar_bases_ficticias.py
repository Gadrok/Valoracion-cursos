# -*- coding: utf-8 -*-
"""Genera pruebas/bases/bases_ficticias.pdf: unas bases inventadas para la prueba de aceptación F.

El documento es ficticio (municipio, plaza y cifras inventados) y reproduce la forma habitual de
redactar el baremo de una fase de concurso, con cabeceras de firma electrónica en cada página.
Uso: python pruebas/generar_bases_ficticias.py
"""
import os

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

AQUI = os.path.dirname(os.path.abspath(__file__))
SALIDA = os.path.join(AQUI, "bases", "bases_ficticias.pdf")

PAGINAS = [
    ["AYUNTAMIENTO DE VILLAEJEMPLO (DOCUMENTO FICTICIO PARA PRUEBAS)",
     "",
     "BASES DE LA CONVOCATORIA PARA LA PROVISIÓN DE UNA PLAZA DE TÉCNICO DE",
     "ARCHIVO, GRUPO A2, POR EL SISTEMA DE CONCURSO OPOSICIÓN.",
     "",
     "3.1. Requisitos. Estar en posesión del título de Grado o equivalente.",
     "3.2. Las solicitudes se presentarán en el registro electrónico. Junto a la",
     "solicitud se aportarán los documentos que acrediten los méritos a valorar",
     "en la Fase de Concurso, referidos siempre a la fecha de finalización del plazo",
     "de presentación de solicitudes.",
     "4.1. El plazo de presentación será de veinte días hábiles."],
    ["6.1.- FASE DE OPOSICIÓN (Máximo: 70 puntos)",
     "El ejercicio se calificará de 0 a 70 puntos.",
     "6.2.- FASE DE CONCURSO (Máximo: 30 puntos)",
     "FORMACIÓN. Este apartado se valorará con un",
     "máximo de 10 puntos.",
     "- La formación se valorará a razón de 0,02 puntos",
     "la hora.",
     "• Solo se valorarán los cursos de al menos 10 horas de duración.",
     "• Cursos de universidades con valoración en créditos. 1 ECTS = 25 horas.",
     "EXPERIENCIA PROFESIONAL. Este apartado se valorará",
     "con un máximo de 15 puntos.",
     "Por cada mes trabajado en la Administración Local en plaza de",
     "igual categoría: 0,10 puntos.",
     "Por cada mes trabajado en otras Administraciones Públicas en",
     "plaza de igual categoría: 0,05 puntos."],
    ["TITULACIÓN. Este apartado se valorará con un máximo de 3 puntos.",
     "Solo se valorará una titulación, la de máxima puntuación.",
     "Doctorado.................................. 3 puntos",
     "Máster universitario.................... 2 puntos",
     "Grado universitario...................... 1 punto",
     "OTROS MÉRITOS. Este apartado se valorará con un máximo de 2 puntos.",
     "0,5 puntos por cada publicación relacionada con la plaza.",
     "El Tribunal solo valorará los méritos acreditados documentalmente.",
     "7.1. La calificación final será la suma de ambas fases."],
]


def main():
    os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
    c = canvas.Canvas(SALIDA, pagesize=A4, invariant=1)
    c.setTitle(""); c.setAuthor(""); c.setCreator(""); c.setProducer("")
    for n, lineas in enumerate(PAGINAS, 1):
        c.setFont("Helvetica", 8)
        c.drawString(50, 810, "Documento firmado electrónicamente (documento ficticio). La autenticidad de este documento puede ser")
        c.drawString(50, 800, "comprobada mediante el CSV: 00000000000000000000 en https://sede.example.org/validacion")
        c.drawString(50, 790, f"Página {n} de {len(PAGINAS)}")
        c.setFont("Helvetica", 11)
        y = 750
        for ln in lineas:
            c.drawString(60, y, ln)
            y -= 18
        c.showPage()
    c.save()
    print(SALIDA)


if __name__ == "__main__":
    main()
