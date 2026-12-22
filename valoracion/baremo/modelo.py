# -*- coding: utf-8 -*-
"""Estructura del baremo y archivo .baremo.

Las cifras se guardan como texto ("0.018") para que no pierdan exactitud al pasar por JSON, y se
manejan como Decimal. Cada apartado, regla, tramo, valor de tabla y criterio puede llevar la cita
literal de las bases de la que sale (texto, número de base y página).
"""
from __future__ import annotations

import copy
import datetime as _dt
import hashlib
import json
import os
import uuid
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Optional

FORMATO_BAREMO = 1  # versión del formato del archivo .baremo
EXTENSION = ".baremo"

# Formas de puntuar
POR_UNIDAD = "unidad"      # cantidad x valor (horas, días, meses, años)
POR_ELEMENTO = "elemento"  # valor fijo por cada elemento (proceso superado, felicitación)
POR_TRAMOS = "tramos"      # valor según el tramo en que cae la cantidad de cada elemento
POR_TABLA = "tabla"        # valor según una clave (Doctor, Grado...)
FORMAS = (POR_UNIDAD, POR_ELEMENTO, POR_TRAMOS, POR_TABLA)

UNIDADES = ("hora", "dia", "mes", "anio", "elemento")
NOMBRE_UNIDAD = {"hora": "hora", "dia": "día", "mes": "mes", "anio": "año", "elemento": "elemento"}

# Selección de elementos dentro de una regla
TODOS, MEJOR, N_MEJORES = "todos", "mejor", "n_mejores"

# Tipos de mérito (qué analizador alimenta el apartado)
TIPOS_MERITO = ("formacion", "experiencia", "titulacion", "procesos", "otros")

BORRADOR, CONFIRMADO = "borrador", "confirmado"

# Condiciones que solo orientan la propuesta automática (no cambian puntos): se pueden ajustar con el
# baremo confirmado sin que deje de estarlo.
CONDICIONES_ORIENTATIVAS = ("claves_plaza", "claves_excluir")


class ErrorBaremo(Exception):
    """Archivo de baremo con estructura o cifras no válidas."""


def dec(v) -> Optional[Decimal]:
    """Texto o número a Decimal exacto. Admite coma decimal ("0,018"). None o "" dan None."""
    if v is None or v == "":
        return None
    if isinstance(v, Decimal):
        return v
    if isinstance(v, bool):
        raise ErrorBaremo(f"Cifra no válida: {v!r}")
    if isinstance(v, float):
        v = repr(v)  # 0.018 y no 0.0179999999999999993338661852249060757458209991455078125
    try:
        return Decimal(str(v).strip().replace(",", "."))
    except InvalidOperation:
        raise ErrorBaremo(f"Cifra no válida: {v!r}") from None


def leer_fecha(texto: str) -> Optional[_dt.date]:
    """Fecha escrita como dd/mm/aaaa, o None si no lo es (también si el día no existe)."""
    try:
        return _dt.datetime.strptime((texto or "").strip(), "%d/%m/%Y").date()
    except ValueError:
        return None


def _txt(v: Optional[Decimal]):
    return None if v is None else format(v, "f")


def _id() -> str:
    return uuid.uuid4().hex[:8]


# ----------------------------------------------------------------------------
@dataclass
class Cita:
    """Texto literal de las bases del que sale una cifra o un criterio."""
    texto: str = ""
    base: str = ""                 # número de base o apartado ("6.2", "V.A.3.1")
    pagina: Optional[int] = None

    def vacia(self) -> bool:
        return not (self.texto or self.base or self.pagina)

    def to_dict(self):
        return {"texto": self.texto, "base": self.base, "pagina": self.pagina}

    @classmethod
    def from_dict(cls, d):
        d = d or {}
        pag = d.get("pagina")
        return cls(texto=d.get("texto", "") or "", base=str(d.get("base", "") or ""),
                   pagina=int(pag) if pag not in (None, "") else None)

    def resumen(self) -> str:
        partes = []
        if self.base:
            partes.append(f"base {self.base}")
        if self.pagina:
            partes.append(f"pág. {self.pagina}")
        return ", ".join(partes)


@dataclass
class Tramo:
    """De «desde» a «hasta», ambos incluidos (None = sin límite)."""
    desde: Optional[Decimal] = None
    hasta: Optional[Decimal] = None
    valor: Decimal = Decimal(0)
    cita: Cita = field(default_factory=Cita)

    def contiene(self, x) -> bool:
        return (self.desde is None or x >= self.desde) and (self.hasta is None or x <= self.hasta)

    def to_dict(self):
        return {"desde": _txt(self.desde), "hasta": _txt(self.hasta), "valor": _txt(self.valor),
                "cita": self.cita.to_dict()}

    @classmethod
    def from_dict(cls, d):
        return cls(desde=dec(d.get("desde")), hasta=dec(d.get("hasta")), valor=dec(d.get("valor")) or Decimal(0),
                   cita=Cita.from_dict(d.get("cita")))


@dataclass
class ValorTabla:
    clave: str = ""                # identificador estable ("doctor", "grado_biblioteconomia")
    nombre: str = ""               # texto que se muestra
    valor: Decimal = Decimal(0)
    cita: Cita = field(default_factory=Cita)

    def to_dict(self):
        return {"clave": self.clave, "nombre": self.nombre, "valor": _txt(self.valor), "cita": self.cita.to_dict()}

    @classmethod
    def from_dict(cls, d):
        return cls(clave=d.get("clave", ""), nombre=d.get("nombre", ""), valor=dec(d.get("valor")) or Decimal(0),
                   cita=Cita.from_dict(d.get("cita")))


@dataclass
class Coeficiente:
    """Multiplica los puntos de un elemento cuando se da una condición (p. ej. 1/3 si solo consta asistencia)."""
    condicion: str = ""            # clave de la condición que marca el analizador o el tribunal ("solo_asistencia")
    nombre: str = ""
    numerador: int = 1
    denominador: int = 1
    cita: Cita = field(default_factory=Cita)

    def to_dict(self):
        return {"condicion": self.condicion, "nombre": self.nombre, "numerador": self.numerador,
                "denominador": self.denominador, "cita": self.cita.to_dict()}

    @classmethod
    def from_dict(cls, d):
        num, den = int(d.get("numerador", 1)), int(d.get("denominador", 1))
        if den == 0:
            raise ErrorBaremo("Un coeficiente no puede tener denominador 0")
        return cls(condicion=d.get("condicion", ""), nombre=d.get("nombre", ""), numerador=num, denominador=den,
                   cita=Cita.from_dict(d.get("cita")))


@dataclass
class Regla:
    nombre: str = ""
    forma: str = POR_UNIDAD
    unidad: str = "hora"                      # unidad en que se expresa la cantidad que puntúa
    valor: Optional[Decimal] = None           # puntos por unidad o por elemento
    tramos: list = field(default_factory=list)        # [Tramo]
    tabla: list = field(default_factory=list)         # [ValorTabla]
    seleccion: str = TODOS                    # todos | mejor | n_mejores
    n_mejores: Optional[int] = None
    max_elementos: Optional[int] = None       # «máximo 2 procesos»
    tope: Optional[Decimal] = None            # tope propio de la regla (además del del apartado)
    minimo: Optional[Decimal] = None          # cantidad mínima por elemento («cursos de al menos 20 horas»)
    bloque: Optional[Decimal] = None          # «0,10 por cada 5 horas»: tamaño del bloque completo
    acumular_restos: bool = False             # los restos de bloques de elementos distintos se suman
    fraccion_superior: Optional[Decimal] = None  # «año o fracción superior a seis meses»: 0.5 de la unidad
    excluir_inicial: Optional[Decimal] = None # cantidad inicial que no puntúa por ser requisito de acceso
    coeficientes: list = field(default_factory=list)  # [Coeficiente]
    condiciones: dict = field(default_factory=dict)   # condiciones de admisión (ámbito, categoría...)
    cita: Cita = field(default_factory=Cita)
    id: str = field(default_factory=_id)

    def to_dict(self):
        return {"id": self.id, "nombre": self.nombre, "forma": self.forma, "unidad": self.unidad,
                "valor": _txt(self.valor), "tramos": [t.to_dict() for t in self.tramos],
                "tabla": [v.to_dict() for v in self.tabla], "seleccion": self.seleccion, "n_mejores": self.n_mejores,
                "max_elementos": self.max_elementos, "tope": _txt(self.tope), "minimo": _txt(self.minimo),
                "bloque": _txt(self.bloque), "acumular_restos": self.acumular_restos,
                "fraccion_superior": _txt(self.fraccion_superior), "excluir_inicial": _txt(self.excluir_inicial),
                "coeficientes": [c.to_dict() for c in self.coeficientes], "condiciones": dict(self.condiciones),
                "cita": self.cita.to_dict()}

    @classmethod
    def from_dict(cls, d):
        forma = d.get("forma", POR_UNIDAD)
        if forma not in FORMAS:
            raise ErrorBaremo(f"Forma de puntuar desconocida: {forma!r}")
        unidad = d.get("unidad", "hora") or "hora"
        if unidad not in UNIDADES:
            raise ErrorBaremo(f"Unidad desconocida: {unidad!r}")
        seleccion = d.get("seleccion", TODOS) or TODOS
        if seleccion not in (TODOS, MEJOR, N_MEJORES):
            raise ErrorBaremo(f"Selección desconocida: {seleccion!r}")

        def entero(k):
            v = d.get(k)
            return int(v) if v not in (None, "") else None
        return cls(id=d.get("id") or _id(), nombre=d.get("nombre", ""), forma=forma, unidad=unidad,
                   valor=dec(d.get("valor")), tramos=[Tramo.from_dict(x) for x in d.get("tramos") or []],
                   tabla=[ValorTabla.from_dict(x) for x in d.get("tabla") or []], seleccion=seleccion,
                   n_mejores=entero("n_mejores"), max_elementos=entero("max_elementos"), tope=dec(d.get("tope")),
                   minimo=dec(d.get("minimo")), bloque=dec(d.get("bloque")),
                   acumular_restos=bool(d.get("acumular_restos", False)),
                   fraccion_superior=dec(d.get("fraccion_superior")), excluir_inicial=dec(d.get("excluir_inicial")),
                   coeficientes=[Coeficiente.from_dict(x) for x in d.get("coeficientes") or []],
                   condiciones=dict(d.get("condiciones") or {}), cita=Cita.from_dict(d.get("cita")))


@dataclass
class Apartado:
    nombre: str = ""
    tipo: str = "otros"                       # formacion | experiencia | titulacion | procesos | otros
    tope: Optional[Decimal] = None            # puntuación máxima del apartado
    reglas: list = field(default_factory=list)       # [Regla]
    apartados: list = field(default_factory=list)    # [Apartado] (un apartado puede contener otros)
    cita: Cita = field(default_factory=Cita)
    id: str = field(default_factory=_id)

    def to_dict(self):
        return {"id": self.id, "nombre": self.nombre, "tipo": self.tipo, "tope": _txt(self.tope),
                "reglas": [r.to_dict() for r in self.reglas], "apartados": [a.to_dict() for a in self.apartados],
                "cita": self.cita.to_dict()}

    @classmethod
    def from_dict(cls, d):
        tipo = d.get("tipo", "otros") or "otros"
        if tipo not in TIPOS_MERITO:
            raise ErrorBaremo(f"Tipo de mérito desconocido: {tipo!r}")
        return cls(id=d.get("id") or _id(), nombre=d.get("nombre", ""), tipo=tipo, tope=dec(d.get("tope")),
                   reglas=[Regla.from_dict(x) for x in d.get("reglas") or []],
                   apartados=[Apartado.from_dict(x) for x in d.get("apartados") or []],
                   cita=Cita.from_dict(d.get("cita")))

    def recorrer(self):
        """Este apartado y todos los que contiene."""
        yield self
        for a in self.apartados:
            yield from a.recorrer()


@dataclass
class Criterio:
    """Cuestión que las bases no regulan: el tribunal fija el criterio una vez por proceso."""
    clave: str = ""
    pregunta: str = ""
    opciones: list = field(default_factory=list)    # [{"clave":..., "nombre":...}]
    decision: Optional[str] = None                  # clave de la opción elegida (None = pendiente)
    texto: str = ""                                 # criterio tal como lo redacta el tribunal
    fecha: str = ""                                 # dd/mm/aaaa en que se fijó
    aviso: str = ""                                 # p. ej. «Cuestión con jurisprudencia...»
    cita: Cita = field(default_factory=Cita)        # si las bases dicen algo relacionado

    @property
    def pendiente(self) -> bool:
        return self.decision is None

    def nombre_decision(self) -> str:
        for o in self.opciones:
            if o.get("clave") == self.decision:
                return o.get("nombre", self.decision)
        return self.decision or ""

    def to_dict(self):
        return {"clave": self.clave, "pregunta": self.pregunta, "opciones": copy.deepcopy(self.opciones),
                "decision": self.decision, "texto": self.texto, "fecha": self.fecha, "aviso": self.aviso,
                "cita": self.cita.to_dict()}

    @classmethod
    def from_dict(cls, d):
        c = cls(clave=d.get("clave", ""), pregunta=d.get("pregunta", ""), opciones=list(d.get("opciones") or []),
                decision=d.get("decision"), texto=d.get("texto", ""), fecha=d.get("fecha", ""),
                aviso=d.get("aviso", ""), cita=Cita.from_dict(d.get("cita")))
        if c.decision is not None and c.opciones and c.decision not in {o.get("clave") for o in c.opciones}:
            raise ErrorBaremo(f"El criterio «{c.pregunta or c.clave}» tiene una opción que no existe: {c.decision!r}")
        return c


# En qué paso se redondea: solo el total (valor inicial), cada apartado (el total es la suma de los
# apartados ya redondeados) o cada mérito (todas las sumas se hacen con valores ya redondeados).
NIVELES_REDONDEO = ("total", "apartado", "elemento")


@dataclass
class Redondeo:
    decimales: int = 4
    nivel: str = "total"
    modo: str = "media_arriba"      # media_arriba (0,00005 sube) | compatible_2_1_0 (proyectos convertidos)

    def to_dict(self):
        return {"decimales": self.decimales, "nivel": self.nivel, "modo": self.modo}

    @classmethod
    def from_dict(cls, d):
        d = d or {}
        modo = d.get("modo", "media_arriba")
        if modo not in ("media_arriba", "compatible_2_1_0"):
            raise ErrorBaremo(f"Modo de redondeo desconocido: {modo!r}")
        nivel = d.get("nivel", "total")
        if nivel not in NIVELES_REDONDEO:
            raise ErrorBaremo(f"Nivel de redondeo desconocido: {nivel!r}")
        decimales = int(d.get("decimales", 4))
        if not 0 <= decimales <= 10:
            raise ErrorBaremo("El número de decimales debe estar entre 0 y 10")
        return cls(decimales=decimales, nivel=nivel, modo=modo)


@dataclass
class Baremo:
    nombre: str = ""
    proceso: str = ""                         # denominación del proceso selectivo
    total: Optional[Decimal] = None           # tope total del concurso
    tope_porcentaje: Optional[Decimal] = None # «máximo el 45 % de la oposición»
    tope_porcentaje_de: Optional[Decimal] = None  # cifra sobre la que se aplica el porcentaje
    apartados: list = field(default_factory=list)     # [Apartado]
    equivalencias: dict = field(default_factory=dict) # unidad de origen -> {"unidad": "hora", "factor": Decimal}
    materias: list = field(default_factory=list)      # [{"nombre":..., "fuertes": [...], "debiles": [...]}]
    entidades: list = field(default_factory=list)     # entidades admitidas para la formación
    fecha_referencia: str = ""                # dd/mm/aaaa
    fecha_referencia_cita: Cita = field(default_factory=Cita)
    fecha_fin_plazo: str = ""                 # dd/mm/aaaa: último día para presentar solicitudes (se escribe a mano)
    redondeo: Redondeo = field(default_factory=Redondeo)
    criterios: list = field(default_factory=list)     # [Criterio]
    estado: str = BORRADOR
    confirmacion: dict = field(default_factory=dict)  # {"fecha":..., "huella":..., "nota":...}
    origen: str = ""                          # cómo se creó (manual, bases, plantilla, conversión 2.1.0)
    cita: Cita = field(default_factory=Cita)
    id: str = field(default_factory=_id)

    # ---------------- serialización
    def to_dict(self):
        # La fecha solo se escribe si se ha indicado: así no cambia la huella de los baremos ya confirmados
        plazo = {"fecha_fin_plazo": self.fecha_fin_plazo} if self.fecha_fin_plazo else {}
        return {**plazo, "formato": FORMATO_BAREMO, "id": self.id, "nombre": self.nombre, "proceso": self.proceso,
                "total": _txt(self.total), "tope_porcentaje": _txt(self.tope_porcentaje),
                "tope_porcentaje_de": _txt(self.tope_porcentaje_de),
                "apartados": [a.to_dict() for a in self.apartados],
                "equivalencias": {k: {"unidad": v["unidad"], "factor": _txt(dec(v["factor"]))}
                                  for k, v in self.equivalencias.items()},
                "materias": copy.deepcopy(self.materias), "entidades": copy.deepcopy(self.entidades),
                "fecha_referencia": self.fecha_referencia,
                "fecha_referencia_cita": self.fecha_referencia_cita.to_dict(), "redondeo": self.redondeo.to_dict(),
                "criterios": [c.to_dict() for c in self.criterios], "estado": self.estado,
                "confirmacion": dict(self.confirmacion), "origen": self.origen, "cita": self.cita.to_dict()}

    @classmethod
    def from_dict(cls, d):
        if not isinstance(d, dict):
            raise ErrorBaremo("El baremo no tiene la estructura esperada")
        formato = d.get("formato", 1)
        if not isinstance(formato, int) or formato > FORMATO_BAREMO:
            raise ErrorBaremo(f"Este baremo es de un formato posterior ({formato}); actualiza la aplicación.")
        estado = d.get("estado", BORRADOR)
        if estado not in (BORRADOR, CONFIRMADO):
            raise ErrorBaremo(f"Estado de baremo desconocido: {estado!r}")
        equiv = {}
        for k, v in (d.get("equivalencias") or {}).items():
            if not isinstance(v, dict) or v.get("unidad") not in UNIDADES or dec(v.get("factor")) is None:
                raise ErrorBaremo(f"Equivalencia no válida: {k}")
            equiv[k] = {"unidad": v["unidad"], "factor": dec(v["factor"])}
        return cls(id=d.get("id") or _id(), nombre=d.get("nombre", ""), proceso=d.get("proceso", ""),
                   total=dec(d.get("total")), tope_porcentaje=dec(d.get("tope_porcentaje")),
                   tope_porcentaje_de=dec(d.get("tope_porcentaje_de")),
                   apartados=[Apartado.from_dict(x) for x in d.get("apartados") or []], equivalencias=equiv,
                   materias=copy.deepcopy(d.get("materias") or []), entidades=copy.deepcopy(d.get("entidades") or []),
                   fecha_referencia=d.get("fecha_referencia", "") or "",
                   fecha_fin_plazo=d.get("fecha_fin_plazo", "") or "",
                   fecha_referencia_cita=Cita.from_dict(d.get("fecha_referencia_cita")), redondeo=Redondeo.from_dict(d.get("redondeo")),
                   criterios=[Criterio.from_dict(x) for x in d.get("criterios") or []], estado=estado,
                   confirmacion=dict(d.get("confirmacion") or {}), origen=d.get("origen", ""),
                   cita=Cita.from_dict(d.get("cita")))

    def copia(self) -> "Baremo":
        """Duplicado independiente (nuevo identificador, sin confirmar) para reutilizarlo en otro proceso."""
        b = Baremo.from_dict(self.to_dict())
        b.id, b.estado, b.confirmacion = _id(), BORRADOR, {}
        b.fecha_fin_plazo = ""    # la fecha es de cada convocatoria
        for c in b.criterios:  # los criterios no previstos se fijan de nuevo en cada proceso
            c.decision, c.texto, c.fecha = None, "", ""
        return b

    # ---------------- consultas
    def recorrer(self):
        for a in self.apartados:
            yield from a.recorrer()

    def apartado(self, id_o_tipo: str) -> Optional[Apartado]:
        for a in self.recorrer():
            if a.id == id_o_tipo:
                return a
        for a in self.recorrer():
            if a.tipo == id_o_tipo:
                return a
        return None

    def criterio(self, clave: str) -> Optional[Criterio]:
        return next((c for c in self.criterios if c.clave == clave), None)

    def tope_global(self) -> Optional[Decimal]:
        """El menor de los topes totales: cifra fija y porcentaje de otra cifra."""
        topes = [t for t in (self.total,) if t is not None]
        if self.tope_porcentaje is not None and self.tope_porcentaje_de is not None:
            topes.append(self.tope_porcentaje * self.tope_porcentaje_de / Decimal(100))
        return min(topes) if topes else None

    def huella(self) -> str:
        """Huella del contenido que puntúa (sin estado ni confirmación): detecta cambios tras confirmar."""
        d = self.to_dict()
        for k in ("estado", "confirmacion", "id", "nombre", "proceso", "origen"):
            d.pop(k, None)

        def sin_orientaciones(aps):  # las palabras clave de la plaza orientan la propuesta, no puntúan
            for a in aps:
                for r in a["reglas"]:
                    for k in CONDICIONES_ORIENTATIVAS:
                        r["condiciones"].pop(k, None)
                sin_orientaciones(a["apartados"])
        sin_orientaciones(d["apartados"])
        return hashlib.sha256(json.dumps(d, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]

    @property
    def confirmado(self) -> bool:
        """Confirmado y sin cambios desde la confirmación."""
        return self.estado == CONFIRMADO and self.confirmacion.get("huella") == self.huella()

    def confirmar(self, fecha: str, nota: str = ""):
        self.estado = CONFIRMADO
        self.confirmacion = {"fecha": fecha, "huella": self.huella(), "nota": nota}


def texto_estado(b: "Baremo") -> str:
    """Estado del baremo tal como se muestra en la ventana."""
    if b.confirmado:
        return f"Baremo confirmado el {b.confirmacion.get('fecha', '')}".strip()
    if b.estado == CONFIRMADO:
        return "Baremo sin confirmar (ha cambiado desde que se confirmó)"
    return "Baremo sin confirmar"


# ----------------------------------------------------------------------------
# Archivo .baremo
# ----------------------------------------------------------------------------
def guardar(baremo: Baremo, ruta: str):
    """Escritura atómica del archivo .baremo."""
    if not ruta.lower().endswith(EXTENSION):
        ruta += EXTENSION
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(baremo.to_dict(), f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, ruta)
    return ruta


def cargar(ruta: str) -> Baremo:
    try:
        with open(ruta, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError) as e:
        raise ErrorBaremo(f"No se puede leer el baremo: {e}") from None
    return Baremo.from_dict(d)
