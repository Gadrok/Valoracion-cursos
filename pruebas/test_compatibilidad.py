"""Prueba de aceptación A: un proyecto de la 2.1.0 da idéntico resultado en la 3.0.

Los proyectos de pruebas/compatibilidad se generaron con el código de la 2.1.0 (datos ficticios,
con decisiones manuales, horas editadas, un curso manual y observaciones) junto con los resultados
que daba esa versión. Aquí se abren con la 3.0 y se exige que todo coincida exactamente.
"""
import glob, json, os, random, shutil, sys, tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="vc_compat_")
if sys.platform == "win32":
    os.environ["APPDATA"] = os.environ["HOME"]
AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
from valoracion import motor, proyecto, valorar
from valoracion.baremo import modelo as bm, plantillas

fallos = []


def ok(cond, txt):
    print(("OK   " if cond else "FALLO") + " " + txt)
    if not cond:
        fallos.append(txt)


COMPAT = os.path.join(AQUI, "compatibilidad")
tmp = tempfile.mkdtemp(prefix="vc_proyectos_")
for ref in sorted(glob.glob(os.path.join(COMPAT, "*.vcursos"))):
    nombre = os.path.basename(ref)
    ruta = shutil.copy2(ref, os.path.join(tmp, nombre))
    original = open(ruta, "rb").read()
    esperado = json.load(open(ref.replace(".vcursos", ".esperado.json"), encoding="utf-8"))
    d, copia = proyecto.leer(ruta)
    ok(copia and os.path.exists(copia) and open(copia, "rb").read() == original,
       f"{nombre}: antes de convertir se guarda una copia intacta ({os.path.basename(copia)})")
    ok(open(ruta, "rb").read() == original, f"{nombre}: el original no se modifica al abrirlo")
    d2, copia2 = proyecto.leer(ruta)
    ok(copia2 == copia and len(glob.glob(os.path.join(tmp, "*copia 2.1.0*"))) == len(glob.glob(os.path.join(tmp, "*copia*"))),
       f"{nombre}: abrirlo otra vez no duplica la copia")
    ok(d["version"] == 2 and "baremo" in d and d["convertido_desde"]["formato"] == 1, f"{nombre}: convertido al formato 2")
    b = bm.Baremo.from_dict(d["baremo"])
    ok(b.confirmado and b.redondeo.modo == "compatible_2_1_0", f"{nombre}: baremo «Formación» confirmado y con el redondeo de la 2.1.0")
    cfg = motor.Config(**{k: v for k, v in d["config"].items() if hasattr(motor.Config(), k)})
    iguales = True
    for a_d, e in zip(d["aspirantes"], esperado["aspirantes"]):
        a = motor.Aspirante.from_dict(a_d)
        t = valorar.totales_formacion(a.cursos, b)
        p = valorar.puntos_cursos(a.cursos, b)
        cursos = [{"id": c.id, "decision": c.decision, "propuesta": c.propuesta, "horas_computables": c.horas_computables,
                   "puntos": p[c.id], "observaciones": c.observaciones} for c in a.cursos]
        if t != e["totales"] or cursos != e["cursos"]:
            iguales = False
            print("   ", a.nombre, t, e["totales"])
    ok(iguales, f"{nombre}: mismos cursos, decisiones, horas, puntos, observaciones y totales que en la 2.1.0")

# Mismo cálculo que la 2.1.0 en miles de casos con cifras que redondean distinto en coma flotante
random.seed(7)
distintos = 0
for _ in range(20000):
    cfg = motor.Config(valor_hora=random.choice([0.01, 0.025, 0.015, 0.0125, 0.005, 0.018, 0.028]),
                       tope=random.choice([0, 0, 1.5, 3.0, 12.0]))
    cursos = [motor.Curso(horas_computables=round(random.choice([random.randint(1, 600), random.randint(1, 60000) / 100]), 2),
                          decision=random.choice(motor.ESTADOS)) for _ in range(random.randint(0, 12))]
    b = plantillas.desde_config_2_1_0({"valor_hora": cfg.valor_hora, "tope": cfg.tope})
    p = valorar.puntos_cursos(cursos, b)
    if valorar.totales_formacion(cursos, b) != motor.totales(cursos, cfg) or \
            any(p[c.id] != motor.puntos_curso(c, cfg) for c in cursos):
        distintos += 1
ok(distintos == 0, f"20.000 casos aleatorios: los totales y puntos coinciden con la 2.1.0 ({distintos} distintos)")

# Formato posterior: se avisa y no se toca
post = os.path.join(tmp, "futuro.vcursos")
with open(post, "w", encoding="utf-8") as f:
    json.dump({"version": 3, "app": "9.0.0", "aspirantes": []}, f)
antes = open(post, "rb").read()
try:
    proyecto.leer(post)
    ok(False, "un proyecto de una versión posterior se rechaza")
except proyecto.ProyectoPosterior as e:
    ok("posterior" in str(e) and open(post, "rb").read() == antes and not glob.glob(os.path.join(tmp, "futuro (copia*")),
       "un proyecto de una versión posterior se avisa y no se modifica ni se copia")

# Interfaz: abrir, ver los mismos totales, guardar en formato 2 y volver a abrir
from PySide6.QtWidgets import QApplication
from valoracion import gui
gui.preguntar = lambda *a, **k: True
mensajes = []
gui.informar = lambda *a, **k: mensajes.append(a[1:])
gui.avisar = lambda *a, **k: mensajes.append(a[1:])
app = QApplication.instance() or QApplication([])
ref = os.path.join(COMPAT, "proyecto_2.1.0_normal.vcursos")
esperado = json.load(open(ref.replace(".vcursos", ".esperado.json"), encoding="utf-8"))
ruta = shutil.copy2(ref, os.path.join(tempfile.mkdtemp(), "proceso.vcursos"))
w = gui.Ventana(diagnostico=True)
w._abrir_proyecto_ruta(ruta)
ok(any("2.1.0" in m[0] for m in mensajes) and os.path.exists(ruta.replace(".vcursos", " (copia 2.1.0).vcursos")),
   "la ventana avisa de la conversión y de la copia del original")
ok([w._totales(a.cursos) for a in w.aspirantes] == [e["totales"] for e in esperado["aspirantes"]],
   "la ventana muestra los mismos totales que la 2.1.0")
w._diagnostico = False
w._autoguardar()
d = json.load(open(ruta, encoding="utf-8"))
ok(d["version"] == 2 and d["baremo"]["redondeo"]["modo"] == "compatible_2_1_0" and d["convertido_desde"]["formato"] == 1,
   "al guardar, el proyecto pasa al formato 2 con su baremo")
ok(all(isinstance(a.get("cursos"), list) for a in d["aspirantes"]) and "valor_hora" in d["config"],
   "el formato 2 conserva «config» y los cursos (la 2.1.0 aún podría abrirlo)")
w2 = gui.Ventana(diagnostico=True)
w2._abrir_proyecto_ruta(ruta)
ok([w2._totales(a.cursos) for a in w2.aspirantes] == [e["totales"] for e in esperado["aspirantes"]]
   and w2.baremo.confirmado, "al volver a abrirlo da lo mismo y el baremo sigue confirmado")
mensajes.clear()
w2._abrir_proyecto_ruta(post)
ok(any("posterior" in (m[1] if len(m) > 1 else "") for m in mensajes) and w2.ruta_proyecto == ruta,
   "la ventana no abre un proyecto posterior y conserva el que estaba abierto")
w3 = gui.Ventana(diagnostico=True)
ok(w3.baremo.redondeo.modo == "media_arriba" and w3.baremo.apartado("formacion") is not None,
   "un proyecto nuevo usa un baremo de formación con decimales exactos")

print("\nRESULTADO:", "TODO CORRECTO" if not fallos else f"{len(fallos)} FALLO(S)")
sys.exit(1 if fallos else 0)
