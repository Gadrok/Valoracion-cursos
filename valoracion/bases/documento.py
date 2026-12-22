# -*- coding: utf-8 -*-
"""La resolución con las bases del proceso: archivo, huella y texto de cada página.

El texto se guarda en el proyecto para poder comprobar las citas aunque el PDF cambie de sitio.
La huella (sha256 del archivo) permite saber si más tarde se carga un PDF distinto.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import os
from dataclasses import dataclass, field


class ErrorBases(Exception):
    """El archivo de bases no se puede leer o no tiene texto."""


@dataclass
class DocumentoBases:
    archivo: str = ""                 # nombre del archivo
    ruta: str = ""                    # ruta en este equipo cuando se cargó
    huella: str = ""                  # sha256 del archivo
    paginas: list = field(default_factory=list)   # texto de cada página (la 1 es paginas[0])
    ocr: list = field(default_factory=list)       # números de página leídas por OCR
    fecha: str = ""                   # dd/mm/aaaa de carga

    def texto(self, pagina: int) -> str:
        return self.paginas[pagina - 1] if 1 <= pagina <= len(self.paginas) else ""

    @property
    def n_paginas(self) -> int:
        return len(self.paginas)

    def resumen(self) -> str:
        p = self.n_paginas
        txt = f"{self.archivo}, {p} página{'s' if p != 1 else ''}"
        if self.ocr:
            txt += f" ({len(self.ocr)} leídas por OCR: revisa las cifras)"
        return txt

    def to_dict(self):
        return {"archivo": self.archivo, "ruta": self.ruta, "huella": self.huella, "paginas": list(self.paginas),
                "ocr": list(self.ocr), "fecha": self.fecha}

    @classmethod
    def from_dict(cls, d):
        d = d or {}
        return cls(archivo=d.get("archivo", ""), ruta=d.get("ruta", ""), huella=d.get("huella", ""),
                   paginas=[str(x) for x in d.get("paginas") or []], ocr=[int(x) for x in d.get("ocr") or []],
                   fecha=d.get("fecha", ""))


def huella_archivo(ruta: str) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def cargar(ruta: str, cancelar=None, progreso=None) -> DocumentoBases:
    """Lee el PDF de las bases (con OCR en las páginas escaneadas, como los certificados)."""
    from .. import motor
    if not os.path.isfile(ruta):
        raise ErrorBases("No se encuentra el archivo.")
    try:
        pags = motor.extraer_paginas(ruta, cancelar=cancelar, progreso=progreso)
    except motor.Cancelado:
        raise
    except Exception as e:
        raise ErrorBases(f"No se ha podido leer el archivo: {e}") from e
    if not pags or not any((t or "").strip() for _, t, _, _ in pags):
        raise ErrorBases("El archivo no tiene texto legible.")
    return DocumentoBases(archivo=os.path.basename(ruta), ruta=os.path.abspath(ruta), huella=huella_archivo(ruta),
                          paginas=[t or "" for _, t, _, _ in pags], ocr=[n for n, _, o, _ in pags if o],
                          fecha=_dt.date.today().strftime("%d/%m/%Y"))
