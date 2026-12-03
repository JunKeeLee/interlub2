"""
Módulo de extracción de fichas técnicas de lubricantes.

Uso:
    from interlub2.extraccion import extraer_ficha, ficha_a_dataframe

    ficha = extraer_ficha("ficha.pdf")   # o los bytes del PDF (Streamlit)
    df = ficha_a_dataframe(ficha)        # una fila por producto/grado

Ver README.md de esta carpeta para el formato de salida.
"""

from interlub2.extraccion.extraer import extraer_ficha, ficha_a_dataframe

__all__ = ["extraer_ficha", "ficha_a_dataframe"]