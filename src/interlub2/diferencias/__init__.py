"""
Diferencias vs Interlub y regresión lineal (etapa 3, Dani).

Uso:
    from interlub2.diferencias import analizar, imprimir_reporte
    res = analizar(consulta, catalogo, modelo, metodo="gower", k=5, n_vars=5,
                   objetivo="Punto_de_Gota_°C")
    imprimir_reporte(res)
"""
from interlub2.diferencias.modificaciones import analizar, imprimir_reporte

__all__ = ["analizar", "imprimir_reporte"]
