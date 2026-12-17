# syntax=docker/dockerfile:1
FROM rust:1-slim-bookworm AS builder

ARG ORBITA_REPO=https://github.com/k-wrk/Orbita.git
ARG ORBITA_REF=main
# A release tag (for example v0.9.19) pins the version measured; empty means the ORBITA_REF branch.
ARG ORBITA_TAG=

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    pkg-config \
    git \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN if [ -n "${ORBITA_TAG}" ]; then \
      cargo install --git "${ORBITA_REPO}" --tag "${ORBITA_TAG}" --locked --root /out orbita-cli; \
    else \
      cargo install --git "${ORBITA_REPO}" --branch "${ORBITA_REF}" --root /out orbita-cli; \
    fi

FROM debian:bookworm-slim AS runtime

RUN mkdir -p /app /data /seed
COPY --from=builder /out/bin/ob /usr/local/bin/ob
COPY orbita-app /app

WORKDIR /app
ENV APP_ENV=production
ENV HOST=0.0.0.0
ENV PORT=8080
ENV ORBITA_DB=/data/bench.db

EXPOSE 8080

CMD ["sh", "-c", "cp /seed/bench.db /data/bench.db && exec ob run --allow-net --allow-read --allow-write --allow-env src/main.tyl"]
