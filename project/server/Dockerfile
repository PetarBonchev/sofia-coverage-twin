FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libexpat1 osmium-tool fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml ./
COPY src ./src
COPY data ./data
RUN pip install --no-cache-dir -e ".[test]"
ENV PYTHONUNBUFFERED=1 \
    PYGEOAPI_CONFIG=/app/src/sct/api/pygeoapi.yml \
    PYGEOAPI_OPENAPI=/app/openapi.yml
RUN pygeoapi openapi generate $PYGEOAPI_CONFIG --output-file $PYGEOAPI_OPENAPI
COPY tests ./tests
