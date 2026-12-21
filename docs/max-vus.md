---
title: Max Concurrent VUs
hide:
  - navigation
---

# Max Concurrent VUs (Orbita v1.0.0)

Standalone concurrency ceiling test for **Orbita (`ob` v1.0.0)** under a fixed SLA:

- **SLA per step:** `< 1.0%` HTTP errors **and** `p95 < 250 ms`
- **Traffic mix (keep-alive):** 40% `GET /api/ping`, 30% `GET /api/users/:id` (with `X-Api-Key`), 20% `GET /api/posts?page=1..10&limit=20&tag=tech` (SQLite JOIN), 10% `GET /ssr?limit=50` (server-rendered HTML)
- **Step duration:** 15 seconds per VU level (after 5s warm-up at 50 VUs)
- **Container limit:** `2 GB RAM`, `0 swap`, Apple silicon (OrbStack Docker)

---

## Summary

| Profile | Max VUs (SLA passed) | Throughput at peak | p50 / p95 at peak | Error rate | RAM at peak |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **1 vCPU (1 worker)** | **3,000 VUs** | 3,874 RPS | 35.0 / 68.3 ms | 0.95% | **24.7 MiB** |
| **4 vCPU (4 workers)** | **1,500 VUs** | **11,295 RPS** | 27.4 / 226.1 ms | **0.01%** | **73.4 MiB** |

> At **4 vCPU**, Orbita also sustains **2,000 VUs** with **0.00% errors** and **9,693 RPS** (`90.0 MiB` RAM), crossing the 250 ms p95 threshold only slightly (`276.9 ms`). At **500 VUs**, it delivers **21,814 RPS** at `63.5 ms` p95 with `46.0 MiB` RAM.

---

## 1 vCPU (1 worker, 2 GB RAM)

| Concurrent VUs | RPS | p50 | p95 | Errors | RAM | SLA |
| ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| 100 | 12,407.4 | 7.9 ms | 10.9 ms | 0.00% | 9.6 MiB | PASS |
| 250 | 12,950.0 | 18.7 ms | 24.2 ms | 0.00% | 13.8 MiB | PASS |
| 500 | 12,204.4 | 41.6 ms | 63.3 ms | 0.00% | 20.4 MiB | PASS |
| 1,000 | 5,399.2 | 52.3 ms | 75.0 ms | 0.00% | 21.6 MiB | PASS |
| 1,500 | 4,088.1 | 42.9 ms | 63.4 ms | 0.13% | 23.5 MiB | PASS |
| 2,000 | 3,736.0 | 44.4 ms | 78.1 ms | 0.21% | 23.5 MiB | PASS |
| **3,000** | **3,873.8** | **35.0 ms** | **68.3 ms** | **0.95%** | **24.7 MiB** | **PASS** |
| 4,000 | 3,720.2 | 39.5 ms | 80.7 ms | 1.48% | 23.6 MiB | FAIL (err > 1%) |

---

## 4 vCPU (4 workers, 2 GB RAM)

| Concurrent VUs | RPS | p50 | p95 | Errors | RAM | SLA |
| ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| 100 | 20,201.5 | 2.3 ms | 7.6 ms | 0.00% | 34.6 MiB | PASS |
| 250 | 15,817.9 | 4.4 ms | 17.0 ms | 0.01% | 38.1 MiB | PASS |
| 500 | 21,813.8 | 9.2 ms | 63.5 ms | 0.00% | 46.0 MiB | PASS |
| 1,000 | 10,581.1 | 21.2 ms | 213.7 ms | 0.00% | 56.7 MiB | PASS |
| **1,500** | **11,295.0** | **27.4 ms** | **226.1 ms** | **0.01%** | **73.4 MiB** | **PASS** |
| 2,000 | 9,693.3 | 40.5 ms | 276.9 ms | 0.00% | 90.0 MiB | FAIL (p95 > 250ms) |

---

## Reproducing

```bash
BENCH_LABEL=v1.0.0 python3 -u scripts/max_vus_run.py
```

Raw output is stored in `results/v1.0.0/max_vus.json`.
