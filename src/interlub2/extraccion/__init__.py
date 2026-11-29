"""
Módulo de extracción de fichas técnicas de lubricantes.

Expone una sola función pública, extraer_ficha(pdf), que encadena:
    pdf_a_texto -> extraer -> normalizar

Recibe el PDF que sube el usuario y regresa una lista de productos
(uno por grado) con sus valores limpios y banderas, en el formato
definido en esquema.py.
"""