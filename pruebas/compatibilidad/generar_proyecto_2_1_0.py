"""Genera con la versión 2.1.0 un proyecto .vcursos de referencia (datos ficticios) y sus resultados.

Se ejecutó una sola vez con el código de la 2.1.0 (commit da66c3d), antes de empezar la 3.0. Los dos
archivos que produce son la referencia de la prueba de compatibilidad A: la 3.0 debe abrir el proyecto
y obtener exactamente los mismos cursos, decisiones, horas y puntos.
Uso: python pruebas/compatibilidad/generar_proyecto_2_1_0.py
"""
import glob, json, os, sys
from dataclasses import asdict
AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(AQUI))
sys.path.insert(0, RAIZ)
from valoracion import motor, __version__

DATOS = os.path.join(RAIZ, "pruebas", "datos")
CONFIGS = {"normal": motor.Config(convocatoria="Proceso ficticio de prueba", valor_hora=0.025, tope=1.5),
           "sin_tope": motor.Config(convocatoria="Proceso ficticio de prueba", valor_hora=0.01, tope=0.0, horas_minimas=10)}
archivos = sorted(f for f in glob.glob(os.path.join(DATOS, "*")) if os.path.splitext(f)[1].lower() in (".pdf", ".jpg")
                  and not os.path.basename(f).startswith("40_"))
grupos = [archivos[0:7], archivos[7:14], archivos[14:]]
nombres = ["Juan Pérez García", "Ana Alemán Francés", "Persona Ficticia Tercera"]


def construir(cfg):
    aspirantes = []
    for nombre, grupo in zip(nombres, grupos):
        a = motor.Aspirante(nombre=nombre, dni="12345678Z")
        for f in grupo:
            for c in motor.analizar_archivo(f, cfg, nombre):
                c.ruta = os.path.relpath(c.ruta, RAIZ).replace(os.sep, "/")
                a.cursos.append(c)
        motor.marcar_duplicados(a.cursos)
        aspirantes.append(a)
    # Decisiones del tribunal y correcciones manuales, como haría el usuario en la 2.1.0
    a0, a1, a2 = aspirantes
    a0.cursos[0].decision, a0.cursos[0].decision_manual = motor.NO_VALORABLE, True
    a0.cursos[0].observaciones = "No relacionado con la plaza (acuerdo del tribunal)"
    for c in a0.cursos:
        if c.decision == motor.DUDOSO:
            c.decision, c.decision_manual = motor.VALORABLE, True
            c.observaciones = "Dudoso resuelto a favor"
            break
    c = a1.cursos[1]
    c.horas, c.editado = 37.5, True
    c.recalcular_horas()
    n = motor.reanalizar(c, cfg, a1.nombre)
    a1.cursos[1] = n
    n.decision, n.decision_manual = motor.VALORABLE, True
    a1.cursos.append(motor.Curso(archivo="(manual)", denominacion="Curso manual ficticio", entidad="Diputación ficticia",
                                 horas=12.25, horas_computables=12.25, propuesta=motor.VALORABLE, decision=motor.VALORABLE,
                                 manual=True, decision_manual=True, observaciones="Añadido a mano"))
    for c in a2.cursos:
        if c.decision == motor.VALORABLE:
            c.decision, c.decision_manual = motor.DUDOSO, True
            break
    return aspirantes


for clave, cfg in CONFIGS.items():
    aspirantes = construir(cfg)
    datos = {"version": 1, "app": __version__, "config": asdict(cfg), "aspirantes": [a.to_dict() for a in aspirantes]}
    with open(os.path.join(AQUI, f"proyecto_2.1.0_{clave}.vcursos"), "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)
    esperado = {"app": __version__, "aspirantes": [
        {"nombre": a.nombre, "totales": motor.totales(a.cursos, cfg),
         "cursos": [{"id": c.id, "decision": c.decision, "propuesta": c.propuesta, "horas_computables": c.horas_computables,
                     "puntos": motor.puntos_curso(c, cfg), "observaciones": c.observaciones} for c in a.cursos]}
        for a in aspirantes]}
    with open(os.path.join(AQUI, f"proyecto_2.1.0_{clave}.esperado.json"), "w", encoding="utf-8") as f:
        json.dump(esperado, f, ensure_ascii=False, indent=1)
    print(clave, [(a["nombre"], a["totales"]) for a in esperado["aspirantes"]])
