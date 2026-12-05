# Recomendador · etapa 2

**Responsable:** Tamara Hernández

```python
from interlub2.recomendador import preparar_modelo, recomendar, METODOS
modelo = preparar_modelo(catalogo)                         # una sola vez
top5 = recomendar(entrada, catalogo, modelo, metodo="gower", k=5)
```

## Filtros y pesos

- **Filtros obligatorios** (no suman puntos, descartan): misma `Familia`; si la consulta es grado alimenticio, solo productos con NSF.
- **Pesos**, tomados de la etiqueta de cada variable en el diccionario de Interlub:

| Peso | Etiqueta del diccionario | Variables |
|---|---|---|
| 3 | Categoría | Aceite base, espesante, grado NLGI, corrosión al cobre |
| 2 | Flexible | Grado ISO VG, viscosidad a 40 °C, viscosidad del aceite base a 40 °C, índice de viscosidad, penetración, punto de gota, punto de flama |
| 1 | Relevancia baja | Las 12 restantes (viscosidad a 100 °C, temperaturas de servicio, 4 bolas, Timken, color, etc.) |

## Los 3 métodos

| Método | Idea |
|---|---|
| **Conteo + coseno** | Cada lubricante se vuelve una "sopa de palabras". Los números caen en 5 tramos por cuantiles de su familia, y un rango ocupa todos los tramos que toca. Cada etiqueta se repite según su peso; después van `CountVectorizer` y similitud coseno. Favorece mucho las coincidencias de peso 3. |
| **Coseno ponderado** | La misma sopa, pero cada etiqueta aparece una vez (0/1) multiplicada por √peso, así que una coincidencia aporta exactamente su peso. |
| **Gower** | Compara variable por variable: categorías 1/0, números `1 − dif/escala` (escala p95−p5 por familia, logaritmo en viscosidades) y, en los rangos, el hueco entre intervalos. Se multiplica por `cobertura^0.5` para que un producto con pocos datos no le gane a uno que los tiene todos. |
