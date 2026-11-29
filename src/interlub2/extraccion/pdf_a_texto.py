"""Lectura de fichas técnicas en PDF con pdfplumber.

Recibe un PDF (ruta, archivo abierto o bytes) y regresa, por cada página,
su texto y las tablas que detecte. Solo extrae: la interpretación de las
tablas (roles de columna, emparejamiento) va en extraer.py.

Si el PDF no tiene texto extraíble (PDF escaneado), lanza un error claro
en lugar de regresar resultados vacíos.
"""

import io

import pdfplumber


def leer_pdf(fuente):
    """Lee un PDF y regresa su contenido página por página.

    Args:
        fuente: Ruta al archivo (str o Path), objeto tipo archivo abierto
            en modo binario, o bytes del PDF (por ejemplo, lo que entrega
            Streamlit al subir un archivo con ``getvalue()``)

    Returns:
        list[dict]: Una entrada por página, con las llaves:
            - "numero": número de página, empezando en 1
            - "texto": texto de la página (cadena vacía si no hay)
            - "tablas": lista de tablas, según ``extract_tables()``

    Raises:
        ValueError: Si ninguna página tiene texto. Casi siempre significa
            que el PDF es un escaneo (imagen sin capa de texto)
    """
    if isinstance(fuente, (bytes, bytearray)):
        archivo = io.BytesIO(fuente)
    else:
        archivo = fuente  # ruta o archivo abierto; pdfplumber lo acepta directo

    paginas = []
    with pdfplumber.open(archivo) as pdf:
        for numero, pagina in enumerate(pdf.pages, start=1):
            paginas.append({
                "numero": numero,
                "texto": pagina.extract_text() or "",
                "tablas": pagina.extract_tables(),
            })

    if not any(p["texto"].strip() for p in paginas):
        raise ValueError(
            "El PDF no tiene texto extraíble. Probablemente es un escaneo; "
            "necesita OCR antes de procesarse."
        )

    return paginas