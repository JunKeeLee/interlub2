"""
modificaciones.py
=================
Parte 3 del recomendador de grasas (Interlub): qué modificar para parecerse a las
grasas recomendadas, y regresión lineal para estimar/simular una variable.

Se conecta DESPUÉS de recomendador.py y usa sus mismas listas y criterios
(CATEGORICAS, NUMERICAS, RANGOS, pesos, escalas por familia, logaritmo en viscosidades).

Uso típico:
    from interlub2.limpieza import preparar_entrada, valores_validos
    from interlub2.recomendador import preparar_modelo
    from interlub2.diferencias import analizar, imprimir_reporte

    modelo   = preparar_modelo(catalogo)
    consulta = entrada.iloc[0]                       # una fila de preparar_entrada(...)
    res      = analizar(consulta, catalogo, modelo, metodo="gower", k=5,
                        n_vars=5, objetivo="Punto_de_Gota_°C")
    imprimir_reporte(res)
"""

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from interlub2.recomendador.recomendador import CATEGORICAS, NUMERICAS, RANGOS, transformar, recomendar_una

COLS_MOD = ["variable", "tipo", "peso", "valor_usuario", "valor_interlub", "accion",
            "magnitud", "cambio_pct", "valor_destino", "dif_normalizada", "puntaje",
            "sugerencia"]


# ======================================================================
# Utilidades
# ======================================================================
def _f(x):
    """A float; si no se puede (vacío, texto), NaN."""
    try:
        return float(x)
    except (TypeError, ValueError):
        return np.nan


def _fmt(x):
    """Texto legible para un valor (números sin ceros de sobra)."""
    if isinstance(x, (int, float, np.integer, np.floating)):
        return f"{x:.2f}".rstrip("0").rstrip(".")      # 2 decimales máx., sin notación científica
    return str(x)


def _fmt_rango(lo, hi):
    """(220, 250) -> '220 a 250'; (240, 240) -> '240'; (200, inf) -> '>200'; (-inf, 5) -> '<5'."""
    if lo == hi:
        return _fmt(lo)
    if np.isinf(hi) and np.isfinite(lo):
        return f">{_fmt(lo)}"
    if np.isinf(lo) and np.isfinite(hi):
        return f"<{_fmt(hi)}"
    return f"{_fmt(lo)} a {_fmt(hi)}"


# ======================================================================
# 1. Diferencias entre la grasa del usuario y una grasa de Interlub
# ======================================================================
def diferencias_grasa(consulta, ref, escalas, n_vars=5):
    """
    Compara la consulta con UNA grasa de referencia y devuelve las n_vars variables
    que más conviene modificar.

    Criterio de orden (consistente con Gower del recomendador):
        puntaje = peso * min(diferencia / escala, 1)
    es decir, cuánta similitud pierde cada variable, ya ponderada por su importancia.

    - Categóricas: si son distintas, se sugiere "cambiar".
    - Numéricas puntuales: diferencia entre valores (con log en viscosidades).
    - Rangos (_lo/_hi): la distancia es el HUECO entre los dos intervalos;
      si se traslapan no hay nada que modificar.
    """
    esc = escalas.get(consulta.get("Familia"), {})
    filas = []

    # ---- Categóricas -------------------------------------------------
    for var, peso in CATEGORICAS.items():
        u, c = consulta.get(var), ref.get(var)
        if pd.notna(u) and pd.notna(c) and u != c:
            filas.append({
                "variable": var, "tipo": "categórica", "peso": peso,
                "valor_usuario": _fmt(u), "valor_interlub": _fmt(c),
                "accion": "cambiar", "magnitud": np.nan, "cambio_pct": np.nan,
                "valor_destino": _f(c),            # solo si es numérica (p. ej. NLGI)
                "dif_normalizada": 1.0, "puntaje": float(peso),
                "sugerencia": f"Cambiar de {_fmt(u)} a {_fmt(c)}",
            })

    # ---- Numéricas puntuales -----------------------------------------
    for var, peso in NUMERICAS.items():
        u, c, escala = _f(consulta.get(var)), _f(ref.get(var)), esc.get(var, np.nan)
        if np.isnan(u) or np.isnan(c) or pd.isna(escala) or u == c:
            continue
        d_norm = abs(transformar(var, c) - transformar(var, u)) / escala
        mag = abs(c - u)
        filas.append({
            "variable": var, "tipo": "numérica", "peso": peso,
            "valor_usuario": _fmt(u), "valor_interlub": _fmt(c),
            "accion": "aumentar" if c > u else "disminuir",
            "magnitud": mag,
            "cambio_pct": (c - u) / abs(u) * 100 if u != 0 else np.nan,
            "valor_destino": c,
            "dif_normalizada": d_norm, "puntaje": peso * min(d_norm, 1.0),
            "sugerencia": f"{'Aumentar' if c > u else 'Disminuir'} de {_fmt(u)} a {_fmt(c)}",
        })

    # ---- Rangos ------------------------------------------------------
    for var, peso in RANGOS.items():
        qlo, qhi = _f(consulta.get(var + "_lo")), _f(consulta.get(var + "_hi"))
        clo, chi = _f(ref.get(var + "_lo")), _f(ref.get(var + "_hi"))
        escala = esc.get(var, np.nan)
        if np.isnan([qlo, qhi, clo, chi]).any() or pd.isna(escala):
            continue
        with np.errstate(invalid="ignore"):
            # nan aparece solo con inf - inf (dos rangos abiertos del mismo lado): se traslapan
            sube = np.nan_to_num(transformar(var, clo) - transformar(var, qhi),
                                 nan=-np.inf, posinf=np.inf, neginf=-np.inf)
            baja = np.nan_to_num(transformar(var, qlo) - transformar(var, chi),
                                 nan=-np.inf, posinf=np.inf, neginf=-np.inf)
        hueco = max(sube, baja, 0.0)
        if hueco <= 0:                      # intervalos traslapados: no hay que modificar
            continue

        if sube > 0:                        # el rango de Interlub está por encima
            accion, desde, hasta = "aumentar", qhi, clo
            mag = clo - qhi
        else:                               # el rango de Interlub está por debajo
            accion, desde, hasta = "disminuir", qlo, chi
            mag = qlo - chi
        signo = 1 if accion == "aumentar" else -1
        v_int = _fmt_rango(clo, chi)
        ref_txt = f"valor de Interlub: {v_int}" if clo == chi else f"rango de Interlub: {v_int}"
        filas.append({
            "variable": var, "tipo": "rango", "peso": peso,
            "valor_usuario": _fmt_rango(qlo, qhi), "valor_interlub": v_int,
            "accion": accion, "magnitud": mag,
            "cambio_pct": signo * mag / abs(desde) * 100 if desde != 0 else np.nan,
            "valor_destino": hasta,
            "dif_normalizada": hueco / escala, "puntaje": peso * min(hueco / escala, 1.0),
            "sugerencia": f"{accion.capitalize()} de {_fmt(desde)} a {_fmt(hasta)} ({ref_txt})",
        })

    if not filas:
        return pd.DataFrame(columns=COLS_MOD)
    df = pd.DataFrame(filas, columns=COLS_MOD)
    return (df.sort_values(["puntaje", "dif_normalizada"], ascending=False)
              .head(n_vars).reset_index(drop=True))


def modificaciones_recomendadas(consulta, catalogo, recomendaciones, escalas, n_vars=5):
    """Corre diferencias_grasa() para CADA grasa recomendada (tabla que devuelve recomendar_una)."""
    tablas = []
    for pos, (_, rec) in enumerate(recomendaciones.iterrows(), start=1):
        ref = catalogo[catalogo["CodigoProducto"] == rec["CodigoProducto"]].iloc[0]
        t = diferencias_grasa(consulta, ref, escalas, n_vars)
        if t.empty:
            continue
        t.insert(0, "similitud", rec["similitud"])
        t.insert(0, "CodigoProducto", rec["CodigoProducto"])
        t.insert(0, "posicion", pos)
        tablas.append(t)
    cols = ["posicion", "CodigoProducto", "similitud"] + COLS_MOD
    return pd.concat(tablas, ignore_index=True) if tablas else pd.DataFrame(columns=cols)


# ======================================================================
# 2. Regresión lineal multivariada
# ======================================================================
# Predictores posibles: todas las variables numéricas del recomendador
# (los rangos se resumen con su punto medio) + NLGI, que es un número ordinal.
VARS_NLGI = ["Grado_NLGI_Consistencia"]
PREDICTORES_REGRESION = list(NUMERICAS) + list(RANGOS) + VARS_NLGI


def _valor_rango(lo, hi):
    """Punto medio de un rango; si es abierto (>x, <x) usa el límite finito."""
    lo, hi = _f(lo), _f(hi)
    if np.isfinite(lo) and np.isfinite(hi):
        return (lo + hi) / 2
    if np.isfinite(lo):
        return lo
    if np.isfinite(hi):
        return hi
    return np.nan


def tabla_numerica(df):
    """Una columna numérica por variable (rangos -> punto medio). Los vacíos quedan NaN."""
    out = pd.DataFrame(index=df.index)
    for var in list(NUMERICAS) + VARS_NLGI:
        out[var] = df[var].map(_f)
    for var in RANGOS:
        out[var] = [_valor_rango(lo, hi) for lo, hi in zip(df[var + "_lo"], df[var + "_hi"])]
    return out


def entrenar_regresion(catalogo, objetivo, familia=None, predictores=None,
                       max_predictores=6, umbral_colinealidad=0.85):
    """
    Entrena:  objetivo = b0 + b1*x1 + b2*x2 + ...

    - familia: si se da, entrena solo con las grasas de esa familia (propiedades comparables).
    - predictores: lista opcional; por defecto se usan todas las numéricas disponibles y se
      conservan las max_predictores más correlacionadas con el objetivo.
    - Se evitan predictores casi duplicados (correlación entre ellos > umbral_colinealidad),
      porque con variables redundantes los coeficientes se vuelven inestables.
    - Las métricas (R², MAE) salen de validación cruzada: el modelo predice grasas que no vio.
    """
    datos = catalogo if familia is None else catalogo[catalogo["Familia"] == familia]
    T = tabla_numerica(datos)
    if objetivo not in T.columns:
        raise ValueError(f"'{objetivo}' no es una variable numérica del recomendador.")

    T = T[T[objetivo].notna()]                       # sin valor objetivo no hay de dónde aprender
    y = T[objetivo]
    cand = [p for p in (predictores or PREDICTORES_REGRESION)
            if p != objetivo and p in T.columns
            and T[p].notna().mean() >= 0.5 and T[p].nunique() > 1]

    max_p = min(max_predictores, len(y) // 5)        # regla práctica: ~5 grasas por predictor
    if len(y) < 15 or max_p < 1 or not cand:
        raise ValueError(f"Datos insuficientes para entrenar ({len(y)} grasas con '{objetivo}').")

    medianas = T[cand].median()
    X = T[cand].fillna(medianas)
    corr = X.corrwith(y).abs().dropna().sort_values(ascending=False)
    entre = X.corr().abs()
    pred = []
    for v in corr.index:                              # greedy: del más al menos correlacionado
        if len(pred) >= max_p:
            break
        if all(entre.loc[v, p] < umbral_colinealidad for p in pred):
            pred.append(v)
    X = X[pred]

    modelo = make_pipeline(StandardScaler(), LinearRegression())
    y_cv = cross_val_predict(modelo, X, y, cv=min(5, len(y)))
    r2, mae = r2_score(y, y_cv), mean_absolute_error(y, y_cv)

    modelo.fit(X, y)
    sc, reg = modelo.named_steps["standardscaler"], modelo.named_steps["linearregression"]
    coef = pd.DataFrame({
        "variable": pred,
        "coeficiente": reg.coef_ / sc.scale_,              # unidades originales
        "coef_estandarizado": reg.coef_,                    # comparable entre variables
    }).sort_values("coef_estandarizado", key=np.abs, ascending=False).reset_index(drop=True)

    return {"modelo": modelo, "objetivo": objetivo, "predictores": pred,
            "medianas": medianas[pred], "coeficientes": coef,
            "r2_cv": r2, "mae_cv": mae, "n": len(y), "familia": familia}


def predecir_variable(info, grasa):
    """Estima la variable objetivo de una grasa (Series). Predictor vacío -> mediana del catálogo."""
    fila = tabla_numerica(pd.DataFrame([grasa])).iloc[0]
    fila = fila.reindex(info["predictores"]).fillna(info["medianas"]).astype(float)
    return float(info["modelo"].predict(fila.to_frame().T)[0])


def simular_modificacion(info, consulta, mods):
    """
    Aplica a la consulta los cambios sugeridos (valor_destino) y estima cómo cambiaría
    la variable objetivo. 'mods' = modificaciones de UNA grasa recomendada.
    """
    modificada = consulta.copy().astype(object)
    aplicadas = []
    for _, f in mods.iterrows():
        v = f["variable"]
        if v not in info["predictores"] or pd.isna(f["valor_destino"]):
            continue
        if v in RANGOS:
            modificada[v + "_lo"] = modificada[v + "_hi"] = f["valor_destino"]
        else:
            modificada[v] = f["valor_destino"]
        aplicadas.append(v)

    antes, despues = predecir_variable(info, consulta), predecir_variable(info, modificada)
    return {"variables_modificadas": ", ".join(aplicadas),
            "prediccion_antes": antes, "prediccion_despues": despues,
            "cambio_estimado": despues - antes}


# ======================================================================
# 3. Pipeline completo
# ======================================================================
def analizar(consulta, catalogo, modelo, metodo="gower", k=5, n_vars=5, objetivo=None):
    """
    1) top-k grasas recomendadas  2) top n_vars variables a modificar para cada una
    3) (opcional) regresión sobre 'objetivo' y simulación del efecto de los cambios.
    """
    recs = recomendar_una(consulta, catalogo, modelo, metodo, k)
    mods = modificaciones_recomendadas(consulta, catalogo, recs, modelo["escalas"], n_vars)
    res = {"recomendaciones": recs, "modificaciones": mods,
           "regresion": None, "simulaciones": pd.DataFrame()}

    if objetivo:
        fam = consulta.get("Familia")
        try:
            info = entrenar_regresion(catalogo, objetivo, familia=fam if pd.notna(fam) else None)
        except ValueError as e:
            print(f"Aviso: no se pudo entrenar la regresión -> {e}")
            return res
        res["regresion"] = info
        sims = []
        for cod, g in mods.groupby("CodigoProducto", sort=False):
            s = simular_modificacion(info, consulta, g)
            s["CodigoProducto"] = cod
            sims.append(s)
        res["simulaciones"] = pd.DataFrame(sims)
    return res


def imprimir_reporte(res):
    print("=== Grasas recomendadas ===")
    print(res["recomendaciones"].to_string(index=False))

    for cod, g in res["modificaciones"].groupby("CodigoProducto", sort=False):
        print(f"\n--- Para parecerse a {cod} (similitud {g['similitud'].iloc[0]}) ---")
        for _, f in g.iterrows():
            print(f"  * {f['variable']}: {f['sugerencia']}")

    info = res["regresion"]
    if info:
        alcance = f" (familia {info['familia']})" if info["familia"] else ""
        print(f"\n=== Regresión lineal para estimar: {info['objetivo']}{alcance} ===")
        print(f"Grasas usadas: {info['n']} | R² (validación cruzada): {info['r2_cv']:.3f} "
              f"| MAE: {info['mae_cv']:.2f}")
        print(info["coeficientes"].round(4).to_string(index=False))
        if not res["simulaciones"].empty:
            print("\nEfecto estimado de aplicar los cambios sugeridos:")
            print(res["simulaciones"].round(2).to_string(index=False))
