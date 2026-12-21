"""Mide el OCR nativo sobre ocho imágenes y contrasta el resultado de ambos recorridos."""
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from valoracion import motor


def leer(i):
    with Image.new("RGB", (1400, 900), "white") as imagen:
        dibujo = ImageDraw.Draw(imagen)
        for fila in range(8):
            dibujo.text((60, 60 + fila * 90), f"Curso de Igualdad de {20+i} horas",
                        fill="black", font_size=44)
        return motor._ocr_pil(imagen).strip()


if __name__ == "__main__":
    print(motor.descripcion_ocr())
    if not leer(0):
        sys.exit("El OCR no ha reconocido la imagen de prueba")
    inicio = time.perf_counter()
    serie = list(map(leer, range(8)))
    medio = time.perf_counter()
    with ThreadPoolExecutor(max_workers=4) as grupo:
        paralelo = list(grupo.map(leer, range(8)))
    fin = time.perf_counter()
    print(f"OCR (8 imágenes) secuencial={medio-inicio:.2f}s paralelo4={fin-medio:.2f}s")
    if not all(serie) or serie != paralelo:
        sys.exit("El OCR ha devuelto lecturas vacías o distintas en paralelo")
