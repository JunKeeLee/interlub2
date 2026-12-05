"""
Prueba de modificaciones.py con un catálogo INVENTADO que imita la estructura real
(mismas columnas que COLS_ENTRADA). No usa datos confidenciales.
Uso, desde la raíz del repo:  uv run python pruebas/prueba_modificaciones.py
"""
import numpy as np
import pandas as pd

from interlub2.limpieza import preparar_entrada, valores_validos
from interlub2.recomendador import preparar_modelo
from interlub2.diferencias import analizar, imprimir_reporte

rng = np.random.default_rng(1)
n = 80


def texto(v, ancho):
    """40% de las veces el valor viene como rango '90-110', si no como número."""
    return f"{v - ancho:.0f}-{v + ancho:.0f}" if rng.random() < 0.4 else f"{v:.0f}"


nlgi = rng.choice([1, 2, 3], n)
visc40 = rng.uniform(80, 400, n)
gota = 180 + 20 * nlgi + 0.1 * visc40 + rng.normal(0, 5, n)   # relación inventada

raw = pd.DataFrame({
    "nombre_lubricante": [f"Grasa {i}" for i in range(n)],
    "Familia": rng.choice(["Automotriz", "Industrial"], n),
    "Aceite_Base": rng.choice(["Mineral", "Sintético"], n),
    "Espesante": rng.choice(["Litio", "Complejo de Litio", "Poliurea"], n),
    "Grado_ISO_VG": rng.choice([68, 100, 150, 220, 320, 460], n),
    "Viscosidad_a_40°C_cSt": [texto(v, 10) for v in visc40],
    "Viscosidad_a_100°C_cSt": visc40 / 9 + rng.normal(0, 1, n),
    "Indice_de_Viscosidad": [texto(v, 5) for v in rng.uniform(90, 150, n)],
    "Punto_de_Flama_°C": [texto(v, 5) for v in rng.uniform(200, 260, n)],
    "Punto_de_Congelamiento_°C": rng.uniform(-30, -10, n),
    "Peso_Específico": rng.uniform(0.85, 0.95, n).round(3).astype(str),
    "Grado_NLGI_Consistencia": nlgi,
    "Penetración_de_Cono_a_25°C_0.1mm": [texto(340 - 30 * g + rng.normal(0, 8), 10) for g in nlgi],
    "Estabilidad_Mecánica_%": rng.uniform(1, 5, n).round(1).astype(str),
    "Viscosidad_del_Aceite_Base_a_40°C._cSt": [texto(v * 0.9, 8) for v in visc40],
    "Punto_de_Gota_°C": [(">250" if g > 262 else texto(g, 4)) for g in gota],
    "Resistencia_al_Lavado_por_Agua_a_80°C_%": rng.uniform(1, 10, n).round(1).astype(str),
    "Factor_de_Velocidad": rng.uniform(2e5, 5e5, n),
    "Desgaste_Cuatro_Bolas_mm": rng.uniform(0.4, 0.8, n).round(2).astype(str),
    "Punto_de_Soldadura_Cuatro_Bolas_kgf": rng.choice(["250", "315", "400"], n),
    "Carga_Timken_Ok_lb": rng.uniform(40, 70, n).round(0).astype(str),
    "Corrosión_al_Cobre": rng.choice(["1a", "1b"], n),
    "Registro_NSF": rng.choice(["No", "No", "H1"], n),
    "Temperatura_de_Servicio_°C_min": rng.uniform(-40, -10, n),
    "Temperatura_de_Servicio_°C_max": rng.uniform(120, 180, n),
    "Color": rng.choice(["Negro", "Ambar", "Beige"], n),
})

validos = valores_validos(raw)
catalogo = preparar_entrada(raw, validos)
catalogo["CodigoProducto"] = [f"IL-{i:03d}" for i in range(n)]

# Grasa del usuario (inventada). Nota: trae Punto_de_Gota; abajo se prueba sin él.
usuario = {
    "nombre_lubricante": "Grasa del usuario", "Familia": "Industrial",
    "Aceite_Base": "Mineral", "Espesante": "Litio", "Grado_ISO_VG": 150,
    "Viscosidad_a_40°C_cSt": "220-240", "Grado_NLGI_Consistencia": 2,
    "Penetración_de_Cono_a_25°C_0.1mm": "265-295", "Punto_de_Gota_°C": "190",
    "Corrosión_al_Cobre": "1a", "Registro_NSF": "No",
    "Temperatura_de_Servicio_°C_min": -20, "Temperatura_de_Servicio_°C_max": 130,
    "Color": "Negro",
}
modelo = preparar_modelo(catalogo)

print("\n########## CASO 1: usuario con todos los datos ##########")
entrada = preparar_entrada(pd.DataFrame([usuario]), validos)
res = analizar(entrada.iloc[0], catalogo, modelo, metodo="gower", k=5, n_vars=5,
               objetivo="Punto_de_Gota_°C")
imprimir_reporte(res)

print("\n########## CASO 2: el usuario NO conoce su punto de gota ##########")
u2 = {k: v for k, v in usuario.items() if k != "Punto_de_Gota_°C"}
entrada2 = preparar_entrada(pd.DataFrame([u2]), validos)
res2 = analizar(entrada2.iloc[0], catalogo, modelo, metodo="conteo", k=5, n_vars=3,
                objetivo="Punto_de_Gota_°C")
print(res2["simulaciones"][["CodigoProducto", "prediccion_antes"]].head(1)
      .rename(columns={"prediccion_antes": "punto de gota estimado"}).to_string(index=False))
