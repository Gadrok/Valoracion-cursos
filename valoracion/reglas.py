# -*- coding: utf-8 -*-
"""Reglas de valoración de cursos (bases del proceso selectivo).

Todo el texto se compara normalizado: minúsculas y sin tildes.
Los pesos de palabras clave: 2 = indicador fuerte, 1 = indicador débil.
Una materia se considera relacionada cuando su puntuación alcanza 2.
"""

ECTS_HORAS = 25

# ----------------------------------------------------------------------------
# MATERIAS RELACIONADAS CON LA PLAZA (enumeración de las bases)
# ----------------------------------------------------------------------------
MATERIAS = {
    "Conocimientos digitales/informáticos": {
        2: ["informatica", "ofimatica", "excel", "microsoft word", "procesador de textos",
            "hoja de calculo", "hojas de calculo", "base de datos", "bases de datos", "access",
            "powerpoint", "office 365", "microsoft 365", "microsoft office", "libreoffice",
            "openoffice", "competencias digitales", "competencia digital", "alfabetizacion digital",
            "administracion electronica", "e-administracion", "firma electronica",
            "certificado digital", "ciberseguridad", "seguridad informatica", "programacion",
            "tecnologias de la informacion", "nuevas tecnologias", "transformacion digital",
            "inteligencia artificial", "sede electronica", "expediente electronico",
            "gestor de expedientes", "gestion documental electronica", "herramientas digitales",
            "herramientas colaborativas", "teletrabajo", "redes sociales",
            "correo electronico", "windows", "linux", "outlook", "google workspace", "tic",
            "digitalizacion", "diseno web", "pagina web", "sistemas operativos", "power bi",
            "big data", "esquema nacional de seguridad", "cloud", "nube"],
        1: ["digital", "software", "aplicaciones", "internet", "plataforma digital"],
    },
    "Conocimiento de la Organización Municipal": {
        2: ["organizacion municipal", "regimen local", "administracion local",
            "entidades locales", "entidad local", "bases del regimen local", "7/1985",
            "procedimiento administrativo", "39/2015", "40/2015", "regimen juridico del sector publico",
            "contratacion publica", "contratacion administrativa", "contratos del sector publico",
            "9/2017", "haciendas locales", "hacienda local", "presupuesto", "presupuestos",
            "tributos locales", "tributacion local", "impuesto sobre bienes inmuebles", "ibi", "bienes inmuebles",
            "plusvalia", "iivtnu", "icio", "ivtm", "iae", "impuesto sobre actividades economicas",
            "impuesto sobre vehiculos", "impuesto sobre construcciones", "tasas", "precios publicos",
            "contribuciones especiales", "ordenanza fiscal", "ordenanzas fiscales", "catastro", "catastral",
            "recaudacion", "inspeccion tributaria", "procedimiento tributario", "ley general tributaria",
            "via de apremio", "gestion recaudatoria", "estabilidad presupuestaria", "contabilidad publica",
            "control interno", "fiscalizacion", "patrimonio de las entidades locales", "bienes de las entidades locales",
            "expediente administrativo", "procedimiento sancionador", "potestad sancionadora", "licencias urbanisticas",
            "padron municipal", "registro electronico", "notificaciones electronicas",
            "funcion publica", "empleo publico", "estatuto basico del empleado publico", "ebep",
            "trebep", "personal al servicio de", "proteccion de datos", "rgpd",
            "lopdgdd", "ordenanzas", "padron", "gestion tributaria", "subvenciones",
            "derecho administrativo", "responsabilidad patrimonial",
            "acto administrativo", "actos administrativos", "recursos administrativos",
            "urbanismo", "disciplina urbanistica", "tesoreria municipal", "intervencion municipal",
            "nominas", "seguridad social", "gestion de personal", "recursos humanos",
            "relacion de puestos de trabajo", "rpt", "atencion a la ciudadania",
            "registro administrativo", "archivo municipal", "pleno", "junta de gobierno",
            "policia local", "servicios sociales comunitarios", "autonomia local",
            "ley de autonomia local de andalucia"],
        1: ["municipal", "municipio", "municipios", "administrativo", "administrativa", "pleno", "impuesto",
            "impuestos", "tributario", "tributaria", "tributos", "fiscal", "hacienda",
            "administracion publica", "sector publico", "normativa", "legislacion"],
    },
    "Conocimiento de técnicas de organización": {
        2: ["tecnicas de organizacion", "organizacion del trabajo", "gestion del tiempo",
            "planificacion del trabajo", "gestion de proyectos", "direccion de proyectos",
            "productividad", "gestion por procesos", "mapa de procesos", "lean", "archivistica",
            "gestion documental", "tecnicas de archivo", "organizacion de oficinas",
            "tecnicas administrativas", "metodos de trabajo", "planificacion estrategica",
            "cuadro de mando", "indicadores de gestion", "agile", "scrum", "kanban",
            "simplificacion administrativa", "racionalizacion"],
        1: ["planificacion", "organizacion", "procesos", "archivo", "eficiencia"],
    },
    "Idiomas": {
        2: ["idioma", "idiomas", "lengua extranjera", "lenguas extranjeras", "lengua inglesa", "lengua francesa",
            "lengua alemana", "lengua italiana", "lengua portuguesa", "english", "mcer", "marco comun europeo",
            "toeic", "toefl", "ielts", "cambridge english", "trinity college", "delf", "dalf", "goethe",
            "business english", "conversacion en ingles", "ingles para", "frances para", "aleman para",
            "valenciano", "catalan", "euskera", "gallego"],
        1: ["ingles", "frances", "aleman", "italiano", "portugues", "chino", "arabe", "ruso", "japones",
            "a1", "a2", "b1", "b2", "c1", "c2", "conversacion", "linguistica", "traduccion"],
    },
    "Liderazgo y motivación de personas": {
        2: ["liderazgo", "lider", "lideres", "direccion de equipos", "gestion de equipos",
            "direccion de personas", "gestion de personas", "habilidades directivas",
            "mandos intermedios", "coaching", "motivacion de equipos", "motivacion de personas",
            "delegacion", "dirigir equipos", "funcion directiva", "management"],
        1: ["motivacion", "direccion", "equipos"],
    },
    "Detectar y resolver problemas": {
        2: ["resolucion de problemas", "solucion de problemas", "resolver problemas",
            "toma de decisiones", "pensamiento critico", "analisis de problemas",
            "gestion de conflictos", "resolucion de conflictos", "mediacion",
            "pensamiento creativo", "creatividad", "design thinking", "gestion de crisis",
            "gestion de incidencias"],
        1: ["problemas", "conflictos", "decisiones", "soluciones"],
    },
    "Habilidades sociales y comunicación oral/escrita": {
        2: ["habilidades sociales", "comunicacion", "atencion al publico",
            "atencion al ciudadano", "atencion ciudadana", "atencion a la ciudadania",
            "atencion telefonica", "atencion al cliente", "redaccion", "escritura",
            "expresion escrita", "expresion oral", "oratoria", "hablar en publico",
            "presentaciones eficaces", "asertividad", "inteligencia emocional", "negociacion",
            "empatia", "negociar", "negociando", "comunicacion estrategica", "perfiles de personalidad",
            "persuasion", "lenguaje administrativo", "lenguaje claro", "lectura facil",
            "protocolo", "relaciones interpersonales", "habilidades comunicativas",
            "lengua de signos", "escucha activa", "documentos administrativos",
            "redaccion de informes", "tecnicas de comunicacion"],
        1: ["comunicar", "dialogo", "trato", "ciudadania", "publico"],
    },
    "Iniciativa": {
        2: ["iniciativa", "proactividad", "intraemprendimiento", "innovacion", "gestion del cambio",
            "adaptarse al cambio", "adaptacion al cambio", "cambio organizacional", "modernizacion",
            "innovacion publica", "laboratorio de innovacion", "autonomia en el trabajo"],
        1: ["innovador", "mejora"],
    },
    "Motivación laboral": {
        2: ["motivacion laboral", "motivacion en el trabajo", "compromiso organizacional",
            "satisfaccion laboral", "engagement", "desarrollo profesional", "desarrollo personal",
            "crecimiento personal", "automotivacion", "bienestar laboral", "felicidad en el trabajo",
            "salario emocional", "clima laboral"],
        1: ["motivacion", "bienestar"],
    },
    "Coordinación y trabajo en equipo": {
        2: ["trabajo en equipo", "equipos de trabajo", "trabajo colaborativo",
            "coordinacion de equipos", "cooperacion", "team building",
            "equipos de alto rendimiento", "trabajo en red", "trabajo cooperativo"],
        1: ["equipo", "equipos", "grupo", "grupos", "coordinacion", "colaboracion"],
    },
    "Resistencia a la tensión": {
        2: ["estres", "estres laboral", "tension", "gestion emocional", "gestion de las emociones",
            "control emocional", "burnout", "sindrome de quemarse", "ansiedad", "mindfulness",
            "resiliencia", "trabajo bajo presion", "relajacion", "autocontrol",
            "inteligencia emocional", "adaptacion al cambio", "adaptarse al cambio", "gestion del cambio",
            "adaptabilidad", "flexibilidad", "cambio organizacional", "cambio organizativo",
            "afrontamiento", "gestion de la incertidumbre"],
        1: ["emocional", "emociones", "presion"],
    },
    "Igualdad": {
        2: ["igualdad", "genero", "violencia de genero", "violencia machista",
            "perspectiva de genero", "coeducacion", "lenguaje no sexista", "lenguaje inclusivo",
            "conciliacion", "corresponsabilidad", "diversidad", "lgtbi", "lgbti", "no discriminacion",
            "acoso sexual", "acoso por razon de sexo", "plan de igualdad", "brecha salarial",
            "discapacidad", "accesibilidad", "inclusion", "interculturalidad", "trata de personas",
            "mutilacion genital", "agente de igualdad", "violencia sexual"],
        1: ["mujer", "mujeres", "inclusiva", "equidad"],
    },
    "Gobierno Abierto": {
        2: ["gobierno abierto", "transparencia", "portal de transparencia", "participacion ciudadana",
            "participacion publica", "datos abiertos", "open data", "rendicion de cuentas", "buen gobierno",
            "acceso a la informacion publica", "derecho de acceso", "19/2013", "1/2014",
            "presupuestos participativos", "colaboracion ciudadana", "integridad publica", "etica publica",
            "codigo etico", "codigo de conducta", "compliance", "publicidad activa", "consejo de transparencia",
            "innovacion democratica", "gobernanza publica", "reutilizacion de la informacion"],
        1: ["participacion", "gobernanza", "integridad", "etica", "rendicion"],
    },
    "Organizativas": {
        2: ["competencias organizativas", "habilidades organizativas", "gestion administrativa",
            "gestion publica", "administracion y gestion", "organizacion administrativa",
            "secretariado", "tecnicas de secretariado", "auxiliar administrativo",
            "gestion de oficinas", "organizacion de eventos"],
        1: ["organizativas", "organizativo", "gestion"],
    },
    "Enfoque a la Calidad": {
        2: ["calidad", "gestion de la calidad", "iso 9001", "efqm", "mejora continua",
            "cartas de servicios", "carta de servicios", "evaluacion de servicios",
            "excelencia", "modelo caf", "calidad en el servicio", "calidad de los servicios",
            "evaluacion de politicas publicas", "auditoria"],
        1: ["mejora", "satisfaccion"],
    },
    "Seguridad y salud": {
        2: ["prevencion de riesgos", "riesgos laborales", "prl", "seguridad y salud",
            "salud laboral", "primeros auxilios", "ergonomia", "emergencias", "autoproteccion",
            "plan de autoproteccion", "extincion de incendios", "evacuacion", "higiene postural",
            "pantallas de visualizacion", "desfibrilador", "desa", "rcp", "soporte vital",
            "reanimacion cardiopulmonar", "socorrismo", "riesgos psicosociales",
            "vigilancia de la salud", "manipulacion manual de cargas", "equipos de proteccion",
            "coordinacion de actividades empresariales", "seguridad laboral",
            "seguridad en el trabajo", "nivel basico en prevencion", "tecnico en prevencion",
            "acoso laboral", "salud mental en el trabajo"],
        1: ["seguridad", "salud", "riesgos", "prevencion"],
    },
}

# Materias cuyas palabras débiles (p. ej. nombres de idiomas, que también son apellidos)
# sólo cuentan si aparecen en la denominación del curso
DEBILES_SOLO_TITULO = {"Idiomas"}

# Frases que aparecen como "boilerplate" en diplomas y que provocan falsos positivos
BOILERPLATE = [
    "formacion para el empleo", "acuerdo de formacion", "plan de formacion",
    "plan agrupado", "plan unitario", "plan interadministrativo", "formacion continua",
    "organizaciones sindicales", "organizacion sindical", "administraciones publicas",
    "administracion publica", "fondo social europeo", "union europea",
    "por el que se regula", "de conformidad con", "secretaria general",
    "servicio de formacion", "seccion de formacion", "departamento de formacion",
    "area de recursos humanos", "seccion de recursos humanos", "delegacion de recursos humanos",
    "concejalia de recursos humanos", "jefe de servicio", "jefa de servicio", "el secretario",
    "la secretaria", "el director", "la directora", "fecha de expedicion", "codigo seguro de verificacion",
    "verificacion", "firmado electronicamente", "sede electronica", "puede verificarse",
    "en colaboracion con", "en calidad de", "modalidad teleformacion", "modalidad de teleformacion",
    "modalidad online", "modalidad on line", "modalidad on-line", "modalidad presencial", "modalidad mixta",
    "modalidad semipresencial", "modalidad virtual", "plataforma de teleformacion", "teleformacion",
    "aula virtual", "campus virtual", "online", "on line",
]

# ----------------------------------------------------------------------------
# ENTIDADES
# ----------------------------------------------------------------------------
# tipo -> (lista regex sobre texto normalizado, descripción)
ENT_AYTO_BENALMADENA = [r"ayuntamiento de benalmadena", r"\bayto\.? de benalmadena",
                        r"excmo\.? ayto\.? de benalmadena", r"concejalia de [a-z ]{3,40} de benalmadena"]

ENT_ADMIN_PUBLICA = [
    r"\bayuntamiento\b", r"\bexcmo\.? ayto", r"\bayto\.? de\b", r"diputacion", r"junta de andalucia",
    r"\bconsejeria\b", r"\bministerio\b", r"gobierno de espana", r"administracion general del estado",
    r"instituto nacional de administracion publica", r"\binap\b",
    r"instituto andaluz de administracion publica", r"\biaap\b",
    r"\bfemp\b", r"federacion espanola de municipios", r"\bfamp\b",
    r"federacion andaluza de municipios", r"\bcemci\b", r"centro de estudios municipales",
    r"\bmancomunidad\b", r"\bconsorcio\b", r"\bcabildo\b", r"\bgeneralitat\b", r"\bxunta\b",
    r"gobierno de (aragon|canarias|cantabria|navarra|la rioja|extremadura|castilla|las illes|les illes|galicia)",
    r"principado de asturias", r"region de murcia", r"comunidad de madrid", r"gobierno vasco",
    r"comunidad autonoma", r"servicio andaluz de empleo", r"\bsepe\b", r"servicio publico de empleo",
    r"servicio andaluz de salud", r"escuela de seguridad publica", r"\bespa\b",
    r"instituto andaluz de la mujer", r"instituto de las mujeres", r"instituto de la mujer",
    r"escuela andaluza de salud publica", r"agencia estatal", r"agencia tributaria",
    r"tesoreria general de la seguridad social", r"instituto nacional de la seguridad social",
    r"delegacion del gobierno", r"subdelegacion del gobierno", r"direccion general de",
    r"guardia civil", r"policia nacional", r"centro del profesorado", r"\bcep de\b",
    r"instituto de educacion secundaria", r"consejo general del poder judicial",
    r"escuela de administracion publica", r"instituto vasco de administracion publica", r"\bivap\b",
    r"escola d.administracio publica", r"\beapc\b", r"instituto aragones de administracion publica",
    r"escuela gallega de administracion publica", r"\begap\b",
    r"instituto andaluz de la juventud", r"instituto de la juventud", r"\binjuve\b",
    r"organismo autonomo", r"patronato municipal", r"area de formacion de la diputacion",
    r"servicio de formacion de la diputacion", r"instituto municipal", r"escuela nacional de proteccion civil",
    r"instituto nacional de seguridad y salud en el trabajo", r"\binsst\b", r"instituto andaluz de prevencion",
    r"centro de prevencion de riesgos laborales", r"\bcprl\b", r"defensor del pueblo",
    r"camara de cuentas", r"tribunal de cuentas", r"\bsae\b", r"red\.es",
    r"instituto nacional de ciberseguridad", r"\bincibe\b", r"centro criptologico nacional",
    r"escuela de practica juridica", r"servicio de empleo", r"agencia de innovacion",
    r"instituto andaluz de tecnologia", r"agencia andaluza", r"agencia digital de andalucia",
    r"empresa publica",
]

ENT_SINDICATO_AFEDAP = [
    r"\bcc\.? ?oo\.?\b", r"comisiones obreras", r"\bugt\b", r"union general de trabajadoras?",
    r"\bcsi[ \-·\.]?f\b", r"central sindical independiente", r"\bcig\b", r"intersindical galega",
    r"ela[ \-]?stv", r"eusko langileen", r"\bifes\b", r"instituto de formacion y estudios sociales",
    r"\bforem\b", r"fundacion formacion y empleo",
]
# ELA se comprueba sobre el texto original en mayúsculas para no confundir.

ENT_SINDICATO_OTRO = [
    r"\bcgt\b", r"confederacion general del trabajo", r"\buso\b sindical", r"\bsindicato\b",
    r"\bsppme\b", r"\bsip-an\b", r"\bjupol\b", r"\bsatse\b", r"\bsaf\b", r"\bcobas\b", r"\banpe\b",
    r"\bsindical\b",
]

ENT_COLEGIO = [r"colegio oficial", r"colegio profesional", r"ilustre colegio", r"consejo general de colegios",
               r"colegio de (abogados|graduados sociales|economistas|psicologos|secretarios|ingenieros|arquitectos|enfermeria|medicos|trabajo social|educadores|procuradores|gestores)",
               r"consejo andaluz de colegios", r"cosital"]

ENT_UNIVERSIDAD = [r"\buniversidad\b", r"\buniversitat\b", r"\buniversidade\b", r"\buned\b",
                   r"universidad internacional de andalucia", r"\bunia\b", r"universidad nacional de educacion a distancia",
                   r"\bmiriadax\b", r"titulo propio", r"experto universitario", r"especialista universitario",
                   r"master propio", r"formacion permanente"]

# Expresiones que acreditan que la Administración convoca, promueve, organiza u homologa el curso
CONTEXTO_CONVOCATORIA = (r"(homologad|convocad|organizad[oa] por|promovid|plan de formacion|plan agrupado|plan unitario|"
                         r"acuerdo de formacion|formacion para el empleo|en colaboracion con|a traves de|financiad|"
                         r"aprobado mediante|resolucion de|por encargo de|en el marco del)")

# Entidades cuyo encaje es discutible: se proponen como DUDOSO
ENT_DUDOSA = [
    (r"\bfundae\b|fundacion estatal para la formacion en el empleo|formacion programada por las empresas",
     "Formación bonificada/programada por empresas (FUNDAE): verificar organizador u homologación"),
    (r"camara (oficial )?de comercio", "Cámara de Comercio (corporación de derecho público): verificar"),
    (r"andalucia emprende", "Fundación pública Andalucía Emprende: verificar naturaleza pública"),
    (r"\bfundacion\b", "Fundación: verificar si es del sector público o si el curso está homologado"),
    (r"certificado de profesionalidad", "Certificado de profesionalidad: acreditación oficial, verificar si computa como curso"),
    (r"escuela oficial de idiomas|\b(a1|a2|b1|b2|c1|c2)\b.*(marco comun europeo|mcer)", "Acreditación oficial de idiomas: verificar"),
    (r"creditos de formacion continuada|comision de formacion continuada", "Créditos de formación continuada (sanitaria): no son ECTS, verificar horas"),
]

ENT_PRIVADA = [
    r"\budemy\b", r"\bcoursera\b", r"\bemagister\b", r"\bdomestika\b", r"linkedin learning",
    r"\bopenwebinars\b", r"google activate", r"\bedx\b", r"\bacademia\b", r"\bs\.l\.u?\.?(?!\w)",
    r"\bs\.a\.(?!\w)", r"\bs\.l\b", r"sociedad limitada", r"escuela de negocios", r"business school",
    r"\bcampus\b", r"formacion online", r"centro de estudios", r"\bcursos? online\b", r"\binstituto europeo\b",
    r"\beuroinnova\b", r"\binesem\b", r"\bdeusto formacion\b", r"\bceac\b", r"\bmasterd\b", r"\bcep formacion\b",
    r"\bmaster\.d\b", r"\bfundacion tripartita\b", r"\bconsultoria\b", r"\bconsulting\b",
]

# ----------------------------------------------------------------------------
# TITULACIÓN OFICIAL (no valorable)
# ----------------------------------------------------------------------------
TITULACION_OFICIAL = [
    r"titulo (oficial )?(universitario )?(oficial )?de (grado|master|doctor|licenciad|diplomad|graduad|tecnico superior|tecnico en|bachiller|ingenier|arquitect)",
    r"\bgrado en [a-z]", r"master universitario", r"master oficial", r"programa de doctorado",
    r"ciclo formativo", r"formacion profesional de grado", r"grado (medio|superior|basico) de formacion profesional",
    r"tecnico superior en", r"\blicenciatura en\b", r"\bdiplomatura en\b", r"\bbachillerato\b",
    r"educacion secundaria obligatoria", r"graduado en educacion secundaria", r"titulo oficial",
    r"curso de adaptacion al grado", r"prueba de acceso a la universidad", r"\bevau\b|\bebau\b|\bpevau\b",
]
# Contexto que indica que el documento acredita la obtención de la titulación (y no una mera mención)
TITULACION_CONTEXTO = r"(ha superado los estudios|ha finalizado los estudios|ha obtenido el titulo|estudios conducentes|plan de estudios|expedicion del titulo|titulo de|superado los estudios)"
# Frases que desactivan la sospecha de titulación oficial
TITULO_NO_OFICIAL = [r"titulo propio", r"master propio", r"experto universitario", r"especialista universitario",
                     r"formacion permanente", r"extension universitaria", r"curso de verano", r"cursos de verano"]

# Marcadores de inicio de certificado (para separar varios certificados en un mismo PDF)
MARCADOR_CERTIFICADO = (r"\b(certifica|certificado|certificacion|diploma|acredita|hace constar|"
                        r"ha (realizado|superado|participado|asistido|completado|seguido|cursado|finalizado)|"
                        r"ha obtenido|por haber (realizado|superado|participado|asistido|completado))")

CRITERIOS_TEXTO = [
    "Se valorarán cursos convocados u homologados por el Ayuntamiento de Benalmádena, Centros Oficiales o Administraciones Públicas.",
    "También se valorarán cursos de Colegios Profesionales y Organizaciones Sindicales integrantes del Acuerdo de Formación para el Empleo de las Administraciones Públicas, realizados y acreditados por dichas organizaciones, sin necesidad de homologación.",
    "Se valorarán cursos de universidades públicas y privadas que tengan valoración en créditos universitarios (1 ECTS = 25 horas).",
    "Los cursos que no recojan las horas no se valoran.",
    "No se valorarán los cursos realizados para la obtención de una titulación oficial.",
    "Relación con la plaza: contenido correspondiente a las funciones del puesto y, en todo caso, a las materias enumeradas en las bases.",
]
