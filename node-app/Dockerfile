# syntax=docker/dockerfile:1
FROM node:22-bookworm AS builder
WORKDIR /app
COPY node-app/package.json ./
RUN npm install --omit=dev

FROM node:22-bookworm-slim
WORKDIR /app
RUN mkdir -p /data /seed
COPY --from=builder /app/node_modules ./node_modules
COPY node-app/package.json node-app/server.js node-app/cluster.js ./
ENV NODE_ENV=production BENCH_DB=/data/bench.db
EXPOSE 8080
CMD ["sh", "-c", "cp /seed/bench.db /data/bench.db && if [ \"${BENCH_WORKERS:-1}\" -gt 1 ]; then exec node cluster.js; else exec node server.js; fi"]
