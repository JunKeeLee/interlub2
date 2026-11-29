"""
Contrato de salida del extractor de fichas técnicas.

Define cómo se ve lo que entrega el módulo de extracción:
- COLUMNAS: las columnas de la plantilla de Interlub que el extractor
  puede llenar a partir de una ficha técnica.
- UNIDADES: la unidad estándar de cada columna (°C, kgf, cSt, etc.).
- BANDERAS: los valores posibles de la bandera que acompaña a cada dato
  (ok, aprox, cota_inf, convertido, rango, no_reportado, no_aplica).

No se procesan datos; es la referencia para este módulo y para el resto
del equipo.
"""