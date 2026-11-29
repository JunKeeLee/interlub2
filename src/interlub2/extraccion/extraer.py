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