# Simulador de Jubilación e Inversión

Aplicación Streamlit para simular crecimiento de capital con fondos indexados y bonos. Usa Finnhub para datos.

## Requisitos
- Python 3.8–3.11
- Agregar la clave de Finnhub en `.streamlit/secrets.toml`:

```
FINNHUB_API_KEY = "tu_api_key"
```

o exportarla como variable de entorno `FINNHUB_API_KEY`.

## Ejecutar
```
pip install -r requirements.txt
streamlit run app.py
```
