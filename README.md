# Orbita Stress Test Benchmarks (Simulated \$12 Droplet)

> The results of each release, with the machine they ran on, are published as a site (`zensical build`; pages written by `scripts/build_docs.py` from `results/`). Start at `docs/index.md`. The microbenchmarks in Rust are in `rust/`.

Reproducible end-to-end stress benchmark comparing **Orbita (`ob`)** against 7 production web stacks under identical hardware limits simulating a **DigitalOcean Basic Droplet (\$12/month)**:

- **Hardware Cap:** `1.0 vCPU`, `2 GB RAM`, `0 swap` (`--cpus=1.0 --memory=2g --memory-swap=2g`)
- **Database:** Identical **SQLite WAL** database (`1,000 users`, `50,000 posts` with indexes, `synchronous=NORMAL`, `busy_timeout=5000`)
- **Load Generator:** `k6` running outside the container, one stack container running at a time
- **Production Tuning:** All stacks run in full production mode (OPcache JIT, YJIT, Java 21 Virtual Threads, compiled routes/views, cached templates)

---

## Results Summary (0.0% Errors Across All 8 Stacks)

| Stack | Baseline (RPS) | DB Read (RPS) | DB Write (RPS) | SSR HTML (RPS) | Cache Hit (RPS) | Saturation 500 VUs (RPS / p95) | Cold Start | Peak RAM |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- | ---: | ---: |
| **Orbita (`ob`)** | **7,387** | **2,901** | **4,257** | **1,604** | **6,681** | **2,931** *(197 ms)* | **34 ms** | **18.4 MiB** |
| **Go 1.24** | 19,287 | 5,174 | 10,755 | 1,546 | 15,155 | 4,087 *(279 ms)* | 109 ms | 53.9 MiB |
| **Spring Boot 3** | 4,495 | 3,649 | 3,658 | 1,468 | 8,620 | 4,344 *(106 ms)* | 4,470 ms | 277.2 MiB |
| **Symfony 7.4** | 4,406 | 3,211 | 4,230 | 2,823 | 4,372 | 2,897 *(160 ms)* | 680 ms | 75.0 MiB |
| **Django 5** | 2,804 | 1,805 | 2,160 | 608 | 2,310 | 1,218 *(469 ms)* | 482 ms | 109.2 MiB |
| **Rails 8 (YJIT)** | 1,534 | 1,088 | 978 | 915 | 1,549 | 1,173 *(1,986 ms)* | 1,249 ms | 256.6 MiB |
| **Laravel Octane** | 1,048 | 842 | 691 | 508 | 1,021 | 866 *(538 ms)* | 1,037 ms | 178.0 MiB |
| **Laravel FPM** | 286 | 247 | 220 | 194 | 247 | 239 *(2,006 ms)* | 1,473 ms | 132.9 MiB |

## Results by release

Each release has its own folder (`results/<tag>/`: `summary.json`, `report.md` and `meta.json`). Only the same machine
compares: read `meta.json` before quoting a number.

| Release | Baseline | DB Read | DB Write | SSR HTML | Cache Hit | Saturation 500 VUs (RPS / p95) | Cold start | Peak RAM | Machine |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- | ---: | ---: | :--- |
| [v1.0.0 (4 vCPU)](results/v1.0.0-4cpu/) | **30,886** | **12,626** | **8,275** | **8,883** | **22,317** | **12,069** *(48 ms)* | 80 ms | 218.1 MiB | Apple silicon, Docker (OrbStack), 4 vCPU / 2 GB per stack |
| [v1.0.0 (1 vCPU)](results/v1.0.0/) | **14,512** | **6,008** | **7,096** | **4,258** | **12,819** | **6,423** *(90 ms)* | 135 ms | 83.9 MiB | Apple silicon, Docker (OrbStack), 1 vCPU / 2 GB per stack |
| [v0.9.19](results/v0.9.19/) | 8,750 | 4,125 | 5,283 | 3,041 | 7,320 | 4,193 *(136 ms)* | 53 ms | 64.6 MiB | Apple silicon, Docker (OrbStack), 1 vCPU / 2 GB per stack |

---

## Scenarios

1. **Baseline:** `GET /api/ping` + `GET /api/users/:id` (with `X-Api-Key` header + PK lookup) — 50 VUs
2. **DB Read:** `GET /api/posts?page=1..10&limit=20&tag=<tag>` (INNER JOIN over 50k posts) — 50 VUs
3. **DB Write:** `POST /api/orders` (JSON validation + concurrent SQLite WAL `INSERT`) — 50 VUs
4. **SSR HTML:** `GET /ssr?limit=50` (layout + 50-row table + HTML XSS escaping) — 50 VUs
5. **Cache Hit / Miss:** `GET /api/stats` (TTL 60s native cache) vs `GET /api/stats?nocache=1` (full-scan SQLite control) — 50 VUs
6. **CPU-Bound:** `POST /api/hash` (~100 KB JSON parse + 100 chained SHA-256 hashes) — 30 VUs
7. **Saturation + Soak:** Mixed realistic traffic ramping `50 -> 150 -> 300 -> 500 VUs` followed by sustained soak at `150 VUs`
8. **Operational Footprint:** Docker image size, cold start to first `200 OK`, idle RAM, and peak RAM under 500 VUs

---

## How to Run

### Prerequisites
- Docker & Docker Compose
- `k6` (`brew install k6`)
- Python 3
- Optional for reports: `weasyprint` (PDFs) and `uv` (`python-pptx` for PPTX)

### 1. Seed the SQLite database
```bash
python3 seed/generate_db.py seed/bench.db
```

### 2. Build & Run Benchmarks
```bash
docker compose build --parallel
BENCH_DURATION=12s SOAK_DURATION=25s python3 -u k6/run_all.py
```

Run a subset of stacks or a longer soak test:
```bash
BENCH_STACKS=orbita,go BENCH_DURATION=30s SOAK_DURATION=10m python3 -u k6/run_all.py
```

### 2b. Measure one Orbita release and keep its numbers

Results are kept **per release**, next to a `meta.json` that says what they were measured on (Orbita version, k6,
Docker, CPUs and memory of the machine, durations):

```bash
docker build -f orbita-app/Dockerfile --build-arg ORBITA_TAG=v0.9.19 -t bench-orbita:latest .
BENCH_STACKS=orbita BENCH_LABEL=v0.9.19 python3 -u k6/run_all.py   # writes results/v0.9.19/summary.json and meta.json
```

Numbers from different machines are not comparable: compare releases measured on the same machine, and read
`meta.json` before quoting a number. The table above was measured earlier and before this layout; see `results/`
for the files it came from.

### 3. Regenerate Reports (PDF & Swiss Design PPTX)
```bash
python3 k6/generate_pdf.py --title "Orbita vs Laravel" --subtitle "Octane & FPM" --stacks orbita,laravel-octane,laravel-fpm --output results/orbita-vs-laravel.pdf
uv run --with python-pptx python3 k6/generate_ppt_swiss.py
```
