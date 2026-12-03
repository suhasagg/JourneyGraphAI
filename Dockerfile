FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY journeygraph ./journeygraph
RUN pip install --no-cache-dir . && useradd --create-home --uid 10001 app && mkdir -p /app/data && chown app:app /app/data
USER app
EXPOSE 8000
CMD ["uvicorn","journeygraph.api:app","--host","0.0.0.0","--port","8000"]
