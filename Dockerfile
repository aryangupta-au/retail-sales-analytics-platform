FROM python:3.12-slim

WORKDIR /app
ENV PYTHONPATH=/app/src \
    PYTHONUNBUFFERED=1

COPY src ./src
COPY sql ./sql
COPY data ./data

# Seed a warehouse from the labelled synthetic sample data at build time so
# the API serves meaningful demo numbers immediately.
RUN python -m retail_analytics --db /app/retail_warehouse.db ingest \
      --sales data/sample/sample_sales.csv \
      --traffic data/sample/sample_traffic.csv \
      --inventory data/sample/sample_inventory.csv

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"

CMD ["python", "-m", "retail_analytics", "--db", "/app/retail_warehouse.db", \
     "serve", "--host", "0.0.0.0", "--port", "8000"]
