"""
Recomendador (etapa 2, Tamara): filtros, pesos y los 3 métodos de similitud.

Uso:
    from interlub2.recomendador import preparar_modelo, recomendar, METODOS
    modelo = preparar_modelo(catalogo)
    top5 = recomendar(entrada, catalogo, modelo, metodo="gower", k=5)
"""
from interlub2.recomendador.recomendador import METODOS, preparar_modelo, recomendar, recomendar_una

__all__ = ["METODOS", "preparar_modelo", "recomendar", "recomendar_una"]
