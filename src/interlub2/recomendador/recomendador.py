import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from interlub2.limpieza.funciones import clave, COL_NOMBRE

PESO_EXACTA = 3      # etiqueta "Categoría"
PESO_FLEXIBLE = 2    # etiquetas "... - Flexible"
PESO_BAJA = 1        # etiquetas "... - Relevancia baja"

FILTROS = ["Familia", "Es_Grado_Alimenticio"]   # obligatorios, no pesan: filtran

CATEGORICAS = {
    "Aceite_Base": PESO_EXACTA,
    "Espesante": PESO_EXACTA,
    "Grado_NLGI_Consistencia": PESO_EXACTA,
    "Corrosión_al_Cobre": PESO_EXACTA,
    "Color_Familia": PESO_BAJA,  
}



NUMERICAS = {
    "Grado_ISO_VG": PESO_FLEXIBLE,
    "Viscosidad_a_100°C_cSt": PESO_BAJA,
    "Punto_de_Congelamiento_°C": PESO_BAJA,
    "Factor_de_Velocidad": PESO_BAJA,
    "Temperatura_de_Servicio_°C_min": PESO_BAJA,
    "Temperatura_de_Servicio_°C_max": PESO_BAJA,
}

# Numéricas con rango (columnas _lo y _hi)
RANGOS = {
    "Viscosidad_a_40°C_cSt": PESO_FLEXIBLE,
    "Penetración_de_Cono_a_25°C_0.1mm": PESO_FLEXIBLE,
    "Viscosidad_del_Aceite_Base_a_40°C._cSt": PESO_FLEXIBLE,
    "Indice_de_Viscosidad": PESO_FLEXIBLE,
    "Punto_de_Flama_°C": PESO_FLEXIBLE,
    "Punto_de_Gota_°C": PESO_FLEXIBLE,
    "Peso_Específico": PESO_BAJA,
    "Estabilidad_Mecánica_%": PESO_BAJA,
    "Resistencia_al_Lavado_por_Agua_a_80°C_%": PESO_BAJA,
    "Desgaste_Cuatro_Bolas_mm": PESO_BAJA,
    "Punto_de_Soldadura_Cuatro_Bolas_kgf": PESO_BAJA,
    "Carga_Timken_Ok_lb": PESO_BAJA,
}

def columnas_necesarias():
    return (FILTROS + list(CATEGORICAS) + list(NUMERICAS)
            + [c + s for c in RANGOS for s in ("_lo", "_hi")])

def revisar_config(catalogo, entrada):
    for nombre, df in [("catálogo", catalogo), ("entrada", entrada)]:
        print(nombre, "-> faltan:", [c for c in columnas_necesarias() if c not in df.columns])



N_BINS = 5

def valores_finitos(df, var):
    """Valores numéricos finitos de una variable (puntual o con rango)."""
    if var in RANGOS:
        v = pd.concat([df[var + "_lo"], df[var + "_hi"]])
    else:
        v = df[var]
    return v.replace([np.inf, -np.inf], np.nan).dropna()

def calcular_cortes(catalogo, n_bins=N_BINS):
    """Cortes por cuantiles de cada variable numérica, por separado para cada familia."""
    cortes = {}
    for fam, g in catalogo.groupby("Familia"):
        cortes[fam] = {}
        for var in list(NUMERICAS) + list(RANGOS):
            v = valores_finitos(g, var)
            if v.nunique() < 2:
                cortes[fam][var] = []          # sin datos suficientes en esta familia
            else:
                q = np.quantile(v, np.linspace(0, 1, n_bins + 1)[1:-1])
                cortes[fam][var] = np.unique(q).tolist()
    return cortes


def a_token(valor):
    """Convierte un valor en un fragmento de palabra sin espacios ni símbolos."""
    if isinstance(valor, (int, float, np.integer, np.floating)):
        return f"{valor:g}".replace(".", "p").replace("-", "m")   # 2.0 -> "2", 0.5 -> "0p5"
    return clave(valor)

def tramo(cortes_var, x):
    """Número de tramo (0, 1, 2…) al que pertenece el valor x."""
    return int(np.searchsorted(cortes_var, x, side="right"))

def fila_a_sopa(fila, cortes, repetir=True):
    """Convierte un lubricante en su texto de palabras. repetir=False: cada palabra una sola vez."""
    palabras = []
    n = lambda peso: peso if repetir else 1
    for var, peso in CATEGORICAS.items():
        v = fila.get(var)
        if pd.notna(v):
            palabras += [f"{clave(var)}_{a_token(v)}"] * n(peso)
    cortes_fam = cortes.get(fila.get("Familia"), {})
    for var, peso in NUMERICAS.items():
        v, c = fila.get(var), cortes_fam.get(var, [])
        if pd.notna(v) and c:
            palabras += [f"{clave(var)}_t{tramo(c, v)}"] * n(peso)
    for var, peso in RANGOS.items():
        lo, hi, c = fila.get(var + "_lo"), fila.get(var + "_hi"), cortes_fam.get(var, [])
        if pd.notna(lo) and pd.notna(hi) and c:
            for t in range(tramo(c, lo), tramo(c, hi) + 1):
                palabras += [f"{clave(var)}_t{t}"] * n(peso)
    return " ".join(palabras)

def construir_sopa(df, cortes, repetir=True):
    return df.apply(lambda fila: fila_a_sopa(fila, cortes, repetir), axis=1)



def candidatos(consulta, catalogo):
    """Filtros obligatorios: misma Familia y, si la consulta es grado alimenticio, solo grado alimenticio."""
    if pd.isna(consulta["Familia"]):
        print("Aviso: la entrada no trae Familia; se busca en todo el catálogo")
        m = pd.Series(True, index=catalogo.index)
    else:
        m = catalogo["Familia"] == consulta["Familia"]
    if consulta["Es_Grado_Alimenticio"] == 1:
        m = m & (catalogo["Es_Grado_Alimenticio"] == 1)
    return m

def ajustar_conteo(catalogo, cortes):
    vect = CountVectorizer(token_pattern=r"\S+", lowercase=False)
    matriz = vect.fit_transform(construir_sopa(catalogo, cortes))
    return vect, matriz

def rankear(sim, consulta, catalogo, k=5, extras=None):
    """Aplica los filtros, ordena por similitud y devuelve los k mejores (con similitud > 0)."""
    mascara = candidatos(consulta, catalogo).to_numpy()
    sim = np.where(mascara, sim, -1.0)                 # los excluidos nunca entran al top
    orden = [i for i in np.argsort(-sim, kind="stable")[:k] if sim[i] > 0]
    res = catalogo.iloc[orden][["CodigoProducto", "Familia", "Aceite_Base"]].copy()
    res["similitud"] = sim[orden].round(4)
    for nombre, arr in (extras or {}).items():
        res[nombre] = np.round(arr[orden], 4)
    return res


def recomendar_conteo(consulta, catalogo, cortes, vect, matriz, k=5):
    vec_q = vect.transform([fila_a_sopa(consulta, cortes)])
    return rankear(cosine_similarity(vec_q, matriz).ravel(), consulta, catalogo, k)

#2do rec
PESO_POR_VARIABLE = {clave(v): p for d in (CATEGORICAS, NUMERICAS, RANGOS) for v, p in d.items()}

def ajustar_ponderado(catalogo, cortes):
    vect = CountVectorizer(token_pattern=r"\S+", lowercase=False, binary=True)
    X = vect.fit_transform(construir_sopa(catalogo, cortes, repetir=False))
    raiz_w = np.sqrt([PESO_POR_VARIABLE[t.split("_")[0]] for t in vect.get_feature_names_out()])
    return vect, raiz_w, X.multiply(raiz_w).tocsr()

def recomendar_ponderado(consulta, catalogo, cortes, vect, raiz_w, matriz, k=5):
    vec_q = vect.transform([fila_a_sopa(consulta, cortes, repetir=False)]).multiply(raiz_w).tocsr()
    return rankear(cosine_similarity(vec_q, matriz).ravel(), consulta, catalogo, k)

#3er rec
VARS_LOG = ["Grado_ISO_VG", "Viscosidad_a_100°C_cSt", "Viscosidad_a_40°C_cSt",
            "Viscosidad_del_Aceite_Base_a_40°C._cSt"]

def transformar(var, x):
    """Aplica logaritmo a las viscosidades; deja el resto igual."""
    if var in VARS_LOG:
        return np.log10(np.clip(x, 1e-9, None))
    return x

def calcular_escalas(catalogo, p_bajo=5, p_alto=95):
    """Escala de cada variable numérica por familia (percentil 95 menos percentil 5)."""
    escalas = {}
    for fam, g in catalogo.groupby("Familia"):
        escalas[fam] = {}
        for var in list(NUMERICAS) + list(RANGOS):
            v = transformar(var, valores_finitos(g, var))
            if len(v) < 2:
                escalas[fam][var] = np.nan
                continue
            esc = np.percentile(v, p_alto) - np.percentile(v, p_bajo)
            if esc == 0:                          # más del 90% comparte valor: uso el rango completo
                esc = v.max() - v.min()
            escalas[fam][var] = esc if esc > 0 else np.nan   # sin variación: no sirve para comparar
    return escalas

ALFA = 0.5    # castigo por datos faltantes en el candidato (0 = ninguno, 1 = máximo)

def similitud_gower(consulta, catalogo, escalas, alfa=ALFA):
    """Devuelve (similitud, cobertura) de la consulta contra cada fila del catálogo."""
    n = len(catalogo)
    esc = escalas.get(consulta["Familia"], {})
    suma_pesos, suma_sim, peso_consulta = np.zeros(n), np.zeros(n), 0.0

    with np.errstate(invalid="ignore", divide="ignore"):
        # Categorías: 1 si coinciden, 0 si no
        for var, peso in CATEGORICAS.items():
            q = consulta.get(var)
            if pd.isna(q):
                continue
            peso_consulta += peso
            c = catalogo[var]
            ambos = c.notna().to_numpy()
            parecido = (c == q).to_numpy().astype(float)
            suma_pesos += peso * ambos
            suma_sim += peso * ambos * parecido

        # Números de un solo valor: 1 - distancia/escala
        for var, peso in NUMERICAS.items():
            q, escala = consulta.get(var), esc.get(var, np.nan)
            if pd.isna(q) or pd.isna(escala):
                continue
            peso_consulta += peso
            c = catalogo[var].to_numpy(dtype=float)
            ambos = ~np.isnan(c)
            d = np.abs(transformar(var, c) - transformar(var, q))
            parecido = np.nan_to_num(1 - np.clip(d / escala, 0, 1))
            suma_pesos += peso * ambos
            suma_sim += peso * ambos * parecido

        # Rangos: la distancia es el hueco entre los dos intervalos (0 si se traslapan)
        for var, peso in RANGOS.items():
            qlo, qhi, escala = consulta.get(var + "_lo"), consulta.get(var + "_hi"), esc.get(var, np.nan)
            if pd.isna(qlo) or pd.isna(qhi) or pd.isna(escala):
                continue
            peso_consulta += peso
            clo = catalogo[var + "_lo"].to_numpy(dtype=float)
            chi = catalogo[var + "_hi"].to_numpy(dtype=float)
            ambos = ~(np.isnan(clo) | np.isnan(chi))
            hueco = np.maximum.reduce([transformar(var, qlo) - transformar(var, chi),
                                       transformar(var, clo) - transformar(var, qhi),
                                       np.zeros(n)])
            parecido = np.nan_to_num(1 - np.clip(hueco / escala, 0, 1))
            suma_pesos += peso * ambos
            suma_sim += peso * ambos * parecido

        if peso_consulta == 0:
            print("Aviso: la entrada no trae variables comparables; no se puede calcular Gower")
            return np.zeros(n), np.zeros(n)
        gower = np.where(suma_pesos > 0, suma_sim / np.where(suma_pesos > 0, suma_pesos, 1), 0.0)
        cobertura = suma_pesos / peso_consulta
    return gower * cobertura ** alfa, cobertura

def recomendar_gower(consulta, catalogo, escalas, k=5, alfa=ALFA):
    sim, cob = similitud_gower(consulta, catalogo, escalas, alfa)
    return rankear(sim, consulta, catalogo, k, extras={"cobertura": cob})


METODOS = {
    "Conteo + coseno (CountVectorizer)": "conteo",
    "Coseno ponderado": "ponderado",
    "Gower": "gower",
}

def preparar_modelo(catalogo):
    """Calcula una sola vez todo lo que dependen del catálogo."""
    cortes = calcular_cortes(catalogo)
    vect, matriz = ajustar_conteo(catalogo, cortes)
    vect_p, raiz_w, matriz_p = ajustar_ponderado(catalogo, cortes)
    return {"cortes": cortes, "vect": vect, "matriz": matriz,
            "vect_p": vect_p, "raiz_w": raiz_w, "matriz_p": matriz_p,
            "escalas": calcular_escalas(catalogo)}

def recomendar_una(consulta, catalogo, modelo, metodo, k=5):
    sim_gower, cobertura = similitud_gower(consulta, catalogo, modelo["escalas"])
    if metodo == "conteo":
        vec_q = modelo["vect"].transform([fila_a_sopa(consulta, modelo["cortes"])])
        sim = cosine_similarity(vec_q, modelo["matriz"]).ravel()
    elif metodo == "ponderado":
        vec_q = modelo["vect_p"].transform(
            [fila_a_sopa(consulta, modelo["cortes"], repetir=False)]).multiply(modelo["raiz_w"]).tocsr()
        sim = cosine_similarity(vec_q, modelo["matriz_p"]).ravel()
    elif metodo == "gower":
        sim = sim_gower
    else:
        raise ValueError(f"Método desconocido: {metodo}. Opciones: {list(METODOS.values())}")
    return rankear(sim, consulta, catalogo, k, extras={"cobertura": cobertura})

def recomendar(entrada, catalogo, modelo, metodo="conteo", k=5):
    """Top-k recomendaciones para cada lubricante de la entrada."""
    tablas = []
    for _, consulta in entrada.iterrows():
        nombre = consulta[COL_NOMBRE]
        res = recomendar_una(consulta, catalogo, modelo, metodo, k)
        if len(res) == 0:
            print(f"Aviso [{nombre}]: sin recomendaciones (nada en común con el catálogo)")
            continue
        if len(res) < k:
            print(f"Aviso [{nombre}]: solo hay {len(res)} recomendaciones disponibles")
        res.insert(0, "posicion", range(1, len(res) + 1))
        res.insert(0, COL_NOMBRE, nombre)
        tablas.append(res)
    columnas = [COL_NOMBRE, "posicion", "CodigoProducto", "Familia", "Aceite_Base", "similitud", "cobertura"]
    return pd.concat(tablas, ignore_index=True) if tablas else pd.DataFrame(columns=columnas)