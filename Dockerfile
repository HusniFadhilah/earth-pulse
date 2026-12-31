# Not built or tested in the authoring environment (no Docker available there).
FROM node:22-slim AS web
WORKDIR /web
COPY web/package*.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY engine engine
COPY api api
COPY data/aoi data/aoi
COPY --from=web /web/out web/out
RUN useradd -m pulse && mkdir -p /app/data/runs /app/data/cache && chown -R pulse /app/data
USER pulse
EXPOSE 8000
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
