"""
Convierte un PDF en texto y tablas.

Va a contener:
- Una función que recibe un PDF (ruta o bytes) y regresa, por cada
  página, su texto y las tablas que detecte (con pdfplumber).

Si el PDF no tiene texto extraíble (PDF escaneado), lanza un error
claro en lugar de regresar resultados vacíos.
"""