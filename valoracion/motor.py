# -*- coding: utf-8 -*-
"""Extracción de texto de certificados y propuesta de valoración."""
from __future__ import annotations

import os
import re
import sys
import unicodedata
import uuid
from dataclasses import dataclass, field, asdict
from typing import Optional

from . import reglas

# Importaciones diferidas (PEP 810, Python 3.15): cada librería se carga la primera vez que se usa,
# no al abrir la app. Si una librería opcional no existe en el sistema (p. ej. ocrmac en Windows),
# el error sólo aparece al usarla y se gestiona allí.
lazy import asyncio
lazy import difflib
lazy import io
lazy import subprocess
lazy import tempfile
lazy import pypdfium2 as pdfium
lazy import pypdfium2.raw as pdfium_c
lazy from PIL import Image, ImageOps
lazy import pytesseract
lazy from ocrmac import ocrmac                                     # macOS: Apple Vision
lazy import winrt.windows.media.ocr as win_ocr                     # Windows: OCR nativo
lazy import winrt.windows.globalization as win_glob
lazy import winrt.windows.graphics.imaging as win_img
lazy import winrt.windows.storage.streams as win_streams

from .estados import VALORABLE, NO_VALORABLE, DUDOSO, ESTADOS  # noqa: F401 (se reexportan)

EXT_PDF = {".pdf"}
EXT_HEIC = {".heic", ".heif"}  # sólo macOS (se convierten con «sips», que no existe en Windows)
EXT_IMG = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".gif", ".webp"} | (EXT_HEIC if sys.platform == "darwin" else set())
EXT_SOPORTADAS = EXT_PDF | EXT_IMG


class Cancelado(Exception):
    """El usuario ha cancelado la lectura: el archivo a medias se descarta entero."""


# ----------------------------------------------------------------------------
# Modelo
# ----------------------------------------------------------------------------
@dataclass
class Curso:
    archivo: str = ""
    ruta: str = ""
    paginas: str = ""
    denominacion: str = ""
    entidad: str = ""
    tipo_entidad: str = ""
    horas: Optional[float] = None
    ects: Optional[float] = None
    horas_computables: float = 0.0
    materias: list = field(default_factory=list)
    claves: list = field(default_factory=list)
    propuesta: str = DUDOSO
    decision: str = DUDOSO
    motivos: list = field(default_factory=list)
    alertas: list = field(default_factory=list)
    observaciones: str = ""
    texto: str = ""
    ocr: bool = False
    lectura_baja: bool = False
    ruta_extracto: str = ""        # PDF sólo con las páginas de este curso (archivos con varios cursos)
    manual: bool = False
    editado: bool = False          # el usuario corrigió denominación, entidad, horas o ECTS
    decision_manual: bool = False  # el usuario fijó la decisión final
    propuesta_base: str = ""       # propuesta antes del control de duplicados
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])

    def motivo_txt(self) -> str:
        partes = list(self.motivos)
        if self.alertas:
            partes += ["Aviso: " + a for a in self.alertas]
        return " | ".join(partes)

    def recalcular_horas(self, ects_horas=None):
        """ects_horas: horas de un crédito ECTS según las bases (por defecto, 25)."""
        f = float(ects_horas) if ects_horas else reglas.ECTS_HORAS
        if self.horas is not None and self.horas > 0:
            self.horas_computables = float(self.horas)
        elif self.ects is not None and self.ects > 0:
            self.horas_computables = round(float(self.ects) * f, 2)
        else:
            self.horas_computables = 0.0
        if self.tipo_entidad == "Universidad" and self.ects and self.ects > 0:
            self.horas_computables = round(float(self.ects) * f, 2)

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        c = cls()
        for k, v in d.items():
            if hasattr(c, k):
                setattr(c, k, v)
        if "decision_manual" not in d:  # proyectos de versiones anteriores
            c.decision_manual = bool(c.decision != c.propuesta or c.manual)
        if not c.propuesta_base:
            c.propuesta_base = c.propuesta
        return c


@dataclass
class Config:
    convocatoria: str = ""
    valor_hora: float = 0.01
    tope: float = 0.0
    horas_minimas: float = 0.0
    separacion: str = "auto"  # auto | archivo | pagina
    forzar_ocr: bool = False
    claves_plaza: str = ""     # palabras clave adicionales (funciones de la plaza), separadas por comas
    claves_excluir: str = ""   # materias claramente ajenas a la plaza (propone NO VALORABLE)
    carpeta_salida: str = ""
    comprobar_nombre: bool = True


# ----------------------------------------------------------------------------
# Utilidades de texto
# ----------------------------------------------------------------------------
def normalizar(t: str) -> str:
    t = unicodedata.normalize("NFKD", t or "")
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    t = t.lower().replace("º", "o").replace("ª", "a")
    t = re.sub(r"[ \t\r\f\v]+", " ", t)
    return t


def _kw_regex(kw: str):
    return re.compile(r"(?<![a-z0-9])" + re.escape(kw) + r"(?![a-z0-9])")


_KW_CACHE = {}


def contiene(texto_norm: str, kw: str) -> bool:
    r = _KW_CACHE.get(kw)
    if r is None:
        r = _KW_CACHE[kw] = _kw_regex(kw)
    return r.search(texto_norm) is not None


def quitar_boilerplate(tn: str) -> str:
    for b in reglas.BOILERPLATE:
        tn = tn.replace(b, " ")
    return tn


# ----------------------------------------------------------------------------
# OCR
# ----------------------------------------------------------------------------
def _ocr_pil(img) -> str:
    """OCR de una imagen PIL, sin conexión: Apple Vision en macOS, Windows.Media.Ocr en Windows
    y Tesseract (si está instalado) como alternativa."""
    if sys.platform == "win32":
        t = _ocr_windows(img)
        if t is not None:
            return t
    if sys.platform == "darwin":
        try:
            for idiomas in (["es-ES", "en-US"], None):
                try:
                    res = ocrmac.OCR(img, language_preference=idiomas,
                                     recognition_level="accurate").recognize()
                    return _ordenar_vision(res)
                except ValueError:
                    continue  # idioma no disponible en esta versión de macOS
        except Exception as e:  # pragma: no cover
            print("OCR Vision falló:", e, file=sys.stderr)
    try:
        return pytesseract.image_to_string(img, lang="spa")
    except Exception:
        try:
            return pytesseract.image_to_string(img)
        except Exception:
            return ""


def _init_winrt_hilo():
    """WinRT exige inicializar COM en cada hilo que lo usa (la lectura va en un hilo aparte)."""
    try:
        import winrt.runtime as rt  # dentro de una función se usa import normal
        rt.init_apartment(getattr(rt, "MTA", 1))
    except Exception:
        pass  # ya inicializado en este hilo, o WinRT no disponible (se gestiona al leer)


# OcrEngine.MaxImageDimension: el OCR de Windows rechaza imágenes con un lado mayor (es 2600 px)
LIMITE_OCR_WINDOWS = 2600


def _ocr_windows(img):
    """OCR nativo de Windows 10/11 (Windows.Media.Ocr). Devuelve None si no está disponible."""
    try:
        _init_winrt_hilo()
        buf = io.BytesIO()
        img = img.convert("RGB")
        lim = int(getattr(win_ocr.OcrEngine, "max_image_dimension", 0) or LIMITE_OCR_WINDOWS)
        if max(img.size) > lim:
            f = lim / max(img.size)
            img = img.resize((max(1, int(img.width * f)), max(1, int(img.height * f))), Image.LANCZOS)
        img.save(buf, "PNG")
        datos = buf.getvalue()

        async def _leer():
            stream = win_streams.InMemoryRandomAccessStream()
            writer = win_streams.DataWriter(stream)
            writer.write_bytes(datos)
            await writer.store_async()
            await writer.flush_async()
            writer.detach_stream()
            stream.seek(0)
            decoder = await win_img.BitmapDecoder.create_async(stream)
            bitmap = await decoder.get_software_bitmap_async()
            motor_ocr = None
            for etiqueta in ("es-ES", "es"):
                try:
                    motor_ocr = win_ocr.OcrEngine.try_create_from_language(win_glob.Language(etiqueta))
                except Exception:
                    motor_ocr = None
                if motor_ocr:
                    break
            if not motor_ocr:
                motor_ocr = win_ocr.OcrEngine.try_create_from_user_profile_languages()
            if not motor_ocr:
                return None
            resultado = await motor_ocr.recognize_async(bitmap)
            return "\n".join(linea.text for linea in resultado.lines)

        return asyncio.run(_leer())
    except Exception as e:  # pragma: no cover (sólo Windows)
        print("OCR de Windows no disponible:", e, file=sys.stderr)
        return None


def descripcion_ocr() -> str:
    """Qué motor de OCR usará la app en este equipo (para «Acerca de» y los avisos). Puede tardar
    algo la primera vez (carga las librerías del sistema): llamarla fuera del hilo de la ventana."""
    if sys.platform == "darwin":
        try:
            ocrmac.OCR  # noqa: B018 (fuerza la carga diferida)
            return "Apple Vision (español), integrado en macOS"
        except Exception:
            pass
    if sys.platform == "win32":
        try:
            _init_winrt_hilo()
            if win_ocr.OcrEngine.is_language_supported(win_glob.Language("es-ES")):
                return "OCR integrado de Windows (español)"
            if win_ocr.OcrEngine.try_create_from_user_profile_languages():
                return ("OCR integrado de Windows SIN el idioma español: los escaneados se leerán peor. "
                        "Instálalo en Configuración > Hora e idioma > Idioma y región > Español (España) > "
                        "Opciones de idioma > Reconocimiento óptico de caracteres")
        except Exception:
            pass
    try:
        return f"Tesseract {pytesseract.get_tesseract_version()}"
    except Exception:
        return "no disponible: los PDF escaneados y las imágenes no se podrán leer"


def _ordenar_vision(res) -> str:
    """Ordena observaciones de Vision (bbox normalizado, origen abajo-izquierda) en líneas."""
    items = []
    for r in res:
        try:
            txt, conf, bbox = r[0], r[1], r[2]
            x, y, w, h = bbox
            items.append((1 - (y + h / 2), x, h, txt))
        except Exception:
            continue
    items.sort()
    lineas, actual, y_act, h_act = [], [], None, None
    for yc, x, h, txt in items:
        if y_act is None or abs(yc - y_act) <= max(h, h_act or h) * 0.6:
            actual.append((x, txt))
            y_act = yc if y_act is None else (y_act + yc) / 2
            h_act = h
        else:
            lineas.append(" ".join(t for _, t in sorted(actual)))
            actual, y_act, h_act = [(x, txt)], yc, h
    if actual:
        lineas.append(" ".join(t for _, t in sorted(actual)))
    return "\n".join(lineas)


def _abrir_imagen(ruta):
    ext = os.path.splitext(ruta)[1].lower()
    if ext in (".heic", ".heif") and sys.platform == "darwin":
        tmp = os.path.join(tempfile.gettempdir(), uuid.uuid4().hex + ".jpg")
        subprocess.run(["sips", "-s", "format", "jpeg", ruta, "--out", tmp],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        ruta_leer = tmp
    else:
        ruta_leer, tmp = ruta, ""
    # Se lee entera y se cierra el archivo enseguida (en Windows un archivo abierto queda bloqueado)
    with Image.open(ruta_leer) as original:
        try:
            img = ImageOps.exif_transpose(original)
        except Exception:
            img = None
        if img is None or img is original:
            img = original.copy()
        img.load()
    if tmp:
        try:
            os.remove(tmp)
        except OSError:
            pass
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    return img


# ----------------------------------------------------------------------------
# Calidad de lectura y OCR robusto (escaneos, copias auténticas, páginas giradas)
# ----------------------------------------------------------------------------
_PALABRAS_ES = set("""de la el en y que los las del con por para un una se ha su al como curso horas
certifica certificado diploma duracion realizado don dona d dna dni administracion formacion fecha
ayuntamiento junta universidad modalidad total superado participado asistido nombre organizado celebrado
dias dia mes ano firma firmado secretario director jefe seccion programa contenidos modulo lectivas
hace constar acredita aprovechamiento asistencia online presencial edicion plan""".split())
UMBRAL_LECTURA = 6


def calidad_texto(t: str) -> int:
    palabras = re.findall(r"[a-z]{1,}", normalizar(t))
    return sum(1 for w in palabras if w in _PALABRAS_ES)


def _pagina_en_blanco(img) -> bool:
    try:
        g = img.convert("L").resize((300, int(300 * img.height / max(img.width, 1)) or 1))
        hist = g.histogram()
        oscuros = sum(hist[:160])
        return oscuros / max(1, g.width * g.height) < 0.003
    except Exception:
        return False


def _ocr_robusto(img, probar_giros=True):
    """OCR con prueba de orientación. Devuelve (texto, calidad)."""
    texto = _ocr_pil(img)  # el OCR se hace siempre
    q = calidad_texto(texto)
    if q >= UMBRAL_LECTURA * 2:
        return texto, q
    if not probar_giros or (not texto.strip() and _pagina_en_blanco(img)):
        return texto, q  # página digital o en blanco: no se prueban otras orientaciones
    mejor = (q, texto)
    # Las otras orientaciones se tantean primero a media resolución (la cuarta parte de píxeles): una
    # página derecha pero con poco texto (p. ej. un reverso con los contenidos) ya no se lee tres
    # veces más a resolución completa. Sólo se relee entera la orientación que mejora a la actual.
    reducida = img.reduce(2) if min(img.size) >= 1200 else None
    for ang in (90, 270, 180):
        try:
            if reducida is not None and calidad_texto(_ocr_pil(reducida.rotate(ang, expand=True))) <= mejor[0]:
                continue
            t2 = _ocr_pil(img.rotate(ang, expand=True))
        except Exception:
            continue
        q2 = calidad_texto(t2)
        if q2 > mejor[0]:
            mejor = (q2, t2)
        if q2 >= UMBRAL_LECTURA * 2:
            break
    return mejor[1], mejor[0]


def _cobertura_imagen(page) -> float:
    """Fracción de la página ocupada por imágenes (indicio de documento escaneado)."""
    try:
        w, h = page.get_size()
        area = max(w * h, 1)
        cov = 0.0
        for obj in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE], max_depth=3):
            l, b, r, t = obj.get_bounds() if hasattr(obj, "get_bounds") else obj.get_pos()
            cov += max(0.0, r - l) * max(0.0, t - b)
        return min(1.0, cov / area)
    except Exception:
        return 0.0


_RE_UTIL = re.compile(r"\b(horas?|ects|creditos|certific|diploma|ha realizado|ha superado|ha participado|curso)")


# ----------------------------------------------------------------------------
# Extracción por páginas
# ----------------------------------------------------------------------------
def extraer_paginas(ruta: str, forzar_ocr: bool = False, cancelar=None, progreso=None):
    """Devuelve lista de (num_pagina, texto, usado_ocr, lectura_baja).
    cancelar(): si devuelve True se lanza Cancelado (nunca se devuelve un archivo leído a medias).
    progreso(pagina, total): se llama al empezar cada página."""
    ext = os.path.splitext(ruta)[1].lower()
    if ext in EXT_IMG:
        if progreso:
            progreso(1, 1)
        img = _abrir_imagen(ruta)
        t, q = _ocr_robusto(img)
        return [(1, t, True, q < UMBRAL_LECTURA)]
    if ext in EXT_PDF:
        out = []
        pdf = pdfium.PdfDocument(ruta)
        try:
            total = len(pdf)
            for i in range(total):
                if cancelar and cancelar():
                    raise Cancelado()
                if progreso:
                    progreso(i + 1, total)
                page = pdf[i]
                try:
                    tp = page.get_textpage()
                    txt = tp.get_text_range() or ""
                    tp.close()
                except Exception:
                    txt = ""
                chars = len(re.sub(r"\s", "", txt))
                cobertura = _cobertura_imagen(page)
                tn = normalizar(txt)
                escaneada = cobertura >= 0.25
                necesita = (forzar_ocr or chars < 15 or                      # sin capa de texto
                            (escaneada and (chars < 400 or not _RE_UTIL.search(tn))) or
                            (calidad_texto(txt) < 3 and not _RE_UTIL.search(tn)))  # capa de texto ilegible
                # Una página digital con texto propio (p. ej. un reverso con los contenidos) no necesita OCR
                ocr, baja = False, False
                if necesita:
                    try:
                        bmp = page.render(scale=3.0)
                        img = bmp.to_pil()
                        t2, q2 = _ocr_robusto(img, probar_giros=escaneada or chars < 15)
                        if t2.strip():
                            q1 = calidad_texto(txt)
                            if chars < 15 or q1 < 3:
                                txt = t2  # texto digital inexistente o basura
                            else:
                                txt = txt + "\n" + t2  # p.ej. pie CSV digital + diploma escaneado
                            ocr = True
                            baja = q2 < UMBRAL_LECTURA and q1 < UMBRAL_LECTURA
                        elif chars < 60:
                            baja = True
                    except Exception as e:
                        print("Render/OCR falló:", e, file=sys.stderr)
                        baja = chars < 60
                out.append((i + 1, txt, ocr, baja))
                page.close()
        finally:
            pdf.close()
        return out
    return []


_RE_FRONTAL = re.compile(r"(certifica\b|certificamos|otorgad[oa]|a favor de|ha realizado|ha superado|ha participado|"
                        r"ha asistido|ha completado|ha cursado|ha seguido|hace constar|por su participacion|"
                        r"por haber (realizado|superado|participado|asistido|completado)|\bd\.?\s?n\.?\s?i\b|\bn\.?\s?i\.?\s?f\b|\bnie\b)")
_RE_ANEXO = re.compile(r"^\W*(programa|contenidos?|indice|temario|modulos?|objetivos|unidades? didacticas?|"
                       r"plan de estudios|relacion de modulos|anexo|reverso)\b")


def _tokens_nombre(aspirante: str):
    return [p for p in normalizar(aspirante).replace(",", " ").split() if len(p) > 2]


def contiene_nombre(tn: str, aspirante: str) -> bool:
    """True si el texto contiene el nombre del aspirante (tolera nombres escritos sin espacios)."""
    partes = _tokens_nombre(aspirante)
    if not partes:
        return False
    compacto = re.sub(r"[^a-z]", "", tn)
    if len(partes) == 1 and len(partes[0]) > 12:  # p. ej. "FERNANDOJESUSHERNANDEZRUIZ"
        return partes[0] in compacto
    # Exige casi todo el nombre en un mismo tramo de texto (una línea o dos seguidas), para no confundir
    # al aspirante con firmantes o terceros que compartan algún nombre o apellido.
    req = len(partes) if len(partes) <= 2 else len(partes) - 1
    lineas = [l for l in tn.split("\n")]
    tramos = lineas + [lineas[i] + " " + lineas[i + 1] for i in range(len(lineas) - 1)]
    for tr in tramos:
        comp = re.sub(r"[^a-z]", "", tr)
        if sum(1 for p in partes if contiene(tr, p) or (len(p) > 4 and p in comp)) >= req:
            return True
    return False


AVISO_NOMBRE = "No se localiza el nombre del aspirante en el certificado"


def nombre_generico(aspirante: str) -> bool:
    return not _tokens_nombre(aspirante) or bool(re.fullmatch(r"\s*aspirante\s*\d*\s*", normalizar(aspirante)))


def verificar_nombre(c, aspirante: str, cfg) -> bool:
    """Recalcula el aviso de nombre con el nombre actual del aspirante. Devuelve True si cambia."""
    antes = AVISO_NOMBRE in c.alertas
    c.alertas = [a for a in c.alertas if a != AVISO_NOMBRE]
    tn = normalizar(c.texto)
    if (cfg.comprobar_nombre and not c.manual and not c.lectura_baja and len(tn.strip()) >= 80
            and not nombre_generico(aspirante) and not contiene_nombre(tn, aspirante)):
        c.alertas.append(AVISO_NOMBRE)
    return antes != (AVISO_NOMBRE in c.alertas)


def _es_frontal(tn: str, aspirante: str = "") -> bool:
    if len(tn.strip()) < 80:
        return False
    if _RE_ANEXO.search(tn.strip()):
        return False
    if aspirante and contiene_nombre(tn, aspirante):
        return True
    return bool(_RE_FRONTAL.search(tn))


def segmentar(paginas, modo: str, aspirante: str = ""):
    """Agrupa páginas en certificados. Devuelve lista de (rango_paginas, texto, ocr, lectura_baja)."""
    if not paginas:
        return []
    if modo == "archivo" or len(paginas) == 1:
        return [(_rango([p[0] for p in paginas]), "\n".join(p[1] for p in paginas),
                 any(p[2] for p in paginas), all(p[3] for p in paginas))]
    if modo == "pagina":
        r = [(str(n), t, o, b) for n, t, o, b in paginas if len(t.strip()) > 0]
        return r or [(str(paginas[0][0]), paginas[0][1], paginas[0][2], paginas[0][3])]
    norm = [normalizar(t) for _, t, _, _ in paginas]
    # Si el nombre del aspirante aparece en alguna página, sólo esas páginas abren certificado
    usar_nombre = not nombre_generico(aspirante) and any(contiene_nombre(tn, aspirante) for tn in norm)
    grupos = []
    for (n, t, o, b), tn in zip(paginas, norm):
        if usar_nombre:
            inicio = contiene_nombre(tn, aspirante) and not _RE_ANEXO.search(tn.strip())
        else:
            inicio = _es_frontal(tn)
        if not grupos or inicio:
            grupos.append([[n], [t], o, b])
        else:
            grupos[-1][0].append(n)
            grupos[-1][1].append(t)
            grupos[-1][2] = grupos[-1][2] or o
            grupos[-1][3] = grupos[-1][3] and b
    return [(_rango(g[0]), "\n".join(g[1]), g[2], g[3]) for g in grupos]


def _rango(nums):
    nums = sorted(nums)
    if not nums:
        return ""
    if len(nums) == 1:
        return str(nums[0])
    if nums == list(range(nums[0], nums[-1] + 1)):
        return f"{nums[0]}-{nums[-1]}"
    return ",".join(map(str, nums))


# ----------------------------------------------------------------------------
# Números en letra
# ----------------------------------------------------------------------------
_UNIDADES = {
    "cero": 0, "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6,
    "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14,
    "quince": 15, "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20,
    "veintiun": 21, "veintiuno": 21, "veintiuna": 21, "veintidos": 22, "veintitres": 23,
    "veinticuatro": 24, "veinticinco": 25, "veintiseis": 26, "veintisiete": 27, "veintiocho": 28,
    "veintinueve": 29, "treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70,
    "ochenta": 80, "noventa": 90, "cien": 100, "ciento": 100, "doscientos": 200, "doscientas": 200,
    "trescientos": 300, "trescientas": 300, "cuatrocientos": 400, "cuatrocientas": 400,
    "quinientos": 500, "quinientas": 500, "seiscientos": 600, "seiscientas": 600,
    "setecientos": 700, "setecientas": 700, "ochocientos": 800, "ochocientas": 800,
    "novecientos": 900, "novecientas": 900,
}
_PAL_NUM = r"(?:" + "|".join(sorted(_UNIDADES, key=len, reverse=True)) + r"|mil|y|media)"
RE_NUM_LETRA = re.compile(r"((?:\b" + _PAL_NUM + r"\b\s+){0,6}\b" + _PAL_NUM + r"\b)\s+(?:\([^)]{0,12}\)\s*)?horas?\b")


def letras_a_numero(s: str) -> Optional[float]:
    total, actual, ok, media = 0, 0, False, False
    for p in s.split():
        if p == "y":
            continue
        if p == "media":
            media = True
            continue
        if p == "mil":
            actual = max(actual, 1) * 1000
            total += actual
            actual = 0
            ok = True
            continue
        v = _UNIDADES.get(p)
        if v is None:
            return None
        actual += v
        ok = True
    if not ok:
        return None
    return total + actual + (0.5 if media else 0)


# ----------------------------------------------------------------------------
# Detección de horas y créditos
# ----------------------------------------------------------------------------
NUM = r"(?<![\d.,/])(\d{1,3}(?:\.\d{3})+|\d{1,4}(?:[.,]\d{1,2})?)"
RE_HORAS = [
    # 40 horas / 40 h. / 40 hrs / 40,5 horas lectivas
    (re.compile(NUM + r"\s*(?:\([a-z\s]{3,40}\)\s*)?(horas?|hrs?\.?|h\.|h)(?![a-z0-9])"), 1),
    # (40) horas
    (re.compile(r"\(\s*" + NUM + r"\s*\)\s*(horas?|h\.)"), 1),
    # duración: 40 / nº de horas: 40 / horas lectivas: 40
    (re.compile(r"(?:n[o°]?\.?\s*(?:de\s*)?horas|numero de horas|horas lectivas|horas totales|total de horas|"
                r"total horas|duracion(?:\s*\(horas\))?|carga lectiva|carga horaria|horas)\s*[:\-]\s*" + NUM + r"(?!\s*[:/]\d)"), 2),
]
RE_CONTEXTO_TOTAL = re.compile(r"(duracion|total|carga lectiva|carga horaria|horas lectivas|con un total|equivalente)")
RE_HORA_RELOJ = re.compile(r"(a las|de las|desde las|hasta las|las)\s*$")
# "en horario de 9 a 14 horas", "de 16 a 20 h": la segunda cifra es una hora del reloj, no la duración
RE_RANGO_RELOJ = re.compile(r"\b(?:de|desde|entre)\s+(?:las\s+)?\d{1,2}(?:[:.]\d{2})?\s*(?:h\.?|horas)?\s+(?:a|y|hasta)\s+(?:las\s+)?$")
# "1 hora y 30 minutos" / "90 minutos"
RE_HORAS_MINUTOS = re.compile(NUM + r"\s*horas?\s*(?:y\s*)?(\d{1,2})\s*min(?:utos|\.)?(?![a-z])")
RE_MINUTOS = re.compile(NUM + r"\s*(?:minutos|min\.)(?![a-z])")
# "20 horas teóricas y 10 horas prácticas": partes de la duración que deben sumarse
RE_PARTE_TEORIA = re.compile(NUM + r"\s*(?:horas?|h\.?)\s*(?:de\s+)?(?:teoric[ao]s?|teoria|presenciales)\b")
RE_PARTE_PRACTICA = re.compile(NUM + r"\s*(?:horas?|h\.?)\s*(?:de\s+)?(?:practic[ao]s?|no presenciales|online|on line|a distancia|virtuales)\b")
AVISO_SUMA = "Horas sumadas"
AVISO_MINUTOS = "Duración indicada en minutos"

RE_ECTS = [
    re.compile(NUM + r"\s*(?:creditos?\s*)?(?:europeos\s*)?\(?\s*e\.?\s?c\.?\s?t\.?\s?s\.?\)?(?![a-z])"),
    re.compile(r"e\.?c\.?t\.?s\.?\s*[:\-]?\s*" + NUM + r"(?!\s*horas)"),
    re.compile(NUM + r"\s*creditos europeos"),
]
RE_CREDITOS = re.compile(NUM + r"\s*creditos?(?!\s*(?:e\.?c\.?t\.?s|europeos|\(e))")


def _f(s: str) -> float:
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", s):  # 1.500 -> 1500
        return float(s.replace(".", ""))
    return float(s.replace(",", "."))


def detectar_horas(tn: str):
    """Devuelve (horas, lista_candidatos, alertas)."""
    cands = []  # (valor, prioridad)
    combinados = set()  # "1 hora y 30 minutos": la cifra de horas sola no se cuenta aparte
    for m in RE_HORAS_MINUTOS.finditer(tn):
        v = round(_f(m.group(1)) + int(m.group(2)) / 60, 2)
        if 0 < v <= 3000 and int(m.group(2)) < 60:
            ctx = tn[max(0, m.start() - 60):m.end() + 20]
            cands.append((v, 1 + (2 if RE_CONTEXTO_TOTAL.search(ctx) else 0)))
            combinados.add(m.start())
    for rx, prio in RE_HORAS:
        for m in rx.finditer(tn):
            raw = m.group(1)
            if m.start() in combinados:
                continue
            unidad = m.group(2) if m.lastindex and m.lastindex >= 2 else "horas"
            antes = tn[max(0, m.start() - 14):m.start()]
            if RE_HORA_RELOJ.search(antes) or RE_RANGO_RELOJ.search(tn[max(0, m.start() - 40):m.start()]):
                continue
            # 10.30 h  / 09:00 h -> hora de reloj
            if unidad and not unidad.startswith("hora") and re.search(r"[.,]\d{2}$", raw):
                continue
            if re.search(r"\d[:]\s*$", tn[max(0, m.start() - 3):m.start()]):
                continue
            v = _f(raw)
            if v <= 0 or v > 3000:
                continue
            ctx = tn[max(0, m.start() - 60):m.end() + 20]
            p = prio + (2 if RE_CONTEXTO_TOTAL.search(ctx) else 0)
            cands.append((v, p))
    for m in RE_NUM_LETRA.finditer(tn):
        antes = tn[max(0, m.start() - 14):m.start()]
        if RE_HORA_RELOJ.search(antes):
            continue
        v = letras_a_numero(m.group(1).strip())
        if v and 0 < v <= 3000:
            ctx = tn[max(0, m.start() - 60):m.end()]
            cands.append((v, 1 + (2 if RE_CONTEXTO_TOTAL.search(ctx) else 0)))
    alertas = []
    if not cands:
        mins = [_f(m.group(1)) for m in RE_MINUTOS.finditer(tn)
                if not RE_HORA_RELOJ.search(tn[max(0, m.start() - 14):m.start()])]
        mins = [v for v in mins if 0 < v <= 3000 * 60]
        if mins:
            horas = round(max(mins) / 60, 2)
            alertas.append(f"{AVISO_MINUTOS} ({_fmt(max(mins))} min = {_fmt(horas)} h)")
            return horas, [horas], alertas
        return None, [], alertas
    maxp = max(p for _, p in cands)
    top = [v for v, p in cands if p == maxp]
    horas = max(top)
    distintos = sorted(set(v for v, _ in cands))
    teoria = sorted({_f(m.group(1)) for m in RE_PARTE_TEORIA.finditer(tn)})
    practica = sorted({_f(m.group(1)) for m in RE_PARTE_PRACTICA.finditer(tn)})
    if len(teoria) == 1 and len(practica) == 1:
        suma = teoria[0] + practica[0]
        if suma not in distintos and horas in (teoria[0], practica[0]):
            alertas.append(f"{AVISO_SUMA}: {_fmt(teoria[0])} h teóricas o presenciales y "
                           f"{_fmt(practica[0])} h prácticas o a distancia = {_fmt(suma)} h")
            return suma, sorted(distintos + [suma]), alertas
    top_dist = sorted(set(top))
    if len(top_dist) > 1 or (maxp < 3 and len(distintos) > 1 and horas != sum(v for v in distintos if v != horas)):
        alertas.append("Varias cifras de horas en el documento (" +
                       ", ".join(_fmt(v) for v in distintos[:8]) + f"); se toma {_fmt(horas)}")
    return horas, distintos, alertas


def detectar_ects(tn: str):
    vals = []
    for rx in RE_ECTS:
        for m in rx.finditer(tn):
            v = _f(m.group(1))
            if 0 < v <= 240:
                vals.append(v)
    ects = max(vals) if vals else None
    creditos = None
    if ects is None:
        cv = [_f(m.group(1)) for m in RE_CREDITOS.finditer(tn) if 0 < _f(m.group(1)) <= 240]
        creditos = max(cv) if cv else None
    return ects, creditos


def _fmt(v):
    if v is None:
        return ""
    return str(int(v)) if float(v).is_integer() else str(v).replace(".", ",")


# ----------------------------------------------------------------------------
# Entidad
# ----------------------------------------------------------------------------
def _buscar(tn, patrones):
    """Devuelve la coincidencia que aparece antes en el texto."""
    mejor = None
    for p in patrones:
        m = re.search(p, tn)
        if m and (mejor is None or m.start() < mejor.start()):
            mejor = m
    return mejor


def _nombre_entidad(texto: str, m, tn: str) -> str:
    """Recupera el nombre de la entidad (con tildes) desde el texto original cuando es posible."""
    ini = m.start()
    fragmento = tn[ini:ini + 90].split("\n")[0]
    fragmento = re.split(r"[,;:()]| con | en | y el | que | por el que| ha | certifica| hace constar| a traves", fragmento)[0]
    fragmento = fragmento.strip()
    t_ws = re.sub(r"[ \t\r\f\v]+", " ", texto or "")
    if len(t_ws) == len(tn) and normalizar(t_ws[ini:ini + len(fragmento)]) == fragmento:
        orig = t_ws[ini:ini + len(fragmento)]
        return (_titulo_es(orig) if orig.isupper() or orig.islower() else orig)[:90]
    return _titulo_es(fragmento)[:90]


_MENORES = {"de", "del", "la", "las", "los", "el", "y", "e", "para", "en", "a", "por", "con"}
_SIGLAS = {"ccoo", "ugt", "csif", "cig", "inap", "iaap", "femp", "famp", "cemci", "uned", "unia", "sepe",
           "forem", "ifes", "fundae", "cgt", "s.l.", "s.a.", "s.l.u."}


def _titulo_es(s: str) -> str:
    out = []
    for i, w in enumerate(s.split()):
        wl = w.lower()
        if normalizar(wl).strip(".,") in _SIGLAS:
            out.append(w.upper())
        elif i > 0 and wl in _MENORES:
            out.append(wl)
        else:
            out.append(wl[:1].upper() + wl[1:])
    return " ".join(out)


# Menciones a un Ayuntamiento como lugar de trabajo del aspirante ("empleado del Ayuntamiento de
# Benalmádena"): no dicen quién organiza el curso. Se tapan con espacios (mismas posiciones).
RE_DESTINATARIO = re.compile(
    r"\b(?:emplead[oa]s?|personal|trabajador(?:a|es|as)?|funcionari[oa]s?|con destino en|adscrit[oa]s? a|"
    r"perteneciente a|al servicio de)\s+(?:del?|al|la|el|en el)?\s*(?:excmo\.?\s+|ilmo\.?\s+)?"
    r"(?:ayuntamiento|ayto\.?)\s+de\s+[a-z]+")


def detectar_entidad(texto: str, tn: str):
    """Devuelve (tipo, entidad, nivel, motivo). nivel: ok | universidad | dudoso | privada | desconocida"""
    hallazgos = []
    tn = RE_DESTINATARIO.sub(lambda x: " " * len(x.group(0)), tn)
    convocatoria = re.search(reglas.CONTEXTO_CONVOCATORIA, tn)
    m = _buscar(tn, reglas.ENT_AYTO_BENALMADENA)
    if m:
        priv = _buscar(tn, reglas.ENT_PRIVADA)
        if priv is not None and priv.start() < m.start() and not convocatoria:
            return ("Entidad privada a verificar", _nombre_entidad(texto, priv, tn), "dudoso",
                    "Entidad privada que menciona al Ayuntamiento de Benalmádena sin constar convocatoria "
                    "u homologación: verificar")
        return ("Ayuntamiento de Benalmádena", "Ayuntamiento de Benalmádena", "ok",
                "Organizado/homologado por el Ayuntamiento de Benalmádena")
    # Homologación expresa
    mh = re.search(r"homologad[oa]s?\s+(?:por|ante|con)\s+(.{0,140})", tn)
    if mh:
        frag = mh.group(1)
        if _buscar(frag, reglas.ENT_ADMIN_PUBLICA):
            ma = _buscar(frag, reglas.ENT_ADMIN_PUBLICA)
            return ("Homologado por Administración Pública", _nombre_entidad(texto, ma, frag), "ok",
                    "Curso homologado por Administración Pública/Centro oficial")
    m = _buscar(tn, reglas.ENT_SINDICATO_AFEDAP)
    if not m and re.search(r"\bELA\b", texto or ""):
        m = re.search(r"\bela\b", tn)
    if m:
        hallazgos.append(("Organización sindical (AFEDAP)", _nombre_entidad(texto, m, tn), "ok",
                          "Organización sindical integrante del Acuerdo de Formación para el Empleo de las AAPP"))
    m_admin = m = _buscar(tn, reglas.ENT_ADMIN_PUBLICA)
    if m:
        hallazgos.append(("Administración Pública / Centro oficial", _nombre_entidad(texto, m, tn), "ok",
                          "Convocado/organizado por Administración Pública o Centro oficial"))
    m = _buscar(tn, reglas.ENT_COLEGIO)
    if m:
        hallazgos.append(("Colegio Profesional", _nombre_entidad(texto, m, tn), "ok", "Colegio Profesional"))
    if hallazgos:
        tipo, ent, nivel, mot = hallazgos[0]
        priv = _buscar(tn, reglas.ENT_PRIVADA)
        if tipo == "Administración Pública / Centro oficial" and priv is not None and not convocatoria:
            colaboracion = re.search(reglas.CONTEXTO_COLABORACION, tn)
            if not colaboracion:
                return ("Entidad privada a verificar", _nombre_entidad(texto, priv, tn), "dudoso",
                        "Entidad privada que menciona a una Administración sin constar convocatoria u homologación: verificar")
            if priv.start() < m_admin.start():
                # Lo expide la entidad privada "en colaboración con" la Administración: las bases piden
                # que la Administración lo convoque u homologue
                return ("Entidad privada a verificar", _nombre_entidad(texto, priv, tn), "dudoso",
                        "Entidad privada en colaboración con una Administración: las bases exigen que el curso "
                        "esté convocado u homologado por ella, verificar")
        return hallazgos[0]
    m = _buscar(tn, reglas.ENT_UNIVERSIDAD)
    if m:
        return ("Universidad", _nombre_entidad(texto, m, tn), "universidad", "Universidad")
    for patron, motivo in reglas.ENT_DUDOSA:
        m = re.search(patron, tn)
        if m:
            return ("Entidad a verificar", _nombre_entidad(texto, m, tn), "dudoso", motivo)
    if mh:
        return ("Homologación a verificar", _titulo_es(mh.group(1)[:60].strip()), "dudoso",
                "Consta homologación pero no se identifica la Administración homologadora")
    m = _buscar(tn, reglas.ENT_SINDICATO_OTRO)
    if m:
        return ("Sindicato no AFEDAP / a verificar", _nombre_entidad(texto, m, tn), "dudoso",
                "Organización sindical no identificada entre las integrantes del AFEDAP (CCOO, UGT, CSIF, CIG, ELA)")
    m = _buscar(tn, reglas.ENT_PRIVADA)
    if m:
        return ("Entidad privada", _nombre_entidad(texto, m, tn), "privada",
                "Entidad privada sin homologación de Administración Pública")
    return ("No identificada", "", "desconocida", "No se identifica entidad organizadora u homologadora reconocida")


# ----------------------------------------------------------------------------
# Denominación del curso
# ----------------------------------------------------------------------------
_FIN_TIT = (r"(?=\s*,|\s*\n|\s+con una duracion|\s+de \d+\s*(?:horas|h\b)|\s+\(\d+\s*h|\s+celebrad|"
            r"\s+impartid|\s+organizad|\s+realizad|\s+durante|\s+en la modalidad|\s+modalidad|\s+con un total|"
            r"\s+con una carga|\s+con \d|\s+desarrollad|\s+del \d|\s+los dias|\s+el dia|\s+de duracion|\.\s|\.$|$)")
RE_TITULO = [
    re.compile(r"[«“\"]([^»”\"\n]{6,220})[»”\"]"),
    re.compile(r"((?:master|experto|especialista|diploma de especializacion|diploma de extension)\s+"
               r"(?:universitari[oa]\s+|propio\s+)?(?:en|de)\s+.{4,170}?)" + _FIN_TIT),
    re.compile(r"(?:curso de verano|curso|accion formativa|actividad formativa|jornadas?|seminario|taller|"
               r"programa formativo|webinar|modulo)\b\s*(?:de formacion\s+)?(?:denominad[oa]|titulad[oa]|sobre)?\s*[:\-]?\s*"
               r"(.{6,180}?)" + _FIN_TIT),
]
RE_LINEA_PREVIA = re.compile(r"(curso de verano|curso|accion formativa|actividad formativa|jornadas?|seminario|taller|"
                             r"programa formativo|webinar|estudios de|superado el|superado la|realizado el|realizado la|"
                             r"siguiente|denominad[oa]|titulad[oa]|participado en|asistido a|asistido al|completado el)\s*:?$")
_INICIO_NO_TIT = re.compile(r"^(de|del|la|el|los|las|en|sobre|denominad[oa]|titulad[oa])\s+")


def _titulo_ok(cand: str) -> bool:
    c = _INICIO_NO_TIT.sub("", cand.strip(" :-.\"'«»“”"))
    return len(c.split()) >= 2 and not re.match(r"^(con una|de \d|con \d|celebrad|impartid|duracion)", c)


def detectar_titulo(texto: str, archivo: str) -> str:
    t = re.sub(r"[ \t]+", " ", texto or "")
    tn = normalizar(t)
    misma = len(t) == len(tn)

    def orig(ini, cand):
        o = t[ini:ini + len(cand)] if misma else cand
        return o if normalizar(o) == cand else cand.capitalize()

    # 1) entrecomillado junto a "curso", "jornada", "denominado"... (evita comillas sueltas del OCR)
    for m in RE_TITULO[0].finditer(t):
        previo = normalizar(t[max(0, m.start() - 90):m.start()])
        if (len(re.findall(r"[A-Za-zÁÉÍÓÚáéíóúÑñ]{3,}", m.group(1))) >= 2 and
                re.search(r"(curso|accion formativa|actividad formativa|jornada|seminario|taller|webinar|"
                          r"programa|denominad|titulad|modulo|master|experto|sobre)\W*$", previo.strip() + " ")):
            return _limpiar_titulo(m.group(1))
    # 2) máster / experto (se conserva la denominación completa)
    m = RE_TITULO[1].search(tn)
    if m and _titulo_ok(m.group(1)):
        return _limpiar_titulo(orig(m.start(1), m.group(1)))
    # 3) línea siguiente a "ha realizado el curso"
    lineas = [l.strip() for l in t.splitlines() if l.strip()]
    for i, l in enumerate(lineas[:-1]):
        if RE_LINEA_PREVIA.search(normalizar(l)):
            for sig in lineas[i + 1:i + 4]:
                if len(re.findall(r"[A-Za-zÁÉÍÓÚáéíóúÑñ]{3,}", sig)) < 2:
                    continue  # línea basura del OCR (comillas, sellos...)
                if _titulo_ok(normalizar(sig)):
                    return _limpiar_titulo(sig)
                break
    # 4) en la misma línea tras "curso ..."
    for m in RE_TITULO[2].finditer(tn):
        cand = m.group(1)
        if _titulo_ok(cand):
            return _limpiar_titulo(orig(m.start(1), cand))
    # 5) entrecomillado sin contexto
    for m in RE_TITULO[0].finditer(t):
        if len(re.findall(r"[A-Za-zÁÉÍÓÚáéíóúÑñ]{3,}", m.group(1))) >= 2:
            return _limpiar_titulo(m.group(1))
    # 6) línea en mayúsculas larga
    mayus = [l for l in lineas if len(l) > 12 and l.upper() == l and len(l.split()) >= 3
             and not re.search(r"CERTIFIC|DIPLOMA|AYUNTAMIENTO|D\.N\.I|DNI|EXCMO|ILMO|JUNTA DE|DIPUTACI|UNIVERSIDAD|INSTITUTO|COLEGIO|CONSEJ|FEDERACI|SINDICAT|CONFEDERACI|MINISTERIO|CSV", l)]
    if mayus:
        return _limpiar_titulo(max(mayus, key=len))
    return os.path.splitext(archivo)[0]


def _limpiar_titulo(s: str) -> str:
    s = re.sub(r"\s+", " ", s).strip(" \"'«»“”:-.,*•·_~`|")
    s = re.sub(r"^(?i:de|del|sobre|denominad[oa]|titulad[oa])\s+", "", s)
    if s.isupper():
        s = s.capitalize()
    return s[:200]


# ----------------------------------------------------------------------------
# Materias
# ----------------------------------------------------------------------------
def detectar_materias(titulo: str, tn: str, claves_plaza: str = "", materias=None, debiles_solo_titulo=None):
    """materias: {nombre: {2: [fuertes], 1: [débiles]}} del baremo (por defecto, las 16 de reglas.MATERIAS)."""
    tn_c = quitar_boilerplate(tn)
    tit = quitar_boilerplate(normalizar(titulo))
    res = []
    extra = [normalizar(k).strip() for k in re.split(r"[,;\n]", claves_plaza or "") if k.strip()]
    tabla = dict(materias if materias is not None else reglas.MATERIAS)
    if debiles_solo_titulo is None:
        debiles_solo_titulo = reglas.DEBILES_SOLO_TITULO
    if extra:
        tabla = dict(tabla)
        tabla["Funciones de la plaza (claves propias)"] = {2: extra, 1: []}
    for materia, pesos in tabla.items():
        puntos, claves = 0, []
        for peso, lista in pesos.items():
            solo_titulo = peso == 1 and materia in debiles_solo_titulo
            for kw in lista:
                en_tit = contiene(tit, kw)
                en_txt = en_tit or (not solo_titulo and contiene(tn_c, kw))
                if en_txt:
                    puntos += peso * (2 if en_tit else 1)
                    claves.append(kw)
        if puntos >= 2:
            res.append((puntos, materia, claves))
    res.sort(key=lambda x: -x[0])
    return [r[1] for r in res], sorted(set(k for r in res for k in r[2]))


# ----------------------------------------------------------------------------
# Análisis completo
# ----------------------------------------------------------------------------
def analizar_texto(texto: str, archivo: str, cfg: Config, ocr: bool = False,
                   aspirante: str = "", lectura_baja: bool = False, corregido: Optional[dict] = None) -> Curso:
    """Analiza el texto. "corregido" contiene los valores que el usuario ha corregido a mano
    (denominacion, entidad, horas, ects), que prevalecen sobre lo detectado."""
    c = Curso(archivo=os.path.basename(archivo), texto=texto or "", ocr=ocr, lectura_baja=lectura_baja)
    tn = normalizar(texto)
    c.denominacion = detectar_titulo(texto, c.archivo)
    horas, _, alertas = detectar_horas(tn)
    ects, creditos = detectar_ects(tn)
    c.horas, c.ects = horas, ects
    c.alertas.extend(alertas)
    tipo, entidad, nivel, motivo_ent = detectar_entidad(texto, tn)
    c.tipo_entidad, c.entidad = tipo, entidad
    if corregido:
        for k in ("denominacion", "entidad", "horas", "ects"):
            if k in corregido:
                setattr(c, k, corregido[k])
        if (c.horas, c.ects) != (horas, ects):
            c.alertas = [a for a in c.alertas if not a.startswith(("Varias cifras de horas", AVISO_SUMA, AVISO_MINUTOS))]
            creditos = None if (c.horas or c.ects) else creditos
        c.editado = True
    f_ects = ects_horas(cfg)
    c.recalcular_horas(f_ects)
    if c.ects and c.horas and abs(c.ects * f_ects - c.horas) > 0.5:
        c.alertas.append(f"{AVISO_DISCREPANCIA} {_fmt(c.ects)} ECTS = {_fmt(c.ects * f_ects)} h frente a {_fmt(c.horas)} h indicadas")
    tn_m = tn
    for parte in normalizar(aspirante).replace(",", " ").split():
        if len(parte) > 2:  # evita que apellidos como Alemán o Francés cuenten como idioma
            tn_m = re.sub(r"(?<![a-z0-9])" + re.escape(parte) + r"(?![a-z0-9])", " ", tn_m)
    materias, claves = detectar_materias(c.denominacion, tn_m, cfg.claves_plaza, getattr(cfg, "materias", None),
                                         getattr(cfg, "debiles_solo_titulo", None))
    c.materias, c.claves = materias, claves
    clasificar(c, cfg, tn, nivel, motivo_ent, creditos, aspirante)
    return c


def ects_horas(cfg) -> float:
    """Horas de un crédito ECTS: las del baremo si la configuración de análisis las trae; si no, 25."""
    return float(getattr(cfg, "ects_horas", None) or reglas.ECTS_HORAS)


def clasificar(c: Curso, cfg: Config, tn: str, nivel: str, motivo_ent: str, creditos=None, aspirante=""):
    no, dud, ok = [], [], []
    texto_corto = len(tn.strip()) < 80 or c.lectura_baja
    # Titulación oficial
    tit_of, fuerte = None, False
    if not any(re.search(p, tn) for p in reglas.TITULO_NO_OFICIAL):
        tit_n = normalizar(c.denominacion)
        for p in reglas.TITULACION_OFICIAL:
            for m in re.finditer(p, tn):
                previo = tn[max(0, m.start() - 45):m.start()]
                if re.search(r"\b(no|ni|sin|carece|carecen)\b", previo):
                    continue  # "no constituye título oficial", "sin validez de título oficial"
                tit_of = m.group(0)
                fuerte = bool(re.search(p, tit_n)) or bool(re.search(reglas.TITULACION_CONTEXTO, previo + m.group(0)))
                break
            if tit_of and fuerte:
                break
    if tit_of and fuerte:
        no.append(f"Curso/estudios conducentes a titulación oficial (\"{tit_of}\")")
    elif tit_of:
        dud.append(f"Se menciona una titulación oficial (\"{tit_of}\"): verificar que no sea un curso para su obtención")
    # Horas
    if c.horas_computables <= 0:
        if creditos:
            dud.append(f"Consta {_fmt(creditos)} créditos sin indicar ECTS: verificar equivalencia en horas")
        elif texto_corto:
            dud.append("Documento escaneado ilegible o de baja calidad: revisar manualmente")
        else:
            no.append("No consta la duración en horas")
    elif cfg.horas_minimas and c.horas_computables < cfg.horas_minimas:
        no.append(f"Duración inferior al mínimo exigido ({_fmt(cfg.horas_minimas)} h)")
    else:
        if c.horas is None and c.ects:
            ok.append(f"{_fmt(c.ects)} ECTS x {_fmt(ects_horas(cfg))} = {_fmt(c.horas_computables)} h")
        else:
            ok.append(f"{_fmt(c.horas_computables)} h")
        if c.horas_computables > 600:
            dud.append("Duración muy elevada: comprobar que no se trata de estudios oficiales o de un error de lectura")
        if any(a.startswith(AVISO_SUMA) for a in c.alertas):
            dud.append("Duración obtenida sumando horas teóricas y prácticas: confirmar el total en el certificado")
        if any(a.startswith(AVISO_DISCREPANCIA) for a in c.alertas):
            dud.append("Las horas indicadas no coinciden con los créditos ECTS: confirmar la duración computable")
    # Entidad
    if nivel == "ok":
        ok.append(motivo_ent)
    elif nivel == "universidad":
        if c.ects:
            ok.append("Universidad con valoración en créditos ECTS")
        else:
            dud.append("Curso universitario sin créditos ECTS: valorable sólo si la universidad es pública (centro oficial)")
    elif nivel == "dudoso":
        dud.append(motivo_ent)
    elif nivel == "privada":
        no.append(motivo_ent)
    else:
        dud.append(motivo_ent)
    # Materia / relación con la plaza
    excl = [normalizar(k).strip() for k in re.split(r"[,;\n]", cfg.claves_excluir or "") if k.strip()]
    tit_n = normalizar(c.denominacion)
    excl_hit = [k for k in excl if contiene(tit_n, k)]
    if excl_hit:
        no.append("Materia ajena a la plaza (" + ", ".join(excl_hit) + ")")
    elif c.materias:
        ok.append("Materia: " + "; ".join(c.materias[:3]))
    else:
        dud.append("Relación con la plaza no acreditada automáticamente: revisar contenido")
    # Lectura OCR
    if c.lectura_baja and c.horas_computables > 0:
        dud.append("Lectura OCR de baja calidad: confirmar horas y entidad en el original")
    elif c.ocr:
        c.alertas.append("Documento escaneado leído por OCR: revisar cifras")
    # Nombre del aspirante
    verificar_nombre(c, aspirante, cfg)
    if no:
        c.propuesta = NO_VALORABLE
        c.motivos = no + dud
    elif dud:
        c.propuesta = DUDOSO
        c.motivos = dud + ok
    else:
        c.propuesta = VALORABLE
        c.motivos = ok
    c.propuesta_base = c.propuesta
    c.decision = c.propuesta


def analizar_archivo(ruta: str, cfg: Config, aspirante: str = "", cancelar=None, progreso=None):
    try:
        paginas = extraer_paginas(ruta, cfg.forzar_ocr, cancelar, progreso)
    except Cancelado:
        raise
    except Exception as e:
        c = Curso(archivo=os.path.basename(ruta), ruta=os.path.abspath(ruta),
                  denominacion=os.path.splitext(os.path.basename(ruta))[0])
        msg = str(e) or type(e).__name__
        if "password" in msg.lower() or "encrypt" in msg.lower():
            msg = "PDF protegido con contraseña"
        c.motivos = [f"No se ha podido leer el archivo ({msg}): revisarlo manualmente"]
        c.propuesta = c.decision = c.propuesta_base = DUDOSO
        return [c]
    cursos = []
    for rango, texto, ocr, baja in segmentar(paginas, cfg.separacion, aspirante):
        c = analizar_texto(texto, ruta, cfg, ocr, aspirante, baja)
        c.ruta = os.path.abspath(ruta)
        c.paginas = rango
        cursos.append(c)
    if not cursos:
        c = Curso(archivo=os.path.basename(ruta), ruta=os.path.abspath(ruta),
                  denominacion=os.path.splitext(os.path.basename(ruta))[0])
        c.motivos = ["No se ha podido leer el archivo (vacío o sin páginas): revisarlo manualmente"]
        c.propuesta_base = c.propuesta
        cursos.append(c)
    return cursos


_DUP = "Posible duplicado de "
AVISO_DISCREPANCIA = "Discrepancia:"


def _numeros_titulo(t: str):
    """Números y ordinales romanos del título: "Excel nivel I" y "Excel nivel II" son cursos distintos."""
    return re.findall(r"\b(\d+|[ivxl]+)\b", normalizar(t))


def marcar_duplicados(cursos):
    # 1) limpiar marcas anteriores (p. ej. si se eliminó el curso original)
    for c in cursos:
        tenia = any(a.startswith(_DUP) for a in c.alertas)
        c.alertas = [a for a in c.alertas if not a.startswith(_DUP)]
        c.motivos = [m for m in c.motivos if not m.startswith(_DUP)]
        if tenia and not c.decision_manual and c.propuesta_base:
            c.propuesta = c.decision = c.propuesta_base
    # 2) volver a marcar
    vistos = {}
    for c in cursos:
        clave = (re.sub(r"[^a-z0-9]", "", normalizar(c.denominacion))[:60], c.horas_computables)
        if clave[0] and clave in vistos:
            o = vistos[clave]
            aviso = f"{_DUP}«{o.denominacion[:60]}» ({o.archivo}{', pág. ' + o.paginas if o.paginas else ''})"
            c.alertas.append(aviso)
            if not c.decision_manual and c.propuesta == VALORABLE:
                c.propuesta = c.decision = DUDOSO
                c.motivos.insert(0, aviso)
        else:
            vistos[clave] = c
    # 3) Títulos casi idénticos (p. ej. una letra distinta por el OCR) con las mismas horas: sólo aviso
    marcados = {id(c) for c in cursos if any(a.startswith(_DUP) for a in c.alertas)}
    unicos = list(vistos.items())
    for i, ((tit, horas), c) in enumerate(unicos):
        if id(c) in marcados or len(tit) < 12:
            continue
        for (tit_o, horas_o), o in unicos[:i]:
            if abs(horas - horas_o) < 0.01 and len(tit_o) >= 12 and \
                    _numeros_titulo(c.denominacion) == _numeros_titulo(o.denominacion) and \
                    difflib.SequenceMatcher(None, tit, tit_o).ratio() >= 0.9:
                c.alertas.append(f"{_DUP}«{o.denominacion[:60]}» ({o.archivo}"
                                 f"{', pág. ' + o.paginas if o.paginas else ''}; título casi idéntico, verificar)")
                break


def puntos_curso(c: Curso, cfg: Config) -> float:
    return round(c.horas_computables * cfg.valor_hora, 4) if c.decision == VALORABLE else 0.0


def totales(cursos, cfg: Config):
    val = [c for c in cursos if c.decision == VALORABLE]
    horas = sum(c.horas_computables for c in val)
    bruto = round(horas * cfg.valor_hora, 4)
    final = min(bruto, cfg.tope) if cfg.tope and cfg.tope > 0 else bruto
    return {
        "n": len(cursos),
        "valorables": len(val),
        "no": sum(1 for c in cursos if c.decision == NO_VALORABLE),
        "dudosos": sum(1 for c in cursos if c.decision == DUDOSO),
        "horas": round(horas, 2),
        "bruto": bruto,
        "final": round(final, 4),
    }


@dataclass
class Aspirante:
    nombre: str = ""
    dni: str = ""
    cursos: list = field(default_factory=list)
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])

    def to_dict(self):
        return {"nombre": self.nombre, "dni": self.dni, "id": self.id,
                "cursos": [c.to_dict() for c in self.cursos]}

    @classmethod
    def from_dict(cls, d):
        a = cls(nombre=d.get("nombre", ""), dni=d.get("dni", ""), id=d.get("id") or uuid.uuid4().hex[:10])
        a.cursos = [Curso.from_dict(x) for x in d.get("cursos", [])]
        return a


def reanalizar(c: Curso, cfg: Config, aspirante: str = "") -> Curso:
    """Vuelve a aplicar las reglas sobre el texto ya extraído, conservando las correcciones manuales."""
    if c.manual:
        return c
    corr = ({"denominacion": c.denominacion, "entidad": c.entidad, "horas": c.horas, "ects": c.ects}
            if c.editado else None)
    n = analizar_texto(c.texto, c.archivo, cfg, c.ocr, aspirante, c.lectura_baja, corr)
    n.ruta, n.paginas, n.id, n.ruta_extracto = c.ruta, c.paginas, c.id, c.ruta_extracto
    n.observaciones = c.observaciones
    if c.decision_manual:
        n.decision, n.decision_manual = c.decision, True
    return n


# ----------------------------------------------------------------------------
# Extractos: PDF con sólo las páginas de cada curso (archivos con varios cursos)
# ----------------------------------------------------------------------------
def paginas_a_indices(paginas: str):
    """"2-3" -> [1, 2]; "1,4" -> [0, 3] (índices base 0)."""
    idx = []
    for parte in (paginas or "").replace(" ", "").split(","):
        if not parte:
            continue
        if "-" in parte:
            a, b = parte.split("-", 1)
            idx.extend(range(int(a) - 1, int(b)))
        else:
            idx.append(int(parte) - 1)
    return idx


def _nombre_seguro(s: str, n: int = 60) -> str:
    s = re.sub(r"[\\/:*?\"<>|\x00-\x1f]+", " ", s or "").strip(" .")
    return re.sub(r"\s+", " ", s)[:n].strip(" .")


def crear_extracto(c: "Curso", carpeta: str) -> str:
    """Crea (o reutiliza) un PDF con las páginas del curso. Devuelve su ruta o "" si no procede."""
    if not c.ruta or not c.paginas or os.path.splitext(c.ruta)[1].lower() != ".pdf" or not os.path.exists(c.ruta):
        return ""
    idx = paginas_a_indices(c.paginas)
    if not idx:
        return ""
    # Los proyectos pueden proceder de otro equipo. El identificador debe ser un nombre local.
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", c.id):
        return ""
    sub = os.path.join(carpeta, c.id)
    if os.path.islink(sub):
        return ""
    os.makedirs(sub, exist_ok=True)
    tit = _nombre_seguro(c.denominacion, 70) or "curso"
    destino = os.path.join(sub, f"{_nombre_seguro(os.path.splitext(c.archivo)[0], 40)} · pág. {c.paginas} · {tit}.pdf")
    if os.path.exists(destino) and os.path.getmtime(destino) >= os.path.getmtime(c.ruta):
        return destino
    src = pdfium.PdfDocument(c.ruta)
    try:
        total = len(src)
        idx = [i for i in idx if 0 <= i < total]
        if not idx or len(idx) == total:
            return ""  # el curso ocupa todo el archivo: se abre el original
        nuevo = pdfium.PdfDocument.new()
        try:
            nuevo.import_pages(src, pages=idx)
            tmp = destino + ".tmp"
            nuevo.save(tmp)
        finally:
            nuevo.close()
        os.replace(tmp, destino)
    finally:
        src.close()
    return destino


def generar_extractos(cursos, carpeta: str):
    """Sólo para archivos de los que se han separado varios cursos."""
    por_archivo = {}
    for c in cursos:
        por_archivo.setdefault(c.ruta, []).append(c)
    for ruta, grupo in por_archivo.items():
        if len(grupo) < 2:
            continue
        for c in grupo:
            try:
                c.ruta_extracto = crear_extracto(c, carpeta)
            except Exception as e:  # nunca debe impedir la carga
                print("Extracto no generado:", e, file=sys.stderr)
