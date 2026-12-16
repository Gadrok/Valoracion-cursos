# Genera certificados ficticios para probar el motor
import os, sys
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas
from reportlab.lib.units import cm

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)

CERTS = {
 "01_ayto_excel.pdf": ["EXCMO. AYUNTAMIENTO DE BENALMÁDENA", "Delegación de Recursos Humanos", "",
   "D.ª María Jesús López Ruiz, Jefa de Sección de Formación, CERTIFICA:",
   "Que D. Juan Pérez García, con DNI 12345678Z, ha realizado el curso",
   "\"Excel avanzado para la gestión administrativa\"", "con una duración de 20 horas lectivas,",
   "celebrado del 3 al 14 de marzo de 2025, en modalidad presencial.", "Benalmádena, 20 de marzo de 2025"],
 "02_iaap_igualdad.pdf": ["JUNTA DE ANDALUCÍA", "Instituto Andaluz de Administración Pública", "",
   "DIPLOMA", "Se otorga a JUAN PÉREZ GARCÍA por haber superado la acción formativa",
   "IGUALDAD DE GÉNERO EN LA ADMINISTRACIÓN PÚBLICA",
   "con una duración de cuarenta (40) horas, en modalidad teleformación.", "Sevilla, 10 de junio de 2024"],
 "03_ccoo_prl.pdf": ["Federación de Servicios a la Ciudadanía de CCOO", "Plan de Formación para el Empleo - AFEDAP 2024", "",
   "CERTIFICADO DE APROVECHAMIENTO", "Juan Pérez García ha participado en el curso:",
   "Prevención de riesgos laborales: nivel básico", "Duración: 30 horas", "Modalidad: online"],
 "04_uma_experto.pdf": ["UNIVERSIDAD DE MÁLAGA", "Título Propio", "",
   "Certifica que D. Juan Pérez García ha superado el", "Experto Universitario en Gestión Pública Local y Organización Municipal",
   "con una carga lectiva de 15 créditos ECTS.", "Málaga, 30 de septiembre de 2023"],
 "05_academia_privada.pdf": ["FORMACIÓN TOTAL ACADEMIA, S.L.", "", "DIPLOMA",
   "Acredita que Juan Pérez García ha realizado el curso de Atención al cliente y calidad",
   "con un total de 50 horas.", "Madrid, 2022"],
 "06_diputacion_sin_horas.pdf": ["DIPUTACIÓN PROVINCIAL DE MÁLAGA", "", "CERTIFICA",
   "Que Juan Pérez García ha asistido a la jornada \"Liderazgo y motivación de equipos en la Administración Local\"",
   "celebrada el día 5 de mayo de 2024, a las 10 horas, en el salón de actos."],
 "07_master_oficial.pdf": ["UNIVERSIDAD DE GRANADA", "", "Certifica que Juan Pérez García ha superado los estudios de",
   "Máster Universitario en Derecho Administrativo", "con 60 créditos ECTS.", "Título oficial."],
 "08_ayto_cocina.pdf": ["AYUNTAMIENTO DE TORREMOLINOS", "", "CERTIFICA que Juan Pérez García ha realizado el",
   "Taller de cocina mediterránea", "de 12 horas de duración."],
 "09_cgt_comunicacion.pdf": ["Confederación General del Trabajo (CGT)", "", "CERTIFICADO",
   "Juan Pérez García ha realizado el curso de Comunicación eficaz y habilidades sociales", "Duración: 20 horas."],
 "11_fecha_trampa.pdf": ["Federación Española de Municipios y Provincias (FEMP)", "",
   "Certifica que Juan Pérez García ha asistido al seminario",
   "«Gestión del tiempo y organización del trabajo»", "celebrado el 3 de marzo de 2024 a las 9.30 h, con una duración de 5 horas."],
 "12_ects_creditos.pdf": ["Universidad Internacional de Andalucía", "", "Certifica que Juan Pérez García ha completado el curso de verano",
   "Inteligencia artificial en la administración", "con 2 créditos."],
}

def pagina(c, lineas, y0=26):
    y = y0 * cm
    for l in lineas:
        c.setFont("Helvetica-Bold" if l.isupper() else "Helvetica", 13)
        c.drawCentredString(10.5 * cm, y, l)
        y -= 1.0 * cm
    c.showPage()

for nombre, lineas in CERTS.items():
    c = canvas.Canvas(os.path.join(OUT, nombre), pagesize=A4)
    pagina(c, lineas)
    c.save()

# PDF múltiple: 3 certificados, el segundo con reverso de contenidos
c = canvas.Canvas(os.path.join(OUT, "13_varios_certificados.pdf"), pagesize=A4)
pagina(c, ["AYUNTAMIENTO DE MARBELLA", "CERTIFICA que Juan Pérez García ha realizado el curso",
           "\"Trabajo en equipo y coordinación\"", "con una duración de 15 horas."])
pagina(c, ["INSTITUTO NACIONAL DE ADMINISTRACIÓN PÚBLICA (INAP)", "DIPLOMA",
           "Juan Pérez García ha superado el curso \"Protección de datos en las entidades locales\"",
           "con una duración total de 25 horas."])
pagina(c, ["CONTENIDOS", "Módulo 1. RGPD (10 horas)", "Módulo 2. LOPDGDD (10 horas)", "Módulo 3. Casos prácticos (5 horas)"])
pagina(c, ["UGT Servicios Públicos - IFES", "CERTIFICADO", "Juan Pérez García ha realizado el curso",
           "\"Primeros auxilios y uso del desfibrilador\"", "Duración: 10 horas"])
c.save()

# Certificado escaneado (imagen)
from PIL import Image, ImageDraw, ImageFont
img = Image.new("RGB", (1654, 2339), "white")
d = ImageDraw.Draw(img)
try:
    f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 44)
except Exception:
    f = ImageFont.load_default()
y = 300
for l in ["AYUNTAMIENTO DE BENALMADENA", "", "CERTIFICA", "Que Juan Perez Garcia ha realizado el curso",
          "\"Atencion a la ciudadania y lenguaje claro\"", "con una duracion de 25 horas."]:
    d.text((150, y), l, fill="black", font=f); y += 90
img.save(os.path.join(OUT, "10_escaneado.jpg"), quality=85)
print("ok", len(os.listdir(OUT)))

EXTRA = {
 "30_ingles.pdf": ["JUNTA DE ANDALUCÍA", "Instituto Andaluz de Administración Pública", "CERTIFICA que Ana Alemán Francés ha superado el curso",
   "\"Inglés para la atención al público. Nivel B1\"", "con una duración de 60 horas."],
 "31_gobierno_abierto.pdf": ["FEMP", "Red de Entidades Locales por la Transparencia y Participación Ciudadana", "CERTIFICADO",
   "Ana Alemán Francés ha realizado el curso", "\"Transparencia, acceso a la información pública y datos abiertos\"", "Duración: 25 horas"],
 "32_orientacion.pdf": ["SERVICIO ANDALUZ DE EMPLEO", "CERTIFICA que Ana Alemán Francés ha realizado el curso",
   "\"Técnicas de orientación laboral e inserción\"", "con una duración de 30 horas."],
 "33_creacion_empresas.pdf": ["DIPUTACIÓN PROVINCIAL DE MÁLAGA", "CERTIFICA que Ana Alemán Francés ha realizado el curso",
   "\"Asesoramiento para la creación de empresas\"", "con una duración de 20 horas."],
}
for nombre, lineas in EXTRA.items():
    c = canvas.Canvas(os.path.join(OUT, nombre), pagesize=A4); pagina(c, lineas); c.save()
