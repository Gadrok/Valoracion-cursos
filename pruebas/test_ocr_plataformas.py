"""Comprueba qué lector de OCR usa la app en cada sistema y que lo usa correctamente.

Se hace creer al motor que está en Windows o en macOS y se le dan versiones simuladas de las
librerías del sistema (WinRT de Windows y ocrmac/Apple Vision), escritas con las MISMAS firmas que
las librerías reales fijadas en requirements-windows.lock y requirements-macos.lock (winrt 4.2.1 /
10.0.28000.2957 y ocrmac 1.0.1). Por dentro, el reconocimiento lo hace Tesseract, para que un
documento escaneado completo pueda compararse con la referencia de la versión 1.6.

Comprueba:
  · Windows: se usa Windows.Media.Ocr (y no Apple), con la secuencia correcta de llamadas, en el
    hilo de lectura de la app; si falta el idioma español usa los del perfil; si falta WinRT no
    rompe nada (el curso queda DUDOSO por lectura insuficiente).
  · macOS: se usa Apple Vision (ocrmac, framework "vision", nivel "accurate", español), nunca WinRT;
    las líneas se ordenan bien a partir de las coordenadas de Vision; si el idioma no está
    disponible se reintenta sin preferencia.
  · En ambos, los certificados escaneados de prueba dan la misma propuesta y horas que la 1.6.
"""
import io, json, os, sys, threading, types

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
from PIL import Image
import pytesseract
try:
    pytesseract.get_tesseract_version()
except Exception:
    print("OMITIDA: esta prueba necesita Tesseract instalado en el equipo de pruebas (simula los OCR del sistema).")
    sys.exit(0)
# Librerías con partes nativas que eligen su componente según el sistema: se cargan con el sistema
# real ANTES de simular Windows o macOS (en un Windows real, asyncio carga _overlapped, que en Linux
# no existe; pypdfium2 carga pdfium.dll / libpdfium.dylib / libpdfium.so según el sistema).
import asyncio, io, subprocess, tempfile  # noqa: F401
import pypdfium2, pypdfium2.raw  # noqa: F401
asyncio.run(asyncio.sleep(0))  # asyncio elige su bucle según el sistema la primera vez: se fija con el real
from valoracion import motor

fallos = []
def ok(cond, txt):
    print(("OK    " if cond else "FALLO ") + txt)
    if not cond:
        fallos.append(txt)

REF = json.load(open(os.path.join(AQUI, "referencia_v1.6.json"), encoding="utf-8"))["analisis"]
ESCANEADOS = [f for f, cs in REF.items() if any(c["ocr"] for c in cs) and not f.startswith("23_")]
LLAMADAS = []

def _tesseract_lineas(img):
    return [l for l in pytesseract.image_to_string(img, lang="spa").splitlines() if l.strip()]

# ---------------------------------------------------------------------------------------------
# WinRT simulado (firmas de winrt-runtime 4.2.1 y proyecciones 10.0.28000.2957)
# ---------------------------------------------------------------------------------------------
class _Op:  # IAsyncOperation: se espera con await
    def __init__(self, v): self.v = v
    def __await__(self):
        if False:
            yield
        return self.v

class InMemoryRandomAccessStream:
    def __init__(self): self.datos = b""; self.pos = 0
    def seek(self, p, /): LLAMADAS.append("seek"); self.pos = p

class DataWriter:
    def __init__(self, output_stream=None, /): self.s = output_stream; self.buf = b""
    def write_bytes(self, value, /): LLAMADAS.append("write_bytes"); self.buf += bytes(value)
    def store_async(self): LLAMADAS.append("store_async"); self.s.datos += self.buf; return _Op(len(self.buf))
    def flush_async(self): LLAMADAS.append("flush_async"); return _Op(True)
    def detach_stream(self): LLAMADAS.append("detach_stream"); return self.s

class _SoftwareBitmap:
    def __init__(self, img): self.img = img

class BitmapDecoder:
    def __init__(self, s): self.s = s
    @classmethod
    def create_async(cls, stream, /):
        LLAMADAS.append("create_async")
        assert stream.pos == 0, "el flujo debe estar al principio"
        return _Op(cls(stream))
    def get_software_bitmap_async(self):
        LLAMADAS.append("get_software_bitmap_async")
        return _Op(_SoftwareBitmap(Image.open(io.BytesIO(self.s.datos))))  # PNG real codificado por la app

class Language:
    def __init__(self, language_tag, /): self.tag = language_tag

class _Linea:
    def __init__(self, t): self.text = t

class _Resultado:
    def __init__(self, lineas): self.lines = [_Linea(t) for t in lineas]; self.text = " ".join(lineas)

ESPANOL_DISPONIBLE = True
TAMANOS = []
class OcrEngine:
    max_image_dimension = 2600  # valor real de Windows 10/11: una imagen mayor da error
    @classmethod
    def is_language_supported(cls, language, /):
        return ESPANOL_DISPONIBLE and language.tag.startswith("es")
    @classmethod
    def try_create_from_language(cls, language, /):
        LLAMADAS.append(f"try_create_from_language:{language.tag}")
        return cls() if ESPANOL_DISPONIBLE else None
    @classmethod
    def try_create_from_user_profile_languages(cls):
        LLAMADAS.append("try_create_from_user_profile_languages")
        return cls()
    def recognize_async(self, bitmap, /):
        LLAMADAS.append("recognize_async")
        TAMANOS.append(bitmap.img.size)
        if max(bitmap.img.size) > self.max_image_dimension:
            raise RuntimeError("The parameter is incorrect (imagen mayor que max_image_dimension)")
        return _Op(_Resultado(_tesseract_lineas(bitmap.img)))

HILOS_COM = set()
def init_apartment(apartment_type, /):
    LLAMADAS.append(f"init_apartment:{apartment_type}")
    if threading.get_ident() in HILOS_COM:
        raise RuntimeError("COM ya inicializado en este hilo")  # como la librería real
    HILOS_COM.add(threading.get_ident())

def _instalar_winrt():
    m = {}
    for nombre in ("winrt", "winrt.windows", "winrt.windows.media", "winrt.windows.graphics", "winrt.windows.storage",
                   "winrt.runtime", "winrt.windows.media.ocr", "winrt.windows.globalization",
                   "winrt.windows.graphics.imaging", "winrt.windows.storage.streams"):
        m[nombre] = types.ModuleType(nombre)
        m[nombre].__path__ = []
    m["winrt.runtime"].init_apartment = init_apartment
    m["winrt.runtime"].MTA = 1
    m["winrt.windows.media.ocr"].OcrEngine = OcrEngine
    m["winrt.windows.globalization"].Language = Language
    m["winrt.windows.graphics.imaging"].BitmapDecoder = BitmapDecoder
    m["winrt.windows.storage.streams"].InMemoryRandomAccessStream = InMemoryRandomAccessStream
    m["winrt.windows.storage.streams"].DataWriter = DataWriter
    for k, v in m.items():
        padre, _, hijo = k.rpartition(".")
        if padre:
            setattr(m[padre], hijo, v)
    sys.modules.update(m)

# ---------------------------------------------------------------------------------------------
# ocrmac simulado (firma de ocrmac 1.0.1: OCR(image, framework="vision", recognition_level,
# language_preference, ...).recognize() -> [(texto, confianza, [x, y, w, h])], origen abajo-izquierda)
# ---------------------------------------------------------------------------------------------
IDIOMAS_APPLE = {"es-ES", "en-US", "fr-FR", "de-DE", "it-IT", "pt-BR"}
class _OCRApple:
    def __init__(self, image, framework="vision", recognition_level="accurate", language_preference=None,
                 confidence_threshold=0.0, detail=True, unit="token"):
        LLAMADAS.append(f"ocrmac:{framework}:{recognition_level}:{language_preference}")
        if language_preference is not None and not set(language_preference) <= IDIOMAS_APPLE:
            raise ValueError("idioma no disponible")
        self.img = image
    def recognize(self):
        d = pytesseract.image_to_data(self.img, lang="spa", output_type=pytesseract.Output.DICT)
        W, H = self.img.size
        lineas = {}
        for i, t in enumerate(d["text"]):
            if t.strip():
                clave = (d["block_num"][i], d["par_num"][i], d["line_num"][i])
                lineas.setdefault(clave, []).append(i)
        res = []
        for idx in lineas.values():
            x0 = min(d["left"][i] for i in idx); y0 = min(d["top"][i] for i in idx)
            x1 = max(d["left"][i] + d["width"][i] for i in idx); y1 = max(d["top"][i] + d["height"][i] for i in idx)
            texto = " ".join(d["text"][i] for i in idx)
            # Vision: coordenadas normalizadas con origen ABAJO a la izquierda
            res.append((texto, 0.9, [x0 / W, 1 - y1 / H, (x1 - x0) / W, (y1 - y0) / H]))
        res.reverse()  # Vision no garantiza el orden: se entregan al revés a propósito
        return res

def _instalar_ocrmac():
    paquete = types.ModuleType("ocrmac"); paquete.__path__ = []
    sub = types.ModuleType("ocrmac.ocrmac"); sub.OCR = _OCRApple
    paquete.ocrmac = sub
    sys.modules.update({"ocrmac": paquete, "ocrmac.ocrmac": sub})

def _comparar_escaneados(etiqueta):
    cfg = motor.Config()
    resultado = {}
    def trabajo():  # la app lee en un hilo aparte (QThread): se reproduce aquí
        for f in ESCANEADOS:
            nombre = "Ana Alemán Francés" if f.startswith("3") else "Juan Pérez García"
            resultado[f] = motor.analizar_archivo(os.path.join(AQUI, "datos", f), cfg, nombre)
    h = threading.Thread(target=trabajo); h.start(); h.join()
    for f in ESCANEADOS:
        esp = [(c["paginas"], c["horas"], c["propuesta"]) for c in REF[f]]
        obt = [(c.paginas, c.horas, c.propuesta) for c in resultado[f]]
        ok(esp == obt, f"{etiqueta}: {f} -> {obt} (1.6: {esp})")

sys.modules.pop("winrt", None); sys.modules.pop("ocrmac", None)
_instalar_winrt(); _instalar_ocrmac()
plataforma_real = sys.platform

# ============================== WINDOWS ==============================
print("== Windows (Windows.Media.Ocr)")
sys.platform = "win32"
try:
    LLAMADAS.clear()
    img = Image.open(os.path.join(AQUI, "datos", "10_escaneado.jpg"))
    texto = motor._ocr_pil(img)
    ok("duracion de 25 horas" in motor.normalizar(texto), "lee el texto del certificado con el OCR de Windows")
    ok(not any(l.startswith("ocrmac") for l in LLAMADAS), "no usa el OCR de Apple")
    orden = [l.split(":")[0] for l in LLAMADAS]
    esperado = ["init_apartment", "write_bytes", "store_async", "flush_async", "detach_stream", "seek",
                "create_async", "get_software_bitmap_async", "try_create_from_language", "recognize_async"]
    ok(orden == esperado, f"secuencia de llamadas WinRT correcta: {orden}")
    ok("try_create_from_language:es-ES" in LLAMADAS, "pide el motor en español (es-ES)")
    LLAMADAS.clear()
    motor._ocr_pil(img)
    ok(any(l.startswith("init_apartment") for l in LLAMADAS), "segunda lectura en el mismo hilo: COM ya iniciado no rompe nada")
    # Una foto de móvil o un escaneado a 600 ppp supera los 2600 px que admite el OCR de Windows
    TAMANOS.clear()
    grande = img.resize((img.width * 3, img.height * 3))
    texto = motor._ocr_pil(grande)
    ok(max(grande.size) > 2600 and TAMANOS and max(TAMANOS[-1]) <= 2600 and "25 horas" in texto,
       f"imagen de {grande.size[0]}x{grande.size[1]} px: se reduce a {TAMANOS[-1] if TAMANOS else '?'} y se lee")
    ok(motor.descripcion_ocr() == "OCR integrado de Windows (español)", "«Acerca de» indica el OCR de Windows en español")
    ESPANOL_DISPONIBLE = False
    ok("SIN el idioma español" in motor.descripcion_ocr(), "avisa si falta el idioma español del OCR de Windows")
    LLAMADAS.clear()
    texto = motor._ocr_pil(img)
    ok("try_create_from_user_profile_languages" in LLAMADAS and "25 horas" in texto,
       "sin el idioma español usa los idiomas del perfil de Windows")
    ESPANOL_DISPONIBLE = True
    _comparar_escaneados("Windows")
    # Sin WinRT (librería ausente): no debe romper
    guardado = {k: v for k, v in sys.modules.items() if k.startswith("winrt")}
    for k in guardado:
        sys.modules[k] = None  # importar falla, como si no estuviera instalada
    orig_tess = motor.pytesseract
    class _SinTesseract:
        def image_to_string(self, *a, **k): raise OSError("tesseract no instalado")
    import importlib
    m2 = importlib.reload(motor)  # nuevo módulo: proxies diferidos sin resolver
    m2.pytesseract = _SinTesseract()
    t = m2._ocr_pil(img)
    ok(t == "", "sin OCR disponible devuelve texto vacío sin excepción")
    c = m2.analizar_archivo(os.path.join(AQUI, "datos", "10_escaneado.jpg"), m2.Config())[0]
    ok(c.propuesta == "DUDOSO" and c.lectura_baja, f"y el curso queda DUDOSO por lectura insuficiente ({c.propuesta})")
    sys.modules.update(guardado)
    motor = importlib.reload(m2)
finally:
    sys.platform = plataforma_real

# ============================== macOS ==============================
print("== macOS (Apple Vision mediante ocrmac)")
sys.platform = "darwin"
try:
    LLAMADAS.clear()
    img = Image.open(os.path.join(AQUI, "datos", "10_escaneado.jpg"))
    texto = motor._ocr_pil(img)
    ok(LLAMADAS and LLAMADAS[0] == "ocrmac:vision:accurate:['es-ES', 'en-US']",
       f"usa Apple Vision, nivel preciso, en español: {LLAMADAS[:1]}")
    ok(not any(l.startswith(("init_apartment", "try_create", "recognize_async")) for l in LLAMADAS), "no usa el OCR de Windows")
    lineas = [l for l in texto.splitlines() if l.strip()]
    ok(motor.normalizar(lineas[0]).startswith("ayuntamiento") and "25 horas" in lineas[-1],
       f"ordena las líneas de arriba abajo con las coordenadas de Vision: {lineas[0]!r} … {lineas[-1]!r}")
    IDIOMAS_APPLE.discard("es-ES")
    LLAMADAS.clear()
    texto = motor._ocr_pil(img)
    ok(LLAMADAS == ["ocrmac:vision:accurate:['es-ES', 'en-US']", "ocrmac:vision:accurate:None"] and "25 horas" in texto,
       "si el español no está disponible, reintenta sin preferencia de idioma")
    IDIOMAS_APPLE.add("es-ES")
    _comparar_escaneados("macOS")
finally:
    sys.platform = plataforma_real

print("\nRESULTADO:", "TODO CORRECTO" if not fallos else f"{len(fallos)} FALLO(S)")
sys.exit(1 if fallos else 0)
