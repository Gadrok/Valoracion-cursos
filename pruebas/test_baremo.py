"""Motor de baremo: pruebas de aceptación B y C (parte de cálculo) y formas de puntuar.

Todos los méritos son ficticios. Los baremos de Biblioteca e Inserción reproducen las cifras de las
bases públicas del Ayuntamiento (comprobadas en cada PDF).
"""
import os, sys, tempfile
from decimal import Decimal as D
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from valoracion.baremo import calculo, comprobaciones, criterios, modelo as m, plantillas
from valoracion.baremo.calculo import Elemento as E
from valoracion.estados import DUDOSO, NO_VALORABLE

fallos = []


def ok(cond, txt):
    print(("OK   " if cond else "FALLO") + " " + txt)
    if not cond:
        fallos.append(txt)


def r4(x):
    return calculo.redondear(x, m.Redondeo(decimales=4))


def pts(res, tipo):
    return calculo.redondear(res.apartado(tipo).final, res.baremo.redondeo)


# ----------------------------------------------------------------------------
print("B. Baremo de Auxiliar de Biblioteca")
bib = plantillas.biblioteca()
asp1 = [E("c1", "formacion", cantidad=D(300)), E("c2", "formacion", cantidad=D(200)),
        E("t1", "titulacion", clave="biblioteconomia", descripcion="Grado en Documentación"),
        E("t2", "titulacion", clave="otro_grado", descripcion="Grado en Historia"),
        E("e1", "exp_local", cantidad=D(1000)), E("e2", "exp_otra_admin", cantidad=D(500)),
        E("e3", "exp_privada", cantidad=D(300)), E("p1", "procesos")]
res = calculo.calcular(bib, asp1)
ok(pts(res, "formacion") == D("9.0000"), f"500 horas x 0,018 = 9,00 ({pts(res, 'formacion')})")
ok(pts(res, "titulacion") == D("2.0000"), f"Documentación y Historia: solo el mayor = 2,00 ({pts(res, 'titulacion')})")
lineas_t = list(res.apartado("titulacion").lineas())
ok([ln.cuenta for ln in lineas_t] == [True, False] and "mayor puntuación" in lineas_t[1].explicacion,
   "el Grado en Historia figura como no sumado por la regla de la mayor puntuación")
ok(pts(res, "experiencia") == D("13.1300"), f"9,60 + 2,60 + 0,93 = 13,13 ({pts(res, 'experiencia')})")
ok(pts(res, "procesos") == D("1.7500"), f"1 proceso x 1,75 = 1,75 ({pts(res, 'procesos')})")
ok(res.total_redondeado() == D("25.8800"), f"total 25,88 ({res.total_redondeado()})")

asp2 = [E("c1", "formacion", cantidad=D(700)), E("t1", "titulacion", clave="biblioteconomia"),
        E("t2", "titulacion", clave="otro_grado"), E("e1", "exp_local", cantidad=D(2000)),
        E("p1", "procesos"), E("p2", "procesos"), E("p3", "procesos")]
res = calculo.calcular(bib, asp2)
brutos = [r4(res.apartado(t).bruto) for t in ("formacion", "titulacion", "experiencia", "procesos")]
finales = [pts(res, t) for t in ("formacion", "titulacion", "experiencia", "procesos")]
ok(brutos == [D("12.6000"), D("2.0000"), D("19.2000"), D("5.2500")], f"segundo aspirante, brutos 12,60, 2,00, 19,20 y 5,25 ({brutos})")
ok(finales == [D("12.0000"), D("2.0000"), D("17.5000"), D("3.5000")], f"con topes 12, 2, 17,5 y 3,5 ({finales})")
ok(res.total_redondeado() == D("35.0000"), f"total 35 ({res.total_redondeado()})")
ok(all(res.apartado(t).tope_aplicado for t in ("formacion", "experiencia", "procesos")), "se marca el tope aplicado")

# Solo puntúa lo VALORABLE
res = calculo.calcular(bib, [E("c1", "formacion", cantidad=D(100)), E("c2", "formacion", DUDOSO, cantidad=D(50)),
                             E("c3", "formacion", NO_VALORABLE, cantidad=D(50))])
ok(pts(res, "formacion") == D("1.8000"), "los méritos DUDOSO y NO VALORABLE no suman")

# ----------------------------------------------------------------------------
print("\nC. Baremo de Técnico de acompañamiento a la inserción")
ins = plantillas.insercion()
res = calculo.calcular(ins, [E("c1", "formacion", cantidad=D(5), unidad="cfc")])
ln = next(res.apartado("formacion").lineas())
ok(ln.computable == 50 and pts(res, "formacion") == D("1.4000"),
   f"5 créditos sanitarios son 50 horas y 1,40 puntos ({calculo.es(ln.computable)} h, {pts(res, 'formacion')})")
res = calculo.calcular(ins, [E("e1", "experiencia", cantidad=D(1500)), E("e2", "experiencia", cantidad=D(500))])
lineas = list(res.apartado("experiencia").lineas())
ok(sum(x.computable for x in lineas) == 905, "2.000 días con 1.095 excluidos dejan 905")
ok(pts(res, "experiencia") == D("4.1630"), f"905 x 0,0046 = 4,163 ({pts(res, 'experiencia')})")
ok(lineas[0].computable == 405 and lineas[1].computable == 500, "la exclusión se descuenta de los primeros periodos")
res = calculo.calcular(ins, [E("t1", "titulacion", clave="master"), E("t2", "titulacion", clave="licenciatura_grado")])
ok(r4(res.apartado("titulacion").bruto) == D("4.0000") and pts(res, "titulacion") == D("3.0000"),
   "Inserción, titulaciones: se suman (2 + 2) y se aplica el máximo de 3")
res = calculo.calcular(ins, [E("c1", "formacion", cantidad=D(10), unidad="horas_raras")])
ok(any("equivalencia" in a for a in next(res.apartado("formacion").lineas()).avisos),
   "una unidad sin equivalencia configurada se avisa y no puntúa")

print("\nComprobaciones al configurar")
mal = plantillas.biblioteca()
mal.apartado("formacion").tope = D(14)
mal.apartado("titulacion").tope = D(1)
avisos = comprobaciones.comprobar(mal)
ok(any(a.clave == "suma_topes" and "suman 36" in a.texto and "35" in a.texto for a in avisos),
   "un baremo de 35 con apartados de 14, 1, 17,5 y 3,5 avisa de que suman 36")
ok(mal.apartado("formacion").tope == D(14) and mal.total == D(35), "el aviso no corrige nada")
ok(not any(a.clave == "suma_topes" for a in comprobaciones.comprobar(plantillas.biblioteca())),
   "el baremo de Biblioteca (12 + 2 + 17,5 + 3,5 = 35) no da aviso de suma")
inal = plantillas.biblioteca()
inal.apartado("procesos").reglas[0].max_elementos = 1
ok(any(a.clave == "tope_inalcanzable" for a in comprobaciones.comprobar(inal)),
   "procesos con máximo 1 x 1,75 y tope 3,5: tope inalcanzable")
ok(any(a.clave == "criterio" for a in comprobaciones.comprobar(plantillas.biblioteca())),
   "faltan criterios por fijar en un baremo nuevo con experiencia")
ok(any(a.clave == "fecha_referencia" for a in comprobaciones.comprobar(plantillas.biblioteca())),
   "con experiencia y sin fecha de referencia, se avisa")
jp = criterios.nuevo("jornada_parcial")
ok(jp.aviso == criterios.AVISO_JURISPRUDENCIA and criterios.nuevo("excedencias").aviso == criterios.AVISO_JURISPRUDENCIA,
   "jornada parcial y excedencias llevan el aviso de jurisprudencia")
ok(not criterios.nuevo("solapes").aviso, "solapes no lleva ese aviso")

# ----------------------------------------------------------------------------
print("\nFormas de puntuar con un baremo ficticio")
c = m.Cita("texto ficticio", "1", 1)
fict = m.Baremo(nombre="Ficticio", total=D(16), tope_porcentaje=D(45), tope_porcentaje_de=D(10), cita=c, apartados=[
    m.Apartado(id="cursos", nombre="Cursos por tramos", tipo="formacion", tope=D(4), cita=c, reglas=[
        m.Regla(id="tramos", nombre="Cursos", forma=m.POR_TRAMOS, unidad="hora", cita=c,
                tramos=[m.Tramo(D(20), D(35), D("0.25")), m.Tramo(D(36), D(75), D("0.30")), m.Tramo(D(76), None, D("0.50"))],
                coeficientes=[m.Coeficiente("solo_asistencia", "solo asistencia", 1, 3)])]),
    m.Apartado(id="docencia", nombre="Docencia", tipo="otros", tope=D(4), cita=c, reglas=[
        m.Regla(id="bloques", nombre="Por cada 5 horas", forma=m.POR_UNIDAD, unidad="hora", valor=D("0.10"),
                bloque=D(5), acumular_restos=True, tope=D(1), cita=c),
        m.Regla(id="bloques_sin", nombre="Por cada 5 horas sin acumular", forma=m.POR_UNIDAD, unidad="hora",
                valor=D("0.10"), bloque=D(5), acumular_restos=False, cita=c)]),
    m.Apartado(id="antig", nombre="Antigüedad", tipo="experiencia", tope=D(4), cita=c, reglas=[
        m.Regla(id="anios", nombre="Año o fracción superior a seis meses", forma=m.POR_UNIDAD, unidad="anio",
                valor=D("0.20"), fraccion_superior=D("0.5"), cita=c)]),
    m.Apartado(id="otros", nombre="Otros", tipo="otros", tope=D(4), cita=c, reglas=[
        m.Regla(id="felic", nombre="Felicitación", forma=m.POR_ELEMENTO, unidad="elemento", valor=D("0.25"),
                max_elementos=4, cita=c),
        m.Regla(id="medalla", nombre="Medalla", forma=m.POR_TABLA, unidad="elemento", seleccion=m.N_MEJORES,
                n_mejores=2, cita=c, tabla=[m.ValorTabla("oro", "Oro", D(3)), m.ValorTabla("plata", "Plata", D(2)),
                                            m.ValorTabla("cruz", "Cruz", D(1))])])])
res = calculo.calcular(fict, [E("a", "tramos", cantidad=D(20), condiciones=("solo_asistencia",))])
ln = next(res.apartado("cursos").lineas())
ok(ln.puntos == calculo.Fraction(1, 12), "curso de 20 horas solo con asistencia: un tercio de 0,25 (exacto, 1/12)")
ok(pts(res, "cursos") == D("0.0833"), f"redondeado a 4 decimales solo al final: 0,0833 ({pts(res, 'cursos')})")
res = calculo.calcular(fict, [E("a", "tramos", cantidad=D("35.5"))])
ok(not next(res.apartado("cursos").lineas()).cuenta, "35,5 horas cae en el hueco entre tramos: no puntúa y se avisa")
ok(any(a.clave == "tramos_hueco" for a in comprobaciones.comprobar(fict)), "la comprobación avisa del hueco entre 35 y 36")
res = calculo.calcular(fict, [E("a", "bloques", cantidad=D(3), grupo="curso1"), E("b", "bloques", cantidad=D(4), grupo="curso2")])
ok(pts(res, "docencia") == D("0.1000"), f"docencia de 3 y 4 horas en cursos distintos, acumulando restos: 0,10 ({pts(res, 'docencia')})")
res = calculo.calcular(fict, [E("a", "bloques_sin", cantidad=D(3), grupo="c1"), E("b", "bloques_sin", cantidad=D(4), grupo="c2")])
ok(pts(res, "docencia") == D("0.0000"), "sin acumular restos, 3 y 4 horas no completan ningún bloque")
res = calculo.calcular(fict, [E("a", "bloques", cantidad=D(60))])
ok(pts(res, "docencia") == D("1.0000"), "60 horas darían 1,20 pero la regla tiene máximo 1,00")
res = calculo.calcular(fict, [E("a", "anios", cantidad=D(7) + D(6) / D(12))])
ok(pts(res, "antig") == D("1.4000"), f"7 años y 6 meses exactos: la fracción no supera seis meses, 1,40 ({pts(res, 'antig')})")
res = calculo.calcular(fict, [E("a", "anios", cantidad=D(7) + D(7) / D(12))])
ok(pts(res, "antig") == D("1.6000"), f"7 años y 7 meses: 8 x 0,20 = 1,60 ({pts(res, 'antig')})")
res = calculo.calcular(fict, [E(f"f{i}", "felic") for i in range(6)])
ok(pts(res, "otros") == D("1.0000"), "6 felicitaciones con máximo 4: 1,00")
res = calculo.calcular(fict, [E("x", "medalla", clave="cruz"), E("y", "medalla", clave="oro"), E("z", "medalla", clave="plata")])
ok(r4(res.apartado("otros").reglas[1].final) == D("5.0000") and pts(res, "otros") == D("4.0000"),
   "tabla con los 2 mejores: oro y plata, 5,00 (la cruz no suma); el apartado se queda en su tope de 4")
res = calculo.calcular(fict, [E("a", "tramos", cantidad=D(100)), E("b", "bloques", cantidad=D(50)),
                              E("c", "anios", cantidad=D(20)), E("f", "medalla", clave="oro")])
ok(fict.tope_global() == D("4.5") and res.total_redondeado() == D("4.5000"),
   f"tope global del 45 % de 10: el total se queda en 4,50 ({res.total_redondeado()})")
ok(res.tope_aplicado, "se marca el tope global aplicado")
ok(any(a.clave == "tope_porcentaje" for a in comprobaciones.comprobar(fict)), "se avisa de que el tope en porcentaje es menor que el total")

print("\nRedondeo")
r = m.Redondeo(decimales=2)
ok(calculo.redondear(D("0.125"), r) == D("0.13") and calculo.redondear(D("0.135"), r) == D("0.14"),
   "media arriba: 0,125 a 0,13 y 0,135 a 0,14")
b3 = m.Baremo(apartados=[m.Apartado(id=f"a{i}", tipo="otros", reglas=[
    m.Regla(id=f"r{i}", forma=m.POR_TABLA, unidad="elemento", tabla=[m.ValorTabla("x", "x", D("0.33335"))])])
    for i in range(3)])
els = [E(f"e{i}", f"r{i}", clave="x") for i in range(3)]
b3.redondeo = m.Redondeo(decimales=4, nivel="total")
t_total = calculo.calcular(b3, els).total_redondeado()
b3.redondeo = m.Redondeo(decimales=4, nivel="apartado")
t_ap = calculo.calcular(b3, els).total_redondeado()
ok(t_total == D("1.0001") and t_ap == D("1.0002"),
   f"solo al final 1,00005 da 1,0001; por apartados 0,3334 x 3 = 1,0002 ({t_total}, {t_ap})")

print("\nArchivo .baremo")
d = tempfile.mkdtemp()
ruta = m.guardar(plantillas.insercion(), os.path.join(d, "insercion"))
b = m.cargar(ruta)
ok(ruta.endswith(".baremo") and b.to_dict() == plantillas.insercion().to_dict() | {"id": b.id},
   "guardar y abrir un .baremo conserva todo (cifras, citas, criterios)")
ok(isinstance(b.apartado("experiencia").reglas[0].valor, D) and str(b.apartado("experiencia").reglas[0].valor) == "0.0046",
   "las cifras se conservan exactas (0.0046 como texto, no 0.00459999...)")
ok(b.apartado("formacion").reglas[0].cita.pagina == 9 and "0,028" in b.apartado("formacion").reglas[0].cita.texto,
   "cada regla lleva su cita literal, base y página")
otro = b.copia()
criterios.decidir(b, "solapes", "una_vez", "Cada día una vez", "21/12/2026")
otro2 = b.copia()
ok(otro.id != b.id and otro2.criterio("solapes").pendiente and otro2.estado == m.BORRADOR,
   "al duplicar un baremo para otro proceso los criterios vuelven a quedar pendientes")
b.confirmar("21/12/2026")
ok(b.confirmado, "baremo confirmado")
b.apartado("formacion").reglas[0].valor = D("0.03")
ok(not b.confirmado, "si se cambia una cifra después de confirmar, deja de estar confirmado")
try:
    m.Baremo.from_dict({"formato": 99})
    ok(False, "un .baremo de formato posterior se rechaza")
except m.ErrorBaremo:
    ok(True, "un .baremo de formato posterior se rechaza")
try:
    m.Baremo.from_dict({"apartados": [{"tipo": "formacion", "reglas": [{"forma": "unidad", "valor": "abc"}]}]})
    ok(False, "una cifra no válida se rechaza")
except m.ErrorBaremo:
    ok(True, "una cifra no válida se rechaza")
ok(calculo.es(D("1234.5")) == "1.234,5" and calculo.es(D("9.60"), 2) == "9,60", "cifras con coma decimal y punto de miles")

print("\nRESULTADO:", "TODO CORRECTO" if not fallos else f"{len(fallos)} FALLO(S)")
sys.exit(1 if fallos else 0)
