# Interfaz · etapa 4

**Responsable:** Jun Kee Lee

```bash
uv run streamlit run app/app.py      # desde la raíz del repo
```

- **Dos formas de entrada:** subir la ficha técnica en PDF (pasa por el extractor con Gemini) o capturar las 25 variables en un cuestionario.
- **Barra lateral:** algoritmo de similitud, número de diferencias a mostrar y variable a estimar con regresión.
- **Resultados:** las 5 grasas con similitud y cobertura, diferencias con cada una, regresión y descarga en CSV.
- **Caché:** el modelo se construye una vez (`st.cache_resource`) y cada PDF va a Gemini una sola vez (`st.cache_data`), para no gastar la cuota diaria.
- **Catálogo:** la app lo lee de `data/processed/interlub/catalogo_lubricantes_limpio.csv`, que se obtiene con `dvc pull` + `scripts/dvc_decrypt.sh`.
