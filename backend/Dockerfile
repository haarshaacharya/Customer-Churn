FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./backend/requirements.txt
COPY requirements-ml.txt ./requirements-ml.txt
RUN pip install --no-cache-dir -r backend/requirements.txt -r requirements-ml.txt

COPY backend/__init__.py ./backend/__init__.py
COPY backend/alembic.ini ./backend/alembic.ini
COPY backend/migrations ./backend/migrations
COPY backend/app ./backend/app
COPY backend/test_setup.py ./backend/test_setup.py
COPY src ./src
COPY data/uploads/Telco-Customer-Churn.csv ./data/uploads/Telco-Customer-Churn.csv

RUN mkdir -p data/processed data/reports models/datasets

EXPOSE 8002

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8002/health')" || exit 1

CMD ["sh", "-c", "alembic -c backend/alembic.ini upgrade head && uvicorn backend.app.main:app --host 0.0.0.0 --port 8002"]
