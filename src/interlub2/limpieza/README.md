# Limpieza de la entrada · etapa 2

**Responsable:** Tamara Hernández

Recibe la tabla cruda del extractor (o del cuestionario manual) y la deja lista para compararse con el catálogo de Interlub.

```python
from interlub2.limpieza import preparar_entrada, valores_validos
entrada = preparar_entrada(df_crudo, valores_validos(catalogo))
```

| Paso | Función | Qué hace |
|---|---|---|
| 1 | `validar_entrada` | Asegura las 25 columnas y `nombre_lubricante`; las faltantes quedan vacías y se avisa |
| 2 | `forzar_numericas` | Convierte a número las columnas numéricas directas |
| 3 | `estandarizar_categoria` | Lleva cada categoría a la forma del catálogo (sin acentos, mayúsculas ni símbolos) |
| 4 | `Color_Familia` | Agrupa tonos de color en familias (`MAPA_COLOR`) |
| 5 | `es_grado_alimenticio` | Registro NSF → 1/0 |
| 6 | `agregar_limites` | Rangos (`265 - 295`, `> 300`, `< 5`) → columnas `_lo` y `_hi` en 12 variables |

Lo que no reconoce no detiene el flujo: queda vacío y se imprime un aviso, que la app muestra en pantalla.
