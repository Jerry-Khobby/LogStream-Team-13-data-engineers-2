FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update && apt-get install -y \
  build-essential \
  gcc \
  libpq-dev \
  curl \
  && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Install pytest for testing
RUN pip install pytest pytest-cov

COPY scripts/ ./scripts/
COPY tests/ ./tests/
COPY logs/  ./logs

RUN mkdir -p /app/logs

CMD ["sleep", "infinity"]