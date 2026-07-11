# Energy Supply Chain Resilience platform — backend + dashboard image.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies first for better layer caching.
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt \
    # Optional infra adapters (uncomment matching services in docker-compose):
    && pip install --no-cache-dir "psycopg[binary]==3.2.3" || true

# Copy the application and the static dashboard.
COPY backend backend
COPY index.html app.js styles.css ./

EXPOSE 8000

# One process serves both the API and the dashboard at /.
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
