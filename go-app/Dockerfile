# syntax=docker/dockerfile:1
FROM golang:1.24-bookworm AS builder

WORKDIR /build
COPY go-app/go.mod ./
COPY go-app/main.go go-app/te.go go-app/ws.go ./
RUN go mod tidy && CGO_ENABLED=1 go build -ldflags="-s -w" -o /bench-go .

FROM debian:bookworm-slim AS runtime
RUN mkdir -p /data /seed
COPY --from=builder /bench-go /usr/local/bin/bench-go
ENV BENCH_DB=/data/bench.db
EXPOSE 8080
CMD ["sh", "-c", "cp /seed/bench.db /data/bench.db && exec /usr/local/bin/bench-go"]
