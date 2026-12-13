# Runs the API and the React dashboard (/app/) from the committed snapshot: no downloads needed.
FROM python:3.12-slim
WORKDIR /srv
# Low-memory mode keeps the API under ~400 MB so it fits a 512 MB host (see docs/architecture.md).
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 GOLDENHOUR_LOW_MEMORY=1
COPY requirements.txt .
# rasterio is only needed to rebuild population data, so it is skipped here.
RUN grep -v -i "rasterio\|streamlit\|plotly" requirements.txt > /tmp/req.txt && pip install -r /tmp/req.txt
COPY . .
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s CMD python -c "import urllib.request as u,os;u.urlopen('http://127.0.0.1:%s/health' % os.environ.get('PORT','8000'))"
CMD ["sh", "-c", "uvicorn src.api.app:app --host 0.0.0.0 --port ${PORT:-8000}"]
