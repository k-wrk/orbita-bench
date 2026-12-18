# syntax=docker/dockerfile:1
FROM oven/bun:1.2-debian
WORKDIR /app
RUN mkdir -p /data /seed
COPY bun-app/server.ts bun-app/start.sh ./
ENV BENCH_DB=/data/bench.db
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
