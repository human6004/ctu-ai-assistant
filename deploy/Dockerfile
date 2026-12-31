FROM python:3.12-slim AS api
COPY --from=ghcr.io/astral-sh/uv:0.13.0 /uv /bin/uv
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-vie fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --no-cache --frozen --no-dev --no-install-project
ENV PATH="/app/.venv/bin:$PATH" PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1
COPY migrations migrations
COPY src/ctu_assistant src/ctu_assistant
RUN install -d -m 700 -o 10001 /var/lib/ctu-deletions /var/lib/ctu-files
USER 10001
CMD ["uvicorn", "ctu_assistant.api:from_env", "--factory", "--host", "0.0.0.0", "--no-access-log", "--forwarded-allow-ips", "*"]

FROM api AS contract
USER root
COPY src/export_openapi.py src/
RUN mkdir client && python src/export_openapi.py

FROM node:26-alpine AS web
WORKDIR /web
COPY client/package*.json ./
RUN npm ci --no-audit --no-fund
COPY --from=contract /app/client/openapi.json ./
RUN npm run generate
COPY client/index.html client/tsconfig.json ./
COPY client/src src
COPY client/public public
ARG VITE_UI_PREVIEW=0
RUN npm run build

FROM caddy:2-alpine AS proxy
COPY deploy/Caddyfile /etc/caddy/Caddyfile
COPY --from=web /web/dist /srv
