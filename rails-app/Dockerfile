# syntax=docker/dockerfile:1
FROM ruby:3.4-slim-bookworm

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libsqlite3-dev \
    libpq-dev \
    libyaml-dev \
    pkg-config \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY rails-app/Gemfile /app/Gemfile
RUN bundle install --jobs 4

COPY rails-app/config.ru /app/config.ru
COPY rails-app/config /app/config
COPY rails-app/views /app/views

RUN mkdir -p /data /seed
ENV RAILS_ENV=production
ENV RUBY_YJIT_ENABLE=1
ENV BENCH_DB=/data/bench.db
EXPOSE 8080

CMD ["sh", "-c", "cp /seed/bench.db /data/bench.db && exec bundle exec puma -b tcp://0.0.0.0:8080 -w ${BENCH_WORKERS:-2} -t 5:5 --preload"]
