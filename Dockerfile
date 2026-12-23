# Production Dockerfile for LUNA (Single-URL: Frontend + Backend + ML Inference)
FROM node:22-alpine AS frontend-builder

WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
# Empty VITE_API_BASE_URL tells the frontend to use same-origin relative /api/v1/... requests
ENV VITE_API_BASE_URL=""
RUN npm run build

FROM python:3.12-slim AS runner

# Prevent Python from writing .pyc files and buffer stdout/stderr
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production

WORKDIR /app

# Install system dependencies if needed (e.g. for psycopg/c-extensions)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend application, frozen ML inference, migrations, and built frontend
COPY backend ./backend
COPY ml ./ml
COPY alembic ./alembic
COPY alembic.ini .
COPY --from=frontend-builder /frontend/dist ./frontend_dist

# Create non-root user for security
RUN adduser --disabled-password --gecos "" appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# Apply database migrations automatically before booting Uvicorn to ensure schema parity before traffic
CMD ["sh", "-c", "alembic upgrade head && uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 2"]
