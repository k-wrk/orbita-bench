#!/bin/sh
set -eu

echo "[entrypoint] Starting heliodbd (sync=${HELIODB_SYNC_MODE}, memtable=${HELIODB_MAX_MEMTABLE_MB}MB)..."
heliodbd &
HELIO_PID=$!

# Wait for HelioDB health endpoint
i=0
while [ "$i" -lt 100 ]; do
  if curl -sf http://127.0.0.1:6789/health >/dev/null 2>&1; then
    echo "[entrypoint] heliodbd is ready (pid=${HELIO_PID})"
    break
  fi
  i=$((i + 1))
  sleep 0.1
done

if ! kill -0 "$HELIO_PID" 2>/dev/null; then
  echo "[entrypoint] heliodbd exited prematurely!" >&2
  exit 1
fi

trap 'kill "$HELIO_PID" 2>/dev/null || true' TERM INT

echo "[entrypoint] Starting Orbita (ob) on ${HOST}:${PORT}..."
exec ob run --allow-net --allow-read --allow-env src/main.tyl
