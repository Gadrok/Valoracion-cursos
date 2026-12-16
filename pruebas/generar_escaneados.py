# Certificados escaneados simulados (imagen dentro de PDF)
import os, sys, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
F = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
if not os.path.exists(F):
    F = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def escaneo(lineas, rot=0.0, ruido=True, gira=0):
    img = Image.new("L", (1654, 2339), 250)
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(F, 42)
    fb = ImageFont.truetype(F, 54)
    y = 280
    for l in lineas:
        font = fb if (l.isupper() and len(l) < 38) else f
        w = d.textlength(l, font=font)
        d.text(((1654 - w) / 2, y), l, fill=20, font=font)
        y += 95
    if ruido:
        for _ in range(3000):
            d.point((random.randint(0, 1653), random.randint(0, 2338)), fill=random.randint(120, 200))
    img = img.rotate(rot, expand=False, fillcolor=250, resample=Image.BICUBIC)
    img = img.filter(ImageFilter.GaussianBlur(0.7))
    if gira:
        img = img.rotate(gira, expand=True)
    return img.convert("RGB")


def pdf_imagenes(nombre, imgs, pie=None):
    c = canvas.Canvas(os.path.join(OUT, nombre), pagesize=A4)
    W, H = A4
    for im in imgs:
        if im.width > im.height:
            c.setPageSize((H, W)); c.drawImage(ImageReader(im), 0, 0, H, W)
        else:
            c.setPageSize(A4); c.drawImage(ImageReader(im), 0, 0, W, H)
        if pie:
            c.setFont("Helvetica", 7)
            c.drawString(30, 15, pie)
            c.drawString(30, 6, "Este documento es copia auténtica. Puede verificarse en la sede electrónica mediante el Código Seguro de Verificación.")
        c.showPage()
    c.save()

random.seed(3)
# a) PDF escaneado con dos certificados
pdf_imagenes("20_escaneado_dos_certificados.pdf", [
    escaneo(["DIPUTACION PROVINCIAL DE MALAGA", "", "CERTIFICA", "Que D. Juan Perez Garcia ha realizado el curso",
             "\"Gestion de conflictos y mediacion\"", "con una duracion de 30 horas,", "celebrado en Malaga en 2023."], rot=1.2),
    escaneo(["INSTITUTO ANDALUZ DE ADMINISTRACION PUBLICA", "", "DIPLOMA", "Juan Perez Garcia ha superado el curso",
             "\"Administracion electronica y sede electronica\"", "con una duracion de 20 horas."], rot=-0.8),
])
# b) Copia auténtica: pie digital con CSV + diploma escaneado
pdf_imagenes("21_copia_autentica_csv.pdf", [
    escaneo(["COLEGIO OFICIAL DE GRADUADOS SOCIALES DE MALAGA", "", "CERTIFICADO", "Juan Perez Garcia ha realizado el curso",
             "\"Nominas y seguros sociales\"", "con una duracion de 40 horas."])],
    pie="CSV: 7XK2-99PL-QW31-ZZ04  Firmado electrónicamente por: Secretaría General  Fecha: 12/02/2025 Página 1/1  Sede electrónica de la entidad https://sede.ejemplo.es")
# c) Página girada 90 grados
pdf_imagenes("22_escaneado_girado.pdf", [
    escaneo(["AYUNTAMIENTO DE BENALMADENA", "", "CERTIFICA", "Que Juan Perez Garcia ha realizado el curso",
             "\"Prevencion de riesgos laborales en oficinas\"", "con una duracion de 10 horas."], gira=90)])
# d) Escaneo ilegible
img = Image.effect_noise((1654, 2339), 90).convert("RGB")
pdf_imagenes("23_ilegible.pdf", [img])
print("ok")
