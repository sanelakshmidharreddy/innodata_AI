# Multi-stage build: compile the React UI, then serve it with FastAPI on one port.
# Deploy target: Render / Railway / Fly.io / any Docker host.

FROM node:20-slim AS frontend
WORKDIR /app/web/frontend
COPY web/frontend/package.json web/frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/frontend/ ./
# VITE_API_BASE is empty for the single-service build (same-origin /api + /ws).
ARG VITE_API_BASE=""
ENV VITE_API_BASE=${VITE_API_BASE}
RUN npm run build

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000
WORKDIR /app
COPY web/requirements.txt web/requirements.txt
RUN pip install --no-cache-dir -r web/requirements.txt
COPY . .
COPY --from=frontend /app/web/frontend/dist web/frontend/dist
RUN python -c "from web.backend.main import app; print('[build] FastAPI app import OK')"
EXPOSE 8000
CMD ["sh", "-c", "python run_web.py --host 0.0.0.0 --port ${PORT:-8000}"]
