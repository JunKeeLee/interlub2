# funciones.py
import re
import numpy as np
import unicodedata
import pandas as pd

COLS_ENTRADA = [
    "Familia", "Aceite_Base", "Espesante", "Grado_ISO_VG", "Viscosidad_a_40°C_cSt",
    "Viscosidad_a_100°C_cSt", "Indice_de_Viscosidad", "Punto_de_Flama_°C",
    "Punto_de_Congelamiento_°C", "Peso_Específico", "Grado_NLGI_Consistencia",
    "Penetración_de_Cono_a_25°C_0.1mm", "Estabilidad_Mecánica_%",
    "Viscosidad_del_Aceite_Base_a_40°C._cSt", "Punto_de_Gota_°C",
    "Resistencia_al_Lavado_por_Agua_a_80°C_%", "Factor_de_Velocidad",
    "Desgaste_Cuatro_Bolas_mm", "Punto_de_Soldadura_Cuatro_Bolas_kgf",
    "Carga_Timken_Ok_lb", "Corrosión_al_Cobre", "Registro_NSF",
    "Temperatura_de_Servicio_°C_min", "Temperatura_de_Servicio_°C_max", "Color",
]

def parse_valor(x):
    """Convierte un valor de la base en (limite_inferior, limite_superior)."""
    if pd.isna(x):
        return (np.nan, np.nan)
    s = str(x).strip().replace(",", ".")
    try:
        v = float(s)
        return (v, v)
    except ValueError:
        pass
    m = re.fullmatch(r"(-?\d+\.?\d*)\s*-\s*(-?\d+\.?\d*)", s)
    if m:
        return (float(m.group(1)), float(m.group(2)))
    m = re.fullmatch(r">\s*(-?\d+\.?\d*)", s)
    if m:
        return (float(m.group(1)), np.inf)
    m = re.fullmatch(r"<\s*(-?\d+\.?\d*)", s)
    if m:
        return (-np.inf, float(m.group(1)))
    return (np.nan, np.nan)



COLS_TEXTO_NUM = [
    "Viscosidad_a_40°C_cSt", "Penetración_de_Cono_a_25°C_0.1mm",
    "Viscosidad_del_Aceite_Base_a_40°C._cSt", "Indice_de_Viscosidad",
    "Punto_de_Flama_°C", "Punto_de_Gota_°C", "Peso_Específico",
    "Estabilidad_Mecánica_%", "Resistencia_al_Lavado_por_Agua_a_80°C_%",
    "Desgaste_Cuatro_Bolas_mm", "Punto_de_Soldadura_Cuatro_Bolas_kgf",
    "Carga_Timken_Ok_lb",
]

def agregar_limites(df, columnas=COLS_TEXTO_NUM):
    """Para cada columna crea <col>_lo y <col>_hi usando parse_valor."""
    df = df.copy()
    for col in columnas:
        pares = df[col].apply(parse_valor)
        df[col + "_lo"] = pares.str[0]
        df[col + "_hi"] = pares.str[1]
    return df


COL_NOMBRE = "nombre_lubricante"

def validar_entrada(df):
    """Verifica columnas, asegura nombre_lubricante y deja las columnas en orden."""
    df = df.copy()
    faltan = [c for c in COLS_ENTRADA if c not in df.columns]
    if faltan:
        print("Aviso: faltan columnas en la entrada, se tratarán como vacías:", faltan)
        for c in faltan:
            df[c] = np.nan
    sobran = set(df.columns) - set(COLS_ENTRADA) - {COL_NOMBRE}
    if sobran:
        print("Aviso: columnas ignoradas:", sorted(sobran))
    nombres = df[COL_NOMBRE] if COL_NOMBRE in df.columns else pd.Series([pd.NA] * len(df), index=df.index)
    df[COL_NOMBRE] = [str(n).strip() if pd.notna(n) and str(n).strip() else f"Lubricante {i+1}"
                      for i, n in enumerate(nombres)]
    return df[[COL_NOMBRE] + COLS_ENTRADA].reset_index(drop=True)


VACIOS_EQUIV = {"na", "nd", "noaplica", "nodisponible", "sindato", "ninguno", "ninguna"}

def clave(texto):
    """Clave de comparación: minúsculas, sin acentos, solo letras y números."""
    if pd.isna(texto):
        return None
    t = unicodedata.normalize("NFKD", str(texto))
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[^a-z0-9]", "", t.lower())
    return t or None

def estandarizar_categoria(serie, validos, nombre_col="", equivalencias=None):
    """Lleva cada valor a la forma del catálogo. Avisa de lo que no reconoce, sin detenerse."""
    mapa = {clave(v): v for v in validos}
    if equivalencias:
        mapa.update({clave(k): v for k, v in equivalencias.items()})

    def convertir(x):
        k = clave(x)
        if k is None or k in VACIOS_EQUIV:
            return np.nan
        return mapa.get(k, np.nan)

    resultado = serie.map(convertir)
    es_vacio = serie.map(lambda x: clave(x) is None or clave(x) in VACIOS_EQUIV)
    no_rec = serie[~es_vacio & resultado.isna()]
    if len(no_rec):
        print(f"Aviso [{nombre_col}]: no reconocidos -> {no_rec.unique().tolist()} (quedan vacíos)")
    return resultado


MAPA_COLOR = {
    "Negro": "Negro",
    "Beige": "Beige", "Beige Claro": "Beige",
    "Ambar": "Ambar", "Ambar Ligero": "Ambar", "Ambar Claro": "Ambar",
    "Ambar Cristalino": "Ambar", "Ambar-Verdoso": "Ambar",
    "Incoloro": "Incoloro", "Cristalino": "Incoloro",
    "Blanco": "Blanco",
    "Amarillo": "Amarillo", "Amarillo Ligero": "Amarillo", "Amarillo Claro": "Amarillo",
    "Gris": "Gris", "Gris Metalico Aluminio": "Gris",
    "Café": "Cafe", "Café Claro": "Cafe",
    "Verde": "Verde", "Ligero Verde": "Verde",
    "Cobre": "Cobre",
    "Roja": "Rojo", "Rojo": "Rojo",
    "Azul": "Azul",
}
COLORES_FAMILIA = sorted(set(MAPA_COLOR.values()))

NO_NSF = VACIOS_EQUIV | {"no", "none", "0", "false"}

def es_grado_alimenticio(serie):
    """1 si hay un registro NSF, 0 si está vacío o dice 'No', 'N/A', '-', etc."""
    def f(x):
        k = clave(x)
        return 0 if (k is None or k in NO_NSF) else 1
    return serie.map(f).astype(int)



COLS_CATEGORIAS = ["Familia", "Aceite_Base", "Espesante", "Corrosión_al_Cobre"]
COLS_NUM_DIRECTAS = ["Grado_ISO_VG", "Viscosidad_a_100°C_cSt", "Punto_de_Congelamiento_°C",
                     "Grado_NLGI_Consistencia", "Factor_de_Velocidad",
                     "Temperatura_de_Servicio_°C_min", "Temperatura_de_Servicio_°C_max"]

def valores_validos(catalogo):
    """Valores únicos de cada categoría, leídos del catálogo limpio."""
    return {c: catalogo[c].dropna().unique().tolist() for c in COLS_CATEGORIAS}

def forzar_numericas(df, columnas=COLS_NUM_DIRECTAS):
    """Convierte a número; lo que no se pueda queda vacío y se avisa."""
    df = df.copy()
    for col in columnas:
        num = pd.to_numeric(df[col], errors="coerce")
        raros = df[col][df[col].notna() & num.isna()]
        if len(raros):
            print(f"Aviso [{col}]: no numéricos -> {raros.unique().tolist()} (quedan vacíos)")
        df[col] = num
    return df

def preparar_entrada(df, validos):
    """Toda la Parte 2: de la salida cruda del compañero a una tabla lista para comparar."""
    df = validar_entrada(df)
    df = forzar_numericas(df)
    for c in COLS_CATEGORIAS:
        df[c] = estandarizar_categoria(df[c], validos[c], c)
    df["Color_Familia"] = estandarizar_categoria(
        df["Color"], COLORES_FAMILIA, "Color", equivalencias=MAPA_COLOR)
    df["Es_Grado_Alimenticio"] = es_grado_alimenticio(df["Registro_NSF"])
    return agregar_limites(df)