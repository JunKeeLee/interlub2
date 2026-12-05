"""Corre los 3 algoritmos sobre entrada_prueba.csv con el catálogo real (requiere dvc pull + decrypt).
Uso, desde la raíz del repo:  uv run python pruebas/prueba_flujo.py
"""
from pathlib import Path

import pandas as pd

from interlub2.limpieza import preparar_entrada, valores_validos
from interlub2.recomendador import preparar_modelo, recomendar, METODOS

RAIZ = Path(__file__).resolve().parents[1]

catalogo = pd.read_csv(RAIZ / "data/processed/interlub/catalogo_lubricantes_limpio.csv")
modelo = preparar_modelo(catalogo)
entrada = preparar_entrada(pd.read_csv(RAIZ / "pruebas/entrada_prueba.csv"), valores_validos(catalogo))

for etiqueta, metodo in METODOS.items():
    print(etiqueta)
    print(recomendar(entrada, catalogo, modelo, metodo=metodo))