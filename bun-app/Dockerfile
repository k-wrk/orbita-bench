# syntax=docker/dockerfile:1
FROM oven/bun:1.2-debian
WORKDIR /app
RUN mkdir -p /data /seed
COPY bun-app/server.ts ./
ENV BENCH_DB=/data/bench.db
EXPOSE 8080
CMD ["sh", "-c", "cp /seed/bench.db /data/bench.db && exec bun run server.ts"]
