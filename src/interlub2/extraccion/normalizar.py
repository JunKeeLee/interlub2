"""
Limpia los valores crudos y los convierte a unidades estándar.

Va a contener funciones pequeñas, una por cada caso:
- Coma decimal ("0,45" -> 0.45).
- Unidades pegadas al valor ("318°C" -> 318).
- Doble unidad ("245(471)" -> 245, se queda el °C).
- Desigualdades y aproximados ("> 300", "c. 250", "Approx. 95").
- Rangos ("265 to 295").
- Conversiones de unidad (N -> kgf).
- Valores faltantes ("n/a", "-", "—").

Cada valor limpio va acompañado de su bandera (definidas en esquema.py).
"""