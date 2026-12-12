# Runs the API and the React dashboard (/app/) from the committed snapshot: no downloads needed.
FROM python:3.12-slim
WORKDIR /srv
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
COPY requirements.txt .
# rasterio is only needed to rebuild population data, so it is skipped here.
RUN grep -v -i "rasterio\|streamlit\|plotly" requirements.txt > /tmp/req.txt && pip install -r /tmp/req.txt
COPY . .
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s CMD python -c "import urllib.request as u;u.urlopen('http://127.0.0.1:8000/health')"
CMD ["uvicorn", "src.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
