# Extracción de fichas técnicas (punto 1)

Lee el PDF de una ficha técnica de la competencia y regresa sus productos con las 25 variables del diccionario de datos de Interlub.

## Uso

```python
from interlub2.extraccion import extraer_ficha, ficha_a_dataframe

ficha = extraer_ficha("ficha.pdf")   # acepta ruta o bytes (lo que da Streamlit al subir un archivo)
df = ficha_a_dataframe(ficha)        # DataFrame: una fila por producto o grado
```

Requiere `GEMINI_API_KEY` en el `.env` (ver `.env.example`). Cada quien usa su propia key de Google AI Studio.

## Qué entrega

- **Una fila por producto o grado.** Una ficha puede traer varios (Starplex trae 6).
- **26 columnas:** `nombre_lubricante` + las 25 variables de Interlub, con sus nombres exactos y en el mismo orden (`COLUMNAS_INTERLUB` en `esquema.py`).
- `nombre_lubricante` es el nombre comercial completo (línea + grado). Es la columna que usa el combo box de Streamlit. Si se junta con el dataset de Interlub, renombrarla a `CodigoProducto`.
- **Valores crudos**, tal como aparecen en el PDF: `245(471)`, `0,45`, `4000 N`, `> 300`, `n/a`. La conversión a números la hace la etapa de limpieza.
- **Celda vacía** = la ficha no reporta esa propiedad.

`extraer_ficha` regresa además un objeto `Ficha` con el **nombre original** de cada propiedad en el PDF (`nombre_pdf`), útil para auditar de dónde salió cada valor.

## Archivos

| Archivo | Qué hace |
|---|---|
| `esquema.py` | Molde de la respuesta (`Ficha` → `Producto` → `ValorExtraido`) y `COLUMNAS_INTERLUB` |
| `extraer.py` | `extraer_ficha()` (llamada a Gemini) y `ficha_a_dataframe()`. Aquí vive `INSTRUCCION`, el prompt con las reglas |
| `pdf_a_texto.py` | `leer_pdf()` con pdfplumber. Quedó de la etapa de exploración; el pipeline final no lo usa |

## Cómo funciona

- Modelo: `gemini-3.5-flash-lite` (plan gratuito: 500 peticiones al día).
- Salida estructurada: Gemini responde con un JSON que sigue el esquema `Ficha` (`response_schema`), con `temperature=0`.
- Todos los campos son **obligatorios pero aceptan `null`**: así Gemini tiene que decidir campo por campo en vez de saltárselos.
- Las reglas críticas van en `INSTRUCCION` y no en las descripciones del esquema: con este modelo, las descripciones se ignoraban (probado con el mismo PDF y el mismo esquema).

## Validación

Las 5 fichas de `data/raw/competencia/pdfs/` (14 productos) se revisaron celda por celda contra el ground truth hecho a mano (`data/raw/competencia/ground_truth/`). Cada regla de `INSTRUCCION` corrige un error real observado:

| Regla | Error que corrige |
|---|---|
| 1–2 | Valores inventados con datos de otra columna (Ventómetro de Starplex EP 0) |
| 5 | Water spray-off (D4049) metido como lavado por agua (D1264) |
| 6, 8 | Viscosidad de grasas en la columna equivocada / viscosidad a 100 °C omitida |
| 9 | Familia sin llenar, o llenada con una descripción larga |
| 10 | Grado ISO metido en aceite base; "ISO VG 100" puesto como viscosidad |
| 11 | Penetración tras 10,000 golpes puesta como estabilidad mecánica |
| 12 | Carga de una prueba "pasa" puesta como punto de soldadura |
| 13 | Porcentaje de espesante pegado al tipo |
| 14 | Registro NSF (H1) que solo viene en el texto |

## Limitaciones conocidas

- `temperature=0` no garantiza respuestas idénticas entre corridas: un error puede aparecer en una corrida y no en otra.
- Cambiar una regla puede romper otra (pasó con el H1 de ANDEROL): después de cualquier cambio a `INSTRUCCION`, volver a correr y revisar las 5 fichas completas.
- Solo se probó con fichas de grasas.
- Plan gratuito de Gemini: límite diario y Google puede usar lo que se le manda. Solo mandar fichas públicas de la competencia, nunca datos de Interlub. Para producción se recomienda un plan de pago.