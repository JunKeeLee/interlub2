"""
Limpieza de la entrada (etapa 2, Tamara).

Lleva la salida cruda del extractor (o del cuestionario manual) a una tabla
comparable con el catálogo de Interlub.

Uso:
    from interlub2.limpieza import preparar_entrada, valores_validos
    entrada = preparar_entrada(df_crudo, valores_validos(catalogo))
"""
from interlub2.limpieza.funciones import parse_valor, preparar_entrada, valores_validos

__all__ = ["parse_valor", "preparar_entrada", "valores_validos"]
