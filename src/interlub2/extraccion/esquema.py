"""
Contrato de salida del extractor de fichas técnicas.

Define la forma de lo que entrega el módulo de extracción:
- ValorExtraido: un valor tal como aparece en el PDF, con el nombre que tenía ahí.
- Producto: un producto o grado de la ficha, con las 25 variables del
  diccionario de datos de Interlub (una fila del CSV de salida).
- Ficha: todo lo que se extrae de un PDF (marca + lista de productos).
- COLUMNAS_INTERLUB: traducción de los nombres de campo en Python a los
  nombres exactos de columna del dataset de Interlub, en el mismo orden.

Las clases se usan como molde (response_schema) para que Gemini responda
siempre con la misma estructura. Las descripciones de cada campo son lo
que Gemini lee para saber qué buscar.
"""

from pydantic import BaseModel, Field


# ── Valor de una celda ──────────────────────────────────────
class ValorExtraido(BaseModel):
    """Un valor tal como aparece en el PDF, con el nombre que tenía ahí."""

    valor_pdf: str = Field(
        description=(
            "El valor exactamente como aparece en el PDF, incluyendo unidades y "
            "símbolos como '-', 'n/a' o '>'. No conviertas unidades. Nunca tomes "
            "un valor de otra columna o de otro producto para llenar este campo"
        ),
    )
    nombre_pdf: str = Field(
        description="El nombre de la propiedad exactamente como aparece en el PDF",
    )


# ── Un producto (una fila del CSV) ──────────────────────────
class Producto(BaseModel):
    """Un producto o grado de la ficha, con las 25 variables del diccionario de Interlub."""

    nombre_lubricante: str = Field(
        description=(
            "Nombre comercial COMPLETO del producto, tal como lo identificaría un "
            "cliente: nombre de la línea + grado o variante. Si el encabezado de la "
            "tabla solo trae el grado (p. ej. '00', '2', 'MCS 1'), anteponle el "
            "nombre de la línea que aparece en el título de la ficha (p. ej. "
            "'Delo Grease EP 2', 'Ultraplex MCS 1'). Si la ficha trae varios "
            "grados, cada grado es un producto distinto y su nombre debe ser "
            "único. No incluyas símbolos como ® o ™, ni la palabra 'grasa' o "
            "'grease' si no forma parte del nombre comercial"
        ),
    )

    familia: ValorExtraido | None = Field(
        default=None,
        description=(
            "Tipo de producto: 'Grasa' si es una grasa lubricante, 'Aceite' si es "
            "un aceite, u otro tipo que indique la ficha"
        ),
    )
    aceite_base: ValorExtraido | None = Field(
        default=None,
        description=(
            "Base oil / aceite base: tipo de aceite base (mineral, sintético, PAO, "
            "éster, white oil...). Solo si la ficha lo menciona"
        ),
    )
    espesante: ValorExtraido | None = Field(
        default=None,
        description=(
            "Thickener / espesante: tipo de espesante (complejo de litio, sulfonato "
            "de calcio, bentonita...)"
        ),
    )
    grado_iso_vg: ValorExtraido | None = Field(
        default=None,
        description="ISO viscosity grade / grado de viscosidad ISO (ISO VG), p. ej. 100, 220, 460",
    )
    viscosidad_40c: ValorExtraido | None = Field(
        default=None,
        description=(
            "Kinematic viscosity at 40 °C / viscosidad cinemática a 40 °C del "
            "PRODUCTO, en cSt o mm²/s. Solo para aceites. En grasas déjalo vacío: "
            "la viscosidad del aceite base va en viscosidad_aceite_base_40c"
        ),
    )
    viscosidad_100c: ValorExtraido | None = Field(
        default=None,
        description="Kinematic viscosity at 100 °C / viscosidad cinemática a 100 °C, en cSt o mm²/s",
    )
    indice_viscosidad: ValorExtraido | None = Field(
        default=None,
        description="Viscosity index / índice de viscosidad (VI)",
    )
    punto_flama: ValorExtraido | None = Field(
        default=None,
        description=(
            "Flash point / punto de inflamación o de flama, en °C "
            "(puede venir con °F entre paréntesis)"
        ),
    )
    punto_congelamiento: ValorExtraido | None = Field(
        default=None,
        description="Pour point / punto de fluidez o de congelamiento, en °C",
    )
    peso_especifico: ValorExtraido | None = Field(
        default=None,
        description="Specific gravity / peso específico o densidad relativa (puede venir como 'density')",
    )
    grado_nlgi: ValorExtraido | None = Field(
        default=None,
        description="NLGI grade / grado NLGI de consistencia (000, 00, 0, 1, 2, 3...)",
    )
    penetracion: ValorExtraido | None = Field(
        default=None,
        description=(
            "Worked penetration / penetración trabajada (60 golpes) a 25 °C, en "
            "0.1 mm. No uses la penetración sin trabajar ni la medida tras "
            "10,000 o más golpes"
        ),
    )
    estabilidad_mecanica: ValorExtraido | None = Field(
        default=None,
        description=(
            "Mechanical / roll / shear stability / estabilidad mecánica: cambio de "
            "penetración tras trabajo prolongado, en %. Solo si la ficha reporta "
            "ese porcentaje; no lo calcules"
        ),
    )
    viscosidad_aceite_base_40c: ValorExtraido | None = Field(
        default=None,
        description=(
            "Base oil viscosity / viscosidad del aceite base a 40 °C, en cSt o "
            "mm²/s. En grasas, la viscosidad cinemática a 40 °C reportada va aquí"
        ),
    )
    punto_gota: ValorExtraido | None = Field(
        default=None,
        description="Dropping point / punto de goteo o de gota, en °C",
    )
    lavado_agua: ValorExtraido | None = Field(
        default=None,
        description=(
            "Water washout / resistencia al lavado por agua (ASTM D1264), en % de "
            "pérdida. NO uses water spray-off (ASTM D4049): es otra prueba"
        ),
    )
    factor_velocidad: ValorExtraido | None = Field(
        default=None,
        description="Speed factor / factor de velocidad (n·dm o DN)",
    )
    desgaste_4bolas: ValorExtraido | None = Field(
        default=None,
        description="Four ball wear scar / huella o cicatriz de desgaste en la prueba de cuatro bolas, en mm",
    )
    soldadura_4bolas: ValorExtraido | None = Field(
        default=None,
        description=(
            "Four ball weld point / weld load / punto o carga de soldadura en la "
            "prueba de cuatro bolas (en kg, kgf o N)"
        ),
    )
    carga_timken: ValorExtraido | None = Field(
        default=None,
        description="Timken OK load / carga Timken OK, en lb",
    )
    corrosion_cobre: ValorExtraido | None = Field(
        default=None,
        description="Copper corrosion / corrosión al cobre (p. ej. 1a, 1b)",
    )
    registro_nsf: ValorExtraido | None = Field(
        default=None,
        description=(
            "Registro NSF (H1, H2, HT1...) o indicación de grado alimenticio / "
            "food grade. Si la ficha no lo menciona, déjalo vacío"
        ),
    )
    temp_servicio_min: ValorExtraido | None = Field(
        default=None,
        description=(
            "Operating / service temperature mínima / temperatura de operación o "
            "servicio mínima, en °C. Si viene como rango ('-20 to 160 °C'), "
            "copia el rango completo"
        ),
    )
    temp_servicio_max: ValorExtraido | None = Field(
        default=None,
        description=(
            "Operating / service temperature máxima / temperatura de operación o "
            "servicio máxima, en °C. Si viene como rango ('-20 to 160 °C'), "
            "copia el rango completo"
        ),
    )
    color: ValorExtraido | None = Field(
        default=None,
        description="Color / apariencia del producto",
    )


# ── La ficha completa ───────────────────────────────────────
class Ficha(BaseModel):
    """Todo lo que se extrae de un PDF: la marca y sus productos."""

    marca: str | None = Field(
        default=None,
        description="Marca o fabricante del producto",
    )
    productos: list[Producto] = Field(
        description="Un elemento por cada producto o grado de la ficha",
    )


# ── Traducción a los nombres exactos de Interlub ────────────
# Mismo orden que el Excel del socio formador. Verificar contra su archivo.
#
# Excepción: la primera columna NO usa el nombre de Interlub ("CodigoProducto").
# Se queda como "nombre_lubricante" por acuerdo con el equipo: así la recibe
# quien hace la limpieza de datos y así la lee el combo box de Streamlit.
# Si en algún momento hay que juntar este CSV con el dataset de Interlub,
# basta con renombrar esa columna a "CodigoProducto".
COLUMNAS_INTERLUB = {
    "nombre_lubricante": "nombre_lubricante",
    "familia": "Familia",
    "aceite_base": "Aceite_Base",
    "espesante": "Espesante",
    "grado_iso_vg": "Grado_ISO_VG",
    "viscosidad_40c": "Viscosidad_a_40°C_cSt",
    "viscosidad_100c": "Viscosidad_a_100°C_cSt",
    "indice_viscosidad": "Indice_de_Viscosidad",
    "punto_flama": "Punto_de_Flama_°C",
    "punto_congelamiento": "Punto_de_Congelamiento_°C",
    "peso_especifico": "Peso_Específico",
    "grado_nlgi": "Grado_NLGI_Consistencia",
    "penetracion": "Penetración_de_Cono_a_25°C_0.1mm",
    "estabilidad_mecanica": "Estabilidad_Mecánica_%",
    "viscosidad_aceite_base_40c": "Viscosidad_del_Aceite_Base_a_40°C._cSt",
    "punto_gota": "Punto_de_Gota_°C",
    "lavado_agua": "Resistencia_al_Lavado_por_Agua_a_80°C_%",
    "factor_velocidad": "Factor_de_Velocidad",
    "desgaste_4bolas": "Desgaste_Cuatro_Bolas_mm",
    "soldadura_4bolas": "Punto_de_Soldadura_Cuatro_Bolas_kgf",
    "carga_timken": "Carga_Timken_Ok_lb",
    "corrosion_cobre": "Corrosión_al_Cobre",
    "registro_nsf": "Registro_NSF",
    "temp_servicio_min": "Temperatura_de_Servicio_°C_min",
    "temp_servicio_max": "Temperatura_de_Servicio_°C_max",
    "color": "Color",
}

# Chequeo de consistencia: cada campo de Producto tiene su columna y viceversa.
# Si alguien agrega o renombra un campo y olvida este diccionario, truena al importar.
assert set(COLUMNAS_INTERLUB) == set(Producto.model_fields), (
    "COLUMNAS_INTERLUB y los campos de Producto no coinciden"
)