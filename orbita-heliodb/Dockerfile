# syntax=docker/dockerfile:1.6

# ------------------------------------------------------------------------------
# Stage 1: Build Orbita (ob) from local workspace (with pooled reqwest::Client)
# ------------------------------------------------------------------------------
FROM rust:1-slim-bookworm AS orbita-builder

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    pkg-config \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /src/orbita
COPY --from=orbita Cargo.toml Cargo.lock ./
COPY --from=orbita src ./src
COPY --from=orbita benches ./benches

RUN cargo build --release --bin ob

# ------------------------------------------------------------------------------
# Stage 2: Build HelioDB (heliodbd) from local workspace
# ------------------------------------------------------------------------------
FROM rust:1-slim-bookworm AS heliodb-builder

RUN apt-get update && apt-get install -y --no-install-recommends \
    pkg-config \
    libssl-dev \
    ca-certificates \
    protobuf-compiler \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /src/heliodb
COPY --from=heliodb Cargo.toml Cargo.lock ./
COPY --from=heliodb crates ./crates

RUN cargo build --release -p heliodb-server --bin heliodbd

# ------------------------------------------------------------------------------
# Stage 3: Single Runtime Container simulating $6 Droplet (1 vCPU, 1 GB RAM)
# ------------------------------------------------------------------------------
FROM debian:bookworm-slim AS runtime

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    libssl3 \
    curl \
    procps \
    && rm -rf /var/lib/apt/lists/*

COPY --from=orbita-builder /src/orbita/target/release/ob /usr/local/bin/ob
COPY --from=heliodb-builder /src/heliodb/target/release/heliodbd /usr/local/bin/heliodbd

RUN mkdir -p /app /data/heliodb
COPY app /app
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

WORKDIR /app

ENV HOST=0.0.0.0 \
    PORT=8080 \
    APP_ENV=production \
    HELIODB_BIND=0.0.0.0:6789 \
    HELIODB_DATA_DIR=/data/heliodb \
    HELIODB_SYNC_MODE=strict \
    HELIODB_MAX_MEMTABLE_MB=64 \
    HELIODB_MAX_BODY_MB=16 \
    HELIODB_URL=http://127.0.0.1:6789 \
    TOKIO_WORKER_THREADS=1 \
    RUST_LOG=warn

EXPOSE 8080 6789

CMD ["/entrypoint.sh"]
