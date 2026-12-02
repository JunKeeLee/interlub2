"""
Encuentra los atributos técnicos en el texto de una ficha.

Va a contener:
- La carga de mapeo_atributos.csv (nombres de atributos tal como
  aparecen en los PDFs -> nombre estándar de la plantilla).
- La búsqueda de esos nombres en el texto y las tablas, tomando el
  valor que aparece junto a cada uno.
- La detección de fichas con varios grados (p. ej. NLGI 00, 0, 1, 2)
  para generar un producto por cada grado.
- La extracción del nombre y la marca del producto.

Regresa una lista de productos con sus valores CRUDOS, tal como
vienen en el PDF. No limpia ni convierte nada.
"""

from pathlib import Path

from dotenv import find_dotenv, load_dotenv
from google import genai
from google.genai import types

from interlub2.extraccion.esquema import Ficha


# ======== Configuración ========
MODELO = "gemini-3.5-flash-lite"

INSTRUCCION = """Extrae de esta ficha técnica todos los productos o grados y sus propiedades, siguiendo el esquema.

Reglas generales:
1. Copia cada valor exactamente como aparece en el PDF, incluyendo unidades y símbolos como '-', 'n/a' o '>'. No conviertas unidades.
2. Nunca tomes un valor de otra columna o de otro producto para llenar un campo.
3. Revisa los 25 campos para cada producto. Usa null solo si la propiedad de verdad no aparece en la ficha.
4. Cada grado de la ficha es un producto distinto. En nombre_lubricante escribe el nombre comercial completo (línea + grado), sin símbolos ® ni ™.

Reglas por campo:
5. lavado_agua: SOLO la prueba de water washout / lavado por agua (ASTM D1264). 'Agua pulverizada', 'water spray-off' y ASTM D4049 son OTRA prueba: si la ficha solo reporta esas, lavado_agua va en null.
6. Si el producto es una grasa, cualquier viscosidad cinemática a 40 °C va en viscosidad_aceite_base_40c, aunque no diga 'aceite base'. En grasas, viscosidad_40c va en null.
7. penetracion: solo la penetración trabajada (60 golpes) a 25 °C.
8. viscosidad_100c: la viscosidad cinemática a 100 °C que reporte la ficha. En grasas es la del aceite base y SÍ se llena (la regla 6 solo aplica a 40 °C).
9. familia: deduce el tipo de producto a partir de todo el documento (por ejemplo 'Grasa' o 'Aceite'), aunque no aparezca como propiedad en una tabla. En ese caso pon nombre_pdf = 'inferido del documento'.
10. grado_iso_vg: el 'Grado de Viscosidad ISO' va SIEMPRE en grado_iso_vg, aunque su nombre diga 'Aceite Base Equivalente'. aceite_base es el TIPO de aceite base (mineral, sintético, éster, refinado...) y nunca es un número.
"""

# ======== Extracción ========
def extraer_ficha(fuente: str | Path | bytes) -> Ficha:
    """
    Extrae la marca y los productos de una ficha técnica en PDF.

    `fuente` puede ser la ruta del PDF o sus bytes ya leídos.
    Regresa un objeto Ficha con los valores tal como aparecen en el PDF.
    """
    if isinstance(fuente, (str, Path)):
        datos = Path(fuente).read_bytes()
    else:
        datos = fuente

    # Busca el .env subiendo de carpeta en carpeta hasta la raíz del proyecto
    load_dotenv(find_dotenv())
    client = genai.Client(http_options={"timeout": 60_000})  # milisegundos

    pdf_part = types.Part.from_bytes(data=datos, mime_type="application/pdf")

    response = client.models.generate_content(
        model=MODELO,
        contents=[pdf_part, INSTRUCCION],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=Ficha,
            temperature=0,
        ),
    )

    if response.parsed is None:
        raise ValueError(
            "Gemini no regresó un JSON válido para el esquema Ficha. "
            f"Respuesta cruda:\n{response.text}"
        )

    return response.parsed