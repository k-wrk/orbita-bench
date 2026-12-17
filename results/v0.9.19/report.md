# Stress Test Report — Simulated \$12 Droplet (1 vCPU, 2 GB RAM, SQLite WAL)

## Scenario 8 — Operational Footprint

| Stack | Image Size | Cold Start (ms) | Idle RAM (MiB) | Peak RAM (MiB) |
| :--- | ---: | ---: | ---: | ---: |
| **orbita** | 175MB | 53.1 | 3.2 | 64.6 |

## Scenarios 1–7 — Throughput (RPS) & Latency (p50 / p95)

| Scenario | orbita (RPS / p50 / p95 / err%) |
| :--- | :--- |
| 1. Baseline (Ping + User Auth) | **8749.63** / 5.73ms / 7.1ms / 0.0% |
| 2. DB Read (Paginated JOIN) | **4124.56** / 12.11ms / 14.4ms / 0.0% |
| 3. DB Write (Validated INSERT) | **5282.67** / 6.38ms / 21.76ms / 0.0% |
| 4. SSR HTML (50 rows) | **3040.78** / 16.6ms / 18.74ms / 0.0% |
| 5a. Cache Hit (Stats) | **7320.27** / 6.91ms / 8.15ms / 0.0% |
| 5b. Cache Miss (Agg SQL) | **60.86** / 847.53ms / 858.9ms / 0.0% |
| 6. CPU (100KB JSON + SHA-256) | **1090.87** / 28.97ms / 30.59ms / 0.0% |
| 7. Saturation (500 VUs) + Soak | **4193.23** / 57.47ms / 136.03ms / 0.0% |
