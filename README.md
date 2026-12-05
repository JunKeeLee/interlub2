# Recomendador de grasas Interlub

Recibe la ficha técnica de un producto de la competencia (PDF) o sus propiedades capturadas a mano, y regresa las **5 grasas del catálogo de Interlub más parecidas**, en qué difieren y una estimación por regresión de las propiedades que falten.

Reto con **Interlub** como socio formador · *Aplicación de métodos multivariados en ciencia de datos* (MA2003B) · Tecnológico de Monterrey, agosto–diciembre 2026 · Equipo 5.

---

## La pipeline

```mermaid
flowchart LR
    A["Ficha técnica PDF<br/>de la competencia"] --> B["1 · Extracción<br/>Gemini + esquema"]
    M["Cuestionario<br/>manual"] --> C
    B -->|"26 columnas<br/>valores crudos"| C["2 · Limpieza<br/>de la entrada"]
    C -->|"tabla comparable<br/>rangos _lo / _hi"| D["2 · Recomendador<br/>filtros + pesos + similitud"]
    K[("Catálogo Interlub<br/>limpio, cifrado")] --> D
    D -->|"top 5"| E["3 · Diferencias<br/>+ regresión"]
    D --> F["4 · App Streamlit"]
    E --> F
```

| Etapa | Qué hace | Carpeta | Responsable |
|---|---|---|---|
| **1. Extracción** | Lee el PDF con Gemini y salida estructurada: un producto por fila y las 25 variables del diccionario de Interlub, con valores tal cual vienen en la ficha | [`src/interlub2/extraccion/`](src/interlub2/extraccion/) | Oscar Baltazar |
| **2. Limpieza y recomendador** | Limpia la entrada contra el catálogo, filtra por familia y grado alimenticio, y ordena por similitud con 3 métodos | [`src/interlub2/limpieza/`](src/interlub2/limpieza/) · [`src/interlub2/recomendador/`](src/interlub2/recomendador/) | Tamara Hernández |
| **3. Diferencias vs Interlub** | Variables en las que más difiere cada recomendada, y regresión lineal para estimar propiedades | [`src/interlub2/diferencias/`](src/interlub2/diferencias/) | Daniela Velderrain |
| **4. Interfaz** | App en Streamlit: subir PDF o capturar a mano, ver las 5 grasas, sus diferencias y descargar el CSV | [`app/`](app/) | Jun Kee Lee |

Cada parte se desarrolló por separado. El **contrato** entre ellas son las 25 columnas del diccionario de Interlub más `nombre_lubricante`, con los mismos nombres y en el mismo orden (`COLUMNAS_INTERLUB` en `esquema.py` y `COLS_ENTRADA` en `funciones.py`).

---

## Estructura del repo

```
interlub2/
├── app/
│   └── app.py                     # 4 · Interfaz en Streamlit
├── src/interlub2/
│   ├── extraccion/                # 1 · PDF → tabla (Gemini)
│   ├── limpieza/                  # 2 · Entrada cruda → tabla comparable
│   ├── recomendador/              # 2 · Filtros, pesos y 3 métodos de similitud
│   └── diferencias/               # 3 · Diferencias + regresión lineal
├── notebooks/                     # Exploración (pdfplumber, pruebas con Gemini)
├── pruebas/                       # Scripts para correr el flujo sin la app
├── data/                          # Solo archivos .dvc: los datos viven cifrados en DagsHub
├── scripts/                       # Cifrar / descifrar con age, configurar DVC
├── .env.example                   # Variables necesarias (sin valores)
└── pyproject.toml                 # Dependencias (uv)
```

---

## Cómo correrlo

Requisitos: [uv](https://docs.astral.sh/uv/), [age](https://github.com/FiloSottile/age) y la llave del equipo (`.age/key.txt`, se comparte por canal seguro y **nunca** se sube).

```bash
# 1. Dependencias
uv sync

# 2. Datos (cifrados en DagsHub vía DVC)
cp .env.example .env              # llenar DVC_DAGSHUB_TOKEN y GEMINI_API_KEY
bash scripts/setup_dvc_remote.sh
uv run dvc pull
bash scripts/dvc_decrypt.sh       # descifra todo data/ con .age/key.txt

# 3. App
uv run streamlit run app/app.py
```

`GEMINI_API_KEY` solo hace falta para el modo PDF; el cuestionario manual funciona sin ella. Cada quien usa su propia key de [Google AI Studio](https://aistudio.google.com).

Sin la app:

```bash
uv run python pruebas/prueba_flujo.py            # los 3 algoritmos sobre entrada_prueba.csv
uv run python pruebas/prueba_modificaciones.py   # diferencias + regresión con un catálogo inventado
```

---

## Cómo funciona cada etapa

### 1 · Extracción (`src/interlub2/extraccion/`)
- **Modelo:** Gemini 3.5 Flash Lite con salida estructurada: un esquema Pydantic con las 25 variables, `temperature=0`.
- **Campos:** todos son obligatorios pero aceptan `null`, así que el modelo decide campo por campo en lugar de saltárselos.
- **Valores:** se copian tal cual vienen en el PDF, sin convertir unidades, y cada uno guarda cómo se llamaba la propiedad en la ficha (trazabilidad).
- **Reglas:** el prompt tiene 14, y cada una corrige un error real observado.
- **Validación:** contra un ground truth hecho a mano, celda por celda: 5 fichas, 14 productos.

Detalle en el [README de la extracción](src/interlub2/extraccion/README.md).

### 2 · Limpieza y recomendador (`limpieza/`, `recomendador/`)
- **Limpieza de la entrada:**
  - Valida las 25 columnas y convierte a número lo numérico.
  - Estandariza categorías contra los valores del catálogo, sin acentos ni mayúsculas.
  - Agrupa colores y convierte el registro NSF en *grado alimenticio sí/no*.
  - Separa los rangos (`265 - 295`, `> 300`) en límites `_lo` y `_hi`.
- **Filtros obligatorios:** misma familia; si la consulta es grado alimenticio, solo productos con NSF.
- **Pesos del diccionario de Interlub:** "Categoría" = 3, "Flexible" = 2, "Relevancia baja" = 1.
- **Tres métodos:**
  - **Conteo + coseno:** "sopa de palabras" con tramos por cuantiles (5 por familia) y etiquetas repetidas según su peso.
  - **Coseno ponderado:** cada etiqueta aparece una vez, multiplicada por la raíz de su peso.
  - **Gower:** compara variable por variable, con escalas por familia y logaritmo en viscosidades. En los rangos, la distancia es el hueco entre intervalos. Penaliza a los productos que no reportan las variables de la consulta (cobertura^α).

### 3 · Diferencias vs Interlub (`diferencias/`)
- **Diferencias:** para cada una de las 5 recomendadas, ordena las variables por `peso × min(diferencia / escala, 1)`, el mismo criterio que Gower, y muestra aumentar, disminuir o cambiar.
- **Regresión lineal por familia:**
  - Usa hasta 6 predictores elegidos por correlación y evita los casi duplicados (correlación > 0.85).
  - Se evalúa con R² y MAE de validación cruzada.
  - Sirve para estimar propiedades que la ficha no reporta.

### 4 · Interfaz (`app/`)
- **Modelo y extracción:** el modelo se construye una sola vez (`st.cache_resource`) y cada PDF va a Gemini una sola vez (`st.cache_data`).
- **Dos entradas:** PDF o cuestionario manual con las 25 variables.
- **Resultados:** las 5 grasas con su similitud y cobertura, las diferencias, la regresión y la descarga en CSV.

---

## Datos y seguridad

- **Datos cifrados:** el **catálogo de Interlub es confidencial**. Él y las fichas de la competencia viven **cifrados con age** en DagsHub vía DVC; en Git solo hay archivos `.dvc`.
- **Llaves:** `.env` y `.age/key.txt` están en `.gitignore` y nunca se suben.
- **Gemini gratuito:** en el plan gratuito, Google puede usar lo que se le manda. Por eso **solo se le envían fichas públicas de la competencia, nunca datos de Interlub.**

## Limitaciones conocidas

- **Valores crudos contra la limpieza:** el extractor entrega valores crudos, como `260 °C`, `4000 N` o `Lithium Complex`, y la limpieza solo reconoce números y categorías del catálogo. Lo que no reconoce queda vacío y la app lo avisa. En la app se pueden revisar los datos extraídos antes de recomendar.
- **No es 100 % determinista:** `temperature=0` no garantiza respuestas idénticas entre corridas de Gemini.
- **Solo grasas:** la extracción se validó únicamente con fichas de grasas.
