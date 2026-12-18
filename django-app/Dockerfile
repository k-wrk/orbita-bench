# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm

WORKDIR /app
RUN pip install --no-cache-dir "django>=5.1,<6" "gunicorn>=23" "psycopg[binary]>=3.2"

COPY django-app/app.py /app/app.py
COPY django-app/templates /app/templates

RUN mkdir -p /data /seed
ENV BENCH_DB=/data/bench.db
EXPOSE 8080

CMD ["sh", "-c", "cp /seed/bench.db /data/bench.db && exec gunicorn app:application --bind 0.0.0.0:8080 --workers ${BENCH_WORKERS:-2} --threads 4 --worker-class gthread --keep-alive 5"]
