import io
import html
from pathlib import Path
import contextlib

import numpy as np
import pandas as pd
import streamlit as st

from interlub2.limpieza.funciones import (COL_NOMBRE, COLS_ENTRADA, COLS_TEXTO_NUM, COLORES_FAMILIA,
                       parse_valor, preparar_entrada, valores_validos)
from interlub2.recomendador.recomendador import preparar_modelo, recomendar, METODOS
from interlub2.diferencias.modificaciones import (analizar, simular_modificacion, tabla_numerica,
                            predecir_variable, PREDICTORES_REGRESION)

K = 5
# Catálogo de Interlub: confidencial, vive cifrado en DVC (ver README de la raíz)
RUTA_CATALOGO = (Path(__file__).resolve().parents[1]
                 / "data" / "processed" / "interlub" / "catalogo_lubricantes_limpio.csv")
TODOS = -1  # valor especial del selector: recomendar para todos los productos de la ficha
SIN_OBJETIVO = "(ninguna)"  # opción del selector de regresión: no estimar ninguna variable

MODO_PDF = "📄 Subir ficha técnica (PDF)"
MODO_MANUAL = "✍️ Capturar manualmente"


# ---------------------------------------------------------------------------
# Etiquetas legibles y secciones del cuestionario (las 25 variables de Interlub)
# ---------------------------------------------------------------------------
ETIQUETAS = {
    "Familia": "Familia",
    "Aceite_Base": "Aceite base",
    "Espesante": "Espesante",
    "Grado_ISO_VG": "Grado ISO VG",
    "Viscosidad_a_40°C_cSt": "Viscosidad a 40 °C (cSt)",
    "Viscosidad_a_100°C_cSt": "Viscosidad a 100 °C (cSt)",
    "Indice_de_Viscosidad": "Índice de viscosidad",
    "Punto_de_Flama_°C": "Punto de flama (°C)",
    "Punto_de_Congelamiento_°C": "Punto de congelamiento (°C)",
    "Peso_Específico": "Peso específico",
    "Grado_NLGI_Consistencia": "Grado NLGI",
    "Penetración_de_Cono_a_25°C_0.1mm": "Penetración trabajada a 25 °C (0.1 mm)",
    "Estabilidad_Mecánica_%": "Estabilidad mecánica (%)",
    "Viscosidad_del_Aceite_Base_a_40°C._cSt": "Viscosidad del aceite base a 40 °C (cSt)",
    "Punto_de_Gota_°C": "Punto de gota (°C)",
    "Resistencia_al_Lavado_por_Agua_a_80°C_%": "Lavado por agua a 80 °C (%)",
    "Factor_de_Velocidad": "Factor de velocidad (n·dm)",
    "Desgaste_Cuatro_Bolas_mm": "Desgaste cuatro bolas (mm)",
    "Punto_de_Soldadura_Cuatro_Bolas_kgf": "Punto de soldadura cuatro bolas (kgf)",
    "Carga_Timken_Ok_lb": "Carga Timken OK (lb)",
    "Corrosión_al_Cobre": "Corrosión al cobre",
    "Registro_NSF": "Registro NSF",
    "Temperatura_de_Servicio_°C_min": "Temperatura mínima de servicio (°C)",
    "Temperatura_de_Servicio_°C_max": "Temperatura máxima de servicio (°C)",
    "Color": "Color",
}

SECCIONES = {
    "Identificación": ["Familia", "Registro_NSF", "Color"],
    "Composición": ["Aceite_Base", "Espesante", "Grado_NLGI_Consistencia", "Grado_ISO_VG"],
    "Viscosidad": ["Viscosidad_del_Aceite_Base_a_40°C._cSt", "Viscosidad_a_40°C_cSt",
                   "Viscosidad_a_100°C_cSt", "Indice_de_Viscosidad"],
    "Propiedades físicas": ["Penetración_de_Cono_a_25°C_0.1mm", "Punto_de_Gota_°C",
                            "Punto_de_Flama_°C", "Punto_de_Congelamiento_°C",
                            "Peso_Específico", "Estabilidad_Mecánica_%"],
    "Desempeño": ["Desgaste_Cuatro_Bolas_mm", "Punto_de_Soldadura_Cuatro_Bolas_kgf",
                  "Carga_Timken_Ok_lb", "Resistencia_al_Lavado_por_Agua_a_80°C_%",
                  "Corrosión_al_Cobre", "Factor_de_Velocidad"],
    "Temperatura de servicio": ["Temperatura_de_Servicio_°C_min", "Temperatura_de_Servicio_°C_max"],
}
# Cada una de las 25 variables aparece exactamente una vez en el cuestionario
assert sorted(c for cols in SECCIONES.values() for c in cols) == sorted(COLS_ENTRADA)
assert set(ETIQUETAS) == set(COLS_ENTRADA)

AYUDAS = {
    "Familia": "Obligatoria: el recomendador solo compara contra productos de la misma familia.",
    "Registro_NSF": "Si es grado alimenticio, solo se recomiendan grasas con registro NSF.",
    "Viscosidad_del_Aceite_Base_a_40°C._cSt": "En grasas, la viscosidad a 40 °C de la ficha casi siempre es la del aceite base: va aquí.",
    "Viscosidad_a_40°C_cSt": "Para aceites. En grasas normalmente se deja vacía.",
    "Penetración_de_Cono_a_25°C_0.1mm": "Penetración trabajada (60 golpes).",
    "Resistencia_al_Lavado_por_Agua_a_80°C_%": "Solo ASTM D1264. El 'water spray-off' (D4049) es otra prueba.",
    "Estabilidad_Mecánica_%": "Solo si la ficha da un porcentaje explícito.",
    "Punto_de_Soldadura_Cuatro_Bolas_kgf": "La carga de soldadura, no una carga 'pasa'.",
}

NSF_OPCIONES = ["H1", "H2", "HT1", "3H"]
NOMBRES_COLOR = {"Ambar": "Ámbar", "Cafe": "Café"}
EJEMPLO_RANGO = "Ej. 220 · 265 - 295 · > 300"

# ---------------------------------------------------------------------------
# Iconos (solo decoración): trazos SVG simples, se colorean con CSS
# ---------------------------------------------------------------------------
ICONOS = {
    "gota": '<path d="M12 2.7C12 2.7 5 10 5 14.5a7 7 0 0 0 14 0C19 10 12 2.7 12 2.7z"/>',
    "ficha": '<path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/>'
             '<path d="M14 3v6h6"/><path d="M8 13h8M8 17h5"/>',
    "chispa": '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/>'
              '<path d="M19 15l.7 2.3L22 18l-2.3.7L19 21l-.7-2.3L16 18l2.3-.7z"/>',
    "diana": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5"/>',
    "termometro": '<path d="M14 14.8V4a2 2 0 0 0-4 0v10.8a4 4 0 1 0 4 0z"/>',
    "matraz": '<path d="M9 3h6M10 3v6L4.5 18.5A1.7 1.7 0 0 0 6 21h12a1.7 1.7 0 0 0 1.5-2.5L14 9V3"/>'
              '<path d="M7.5 15h9"/>',
    "medidor": '<path d="M12 14l4-4"/><path d="M3.3 19a10 10 0 1 1 17.4 0"/>',
    "capas": '<path d="M12 2 2 7l10 5 10-5z"/><path d="m2 17 10 5 10-5"/><path d="m2 12 10 5 10-5"/>',
    "escudo": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/>',
    "pulso": '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
    "base": '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5"/>'
            '<path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
}
SECCION_ICONO = {
    "Identificación": "escudo", "Composición": "capas", "Viscosidad": "gota",
    "Propiedades físicas": "matraz", "Desempeño": "medidor", "Temperatura de servicio": "termometro",
}
# Foto de grasa del sitio de Interlub (si no carga, se ve una gota roja en su lugar)
FOTO_HERO = "https://interlub.com/video-gif/hero_section/imagen-grasa-lubricacion-estrategica.webp"


def _icono(nombre):
    return f'<svg class="il-ico" viewBox="0 0 24 24" aria-hidden="true">{ICONOS[nombre]}</svg>'


def _engrane(clase):
    return (f'<svg class="il-engrane {clase}" viewBox="0 0 100 100" aria-hidden="true">'
            '<circle cx="50" cy="50" r="38" stroke-width="12" stroke-dasharray="11 8.9"/>'
            '<circle class="hueco" cx="50" cy="50" r="12"/></svg>')


def _ola(base, amp):
    """Trazo de una ola periódica (periodo 1440) para la animación del hero. Solo decoración."""
    d = f"M0 {base}"
    for x0 in (0, 1440):
        d += (f" C {x0 + 240} {base - amp}, {x0 + 480} {base - amp}, {x0 + 720} {base}"
              f" C {x0 + 960} {base + amp}, {x0 + 1200} {base + amp}, {x0 + 1440} {base}")
    return d + " V 90 H 0 Z"


OLA_HERO = (
    '<div class="il-ola"><svg viewBox="0 0 2880 90" preserveAspectRatio="none" aria-hidden="true">'
    f'<path class="w1" d="{_ola(38, 26)}"/><path class="w2" d="{_ola(50, 22)}"/>'
    f'<path class="w3" d="{_ola(64, 16)}"/></svg></div>'
)


def _podio(tabla):
    """Tarjetas de las recomendaciones (solo presentación: lee las mismas columnas de la tabla)."""
    def _pct(x):
        try:
            return max(0.0, min(100.0, float(x) * 100))
        except (TypeError, ValueError):
            return 0.0

    def _meta(r):
        partes = [str(r.get(c)) for c in ("Familia", "Aceite_Base") if pd.notna(r.get(c))]
        return html.escape(" · ".join(partes)) or "—"

    def _cob(r):
        c = _pct(r.get("cobertura"))
        return (f'<div class="il-cob"><div class="il-cob-barra"><i style="width:{c:.0f}%"></i></div>'
                f'<div class="il-cob-txt">Cobertura {c:.0f}%</div></div>')

    filas = [r for _, r in tabla.iterrows()]
    if not filas:
        return ""
    top, resto = filas[0], filas[1:]
    s = _pct(top["similitud"])
    h = ('<div class="il-podio"><div class="il-top">'
         f'<span class="il-top-rank">{_icono("diana")} #{int(top["posicion"])} · Mejor coincidencia</span>'
         f'<div class="il-anillo grande" style="--v:{s:.1f}"><div class="il-anillo-txt">'
         f'<b>{s:.0f}%</b><small>similitud</small></div></div>'
         f'<div class="il-top-cod">{html.escape(str(top["CodigoProducto"]))}</div>'
         f'<div class="il-top-meta">{_meta(top)}</div>{_cob(top)}</div><div class="il-resto">')
    for r in resto:
        s = _pct(r["similitud"])
        h += (f'<div class="il-mini"><div class="il-anillo" style="--v:{s:.1f}"><b>{s:.0f}%</b></div>'
              '<div style="min-width:0;flex:1">'
              f'<div class="il-mini-rank">#{int(r["posicion"])}</div>'
              f'<div class="il-mini-cod">{html.escape(str(r["CodigoProducto"]))}</div>'
              f'<div class="il-mini-meta">{_meta(r)}</div>{_cob(r)}</div></div>')
    return h + '</div></div>'


def _fmt_num(x):
    return f"{x:g}" if isinstance(x, (int, float, np.integer, np.floating)) else str(x)


def _es_vacio(v):
    return v is None or (isinstance(v, float) and np.isnan(v)) or (isinstance(v, str) and not v.strip())


def efecto_por_variable(info, consulta, mods):
    """Efecto estimado de cambiar CADA variable por separado (una fila por producto y variable).

    Reutiliza simular_modificacion() pasándole una sola fila de 'mods' a la vez. Solo aparecen
    las variables que son predictoras del modelo de regresión; las demás no afectan la estimación.
    """
    filas = []
    for i, f in mods.iterrows():
        if f["variable"] not in info["predictores"] or pd.isna(f["valor_destino"]):
            continue
        s = simular_modificacion(info, consulta, mods.loc[[i]])
        filas.append({
            "CodigoProducto": f["CodigoProducto"],
            "variable": f["variable"],
            "valor_usuario": f["valor_usuario"],
            "valor_interlub": f["valor_interlub"],
            "prediccion_antes": s["prediccion_antes"],
            "prediccion_despues": s["prediccion_despues"],
            "cambio_estimado": s["cambio_estimado"],
        })
    return pd.DataFrame(filas).round(3)

st.set_page_config(page_title="Recomendador de lubricantes", page_icon="🛢️", layout="wide")


# ---------------------------------------------------------------------------
# Estilo visual (solo apariencia): colores e identidad Interlub
# Para ajustar los colores de marca, cambia las variables de :root.
# ---------------------------------------------------------------------------
ESTILOS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Montserrat:wght@500;600;700;800;900&family=DM+Sans:opsz,wght@9..40,400;9..40,500;9..40,600;9..40,700&display=swap');

/* ============================================================
   Identidad Interlub. Para ajustar colores, cambia solo :root
   ============================================================ */
:root {
    --il-rojo: #D6001C;
    --il-rojo-oscuro: #A50016;
    --il-rosa: #FF4D63;
    --il-coral: #FF8A5C;
    --il-crema: #FFF1F2;
    --il-negro: #141416;
    --il-tinta: #1C1C1E;
    --il-gris: #6B6E76;
    --il-borde: #EFE7E8;
    --il-fondo: #FAF7F6;
    --il-sombra: 0 18px 40px -18px rgba(120, 0, 18, .28);
    --il-radio: 26px;
}

/* El anillo de similitud se anima porque --p es una propiedad registrada */
@property --p { syntax: '<number>'; inherits: false; initial-value: 0; }

/* ---------- Base ---------- */
.stApp, .stApp p, .stApp label, .stApp li, .stApp input, .stApp textarea, .stApp button,
.stApp [data-testid="stMarkdownContainer"] { font-family: 'DM Sans', sans-serif; }
.stApp h1, .stApp h2, .stApp h3, .il-titulo, .il-titulo-seccion, .il-res-nombre, .il-marca,
.il-top-cod, .il-mini-cod, .il-nodo-tit, [data-testid="stMetricValue"] {
    font-family: 'Montserrat', sans-serif;
}
.stApp { background: var(--il-fondo); }
.block-container { padding-top: 1.6rem; max-width: 1280px; position: relative; z-index: 1; }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stDecoration"] {
    height: 3px; background: linear-gradient(90deg, var(--il-rojo), var(--il-rosa), var(--il-coral), var(--il-rojo));
    background-size: 300% 100%; animation: il-correr 8s linear infinite;
}

/* Manchas de color que flotan detrás de todo */
.il-fondo-vivo { position: fixed; inset: 0; pointer-events: none; z-index: 0; overflow: hidden; }
.il-fondo-vivo span {
    position: absolute; border-radius: 50%; filter: blur(70px); opacity: .45;
    animation: il-deriva 22s ease-in-out infinite alternate;
}
.il-fondo-vivo span:nth-child(1) { width: 520px; height: 520px; background: #FFD3D8; top: 30%; left: -180px; }
.il-fondo-vivo span:nth-child(2) { width: 460px; height: 460px; background: #FFE2D6; top: 65%; right: -160px; animation-delay: -8s; }
.il-fondo-vivo span:nth-child(3) { width: 300px; height: 300px; background: #FFC2CA; top: 110%; left: 40%; animation-delay: -14s; }

/* ---------- Hero ---------- */
.il-hero {
    position: relative; overflow: hidden; border-radius: 36px 36px 28px 28px;
    background: radial-gradient(120% 140% at 0% 0%, #2A0A10 0%, #16161A 45%, #101012 100%);
    padding: 2.6rem 2.8rem 5.2rem; margin-bottom: 1.4rem; box-shadow: 0 30px 60px -30px rgba(80, 0, 12, .55);
    animation: il-aparecer .8s cubic-bezier(.2, .8, .2, 1) both;
}
.il-hero-manchas span {
    position: absolute; border-radius: 50%; filter: blur(50px); pointer-events: none;
    animation: il-deriva 16s ease-in-out infinite alternate;
}
.il-hero-manchas .m1 { width: 380px; height: 380px; background: rgba(214, 0, 28, .55); right: 8%; top: -140px; }
.il-hero-manchas .m2 { width: 260px; height: 260px; background: rgba(255, 138, 92, .28); left: 30%; bottom: -120px; animation-delay: -6s; }
.il-hero-grid {
    position: relative; z-index: 2; display: grid; grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr);
    gap: 2rem; align-items: center;
}
.il-eyebrow {
    display: inline-flex; align-items: center; gap: .5rem; padding: .4rem .95rem .4rem .45rem;
    border-radius: 999px; background: rgba(255, 255, 255, .08); border: 1px solid rgba(255, 255, 255, .12);
    color: #FFD3D8; font-size: .78rem; font-weight: 600; letter-spacing: .02em;
    animation: il-entrar .6s ease-out .1s both;
}
.il-eyebrow .il-ico {
    background: var(--il-rojo); color: #fff; border-radius: 50%; padding: 5px; width: 24px; height: 24px;
}
.il-titulo {
    color: #FFFFFF; font-size: clamp(2.2rem, 4.2vw, 3.4rem); font-weight: 900; line-height: 1.02;
    letter-spacing: -.035em; margin-top: 1rem; animation: il-entrar .7s ease-out .2s both;
}
.il-grad {
    background: linear-gradient(90deg, var(--il-rosa), var(--il-rojo), var(--il-coral), var(--il-rosa));
    background-size: 250% auto; -webkit-background-clip: text; background-clip: text; color: transparent;
    animation: il-texto 6s linear infinite; padding-right: .04em;
}
.il-sub {
    color: #C9C3C5; font-size: 1.05rem; line-height: 1.55; margin-top: .9rem; max-width: 34rem;
    animation: il-entrar .7s ease-out .32s both;
}
.il-chips { display: flex; flex-wrap: wrap; gap: .55rem; margin-top: 1.5rem; }
.il-chip {
    display: inline-flex; align-items: center; gap: .45rem; padding: .5rem 1rem; border-radius: 999px;
    background: rgba(255, 255, 255, .07); border: 1px solid rgba(255, 255, 255, .13);
    color: #F4F1F2; font-size: .84rem; font-weight: 600; backdrop-filter: blur(8px);
    transition: transform .25s ease, background .25s ease, border-color .25s ease;
    animation: il-entrar .6s ease-out backwards;
}
.il-chip:nth-child(1) { animation-delay: .45s; } .il-chip:nth-child(2) { animation-delay: .55s; }
.il-chip:nth-child(3) { animation-delay: .65s; }
.il-chip .il-ico { color: var(--il-rosa); }
.il-chip:hover { transform: translateY(-3px); background: rgba(214, 0, 28, .28); border-color: rgba(255, 77, 99, .6); }

/* Visual: gota con foto, órbitas y etiquetas flotantes */
.il-visual { position: relative; height: 300px; display: grid; place-items: center; }
.il-orbita {
    position: absolute; border-radius: 50%; border: 1.5px dashed rgba(255, 255, 255, .16);
    animation: il-girar 40s linear infinite;
}
.il-orbita.o1 { width: 290px; height: 290px; }
.il-orbita.o2 { width: 360px; height: 360px; border-style: solid; border-color: rgba(255, 77, 99, .14); animation-duration: 60s; animation-direction: reverse; }
.il-orbita i {
    position: absolute; top: -6px; left: calc(50% - 6px); width: 12px; height: 12px; border-radius: 50%;
    background: var(--il-rosa); box-shadow: 0 0 18px var(--il-rosa);
}
.il-orbita.o2 i { top: auto; bottom: 18%; left: 4%; width: 8px; height: 8px; background: var(--il-coral); box-shadow: 0 0 14px var(--il-coral); }
.il-foto {
    position: relative; z-index: 2; width: 220px; height: 220px; overflow: hidden;
    border-radius: 42% 58% 63% 37% / 41% 44% 56% 59%;
    background: radial-gradient(circle at 30% 30%, var(--il-rosa), #7A0012 72%);
    box-shadow: 0 0 0 8px rgba(255, 255, 255, .05), 0 26px 60px rgba(214, 0, 28, .5);
    animation: il-blob 12s ease-in-out infinite, il-flotar 7s ease-in-out infinite;
}
.il-foto-fallback { position: absolute; inset: 0; display: grid; place-items: center; color: rgba(255, 255, 255, .9); }
.il-foto-fallback .il-ico { width: 84px; height: 84px; stroke-width: 1.3; }
.il-foto-img { position: absolute; inset: 0; background: url("__FOTO__") center / cover no-repeat; transition: transform .8s ease; }
.il-foto:hover .il-foto-img { transform: scale(1.12); }
.il-badge {
    position: absolute; z-index: 3; display: inline-flex; align-items: center; gap: .45rem;
    background: rgba(255, 255, 255, .97); color: var(--il-tinta); font-size: .78rem; font-weight: 700;
    padding: .5rem .85rem; border-radius: 999px; box-shadow: 0 14px 30px rgba(0, 0, 0, .3);
    animation: il-flotar 6s ease-in-out infinite;
}
.il-badge .il-ico { color: var(--il-rojo); }
.il-badge.b1 { top: 6%; left: 2%; animation-delay: -1s; }
.il-badge.b2 { top: 46%; right: -2%; animation-delay: -3s; }
.il-badge.b3 { bottom: 4%; left: 18%; animation-delay: -4.5s; }

/* Ola líquida al pie del hero */
.il-ola { position: absolute; left: 0; right: 0; bottom: -1px; height: 90px; z-index: 1; overflow: hidden; }
.il-ola svg { position: absolute; bottom: 0; width: 200%; height: 100%; }
.il-ola .w1 { fill: rgba(214, 0, 28, .55); animation: il-ola 14s linear infinite; }
.il-ola .w2 { fill: rgba(255, 77, 99, .35); animation: il-ola 20s linear infinite reverse; }
.il-ola .w3 { fill: var(--il-fondo); animation: il-ola 26s linear infinite; }

/* ---------- Ruta de 3 pasos ---------- */
.il-ruta { position: relative; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 1rem; margin: .4rem 0 2rem; }
.il-ruta-linea { position: absolute; left: 0; right: 0; top: 0; width: 100%; height: 72px; z-index: 0; overflow: visible; }
.il-ruta-linea path {
    fill: none; stroke: var(--il-rojo); stroke-width: 2.5; stroke-linecap: round; stroke-dasharray: 2 12;
    opacity: .55; animation: il-hormiga 1.4s linear infinite;
}
.il-nodo { position: relative; z-index: 1; display: flex; flex-direction: column; align-items: center; text-align: center; }
.il-nodo-ico {
    width: 72px; height: 72px; border-radius: 50%; display: grid; place-items: center; color: #fff;
    background: linear-gradient(140deg, var(--il-rosa), var(--il-rojo) 55%, var(--il-rojo-oscuro));
    box-shadow: 0 0 0 8px var(--il-fondo), 0 14px 30px rgba(214, 0, 28, .35);
    transition: transform .35s cubic-bezier(.3, 1.6, .5, 1);
}
.il-nodo:hover .il-nodo-ico { transform: scale(1.1) rotate(-8deg); }
.il-nodo-ico .il-ico { width: 28px; height: 28px; }
.il-nodo-num { margin-top: .85rem; font-size: .72rem; font-weight: 700; color: var(--il-rojo); letter-spacing: .08em; }
.il-nodo-tit { font-weight: 800; color: var(--il-tinta); font-size: 1.08rem; letter-spacing: -.01em; }
.il-nodo-txt { font-size: .88rem; color: var(--il-gris); max-width: 16rem; }

/* ---------- Selector de modo (pastilla) ---------- */
[data-testid="stButtonGroup"] > div {
    background: #FFFFFF; border-radius: 999px; padding: 6px; display: inline-flex; gap: 4px; width: auto;
    box-shadow: var(--il-sombra); border: 1px solid var(--il-borde); margin-top: .35rem;
}
[data-testid="stButtonGroup"] button {
    border: none !important; border-radius: 999px !important; padding: .6rem 1.4rem !important;
    background: transparent !important; color: var(--il-gris); font-weight: 600; transition: all .25s ease;
}
[data-testid="stButtonGroup"] button p { color: inherit; font-weight: 600; }
[data-testid="stButtonGroup"] button:hover { color: var(--il-rojo); background: var(--il-crema) !important; }
[data-testid="stButtonGroup"] button[aria-checked="true"], [data-testid="stButtonGroup"] button[kind$="Active"] {
    background: linear-gradient(135deg, var(--il-rosa), var(--il-rojo)) !important; color: #fff !important;
    box-shadow: 0 10px 22px -8px rgba(214, 0, 28, .6);
}
[data-testid="stButtonGroup"] button[aria-checked="true"] p, [data-testid="stButtonGroup"] button[kind$="Active"] p { color: #fff !important; }
[data-testid="stWidgetLabel"] p { font-weight: 600; color: var(--il-tinta); }

/* ---------- Carga de PDF ---------- */
[data-testid="stFileUploaderDropzone"] {
    background: #FFFFFF; border: 2px dashed rgba(214, 0, 28, .35); border-radius: var(--il-radio);
    padding: 2rem 1.6rem; transition: all .3s ease;
}
[data-testid="stFileUploaderDropzone"]:hover {
    border-color: var(--il-rojo); background: var(--il-crema); transform: translateY(-2px); box-shadow: var(--il-sombra);
}
[data-testid="stFileUploaderDropzone"] button { border-radius: 999px; }

/* ---------- Formulario ---------- */
[data-testid="stForm"] {
    background: rgba(255, 255, 255, .88); backdrop-filter: blur(10px); border: 1px solid var(--il-borde);
    border-radius: 32px; padding: 1.8rem 2rem 2rem; box-shadow: var(--il-sombra);
}
.il-seccion {
    display: inline-flex; align-items: center; gap: .6rem; margin: 1.3rem 0 .2rem;
    padding: .3rem 1.1rem .3rem .3rem; border-radius: 999px; background: var(--il-crema);
    color: var(--il-rojo-oscuro); font-weight: 700; font-size: .86rem;
}
.il-seccion .il-ico { width: 30px; height: 30px; padding: 7px; border-radius: 50%; background: var(--il-rojo); color: #fff; }
.stApp [data-baseweb="input"], .stApp [data-baseweb="select"] > div {
    border-radius: 14px !important; background: #FBF8F8; border-color: var(--il-borde) !important;
    transition: border-color .2s ease, box-shadow .2s ease, background .2s ease;
}
.stApp [data-baseweb="input"] > div, .stApp [data-baseweb="input"] input { background: transparent; }
.stApp [data-baseweb="input"]:focus-within, .stApp [data-baseweb="select"] > div:focus-within {
    border-color: var(--il-rojo) !important; background: #FFFFFF; box-shadow: 0 0 0 4px rgba(214, 0, 28, .12);
}
[data-testid="stNumberInput"] button { border-radius: 10px; }

/* ---------- Botones ---------- */
.stButton button, [data-testid="stFormSubmitButton"] button, [data-testid="stDownloadButton"] button {
    border-radius: 999px; font-weight: 700; position: relative; overflow: hidden;
    transition: transform .2s ease, box-shadow .25s ease, background .25s ease, color .2s ease;
}
[data-testid="stFormSubmitButton"] button, .stButton button[kind="primary"] {
    background: linear-gradient(135deg, var(--il-rosa), var(--il-rojo) 55%, var(--il-rojo-oscuro));
    background-size: 160% 100%; border: none; color: #fff; padding: .8rem 1.4rem;
    box-shadow: 0 14px 28px -12px rgba(214, 0, 28, .7);
}
[data-testid="stFormSubmitButton"] button:hover, .stButton button[kind="primary"]:hover {
    background-position: 100% 0; transform: translateY(-2px); color: #fff;
    box-shadow: 0 18px 34px -12px rgba(214, 0, 28, .8);
}
[data-testid="stFormSubmitButton"] button p { color: #fff; }
[data-testid="stDownloadButton"] button {
    background: #fff; color: var(--il-rojo); border: 1.5px solid rgba(214, 0, 28, .4); padding: .55rem 1.3rem;
}
[data-testid="stDownloadButton"] button p { color: inherit; }
[data-testid="stDownloadButton"] button:hover { background: var(--il-rojo); color: #fff; transform: translateY(-2px); box-shadow: var(--il-sombra); }
.stButton button::after, [data-testid="stFormSubmitButton"] button::after, [data-testid="stDownloadButton"] button::after {
    content: ""; position: absolute; top: 0; bottom: 0; left: 0; width: 40%; pointer-events: none;
    background: linear-gradient(90deg, transparent, rgba(255, 255, 255, .4), transparent);
    transform: translateX(-150%) skewX(-20deg);
}
.stButton button:hover::after, [data-testid="stFormSubmitButton"] button:hover::after,
[data-testid="stDownloadButton"] button:hover::after { transition: transform .8s ease; transform: translateX(330%) skewX(-20deg); }
.stButton button:active, [data-testid="stFormSubmitButton"] button:active, [data-testid="stDownloadButton"] button:active { transform: scale(.97); }

/* ---------- Avisos, desplegables, tablas ---------- */
[data-testid="stAlert"] { border-radius: 18px; border: none; animation: il-entrar .45s ease-out both; }
[data-testid="stExpander"] details {
    background: rgba(255, 255, 255, .92); border: 1px solid var(--il-borde); border-radius: 22px;
    transition: box-shadow .3s ease, border-color .3s ease;
}
[data-testid="stExpander"] details:hover { border-color: rgba(214, 0, 28, .3); box-shadow: var(--il-sombra); }
[data-testid="stExpander"] summary { padding: .9rem 1.2rem; }
[data-testid="stExpander"] summary p { font-weight: 700; }
[data-testid="stExpander"] summary:hover p, [data-testid="stExpander"] summary:hover svg { color: var(--il-rojo); }
[data-testid="stDataFrame"] { border-radius: 16px; overflow: hidden; border: 1px solid var(--il-borde); background: #fff; }

/* ---------- Títulos de sección ---------- */
.il-titulo-seccion {
    display: flex; align-items: center; gap: .8rem; font-size: 1.9rem; font-weight: 900;
    color: var(--il-tinta); letter-spacing: -.03em; margin: 2.2rem 0 1rem;
}
.il-titulo-seccion .il-ico {
    width: 44px; height: 44px; padding: 11px; border-radius: 50%; color: #fff;
    background: linear-gradient(140deg, var(--il-rosa), var(--il-rojo));
    box-shadow: 0 10px 22px -8px rgba(214, 0, 28, .6);
}

/* ---------- Métricas como burbujas ---------- */
[data-testid="stMetric"] {
    background: #fff; border: 1px solid var(--il-borde); border-radius: var(--il-radio);
    padding: 1.1rem 1.4rem; box-shadow: var(--il-sombra); position: relative; overflow: hidden;
    transition: transform .3s cubic-bezier(.3, 1.4, .5, 1);
}
[data-testid="stMetric"]::after {
    content: ""; position: absolute; right: -30px; top: -30px; width: 110px; height: 110px; border-radius: 50%;
    background: radial-gradient(circle, rgba(255, 77, 99, .22), transparent 70%);
}
[data-testid="stMetric"]:hover { transform: translateY(-4px); }
[data-testid="stMetricLabel"] p { font-size: .82rem !important; color: var(--il-gris); font-weight: 600; }
[data-testid="stMetricValue"] { color: var(--il-tinta); font-weight: 800; letter-spacing: -.02em; font-size: clamp(1.3rem, 2.2vw, 2rem); }
[data-testid="stMetricValue"], [data-testid="stMetricValue"] * { white-space: normal !important; overflow: visible !important; text-overflow: clip !important; line-height: 1.15; }

/* ---------- Encabezado de cada producto consultado ---------- */
.il-res-head {
    position: relative; overflow: hidden; display: flex; align-items: center; gap: 1rem;
    margin: 2rem 0 1rem; padding: 1.1rem 1.4rem 1.1rem 1.1rem; border-radius: 999px;
    background: radial-gradient(140% 220% at 0% 50%, #3A0A12 0%, #1C1C1E 55%, #141416 100%);
    box-shadow: 0 20px 40px -22px rgba(80, 0, 12, .7);
}
.il-res-ico {
    width: 52px; height: 52px; border-radius: 50%; display: grid; place-items: center; color: #fff; flex-shrink: 0;
    background: linear-gradient(140deg, var(--il-rosa), var(--il-rojo)); animation: il-onda 2.6s infinite;
}
.il-res-ico .il-ico { width: 24px; height: 24px; }
.il-res-label { font-size: .74rem; color: #B9B3B5; font-weight: 600; }
.il-res-nombre { color: #fff; font-size: 1.35rem; font-weight: 800; letter-spacing: -.02em; }
.il-res-pill {
    margin-left: auto; display: inline-flex; align-items: center; gap: .4rem; white-space: nowrap;
    background: rgba(255, 255, 255, .1); color: #FFD3D8; border: 1px solid rgba(255, 255, 255, .16);
    padding: .45rem .95rem; border-radius: 999px; font-size: .82rem; font-weight: 700;
}

/* ---------- Podio de recomendaciones ---------- */
.il-podio { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.55fr); gap: 1rem; margin-bottom: .6rem; }
.il-top {
    position: relative; overflow: hidden; border-radius: 30px; padding: 1.6rem 1.6rem 1.4rem; color: #fff;
    background: linear-gradient(150deg, var(--il-rosa) 0%, var(--il-rojo) 45%, #7A0012 100%);
    box-shadow: 0 26px 50px -24px rgba(214, 0, 28, .8);
    display: flex; flex-direction: column; align-items: center; text-align: center;
    animation: il-subir .7s cubic-bezier(.2, .8, .2, 1) both;
}
.il-top::before {
    content: ""; position: absolute; width: 300px; height: 300px; border-radius: 50%; right: -120px; top: -140px;
    background: radial-gradient(circle, rgba(255, 255, 255, .22), transparent 65%);
}
.il-top-rank {
    align-self: flex-start; display: inline-flex; align-items: center; gap: .4rem; padding: .35rem .8rem;
    border-radius: 999px; background: rgba(255, 255, 255, .18); font-size: .78rem; font-weight: 700;
}
.il-top-cod { font-size: 1.5rem; font-weight: 900; letter-spacing: -.02em; margin-top: .9rem; word-break: break-word; }
.il-top-meta { font-size: .9rem; opacity: .85; }
.il-resto { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1rem; }
.il-mini {
    display: flex; align-items: center; gap: 1rem; padding: 1rem 1.1rem; border-radius: 24px;
    background: #fff; border: 1px solid var(--il-borde); box-shadow: var(--il-sombra);
    transition: transform .3s cubic-bezier(.3, 1.4, .5, 1), border-color .3s ease;
    animation: il-subir .7s cubic-bezier(.2, .8, .2, 1) both;
}
.il-mini:nth-child(1) { animation-delay: .1s; } .il-mini:nth-child(2) { animation-delay: .18s; }
.il-mini:nth-child(3) { animation-delay: .26s; } .il-mini:nth-child(4) { animation-delay: .34s; }
.il-mini:hover { transform: translateY(-4px) rotate(-.4deg); border-color: rgba(214, 0, 28, .35); }
.il-mini-rank { font-size: .72rem; font-weight: 700; color: var(--il-rojo); }
.il-mini-cod { font-size: 1.02rem; font-weight: 800; color: var(--il-tinta); letter-spacing: -.01em; word-break: break-word; }
.il-mini-meta { font-size: .8rem; color: var(--il-gris); }

/* Anillo de similitud (se llena al aparecer) */
.il-anillo {
    --p: var(--v); position: relative; flex-shrink: 0; width: 64px; height: 64px; border-radius: 50%;
    background: conic-gradient(var(--il-rojo) calc(var(--p) * 1%), #F6E3E6 0);
    display: grid; place-items: center; animation: il-llenar 1.4s cubic-bezier(.2, .8, .2, 1) .2s both;
}
.il-anillo::before { content: ""; position: absolute; inset: 7px; border-radius: 50%; background: #fff; }
.il-anillo b { position: relative; font: 800 .9rem 'Montserrat', sans-serif; color: var(--il-tinta); }
.il-anillo.grande { width: 150px; height: 150px; margin-top: .6rem; background: conic-gradient(#fff calc(var(--p) * 1%), rgba(255, 255, 255, .2) 0); }
.il-anillo.grande::before { inset: 12px; background: linear-gradient(150deg, #E0132E, #A50016); }
.il-anillo.grande b { color: #fff; font-size: 2.1rem; font-weight: 900; letter-spacing: -.03em; }
.il-anillo.grande small { position: relative; display: block; font-size: .7rem; font-weight: 600; opacity: .85; letter-spacing: 0; }
.il-anillo-txt { position: relative; text-align: center; line-height: 1.05; }

/* Barra de cobertura */
.il-cob { width: 100%; margin-top: .45rem; }
.il-cob-barra { height: 6px; border-radius: 99px; background: #F3E4E6; overflow: hidden; }
.il-cob-barra i { display: block; height: 100%; border-radius: 99px; background: linear-gradient(90deg, var(--il-coral), var(--il-rojo)); animation: il-crecer 1.2s ease-out .3s both; }
.il-cob-txt { font-size: .72rem; color: var(--il-gris); margin-top: .2rem; }
.il-top .il-cob { margin-top: 1rem; max-width: 220px; }
.il-top .il-cob-barra { background: rgba(255, 255, 255, .22); }
.il-top .il-cob-barra i { background: #fff; }
.il-top .il-cob-txt { color: rgba(255, 255, 255, .85); }

/* ---------- Barra lateral ---------- */
[data-testid="stSidebar"] {
    background: radial-gradient(120% 60% at 0% 0%, #3A0A12 0%, #18181B 55%, #121214 100%);
    border-right: none; box-shadow: 8px 0 30px rgba(0, 0, 0, .12);
}
[data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3,
[data-testid="stSidebar"] label, [data-testid="stSidebar"] label p,
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
[data-testid="stSidebar"] [data-testid="stCaptionContainer"], [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p,
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color: #F1EEEF !important; }
[data-testid="stSidebar"] h2 { font-size: .8rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; color: #A8A2A4 !important; }
[data-testid="stSidebar"] hr { border-color: rgba(255, 255, 255, .12); }
[data-testid="stSidebar"] [data-testid="stTooltipIcon"] svg, [data-testid="stSidebarHeader"] button { color: #C9C3C5; stroke: #C9C3C5; }
[data-testid="stSidebar"] [data-baseweb="select"] > div, [data-testid="stSidebar"] [data-baseweb="input"] {
    background: rgba(255, 255, 255, .07) !important; border-color: rgba(255, 255, 255, .14) !important; color: #fff;
}
[data-testid="stSidebar"] [data-baseweb="select"] * , [data-testid="stSidebar"] [data-baseweb="input"] input { color: #fff !important; }
[data-testid="stSidebar"] [data-testid="stNumberInput"] button { background: rgba(255, 255, 255, .08); color: #fff; border: none; }
[data-testid="stSidebar"] .stButton button { background: transparent; color: #fff; border: 1px solid rgba(255, 255, 255, .3); width: 100%; }
[data-testid="stSidebar"] .stButton button:hover { background: var(--il-rojo); border-color: var(--il-rojo); color: #fff; }
.il-marca { font-size: 1.8rem; font-weight: 900; color: #fff; letter-spacing: -.03em; line-height: 1; }
.il-marca span { color: var(--il-rojo); display: inline-block; animation: il-latido 2.8s ease-in-out infinite; }
.il-marca-tag { font-size: .7rem; letter-spacing: .14em; text-transform: uppercase; color: #A8A2A4; margin: .45rem 0 1.2rem; }

/* ---------- Pie ---------- */
.il-pie {
    position: relative; margin-top: 3rem; padding: 2.6rem 1rem 1.6rem; text-align: center;
    color: #C9C3C5; font-size: .84rem; border-radius: 36px 36px 0 0; overflow: hidden;
    background: radial-gradient(120% 160% at 50% 120%, #3A0A12 0%, #1C1C1E 60%);
}
.il-pie b { color: #fff; }
.il-pie .il-ico { color: var(--il-rosa); }

/* ---------- Iconos ---------- */
.il-ico {
    width: 1.05em; height: 1.05em; flex-shrink: 0; vertical-align: -.15em;
    fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round;
}

/* ---------- Animaciones ---------- */
@keyframes il-aparecer { from { opacity: 0; transform: translateY(18px) scale(.985); } to { opacity: 1; transform: none; } }
@keyframes il-entrar { from { opacity: 0; transform: translateX(-16px); } to { opacity: 1; transform: none; } }
@keyframes il-subir { from { opacity: 0; transform: translateY(26px) scale(.97); } to { opacity: 1; transform: none; } }
@keyframes il-texto { to { background-position: 250% center; } }
@keyframes il-correr { to { background-position: 300% 0; } }
@keyframes il-girar { to { transform: rotate(360deg); } }
@keyframes il-flotar { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-12px); } }
@keyframes il-deriva { 0% { transform: translate(0, 0) scale(1); } 100% { transform: translate(60px, -40px) scale(1.12); } }
@keyframes il-blob {
    0%, 100% { border-radius: 42% 58% 63% 37% / 41% 44% 56% 59%; }
    33% { border-radius: 58% 42% 38% 62% / 55% 38% 62% 45%; }
    66% { border-radius: 50% 50% 55% 45% / 38% 60% 40% 62%; }
}
@keyframes il-ola { to { transform: translateX(-50%); } }
@keyframes il-hormiga { to { stroke-dashoffset: -28; } }
@keyframes il-onda {
    0% { box-shadow: 0 0 0 0 rgba(255, 77, 99, .55); } 70% { box-shadow: 0 0 0 14px rgba(255, 77, 99, 0); }
    100% { box-shadow: 0 0 0 0 rgba(255, 77, 99, 0); }
}
@keyframes il-llenar { from { --p: 0; } }
@keyframes il-crecer { from { width: 0; } }
@keyframes il-latido { 0%, 100% { transform: scale(1); } 50% { transform: scale(1.35); } }

/* ---------- Pantallas chicas ---------- */
@media (max-width: 900px) {
    .il-hero { padding: 2rem 1.4rem 4.6rem; }
    .il-hero-grid, .il-podio { grid-template-columns: minmax(0, 1fr); }
    .il-visual { height: 260px; }
    .il-ruta { grid-template-columns: minmax(0, 1fr); gap: 1.4rem; }
    .il-ruta-linea { display: none; }
    .il-res-head { border-radius: 26px; }
}
@media (max-width: 600px) { .il-resto { grid-template-columns: minmax(0, 1fr); } }
@media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation: none !important; transition: none !important; } }
</style>
"""
st.markdown(ESTILOS.replace("__FOTO__", FOTO_HERO), unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Carga del catálogo y del modelo (una sola vez por proceso del servidor)
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner="Cargando catálogo y construyendo el modelo…")
def cargar():
    catalogo = pd.read_csv(RUTA_CATALOGO)
    return catalogo, preparar_modelo(catalogo)


try:
    catalogo, modelo = cargar()
except FileNotFoundError:
    st.error("No se encontró el catálogo en `data/processed/interlub/`. Corre `uv run dvc pull` "
             "y luego `bash scripts/dvc_decrypt.sh` (ver README).")
    st.stop()

VALIDOS = valores_validos(catalogo)


def _opciones_numericas(col):
    """Valores distintos que existen en el catálogo para una columna numérica (NLGI, ISO VG)."""
    v = pd.to_numeric(catalogo[col], errors="coerce").dropna().unique()
    return sorted(float(x) for x in v)


# ---------------------------------------------------------------------------
# Extracción del PDF con Gemini (cacheada por contenido del archivo, así el
# mismo PDF no gasta otra petición de la cuota diaria al reejecutarse la app).
# Aquí NO se usa st.error / st.stop: se deja subir la excepción.
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner="Leyendo la ficha técnica con Gemini…")
def extraer(pdf_bytes: bytes):
    # Import dentro de la función: si falta una dependencia (p. ej. google-genai),
    # el error se muestra en la app en vez de tumbarla al arrancar.
    from interlub2.extraccion import extraer_ficha, ficha_a_dataframe

    ficha = extraer_ficha(pdf_bytes)
    return ficha_a_dataframe(ficha).reset_index(drop=True), ficha.marca


# ---------------------------------------------------------------------------
# Barra lateral
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown('<div class="il-marca">INTERLUB<span>.</span></div>'
                '<div class="il-marca-tag">The Uncommon Lubricant Company</div>',
                unsafe_allow_html=True)
    st.header("Configuración")
    etiqueta = st.selectbox("Algoritmo", list(METODOS))
    mostrar_detalle = st.checkbox("Mostrar detalles del catálogo", value=False)

    mostrar_mods = st.checkbox("Sugerir modificaciones", value=True,
                               help="Qué variables cambiar para parecerse a cada grasa recomendada.")
    n_vars, objetivo = 5, SIN_OBJETIVO
    if mostrar_mods:
        n_vars = st.number_input("Variables a modificar por recomendación", 1, 10, 5)
        objetivo = st.selectbox("Estimar variable (regresión)",
                                [SIN_OBJETIVO] + PREDICTORES_REGRESION,
                                help="Opcional: estima cómo cambiaría esta variable al aplicar los cambios.")

    st.divider()
    st.caption(f"Catálogo: {len(catalogo):,} productos")
    if st.button("Recargar catálogo", icon=":material/refresh:",
                 help="Limpia la caché y reconstruye el modelo. "
                      "Úsalo después de reemplazar el CSV del catálogo."):
        st.cache_resource.clear()
        st.rerun()


# ---------------------------------------------------------------------------
# Cuerpo principal
# ---------------------------------------------------------------------------
st.markdown('<div class="il-fondo-vivo"><span></span><span></span><span></span></div>',
            unsafe_allow_html=True)

st.markdown(
    '<div class="il-hero"><div class="il-hero-manchas"><span class="m1"></span><span class="m2"></span></div>'
    '<div class="il-hero-grid"><div class="il-hero-texto">'
    f'<div class="il-eyebrow">{_icono("gota")} Interlub · Lubricación estratégica</div>'
    '<div class="il-titulo">Recomendador de <span class="il-grad">lubricantes</span></div>'
    '<div class="il-sub">Compara la ficha técnica de un producto de la competencia contra el '
    'catálogo Interlub y encuentra las grasas más parecidas, junto con qué ajustar para igualarlas.</div>'
    '<div class="il-chips">'
    f'<span class="il-chip">{_icono("chispa")} Lectura de fichas con IA</span>'
    f'<span class="il-chip">{_icono("base")} {len(catalogo):,} productos</span>'
    f'<span class="il-chip">{_icono("diana")} Top {K} por consulta</span>'
    '</div></div>'
    '<div class="il-visual">'
    '<div class="il-orbita o2"><i></i></div><div class="il-orbita o1"><i></i></div>'
    f'<div class="il-foto"><div class="il-foto-fallback">{_icono("gota")}</div>'
    '<div class="il-foto-img"></div></div>'
    f'<div class="il-badge b1">{_icono("termometro")} Temperatura</div>'
    f'<div class="il-badge b2">{_icono("medidor")} NLGI · ISO VG</div>'
    f'<div class="il-badge b3">{_icono("matraz")} Desempeño</div>'
    '</div></div>' + OLA_HERO + '</div>',
    unsafe_allow_html=True,
)


def _nodo(num, icono, titulo, texto):
    return (f'<div class="il-nodo"><div class="il-nodo-ico">{_icono(icono)}</div>'
            f'<div class="il-nodo-num">PASO {num}</div><div class="il-nodo-tit">{titulo}</div>'
            f'<div class="il-nodo-txt">{texto}</div></div>')


st.markdown(
    '<div class="il-ruta">'
    '<svg class="il-ruta-linea" viewBox="0 0 1000 72" preserveAspectRatio="none" aria-hidden="true">'
    '<path d="M167 36 C 280 -6, 390 78, 500 36 S 720 -6, 833 36"/></svg>'
    + _nodo(1, "ficha", "Ingresa el producto", "Sube la ficha PDF o captúrala")
    + _nodo(2, "chispa", "Comparamos", "Contra todo el catálogo Interlub")
    + _nodo(3, "diana", "Recomendación", "Las más parecidas y qué ajustar")
    + '</div>',
    unsafe_allow_html=True,
)

modo = st.segmented_control("¿Cómo quieres ingresar el producto de la competencia?",
                            [MODO_PDF, MODO_MANUAL], default=MODO_PDF, key="modo")
modo = modo or MODO_PDF  # si el usuario deselecciona el botón, se queda en PDF


# ---------------------------------------------------------------------------
# Entrada 1: PDF
# ---------------------------------------------------------------------------
def entrada_desde_pdf():
    archivo = st.file_uploader("Ficha técnica de la competencia (PDF)", type="pdf",
                               label_visibility="collapsed")
    st.caption("Sube solo fichas públicas de la competencia, nunca datos internos de Interlub: "
               "el plan gratuito de Gemini puede usar lo que se le envía.")

    if archivo is None:
        st.info("Sube un PDF con la ficha técnica de un lubricante para obtener las "
                f"**{K} recomendaciones** más cercanas del catálogo.", icon=":material/upload_file:")
        st.stop()

    # 1) Extraer datos del PDF -------------------------------------------------------
    try:
        df_entrada, marca = extraer(archivo.getvalue())
    except ImportError as e:
        st.error(f"Falta una dependencia del extractor: `{e}`. "
                 "Instálala con `python -m pip install -r requirements.txt`.")
        st.stop()
    except Exception as e:  # noqa: BLE001
        st.error(f"No pude leer la ficha: {e}")
        st.caption("Revisa que `GEMINI_API_KEY` esté en el archivo `.env` (raíz del proyecto), "
                   "que haya conexión a internet y que el PDF no esté dañado.")
        st.stop()

    if df_entrada is None or df_entrada.empty:
        st.warning("No se encontraron productos en el PDF. Asegúrate de subir una ficha técnica válida.")
        st.stop()

    if marca:
        st.caption(f"Marca detectada: **{marca}** · Productos encontrados: **{len(df_entrada)}**")

    # 2) Elegir producto (por posición, para que nombres repetidos no se mezclen) -------
    opciones = list(df_entrada.index)
    if len(opciones) > 1:
        opciones = [TODOS] + opciones


    def _nombre_opcion(i):
        if i == TODOS:
            return f"Todos los productos de la ficha ({len(df_entrada)})"
        return str(df_entrada.loc[i, "nombre_lubricante"])


    seleccion = st.selectbox(
        "Producto de la ficha",
        options=opciones,
        format_func=_nombre_opcion,
        index=1 if len(opciones) > 1 else 0,  # por defecto, el primer producto
        key=f"producto_{archivo.name}_{archivo.size}",  # se reinicia al subir otro PDF
    )

    fila = df_entrada.copy() if seleccion == TODOS else df_entrada.loc[[seleccion]].copy()

    with st.expander("Ver datos extraídos del PDF (revísalos antes de confiar en el resultado)",
                     icon=":material/description:"):
        if len(fila) == 1:
            st.dataframe(fila.T.rename(columns={fila.index[0]: "Valor"}).fillna("—"),
                         width="stretch")
        else:
            st.dataframe(fila.fillna("—"), hide_index=True, width="stretch")
    return fila


# ---------------------------------------------------------------------------
# Entrada 2: cuestionario manual
# ---------------------------------------------------------------------------
def _campo(col):
    """Dibuja el widget adecuado para una variable y regresa su valor (None si está vacío)."""
    etiqueta_c, ayuda = ETIQUETAS[col], AYUDAS.get(col)
    clave_w = f"man_{col}"

    if col in VALIDOS:  # Familia, Aceite_Base, Espesante, Corrosión_al_Cobre
        return st.selectbox(etiqueta_c, sorted(VALIDOS[col], key=str), index=None,
                            placeholder="Elige una opción" if col == "Familia" else "Sin dato",
                            help=ayuda, key=clave_w)
    if col == "Registro_NSF":
        return st.selectbox(etiqueta_c, NSF_OPCIONES, index=None, placeholder="Sin registro",
                            help=ayuda, key=clave_w)
    if col == "Color":
        return st.selectbox(etiqueta_c, COLORES_FAMILIA, index=None, placeholder="Sin dato",
                            format_func=lambda c: NOMBRES_COLOR.get(c, c), key=clave_w)
    if col in ("Grado_NLGI_Consistencia", "Grado_ISO_VG"):
        return st.selectbox(etiqueta_c, _opciones_numericas(col), index=None, placeholder="Sin dato",
                            format_func=_fmt_num, accept_new_options=True,
                            help="Elige de la lista o escribe otro valor.", key=clave_w)
    if col in COLS_TEXTO_NUM:  # aceptan un valor, un rango o un límite
        texto = st.text_input(etiqueta_c, placeholder=EJEMPLO_RANGO,
                              help=(ayuda + " " if ayuda else "")
                              + "Usa punto decimal y no pongas comas de miles.", key=clave_w)
        return texto.strip() or None
    return st.number_input(etiqueta_c, value=None, step=1.0, format="%g",
                           placeholder="Sin dato", help=ayuda, key=clave_w)


def entrada_manual():
    st.caption("Llena lo que reporte la ficha; deja vacío lo que no venga. "
               "Mientras más campos llenes, mejor la comparación.")
    with st.form("cuestionario"):
        nombre = st.text_input("Nombre del producto de la competencia",
                               placeholder="Ej. Starplex EP 2", key="man_nombre")
        valores = {}
        for seccion, columnas in SECCIONES.items():
            st.markdown(f'<div class="il-seccion">{_icono(SECCION_ICONO[seccion])}{seccion}</div>',
                        unsafe_allow_html=True)
            cols_ui = st.columns(3)
            for i, col in enumerate(columnas):
                with cols_ui[i % 3]:
                    valores[col] = _campo(col)
        enviado = st.form_submit_button("Buscar grasas Interlub", type="primary", width="stretch",
                                        icon=":material/search:")

    if enviado:
        errores = []
        if valores["Familia"] is None:
            errores.append("Elige la **familia**: es el filtro principal del recomendador.")
        for col in COLS_TEXTO_NUM:
            v = valores[col]
            if v is not None and all(np.isnan(x) for x in parse_valor(v)):
                errores.append(f"**{ETIQUETAS[col]}**: no entiendo «{v}». {EJEMPLO_RANGO}.")
        t_min, t_max = valores["Temperatura_de_Servicio_°C_min"], valores["Temperatura_de_Servicio_°C_max"]
        if t_min is not None and t_max is not None and t_min > t_max:
            errores.append("La temperatura mínima de servicio es mayor que la máxima.")
        if errores:
            for e in errores:
                st.error(e)
            st.stop()

        llenos = sum(not _es_vacio(v) for c, v in valores.items() if c != "Familia")
        if llenos < 3:
            st.warning(f"Solo llenaste {llenos} campo(s) además de la familia: "
                       "la recomendación será poco confiable.")
        fila = {COL_NOMBRE: nombre.strip() or "Producto capturado"}
        fila.update({c: (None if _es_vacio(v) else v) for c, v in valores.items()})
        st.session_state["entrada_manual"] = pd.DataFrame([fila])[[COL_NOMBRE] + COLS_ENTRADA]

    if "entrada_manual" not in st.session_state:
        st.info(f"Llena el cuestionario y presiona **Buscar grasas Interlub** para ver las "
                f"**{K} recomendaciones**.", icon=":material/edit_note:")
        st.stop()
    return st.session_state["entrada_manual"].copy()


fila = entrada_desde_pdf() if modo == MODO_PDF else entrada_manual()

# 3) Limpiar entrada + recomendar, capturando los print() como avisos --------------
avisos = io.StringIO()
resultados = None
error = None
analisis = {}  # nombre_lubricante -> resultado de analizar()
error_mod = None
with contextlib.redirect_stdout(avisos):
    try:
        entrada = preparar_entrada(fila, valores_validos(catalogo))
        resultados = recomendar(entrada, catalogo, modelo, metodo=METODOS[etiqueta], k=K)
    except Exception as e:  # noqa: BLE001
        error = e

    # Modificaciones sugeridas (try aparte: si fallan, las recomendaciones se siguen mostrando)
    if mostrar_mods and error is None and resultados is not None and not resultados.empty:
        try:
            for _, consulta in entrada.iterrows():
                nombre = consulta.get("nombre_lubricante", consulta.name)
                analisis[nombre] = analizar(
                    consulta, catalogo, modelo, metodo=METODOS[etiqueta], k=K, n_vars=int(n_vars),
                    objetivo=None if objetivo == SIN_OBJETIVO else objetivo)
                analisis[nombre]["consulta"] = consulta  # para simular cada variable por separado
        except Exception as e:  # noqa: BLE001
            error_mod = e

for linea in avisos.getvalue().splitlines():
    if linea.strip():
        st.warning(linea.strip())

if error is not None:
    st.error(f"Ocurrió un error al generar las recomendaciones: {error}")
    st.stop()

# 4) Caso límite: nada comparable ----------------------------------------------------
if resultados is None or resultados.empty:
    st.error(
        "No se pudo generar ninguna recomendación: la entrada no tiene datos "
        "en común con el catálogo. Revisa los datos de entrada."
    )
    st.stop()

if error_mod is not None:
    st.error(f"No se pudieron calcular las modificaciones sugeridas: {error_mod}")

# 5) Detalles opcionales del catálogo ------------------------------------------------
if mostrar_detalle:
    extra = catalogo.drop_duplicates(subset="CodigoProducto").copy()
    extra["CodigoProducto"] = extra["CodigoProducto"].astype(str)
    extra = extra.drop(columns=[c for c in extra.columns
                                if c in resultados.columns and c != "CodigoProducto"])
    resultados = (resultados
                  .assign(CodigoProducto=resultados["CodigoProducto"].astype(str))
                  .merge(extra, on="CodigoProducto", how="left"))

# 6) Resumen + descarga ----------------------------------------------------------------
st.markdown(f'<div class="il-titulo-seccion">{_icono("pulso")} Resultados</div>', unsafe_allow_html=True)
c1, c2, c3 = st.columns(3)
c1.metric(":material/inventory_2: Productos consultados", resultados["nombre_lubricante"].nunique())
c2.metric(":material/recommend: Recomendaciones", len(resultados))
c3.metric(":material/memory: Algoritmo", etiqueta)

st.download_button(
    "Descargar resultados (CSV)",
    data=resultados.to_csv(index=False).encode("utf-8"),
    file_name="recomendaciones.csv",
    mime="text/csv",
    icon=":material/download:",
)

st.caption(
    "**Cobertura**: fracción de los datos de la consulta que se pudo comparar "
    "con el producto recomendado (1.0 = todos)."
)

# 7) Un bloque por lubricante ------------------------------------------------------------
config_columnas = {
    "posicion": st.column_config.NumberColumn("Posición", format="%d"),
    "similitud": st.column_config.NumberColumn("Similitud", format="%.3f"),
    "cobertura": st.column_config.ProgressColumn(
        "Cobertura", min_value=0.0, max_value=1.0, format="%.2f"
    ),
}

for nombre, tabla in resultados.groupby("nombre_lubricante", sort=False):
    tabla = tabla.drop(columns="nombre_lubricante").sort_values("posicion")
    st.markdown(
        f'<div class="il-res-head"><div class="il-res-ico">{_icono("gota")}</div><div>'
        '<div class="il-res-label">Producto consultado</div>'
        f'<div class="il-res-nombre">{html.escape(str(nombre))}</div></div>'
        f'<div class="il-res-pill">{_icono("diana")} Top {len(tabla)}</div></div>'
        + _podio(tabla),
        unsafe_allow_html=True,
    )
    with st.expander("Ver tabla completa de recomendaciones", icon=":material/table_chart:"):
        st.dataframe(tabla, hide_index=True, width="stretch", column_config=config_columnas)
    if (tabla["cobertura"] < 1).any():
        st.caption("⚠️ Algunas recomendaciones se calcularon con datos parciales (cobertura < 1).")

    res = analisis.get(nombre)
    if res is not None:
        with st.expander("Qué modificar para parecerse a las recomendadas", icon=":material/tune:"):
            mods = res["modificaciones"]
            if mods.empty:
                st.write("No hay diferencias que modificar.")
            for cod, g in mods.groupby("CodigoProducto", sort=False):
                st.markdown(f":material/arrow_forward: **Para parecerse a {cod}** "
                            f"(similitud {g['similitud'].iloc[0]:.3f})")
                st.dataframe(
                    g[["variable", "sugerencia", "cambio_pct"]],
                    hide_index=True,
                    width="stretch",
                    column_config={"cambio_pct": st.column_config.NumberColumn("Cambio (%)", format="%.1f")},
                )

            info = res["regresion"]

            # Valor de la variable elegida en la ficha (rangos: punto medio) y su estimado
            if objetivo != SIN_OBJETIVO:
                cons = res["consulta"]
                valor = tabla_numerica(pd.DataFrame([cons])).iloc[0][objetivo]
                m1, m2 = st.columns(2)
                m1.metric(f"{objetivo} en la ficha",
                          "No reportado" if pd.isna(valor) else f"{valor:,.2f}")
                if info:
                    m2.metric("Estimado por el modelo", f"{predecir_variable(info, cons):,.2f}")
                if f"{objetivo}_lo" in cons.index:
                    st.caption("Esta variable es un rango: se usa su punto medio.")

            if info:
                alcance = f" (familia {info['familia']})" if info["familia"] else ""
                st.markdown(f"**Regresión lineal para estimar {info['objetivo']}**{alcance}")
                st.caption(f"Grasas usadas: {info['n']} · R² (validación cruzada): {info['r2_cv']:.3f} "
                           f"· MAE: {info['mae_cv']:.2f}")
                st.dataframe(info["coeficientes"], hide_index=True, width="stretch")
                efectos = efecto_por_variable(info, res["consulta"], res["modificaciones"])
                if efectos.empty:
                    st.caption("Ninguna de las variables sugeridas es predictora del modelo, "
                               "así que no hay efecto que estimar.")
                else:
                    st.markdown(f"Efecto estimado en {info['objetivo']} de cambiar cada variable por separado:")
                    st.dataframe(efectos, hide_index=True, width="stretch")
                    st.caption("Cada fila cambia solo esa variable. Las variables que no son predictoras "
                               "del modelo no aparecen porque no afectan la estimación.")

st.markdown(f'<div class="il-pie">{_icono("gota")} <b>Interlub</b> · The Uncommon Lubricant Company '
            '· Recomendador de lubricantes</div>', unsafe_allow_html=True)
