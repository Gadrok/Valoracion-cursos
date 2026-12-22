# -*- coding: utf-8 -*-
"""Propuesta de baremo sacada de las bases y su paso a baremo, siempre verificada.

La lectura por reglas y la respuesta de una IA externa producen el mismo formato («propuesta»).
Antes de convertirla en baremo se comprueba contra el texto de las bases:

* cada cita está, palabra por palabra, en el documento (si está en otra página se corrige la página
  y se avisa);
* cada cifra (puntos, máximos, horas de un crédito...) aparece en su propia cita o en la del
  apartado que la contiene. Una cifra que no está en las bases se rechaza: la app no inventa reglas.

Si hay un solo error, la propuesta entera se rechaza y no se toca el baremo.

Formato (JSON, cifras como texto con punto o coma decimal):

    {"formato": "baremator-propuesta-1",
     "proceso": "...",
     "total": {"puntos": "35", "cita": CITA},
     "fecha_referencia": {"texto": "Fin del plazo de presentación de solicitudes", "cita": CITA},
     "equivalencias": [{"de": "ects", "horas": "25", "cita": CITA}],
     "apartados": [{"nombre": "...", "tipo": "formacion|experiencia|titulacion|procesos|otros",
                    "tope": "12", "cita": CITA,
                    "reglas": [{"nombre": "...", "forma": "unidad|elemento|tramos|tabla",
                                "unidad": "hora|dia|mes|anio|elemento", "valor": "0.018",
                                "seleccion": "todos|mejor", "max_elementos": "2", "tope": "...",
                                "minimo": "...", "bloque": "...",
                                "citas_cifras": {"minimo": CITA},
                                "tabla": [{"nombre": "...", "valor": "2", "cita": CITA}],
                                "tramos": [{"desde": "...", "hasta": "...", "valor": "...", "cita": CITA}],
                                "cita": CITA}],
                    "apartados": [...]}],
     "pendientes": ["Lo que las bases no aclaran"]}

    CITA = {"texto": "texto literal de las bases", "base": "6.2", "pagina": 7}
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from decimal import Decimal

from ..baremo import criterios as crit
from ..baremo import modelo as m
from ..baremo import plantillas
from . import verificar as v

FORMATO = "baremator-propuesta-1"

# Cifras de cada objeto que se comprueban contra las citas
_CIFRAS_REGLA = ("valor", "max_elementos", "tope", "minimo", "bloque", "fraccion_superior", "n_mejores")


class PropuestaRechazada(Exception):
    def __init__(self, errores):
        self.errores = list(errores)
        super().__init__("; ".join(self.errores))


@dataclass
class Informe:
    """Resultado de la verificación: errores (rechazan), avisos (se muestran) y pendientes."""
    errores: list = field(default_factory=list)
    avisos: list = field(default_factory=list)
    pendientes: list = field(default_factory=list)
    citas_comprobadas: int = 0
    cifras_comprobadas: int = 0


def leer_json(texto: str) -> dict:
    """Saca el objeto JSON de la respuesta (admite que venga entre ```json ... ``` o con texto alrededor)."""
    t = (texto or "").strip()
    mt = re.search(r"```(?:json)?\s*(\{.*\})\s*```", t, re.S)
    if mt:
        t = mt.group(1)
    else:
        i, j = t.find("{"), t.rfind("}")
        if i < 0 or j <= i:
            raise PropuestaRechazada(["La respuesta no contiene un objeto JSON."])
        t = t[i:j + 1]
    try:
        d = json.loads(t, parse_float=Decimal)
    except json.JSONDecodeError as e:
        raise PropuestaRechazada([f"El JSON no es válido (línea {e.lineno}, columna {e.colno}): {e.msg}."]) from None
    if not isinstance(d, dict):
        raise PropuestaRechazada(["La respuesta no tiene la estructura esperada."])
    return d


def _cifra(x, donde, inf, nombre):
    if x is None or x == "":
        return None
    try:
        val = m.dec(x)
    except m.ErrorBaremo:
        inf.errores.append(f"{donde}: «{x}» no es una cifra ({nombre}).")
        return None
    if val is not None and val < 0:
        inf.errores.append(f"{donde}: {nombre} negativo ({x}).")
    return val


class _Verificador:
    def __init__(self, doc, inf: Informe):
        self.doc, self.inf = doc, inf

    def cita(self, d, donde, obligatoria=True) -> m.Cita:
        c = m.Cita.from_dict(d if isinstance(d, dict) else {})
        if not c.texto.strip():
            if obligatoria:
                self.inf.errores.append(f"{donde}: falta la cita literal de las bases.")
            return c
        self.inf.citas_comprobadas += 1
        pags = v.paginas_con(self.doc, c.texto)
        corta = c.texto if len(c.texto) <= 90 else c.texto[:87] + "..."
        if not pags:
            self.inf.errores.append(f"{donde}: la cita «{corta}» no está en las bases.")
        elif c.pagina not in pags:
            antes = f"la página {c.pagina}" if c.pagina else "ninguna página"
            self.inf.avisos.append(f"{donde}: la cita indicaba {antes} y está en la {pags[0]}; se ha corregido.")
            c.pagina = pags[0]
        if c.base and not v.base_en_documento(self.doc, c.base):
            self.inf.avisos.append(f"{donde}: el número de base «{c.base}» no aparece en el documento; compruébalo.")
        return c

    def cifra(self, valor, citas, donde, nombre):
        """La cifra debe estar en alguna de las citas (la propia o la del apartado que la contiene)."""
        if valor is None:
            return
        self.inf.cifras_comprobadas += 1
        if not any(c.texto and v.cifra_en(c.texto, valor) for c in citas):
            self.inf.errores.append(f"{donde}: la cifra {_es(valor)} ({nombre}) no aparece en su cita de las bases.")


def _es(x) -> str:
    """Cifra en formato español sin ceros de más (0,018; 17,5; 12)."""
    t = format(m.dec(x).normalize(), "f")
    return t.replace(".", ",")


def _entero(x, donde, inf, nombre):
    val = _cifra(x, donde, inf, nombre)
    if val is None:
        return None
    if val != val.to_integral():
        inf.errores.append(f"{donde}: {nombre} debe ser un número entero ({x}).")
        return None
    return int(val)


def _regla(d, donde, vf: _Verificador, citas_padre, inf) -> m.Regla:
    if not isinstance(d, dict):
        inf.errores.append(f"{donde}: no tiene la estructura esperada.")
        return m.Regla()
    nombre = str(d.get("nombre") or "").strip() or "Regla sin nombre"
    donde = f"{donde} «{nombre}»"
    forma = d.get("forma") or m.POR_UNIDAD
    if forma not in m.FORMAS:
        inf.errores.append(f"{donde}: forma de puntuar desconocida ({forma}).")
        forma = m.POR_UNIDAD
    unidad = d.get("unidad") or ("elemento" if forma in (m.POR_ELEMENTO, m.POR_TABLA) else "hora")
    if unidad not in m.UNIDADES:
        inf.errores.append(f"{donde}: unidad desconocida ({unidad}).")
        unidad = "hora"
    seleccion = d.get("seleccion") or m.TODOS
    if seleccion not in (m.TODOS, m.MEJOR, m.N_MEJORES):
        inf.errores.append(f"{donde}: selección desconocida ({seleccion}).")
        seleccion = m.TODOS
    cita = vf.cita(d.get("cita"), donde)
    citas = [cita] + citas_padre
    r = m.Regla(nombre=nombre, forma=forma, unidad=unidad, seleccion=seleccion, cita=cita)
    r.valor = _cifra(d.get("valor"), donde, inf, "valor")
    for k in ("tope", "minimo", "bloque", "fraccion_superior"):
        setattr(r, k, _cifra(d.get(k), donde, inf, k))
    r.max_elementos = _entero(d.get("max_elementos"), donde, inf, "máximo de elementos")
    r.n_mejores = _entero(d.get("n_mejores"), donde, inf, "número de mejores")
    propias = d.get("citas_cifras") if isinstance(d.get("citas_cifras"), dict) else {}
    for k in _CIFRAS_REGLA:
        extra = [vf.cita(propias[k], f"{donde}, cita de «{k}»")] if k in propias else []
        vf.cifra(getattr(r, k), extra + citas, donde, k.replace("_", " "))
    if forma in (m.POR_UNIDAD, m.POR_ELEMENTO) and r.valor is None:
        inf.errores.append(f"{donde}: falta el valor en puntos.")
    for i, x in enumerate(d.get("tabla") or [], 1):
        if not isinstance(x, dict):
            inf.errores.append(f"{donde}, fila {i} de la tabla: no tiene la estructura esperada.")
            continue
        dn = f"{donde}, «{x.get('nombre') or f'fila {i}'}»"
        c = vf.cita(x.get("cita"), dn, obligatoria=False)
        val = _cifra(x.get("valor"), dn, inf, "valor")
        if val is None:
            inf.errores.append(f"{dn}: falta el valor en puntos.")
            continue
        vf.cifra(val, [c] + citas, dn, "valor")
        clave = re.sub(r"[^a-z0-9]+", "_", v.normalizar(x.get("nombre") or f"fila {i}"))[:40].strip("_")
        r.tabla.append(m.ValorTabla(clave=clave or f"fila_{i}", nombre=str(x.get("nombre") or f"Fila {i}"),
                                    valor=val, cita=c if c.texto else cita))
    for i, x in enumerate(d.get("tramos") or [], 1):
        if not isinstance(x, dict):
            inf.errores.append(f"{donde}, tramo {i}: no tiene la estructura esperada.")
            continue
        dn = f"{donde}, tramo {i}"
        c = vf.cita(x.get("cita"), dn, obligatoria=False)
        t = m.Tramo(desde=_cifra(x.get("desde"), dn, inf, "desde"), hasta=_cifra(x.get("hasta"), dn, inf, "hasta"),
                    valor=_cifra(x.get("valor"), dn, inf, "valor") or Decimal(0), cita=c if c.texto else cita)
        for k in ("desde", "hasta", "valor"):
            vf.cifra(getattr(t, k), [c] + citas, dn, k)
        r.tramos.append(t)
    if forma == m.POR_TABLA and not r.tabla:
        inf.errores.append(f"{donde}: la forma es por tabla pero no tiene filas.")
    if forma == m.POR_TRAMOS and not r.tramos:
        inf.errores.append(f"{donde}: la forma es por tramos pero no tiene tramos.")
    return r


def _apartado(d, donde, vf: _Verificador, citas_padre, inf) -> m.Apartado:
    if not isinstance(d, dict):
        inf.errores.append(f"{donde}: no tiene la estructura esperada.")
        return m.Apartado()
    nombre = str(d.get("nombre") or "").strip() or "Apartado sin nombre"
    donde = f"Apartado «{nombre}»"
    tipo = d.get("tipo") or "otros"
    if tipo not in m.TIPOS_MERITO:
        inf.errores.append(f"{donde}: tipo de mérito desconocido ({tipo}).")
        tipo = "otros"
    cita = vf.cita(d.get("cita"), donde)
    citas = [cita] + citas_padre
    a = m.Apartado(nombre=nombre, tipo=tipo, cita=cita, tope=_cifra(d.get("tope"), donde, inf, "máximo"))
    vf.cifra(a.tope, citas, donde, "máximo")
    a.reglas = [_regla(x, f"{donde}, regla", vf, citas, inf) for x in d.get("reglas") or []]
    a.apartados = [_apartado(x, f"{donde}, subapartado", vf, citas, inf) for x in d.get("apartados") or []]
    if not a.reglas and not a.apartados:
        inf.avisos.append(f"{donde}: no tiene ninguna forma de puntuar; complétalo a mano.")
    return a


def _enlazar_formacion(b: m.Baremo):
    """El primer apartado de formación y su primera regla por horas reciben los identificadores que usa
    el lector de cursos. El mínimo de horas pasa a la condición que marca NO VALORABLE con su motivo."""
    for ap in b.apartados:
        for a in ap.recorrer():
            if a.tipo != "formacion":
                continue
            if not any(x.id == "formacion" for x in b.apartados):
                a.id = "formacion"
            for r in a.reglas:
                if r.forma == m.POR_UNIDAD and r.unidad == "hora":
                    r.id = plantillas.ID_REGLA_FORMACION
                    r.condiciones = {"horas_minimas": format(r.minimo or Decimal(0), "f"), "claves_plaza": "",
                                     "claves_excluir": ""}
                    r.minimo = None
                    return


def construir(prop: dict, doc, origen: str) -> tuple:
    """Verifica la propuesta contra el documento y devuelve (baremo, informe).
    Lanza PropuestaRechazada si hay algún error."""
    inf = Informe()
    if not isinstance(prop, dict):
        raise PropuestaRechazada(["La propuesta no tiene la estructura esperada."])
    fmt = prop.get("formato")
    if fmt not in (None, FORMATO):
        inf.errores.append(f"Formato de propuesta desconocido ({fmt}); se esperaba {FORMATO}.")
    if doc is None or not doc.paginas:
        raise PropuestaRechazada(["Antes hay que cargar la resolución con las bases del proceso."])
    vf = _Verificador(doc, inf)
    b = m.Baremo(nombre=str(prop.get("proceso") or "").strip() or "Baremo de las bases",
                 proceso=str(prop.get("proceso") or "").strip(), origen=origen,
                 materias=plantillas.materias_iniciales())
    citas_raiz = []
    tot = prop.get("total")
    if isinstance(tot, dict):
        b.cita = vf.cita(tot.get("cita"), "Total del concurso")
        b.total = _cifra(tot.get("puntos"), "Total del concurso", inf, "máximo")
        vf.cifra(b.total, [b.cita], "Total del concurso", "máximo")
        citas_raiz = [b.cita]
    elif tot not in (None, ""):
        inf.errores.append("Total del concurso: no tiene la estructura esperada.")
    pct = prop.get("tope_porcentaje")
    if isinstance(pct, dict):
        c = vf.cita(pct.get("cita"), "Tope en porcentaje")
        b.tope_porcentaje = _cifra(pct.get("porcentaje"), "Tope en porcentaje", inf, "porcentaje")
        b.tope_porcentaje_de = _cifra(pct.get("de"), "Tope en porcentaje", inf, "cifra de referencia")
        vf.cifra(b.tope_porcentaje, [c], "Tope en porcentaje", "porcentaje")
        vf.cifra(b.tope_porcentaje_de, [c], "Tope en porcentaje", "cifra de referencia")
        if b.tope_porcentaje is not None and b.tope_porcentaje_de is None:
            inf.pendientes.append("Tope en porcentaje: falta la cifra sobre la que se aplica.")
    fr = prop.get("fecha_referencia")
    if isinstance(fr, dict):
        b.fecha_referencia = str(fr.get("texto") or "").strip()
        b.fecha_referencia_cita = vf.cita(fr.get("cita"), "Fecha de referencia de los méritos")
    for i, e in enumerate(prop.get("equivalencias") or [], 1):
        if not isinstance(e, dict):
            inf.errores.append(f"Equivalencia {i}: no tiene la estructura esperada.")
            continue
        de = re.sub(r"[^a-z0-9]+", "_", v.normalizar(str(e.get("de") or ""))).strip("_")
        dn = f"Equivalencia «{e.get('de') or i}»"
        c = vf.cita(e.get("cita"), dn)
        horas = _cifra(e.get("horas"), dn, inf, "horas")
        if not de or horas is None:
            inf.errores.append(f"{dn}: faltan la unidad o las horas.")
            continue
        vf.cifra(horas, [c], dn, "horas")
        b.equivalencias[de] = {"unidad": "hora", "factor": horas}
    b.apartados = [_apartado(x, f"Apartado {i}", vf, citas_raiz, inf)
                   for i, x in enumerate(prop.get("apartados") or [], 1)]
    if not b.apartados:
        inf.errores.append("No trae ningún apartado del baremo.")
    for p in prop.get("pendientes") or []:
        if str(p).strip():
            inf.pendientes.append(str(p).strip())
    if inf.errores:
        raise PropuestaRechazada(inf.errores)
    _enlazar_formacion(b)
    crit.completar(b)
    return b, inf
