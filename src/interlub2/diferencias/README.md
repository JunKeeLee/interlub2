# Diferencias vs Interlub y regresión · etapa 3

**Responsable:** Daniela Velderrain

```python
from interlub2.diferencias import analizar, imprimir_reporte
res = analizar(consulta, catalogo, modelo, metodo="gower", k=5, n_vars=5,
               objetivo="Punto_de_Gota_°C")    # objetivo es opcional
imprimir_reporte(res)
```

## Diferencias
Compara la grasa de la competencia con cada una de las 5 recomendadas, variable por variable:

| Tipo | Cómo se mide | Acción |
|---|---|---|
| Categórica | Distinta o igual | Cambiar |
| Numérica | Diferencia normalizada con la escala del catálogo (logaritmo en viscosidades) | Aumentar / disminuir |
| Rango | Hueco entre intervalos; si se traslapan, no hay diferencia | Aumentar / disminuir |

Se ordenan por `peso × min(diferencia / escala, 1)`, el mismo criterio que Gower, y se muestran las `n_vars` principales.

## Regresión lineal
- **Datos:** entrena solo con productos de la misma familia; los rangos se resumen con su punto medio.
- **Predictores:** hasta 6, los más correlacionados con el objetivo, evitando los casi duplicados (correlación > 0.85). Usa unos 5 productos por predictor.
- **Evaluación:** R² y MAE de **validación cruzada**, sobre productos que el modelo no vio al entrenar.
- **Uso:** estima propiedades que la ficha no reporta y el efecto de cambiar cada variable.
