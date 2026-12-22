# -*- coding: utf-8 -*-
"""Prueba de aceptación F: configurar el baremo desde la resolución con las bases.

Usa unas bases ficticias (pruebas/bases/bases_ficticias.pdf, generadas con generar_bases_ficticias.py).
1) Documento: texto por página y huella.
2) Lectura por reglas: apartados, máximos, valores, equivalencias y fecha de referencia con su cita,
   sin cifras inventadas.
3) Respuesta de una IA: se acepta si cada cita y cada cifra están en las bases; se rechaza entera si no.
4) Lector de cursos con las materias y equivalencias del baremo.
5) Cambio de un baremo confirmado: quién cambia y cuánto.
6) Interfaz: paso previo obligatorio, pantalla del baremo, confirmación, proyecto con las bases y
   exportación marcada como borrador sin confirmar.
"""
import copy
import json
import os
import sys
import tempfile
from decimal import Decimal

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from valoracion import motor, valorar  # noqa: E402
from valoracion.baremo import calculo, comprobaciones, criterios as crit, impacto, modelo as bm, plantillas  # noqa: E402
from valoracion.bases import documento, ia, lectura, propuesta, verificar  # noqa: E402

PDF = os.path.join(AQUI, "bases", "bases_ficticias.pdf")
fallos = 0


def ok(cond, txt):
    global fallos
    print(("  ok   " if cond else "  FALLO ") + txt)
    if not cond:
        fallos += 1


print("1) Documento de bases")
doc = documento.cargar(PDF)
ok(doc.n_paginas == 3, f"3 páginas leídas ({doc.n_paginas})")
ok(len(doc.huella) == 64, "huella sha256 del archivo")
ok("FASE DE CONCURSO" in doc.texto(2), "texto de la página 2")
ok(documento.DocumentoBases.from_dict(doc.to_dict()) == doc, "se guarda y se recupera igual")
try:
    documento.cargar(os.path.join(AQUI, "no_existe.pdf"))
    ok(False, "un archivo inexistente da error")
except documento.ErrorBases:
    ok(True, "un archivo inexistente da error claro")

print("2) Comparación de citas y cifras")
ok(verificar.cifra_en("máximo de 17,50 puntos", "17.5"), "17,50 es 17,5")
ok(verificar.cifra_en("dos puntos", 2), "«dos» es 2")
ok(verificar.cifra_en("1.095 días", 1095), "1.095 con punto de millares es 1095")
ok(not verificar.cifra_en("0,018 puntos", "0.18"), "0,018 no es 0,18")
ok(verificar.normalizar("Biblio-\nteconomía") == "biblioteconomia", "une palabras partidas al final de línea")
ok(verificar.paginas_con(doc, "1 ECTS=25 HORAS") == [2], "la cita se encuentra aunque cambien espacios y mayúsculas")

print("3) Lectura de las bases por reglas")
b, inf = lectura.proponer(doc)
ok(b.total == Decimal(30) and b.cita.base == "6.2" and b.cita.pagina == 2, "total 30, base 6.2, página 2")
ok(b.fecha_referencia.startswith("Fecha de finalización del plazo") and b.fecha_referencia_cita.base == "3.2"
   and b.fecha_referencia_cita.pagina == 1, f"fecha de referencia con su cita ({b.fecha_referencia})")
ok(b.equivalencias.get("ects", {}).get("factor") == Decimal(25), "1 ECTS = 25 horas")
tipos = [(a.tipo, a.tope) for a in b.apartados]
ok(tipos == [("formacion", Decimal(10)), ("experiencia", Decimal(15)), ("titulacion", Decimal(3)),
             ("otros", Decimal(2))], f"cuatro apartados con su máximo {tipos}")
form = b.apartado("formacion")
r = form.reglas[0]
ok(r.id == plantillas.ID_REGLA_FORMACION and r.valor == Decimal("0.02") and r.unidad == "hora",
   "formación: 0,02 por hora en la regla que lee los cursos")
ok(r.condiciones.get("horas_minimas") == "10", "mínimo de 10 horas por curso (marca NO VALORABLE con su motivo)")
exp = b.apartado("experiencia")
ok([(x.unidad, x.valor) for x in exp.reglas] == [("mes", Decimal("0.10")), ("mes", Decimal("0.05"))],
   "experiencia: 0,10 y 0,05 por mes")
tit = b.apartado("titulacion").reglas[0]
ok(tit.forma == bm.POR_TABLA and tit.seleccion == bm.MEJOR
   and [(v.nombre, v.valor) for v in tit.tabla] == [("Doctorado", 3), ("Máster universitario", 2),
                                                    ("Grado universitario", 1)],
   "titulación: tabla con solo la de más puntos")
otros = b.apartado("otros").reglas[0]
ok(otros.forma == bm.POR_ELEMENTO and otros.valor == Decimal("0.5"), "otros méritos: 0,5 por publicación")
todas = [(x.nombre, x.cita) for a in b.recorrer() for x in [a] + a.reglas]
ok(all(c.texto and verificar.paginas_con(doc, c.texto) == [c.pagina] for _, c in todas),
   "cada apartado y regla tiene su cita literal en la página indicada")
ok(not inf.pendientes and not inf.avisos, f"sin pendientes ni avisos ({inf.pendientes + inf.avisos})")
ok(not b.confirmado and b.origen == "Lectura de las bases por reglas", "queda sin confirmar")
ok({c.clave for c in crit.pendientes(b)} >= {"redondeo", "jornada_parcial", "solapes"},
   "pide los criterios no previstos (redondeo y los de experiencia)")

print("4) La app no inventa cifras")
prop = lectura.leer(doc)
mal = copy.deepcopy(prop)
mal["apartados"][0]["reglas"][0]["valor"] = "0.03"
try:
    propuesta.construir(mal, doc, "x")
    ok(False, "una cifra que no está en las bases se rechaza")
except propuesta.PropuestaRechazada as e:
    ok(any("0,03" in x for x in e.errores), f"una cifra que no está en las bases se rechaza: {e.errores[0]}")
mal = copy.deepcopy(prop)
mal["apartados"][1]["cita"]["texto"] = "Este apartado se valorará con un máximo de 15 puntos por año completo"
try:
    propuesta.construir(mal, doc, "x")
    ok(False, "una cita que no está en las bases se rechaza")
except propuesta.PropuestaRechazada as e:
    ok(any("no está en las bases" in x for x in e.errores), "una cita que no está en las bases se rechaza")

print("5) Respuesta de una IA externa")
ok("Responde solo con el JSON" in ia.instrucciones() and "baremator-propuesta-1" in ia.instrucciones(),
   "las instrucciones piden el formato y prohíben inventar")
resp = {
    "formato": "baremator-propuesta-1", "proceso": "Técnico de Archivo (ficticio)",
    "total": {"puntos": "30", "cita": {"texto": "FASE DE CONCURSO (Máximo: 30 puntos)", "base": "6.2", "pagina": 2}},
    "equivalencias": [{"de": "ECTS", "horas": 25, "cita": {"texto": "1 ECTS = 25 horas", "base": "6.2", "pagina": 2}}],
    "apartados": [
        {"nombre": "Formación", "tipo": "formacion", "tope": "10",
         "cita": {"texto": "FORMACIÓN. Este apartado se valorará con un máximo de 10 puntos.", "base": "6.2", "pagina": 2},
         "reglas": [{"nombre": "Cursos", "forma": "unidad", "unidad": "hora", "valor": "0,02", "minimo": "10",
                     "cita": {"texto": "La formación se valorará a razón de 0,02 puntos la hora", "base": "6.2",
                              "pagina": 2},
                     "citas_cifras": {"minimo": {"texto": "Solo se valorarán los cursos de al menos 10 horas de "
                                                          "duración", "base": "6.2", "pagina": 2}}}]},
        {"nombre": "Titulación", "tipo": "titulacion", "tope": "3",
         "cita": {"texto": "TITULACIÓN. Este apartado se valorará con un máximo de 3 puntos.", "base": "6.2", "pagina": 2},
         "reglas": [{"nombre": "Titulación", "forma": "tabla", "seleccion": "mejor",
                     "cita": {"texto": "Solo se valorará una titulación, la de máxima puntuación.", "base": "6.2",
                              "pagina": 3},
                     "tabla": [{"nombre": "Doctorado", "valor": "3", "cita": {"texto": "Doctorado.......... 3 puntos",
                                                                             "pagina": 3}}]}]}],
    "pendientes": ["Las bases no regulan la jornada parcial."]}
texto = "Aquí tienes el baremo:\n```json\n" + json.dumps(resp, ensure_ascii=False) + "\n```"
b_ia, inf_ia = ia.importar(texto, doc)
ok(b_ia.total == 30 and b_ia.apartado("formacion").reglas[0].valor == Decimal("0.02"),
   "respuesta correcta aceptada (aunque venga entre ```json)")
ok(b_ia.apartado("formacion").reglas[0].condiciones.get("horas_minimas") == "10",
   "el mínimo de horas se comprueba en su propia cita")
ok(any("está en la 3" in a for a in inf_ia.avisos) and b_ia.apartado("titulacion").cita.pagina == 3,
   "una página equivocada se corrige y se avisa")
ok(inf_ia.pendientes == ["Las bases no regulan la jornada parcial."], "conserva lo que la IA deja pendiente")
for desc, cambiar in [
        ("cifra inventada (12 puntos de formación)", lambda d: d["apartados"][0].__setitem__("tope", "12")),
        ("cita inventada", lambda d: d["total"]["cita"].__setitem__("texto", "FASE DE CONCURSO (Máximo: 30 puntos "
                                                                            "sin contar la entrevista)")),
        ("tipo de mérito desconocido", lambda d: d["apartados"][0].__setitem__("tipo", "entrevista")),
        ("falta la cita", lambda d: d["apartados"][1].pop("cita")),
        ("conversión de unidades no escrita", lambda d: d["apartados"][0]["reglas"][0].__setitem__("minimo", "600"))]:
    d = copy.deepcopy(resp)
    cambiar(d)
    try:
        ia.importar(json.dumps(d, ensure_ascii=False), doc)
        ok(False, f"se rechaza: {desc}")
    except propuesta.PropuestaRechazada as e:
        ok(True, f"se rechaza: {desc} ({e.errores[0]})")
for desc, txt in [("texto sin JSON", "No puedo ayudarte con eso."), ("JSON roto", '{"apartados": [}')]:
    try:
        ia.importar(txt, doc)
        ok(False, f"se rechaza: {desc}")
    except propuesta.PropuestaRechazada:
        ok(True, f"se rechaza: {desc}")
try:
    ia.importar(texto, None)
    ok(False, "sin bases cargadas no se importa")
except propuesta.PropuestaRechazada:
    ok(True, "sin bases cargadas no se importa")

print("6) Lector de cursos con lo del baremo")
cfg = motor.Config()
base_cfg = valorar.config_analisis(cfg, plantillas.solo_formacion())
textos = [("Certificado de asistencia al curso Excel avanzado con una duración de 20 horas, impartido por el "
           "Ayuntamiento de Ejemplo", "a.pdf"),
          ("La Universidad certifica que ha superado el curso de Gestión documental con 4 créditos ECTS", "b.pdf"),
          ("Diploma del curso de Archivística y gestión de expedientes, 30 horas, Diputación Provincial", "c.pdf")]
iguales = all(motor.analizar_texto(t, f, cfg).to_dict() | {"id": ""} == motor.analizar_texto(t, f, base_cfg).to_dict()
              | {"id": ""} for t, f in textos)
ok(iguales, "con las materias iniciales el resultado es idéntico al de siempre")
b2 = plantillas.solo_formacion()
b2.materias.append({"clave": "archivo", "nombre": "Archivística", "fuertes": ["archivistica"], "debiles": [],
                    "solo_titulo_debiles": False})
b2.equivalencias["ects"]["factor"] = Decimal(30)
c2 = valorar.config_analisis(cfg, b2)
cur = motor.analizar_texto(textos[2][0], "c.pdf", c2)
ok("Archivística" in cur.materias, "una materia añadida en el baremo se reconoce")
cur = motor.analizar_texto(textos[1][0], "b.pdf", c2)
ok(cur.horas_computables == 120 and any("ECTS x 30" in m for m in cur.motivos),
   f"1 ECTS = 30 horas según el baremo ({cur.horas_computables} h)")
b3 = plantillas.solo_formacion()
huella_antes = b3.huella()
r3 = valorar.regla_formacion(b3)
r3.condiciones["claves_plaza"] = "archivo"
ok(b3.huella() == huella_antes, "las palabras clave de la plaza no cambian la huella (no puntúan)")
r3.condiciones["horas_minimas"] = "20"
ok(b3.huella() != huella_antes, "el mínimo de horas sí la cambia (puntúa)")

print("7) Cambiar un baremo confirmado")
asp = motor.Aspirante(nombre="Aspirante Ficticio Uno")
c = motor.Curso(denominacion="Curso ficticio", horas=20.0, horas_computables=20.0, decision=motor.VALORABLE)
asp.cursos = [c]
asp2 = motor.Aspirante(nombre="Aspirante Ficticio Dos")
antes = plantillas.solo_formacion(Decimal("0.02"))
crit.decidir(antes, "redondeo", "total", "Solo el total.", "22/12/2026")
antes.confirmar("22/12/2026")
despues = bm.Baremo.from_dict(antes.to_dict())
valorar.regla_formacion(despues).valor = Decimal("0.03")
cambios = impacto.impacto(antes, despues, [asp, asp2])
ok(len(cambios) == 1 and cambios[0].antes == Decimal("0.4") and cambios[0].despues == Decimal("0.6"),
   "lista a quien cambia: 0,40 pasa a 0,60 (el aspirante sin cursos no aparece)")
ok(impacto.impacto(antes, bm.Baremo.from_dict(antes.to_dict()), [asp]) == [], "sin cambios no lista a nadie")

print("8) Interfaz")
from PySide6.QtWidgets import QApplication  # noqa: E402
app = QApplication.instance() or QApplication([])
from valoracion import gui, gui_baremo  # noqa: E402
mensajes = []
gui.informar = lambda *a, **k: mensajes.append(("informar", a[1] if len(a) > 1 else ""))
gui.avisar = lambda *a, **k: mensajes.append(("avisar", a[1] if len(a) > 1 else ""))
gui.preguntar = lambda *a, **k: True
gui.EXIGIR_BASES = True
w = gui.Ventana(diagnostico=True)
ok(w.paso_bases.isVisibleTo(w) and not w.baremo.confirmado, "proyecto nuevo: pide las bases y el baremo está sin confirmar")
ok("sin confirmar" in w.b_estado_baremo.text(), f"la ventana lo muestra ({w.b_estado_baremo.text()})")
w.nuevo_aspirante()
ok(not w.aspirantes and mensajes and "bases" in mensajes[-1][1], "sin bases no se pueden añadir aspirantes")
d = gui_baremo.DialogoBaremo(w.baremo, w._bases, w.aspirantes, parent=w)
ok(not d.b_leer.isEnabled() and not d.b_pegar.isEnabled(), "sin bases no se puede leer ni importar")
ok(d.cargar_bases(PDF) and d.b.total == 30 and len(d.b.apartados) == 4, "al cargar las bases se leen solas")
ok(d.arbol.topLevelItem(0).childCount() == 4, "el árbol muestra los cuatro apartados")
ok(not d.aceptar(confirmar=True, preguntar=False) and d.pestanas.currentIndex() == 1,
   "no se confirma con criterios pendientes (se abre su pestaña)")
for c in crit.pendientes(d.b):
    crit.decidir(d.b, c.clave, c.opciones[0]["clave"], "Criterio de prueba.", "22/12/2026")
d.b.fecha_fin_plazo = "09/03/2026"
# Edición desde la pantalla: valor de la regla de formación
it = d._buscar_item(valorar.regla_formacion(d.b))
d.arbol.setCurrentItem(it)
d.g_valor.setText("0,025")
d._cambio_regla()
ok(valorar.regla_formacion(d.b).valor == Decimal("0.025") and "0,025" in it.text(1), "se edita una cifra en la pantalla")
d.g_valor.setText("0,02")
d._cambio_regla()
ruta_baremo = d.guardar_archivo(os.path.join(tempfile.mkdtemp(), "ficticio"))
ok(ruta_baremo.endswith(".baremo") and os.path.exists(ruta_baremo), "se guarda como archivo .baremo")
ok(not d.importar_ia("{}"), "una respuesta vacía se rechaza")
ok(d.b.total == 30, "y el baremo no se toca")
ok(d.aceptar(confirmar=True, preguntar=False), "se confirma con los criterios fijados")
w.aplicar_baremo(d.b, d.bases)
ok(w.baremo.confirmado and "confirmado" in w.b_estado_baremo.text(), "la ventana muestra el baremo confirmado")
ok(not w.paso_bases.isVisibleTo(w), "el paso previo desaparece")
ok(abs(w.s_valor.value() - 0.02) < 1e-9 and w.s_min.value() == 10 and w.s_tope.value() == 10,
   "los parámetros de formación salen del baremo")
ok(not w.s_valor.isEnabled(), "y no se cambian desde la ventana (se cambian en el baremo)")
w.nuevo_aspirante()
ok(len(w.aspirantes) == 1, "con las bases ya se pueden añadir aspirantes")
w.actual.nombre = "Aspirante Ficticio"
w.actual.cursos = [motor.Curso(denominacion="Curso ficticio", horas=20.0, horas_computables=20.0,
                               decision=motor.VALORABLE, propuesta=motor.VALORABLE)]
ok(abs(w._totales(w.actual.cursos)["final"] - 0.4) < 1e-9, "20 horas a 0,02 = 0,40")
ok(w._cfg_excel() is w.cfg, "con el baremo confirmado el Excel no lleva marca de borrador")
tmp = tempfile.mkdtemp()
w.ruta_proyecto = os.path.join(tmp, "proceso ficticio.vcursos")
w._escribir_json(w.ruta_proyecto, w._datos_proyecto())
datos = json.load(open(w.ruta_proyecto, encoding="utf-8"))
ok(datos["version"] == 2 and datos["bases"]["huella"] == doc.huella and len(datos["bases"]["paginas"]) == 3,
   "el proyecto guarda las bases (huella y texto de cada página)")
w2 = gui.Ventana(diagnostico=True)
w2._abrir_proyecto_ruta(w.ruta_proyecto)
ok(w2._bases is not None and w2._bases.huella == doc.huella and w2.baremo.confirmado,
   "al reabrir siguen las bases y el baremo confirmado")
ok(not w2.paso_bases.isVisibleTo(w2), "y no vuelve a pedir las bases")
# Cambio del baremo confirmado con aspirantes valorados
d2 = gui_baremo.DialogoBaremo(w2.baremo, w2._bases, w2.aspirantes, parent=w2)
valorar.regla_formacion(d2.b).valor = Decimal("0.03")
ok(d2.aceptar(confirmar=False, preguntar=False) and len(d2.cambios) == 1
   and d2.cambios[0].despues == Decimal("0.6"), "antes de cambiarlo muestra a quién afecta y cuánto")
w2.aplicar_baremo(d2.b, d2.bases)
ok(not w2.baremo.confirmado and "sin confirmar" in w2.b_estado_baremo.text(), "el baremo cambiado queda sin confirmar")
ok(abs(w2._totales(w2.aspirantes[0].cursos)["final"] - 0.6) < 1e-9, "y la puntuación de la ventana cambia a 0,60")
cfg_x = w2._cfg_excel()
ok(cfg_x is not w2.cfg and cfg_x.convocatoria.startswith("BORRADOR (baremo sin confirmar)"),
   "sin confirmar, el Excel sale marcado como borrador")
# Partir de un baremo guardado: queda sin confirmar y con los criterios por fijar
d3 = gui_baremo.DialogoBaremo(w2.baremo, w2._bases, w2.aspirantes, parent=w2)
ok(d3.partir_de("archivo", ruta_baremo) and not d3.b.confirmado and crit.pendientes(d3.b),
   "un baremo guardado se reutiliza sin confirmar y con los criterios por fijar")
ok(d3.partir_de("biblioteca") and d3.b.total == 35, "también se puede partir de las bases de Biblioteca")
# Un proyecto convertido desde la 2.1.0 no pide las bases
w3 = gui.Ventana(diagnostico=True)
import shutil  # noqa: E402
v1 = shutil.copy(os.path.join(AQUI, "compatibilidad", "proyecto_2.1.0_normal.vcursos"), tempfile.mkdtemp())
w3._abrir_proyecto_ruta(v1)
ok(not w3.paso_bases.isVisibleTo(w3) and w3.baremo.confirmado, "un proyecto de la 2.1.0 no pide las bases")
for x in (w, w2, w3, d, d2, d3):
    x.close()

print("9) Titulación dentro de Formación, «Mover a» y fin del plazo de solicitudes")
P1 = ("6.2.- FASE CONCURSO (Máximo: 35 puntos)\nFORMACIÓN. Este apartado se valorará con un\nmáximo de 14 puntos. PUNTUACIÓN\n"
      "- La formación se valorará a razón de 0.028 Puntos\nla hora hasta un máximo de 14 puntos.\nmaterias:\n• Idiomas\n"
      "• Seguridad y salud\n- Otra Titulación distinta relacionada con la plaza\nconvocada. Este apartado se valorará con un "
      "máximo\nde 1 punto.\nEstar en posesión de titulación distinta a la exigida en la\nconvocatoria.\n1 punto\n")
P2 = ("DENOMINACIÓN DE LA EXPERIENCIA. Este apartado\nse valorará con un máximo de 17,5 puntos. PUNTUACIÓN\n"
      "Por cada día trabajado en la Administración Local\n0,016 Punto\nPROCESO SELECTIVO SUPERADO de la plaza a la que\n"
      "se opta. Este apartado se valorará con un máximo de\n3,5 puntos.\n1,75 Puntos\npor proceso\nselectivo.\n")
doc_t = documento.DocumentoBases(archivo="ficticias.pdf", huella="0" * 64, paginas=[P1, P2])
bt, it_ = lectura.proponer(doc_t)
ok([a.tope for a in bt.apartados] == [14, Decimal("17.5"), Decimal("3.5")], "tres apartados de primer nivel que suman 35")
ot = bt.apartados[0].apartados[0]
ok(ot.nombre.startswith("Otra Titulación") and ot.tope == 1 and ot.reglas[0].valor == 1,
   f"«Otra Titulación» queda dentro de Formación, 1 punto ({ot.nombre})")
ok(any("va dentro de" in x for x in it_.pendientes), "y se avisa para que el tribunal lo compruebe")
avs = comprobaciones.comprobar(bt)
ok(not any(a.clave in ("suma_topes", "tope_inalcanzable") for a in avs), "sin avisos falsos de sumas")
doc_n = documento.DocumentoBases(archivo="f.pdf", paginas=[P1.replace("35 puntos", "36 puntos"), P2])
bn, in_ = lectura.proponer(doc_n)
ok(len(bn.apartados) == 4 and any("no lo confirman" in x for x in in_.pendientes),
   "si las cuentas no lo confirman, no se mueve y se avisa")
res = calculo.calcular(bt, [calculo.Elemento(id="c", regla="formacion", cantidad=Decimal(1000), unidad="hora"),
                            calculo.Elemento(id="t", regla=ot.reglas[0].id, cantidad=Decimal(1), unidad="elemento")])
ok(res.total == 14, "cursos y titulación juntos no pasan de 14")
res = calculo.calcular(bt, [calculo.Elemento(id="c", regla="formacion", cantidad=Decimal(100), unidad="hora"),
                            calculo.Elemento(id="t", regla=ot.reglas[0].id, cantidad=Decimal(1), unidad="elemento"),
                            calculo.Elemento(id="t2", regla=ot.reglas[0].id, cantidad=Decimal(1), unidad="elemento")])
ok(float(res.total) == 3.8, "100 h (2,8) y dos titulaciones (máximo 1) dan 3,8")

d4 = gui_baremo.DialogoBaremo(bt, doc_t, [])
ot = d4.b.apartados[0].apartados[0]
d4.arbol.setCurrentItem(d4._buscar_item(ot))
ok(d4.mover(None) and d4.b.apartados[1] is ot and not d4.b.apartados[0].apartados, "se saca al primer nivel")
ok(d4.mover(d4.b.apartados[0]) and d4.b.apartados[0].apartados == [ot] and len(d4.b.apartados) == 3,
   "y se vuelve a integrar en Formación")
d4.arbol.setCurrentItem(d4._buscar_item(d4.b.apartados[0]))
ok(not d4.mover(ot) and not d4.mover(d4.b.apartados[0]), "un apartado no se puede meter dentro de sí mismo")
r_t = ot.reglas[0]
d4.arbol.setCurrentItem(d4._buscar_item(r_t))
ok(d4.mover(d4.b.apartados[1]) and r_t in d4.b.apartados[1].reglas and not ot.reglas, "una regla cambia de apartado")
d4.mover(ot)

for c in list(crit.pendientes(d4.b)):
    crit.decidir(d4.b, c.clave, "fin_plazo" if c.clave == "contrato_en_vigor" else c.opciones[0]["clave"], "", "22/12/2026")
d4._pintar_todo()
ok(not d4.aceptar(confirmar=True, preguntar=False), "con «fin del plazo» no se confirma sin la fecha")
d4.c_plazo.setText("31/02/2026"); d4._cambio_plazo(d4.c_plazo)
ok(d4.b.fecha_fin_plazo == "" and crit.falta_fecha_plazo(d4.b), "una fecha que no existe no se acepta")
d4.c_plazo.setText("9/3/2026"); d4._cambio_plazo(d4.c_plazo)
ok(d4.b.fecha_fin_plazo == "09/03/2026" and d4.r_plazo.text() == "09/03/2026", "la fecha se escribe a mano")
ok(d4.aceptar(confirmar=True, preguntar=False), "y ya se confirma")
vuelta = bm.Baremo.from_dict(json.loads(json.dumps(d4.b.to_dict())))
ok(vuelta.fecha_fin_plazo == "09/03/2026" and vuelta.confirmado, "se guarda con el baremo")
ok(vuelta.copia().fecha_fin_plazo == "", "al reutilizar el baremo en otro proceso se pide de nuevo")
ok("fecha_fin_plazo" not in plantillas.solo_formacion().to_dict(), "los baremos ya confirmados conservan su huella")
viejo = crit.nuevo("contrato_en_vigor")
viejo.opciones = viejo.opciones[1:]
b_v = bm.Baremo(criterios=[viejo])
crit.decidir(b_v, "contrato_en_vigor", "fin_plazo", "", "22/12/2026")
ok(viejo.decision == "fin_plazo", "un baremo guardado con la 2.9.2 también ofrece la opción nueva")
d4.close()

print()
print("RESULTADO:", "TODO CORRECTO" if not fallos else f"{fallos} FALLO(S)")
sys.exit(1 if fallos else 0)
