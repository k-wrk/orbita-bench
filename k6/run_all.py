#!/usr/bin/env python3
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMPOSE_FILE = ROOT / "docker-compose.yml"
K6_DIR = ROOT / "k6"
# BENCH_LABEL (for example v0.9.19) keeps the results of one Orbita release apart: results/<label>/.
LABEL = os.environ.get("BENCH_LABEL", "").strip()
RESULTS_DIR = ROOT / "results" / LABEL if LABEL else ROOT / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

STACKS = [
    {"name": "orbita", "service": "orbita", "container": "bench-orbita", "image": "bench-orbita:latest", "port": 8081},
    {"name": "orbita-batch", "service": "orbita-batch", "container": "bench-orbita-batch", "image": "bench-orbita:latest", "port": 8091},
    {"name": "laravel-fpm", "service": "laravel-fpm", "container": "bench-laravel-fpm", "image": "bench-laravel-fpm:latest", "port": 8082},
    {"name": "laravel-octane", "service": "laravel-octane", "container": "bench-laravel-octane", "image": "bench-laravel-octane:latest", "port": 8083},
    {"name": "rails", "service": "rails", "container": "bench-rails", "image": "bench-rails:latest", "port": 8084},
    {"name": "django", "service": "django", "container": "bench-django", "image": "bench-django:latest", "port": 8085},
    {"name": "symfony", "service": "symfony", "container": "bench-symfony", "image": "bench-symfony:latest", "port": 8086},
    {"name": "springboot", "service": "springboot", "container": "bench-springboot", "image": "bench-springboot:latest", "port": 8087},
    {"name": "go", "service": "go", "container": "bench-go", "image": "bench-go:latest", "port": 8088},
    {"name": "node", "service": "node", "container": "bench-node", "image": "bench-node:latest", "port": 8089},
    {"name": "bun", "service": "bun", "container": "bench-bun", "image": "bench-bun:latest", "port": 8090},
]

DURATION = os.environ.get("BENCH_DURATION", "15s")
SOAK_DURATION = os.environ.get("SOAK_DURATION", "30s")

SCENARIOS = [
    {"id": "1_baseline", "label": "1. Baseline (Ping + User Auth)", "script": "1_baseline.js", "env": {"DURATION": DURATION}},
    {"id": "2_db_read", "label": "2. DB Read (Paginated JOIN)", "script": "2_db_read.js", "env": {"DURATION": DURATION}},
    {"id": "3_db_write", "label": "3. DB Write (Validated INSERT)", "script": "3_db_write.js", "env": {"DURATION": DURATION}},
    {"id": "4_ssr", "label": "4. SSR HTML (50 rows)", "script": "4_ssr.js", "env": {"DURATION": DURATION}},
    {"id": "5a_cache_hit", "label": "5a. Cache Hit (Stats)", "script": "5_cache.js", "env": {"DURATION": DURATION, "CACHE_MODE": "hit"}},
    {"id": "5b_cache_miss", "label": "5b. Cache Miss (Agg SQL)", "script": "5_cache.js", "env": {"DURATION": DURATION, "CACHE_MODE": "miss"}},
    {"id": "6_cpu_crypto", "label": "6. CPU (100KB JSON + SHA-256)", "script": "6_cpu_json_crypto.js", "env": {"DURATION": DURATION}},
    {"id": "7_saturation_soak", "label": "7. Saturation (500 VUs) + Soak", "script": "7_saturation_soak.js", "env": {"SOAK_DURATION": SOAK_DURATION}, "once": True},
]

# TechEmpower-style scenarios on PostgreSQL (the same endpoints and rules on every stack)
TE_SCENARIOS = [
    {"id": "te_plaintext", "label": "TE plaintext", "script": "te.js", "env": {"DURATION": DURATION, "TE_PATH": "/te/plaintext", "TE_CHECK": "Hello, World!"}},
    {"id": "te_json", "label": "TE JSON serialization", "script": "te.js", "env": {"DURATION": DURATION, "TE_PATH": "/te/json", "TE_CHECK": "Hello, World!"}},
    {"id": "te_db", "label": "TE single query", "script": "te.js", "env": {"DURATION": DURATION, "TE_PATH": "/te/db", "TE_CHECK": "randomNumber"}},
    {"id": "te_queries", "label": "TE 20 queries", "script": "te.js", "env": {"DURATION": DURATION, "TE_PATH": "/te/queries?queries=20", "TE_CHECK": "randomNumber", "TE_ITEMS": "20"}},
    {"id": "te_fortunes", "label": "TE fortunes", "script": "te.js", "env": {"DURATION": DURATION, "TE_PATH": "/te/fortunes", "TE_CHECK": "&lt;script&gt;alert"}},
    {"id": "te_updates", "label": "TE 20 updates", "script": "te.js", "env": {"DURATION": DURATION, "TE_PATH": "/te/updates?queries=20", "TE_CHECK": "randomNumber", "TE_ITEMS": "20"}},
]

# BENCH_SUITE=sqlite|te|all (default all)
SUITE = os.environ.get("BENCH_SUITE", "all").strip() or "all"
ALL_SCENARIOS = (SCENARIOS if SUITE in ("sqlite", "all") else []) + (TE_SCENARIOS if SUITE in ("te", "all") else [])

# BENCH_SCENARIOS=te_queries,te_updates keeps only those scenarios (by id), for repeating one measurement.
_only = {x.strip() for x in os.environ.get("BENCH_SCENARIOS", "").split(",") if x.strip()}
if _only:
    ALL_SCENARIOS = [sc for sc in ALL_SCENARIOS if sc["id"] in _only]

# Every scenario is warmed up (its numbers thrown away) and then measured REPS times; the result is the median.
REPS = int(os.environ.get("BENCH_REPS", "3"))
WARMUP = os.environ.get("BENCH_WARMUP", "5s")


def sh(cmd, check=True, capture=True):
    return subprocess.run(cmd, check=check, text=True, capture_output=capture)


def parse_mem_mib(mem_str: str) -> float:
    # e.g. "18.45MiB / 2GiB" or "1.05GiB / 2GiB" or "512KiB / 2GiB"
    part = mem_str.split("/")[0].strip()
    m = re.match(r"([0-9.]+)\s*([A-Za-z]+)", part)
    if not m:
        return 0.0
    val = float(m.group(1))
    unit = m.group(2).lower()
    if unit.startswith("gib") or unit == "gb":
        return val * 1024.0
    if unit.startswith("mib") or unit == "mb":
        return val
    if unit.startswith("kib") or unit == "kb":
        return val / 1024.0
    return val / (1024.0 * 1024.0)


def parse_cpu_pct(cpu_str: str) -> float:
    try:
        return float(cpu_str.strip().rstrip("%"))
    except ValueError:
        return 0.0


def sample_stats(container: str):
    res = sh(
        ["docker", "stats", "--no-stream", "--format", "{{.CPUPerc}}|{{.MemUsage}}", container],
        check=False,
    )
    if res.returncode != 0 or "|" not in res.stdout:
        return 0.0, 0.0
    cpu_s, mem_s = res.stdout.strip().split("|", 1)
    return parse_cpu_pct(cpu_s), parse_mem_mib(mem_s)


def get_image_size(image: str) -> str:
    res = sh(["docker", "images", image, "--format", "{{.Size}}"], check=False)
    return res.stdout.strip() if res.returncode == 0 else "N/A"


def wait_for_ready(url: str, timeout: float = 30.0) -> float:
    t0 = time.perf_counter()
    deadline = t0 + timeout
    while time.perf_counter() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as resp:
                if resp.status == 200:
                    return (time.perf_counter() - t0) * 1000.0
        except Exception:
            time.sleep(0.05)
    raise RuntimeError(f"Timeout waiting for {url}")


def smoke_test(base_url: str, stack_name: str):
    # 1. ping
    with urllib.request.urlopen(f"{base_url}/api/ping", timeout=5) as r:
        assert r.status == 200, f"{stack_name} ping failed"
    # 2. user
    req = urllib.request.Request(f"{base_url}/api/users/42", headers={"X-Api-Key": "bench-secret"})
    with urllib.request.urlopen(req, timeout=5) as r:
        assert r.status == 200, f"{stack_name} user failed"
    # 3. posts
    with urllib.request.urlopen(f"{base_url}/api/posts?page=1&limit=5&tag=rust", timeout=5) as r:
        assert r.status == 200, f"{stack_name} posts failed"
    # 4. orders
    order_req = urllib.request.Request(
        f"{base_url}/api/orders",
        data=json.dumps({"user_id": 1, "item": "Smoke", "quantity": 1, "total": 9.99}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(order_req, timeout=5) as r:
        assert r.status == 201, f"{stack_name} order failed"
    # 5. ssr
    with urllib.request.urlopen(f"{base_url}/ssr?limit=10", timeout=5) as r:
        body = r.read().decode("utf-8", errors="ignore")
        assert r.status == 200 and "<table>" in body, f"{stack_name} ssr failed"
    # 6. stats
    with urllib.request.urlopen(f"{base_url}/api/stats", timeout=5) as r:
        assert r.status == 200, f"{stack_name} stats failed"
    # 7. hash
    hash_req = urllib.request.Request(
        f"{base_url}/api/hash",
        data=json.dumps({"records": [{"id": 1, "payload": "abc"}]}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(hash_req, timeout=5) as r:
        assert r.status == 200, f"{stack_name} hash failed"
    if SUITE in ("te", "all"):
        te_smoke_test(base_url, stack_name)
    print(f"  [OK] Smoke test passed for {stack_name}")


def te_smoke_test(base_url, stack_name):
    """The answers must be the ones the TechEmpower rules ask for, or the numbers compare nothing."""
    def get(path):
        with urllib.request.urlopen(f"{base_url}{path}", timeout=10) as r:
            return r.status, r.headers.get("Content-Type", ""), r.read().decode("utf-8")

    st, ct, body = get("/te/plaintext")
    assert st == 200 and body == "Hello, World!" and ct.startswith("text/plain"), f"{stack_name} /te/plaintext: {st} {ct} {body!r}"
    st, ct, body = get("/te/json")
    assert st == 200 and json.loads(body) == {"message": "Hello, World!"} and "json" in ct, f"{stack_name} /te/json: {body!r}"
    st, _, body = get("/te/db")
    w = json.loads(body)
    assert st == 200 and set(w) == {"id", "randomNumber"} and 1 <= w["id"] <= 10000 and isinstance(w["randomNumber"], int), f"{stack_name} /te/db: {body!r}"
    for path, n in (("/te/queries?queries=20", 20), ("/te/queries?queries=0", 1), ("/te/queries?queries=abc", 1), ("/te/queries?queries=501", 500), ("/te/updates?queries=20", 20)):
        st, _, body = get(path)
        arr = json.loads(body)
        assert st == 200 and len(arr) == n and all(set(x) == {"id", "randomNumber"} for x in arr), f"{stack_name} {path}: {body[:120]!r}"
    st, ct, body = get("/te/fortunes")
    assert st == 200 and ct.startswith("text/html"), f"{stack_name} /te/fortunes: {st} {ct}"
    assert "<script>alert(" not in body and "&lt;script&gt;alert(" in body, f"{stack_name} /te/fortunes does not escape the script fortune"
    assert "フレームワークのベンチマーク" in body and "Additional fortune added at request time." in body, f"{stack_name} /te/fortunes misses rows"
    assert body.index("A bad random number generator") < body.index("After enough decimal"), f"{stack_name} /te/fortunes is not sorted"


def run_k6_once(stack: dict, sc: dict, out_json: Path, extra_env: dict) -> dict:
    """One k6 run; returns its metrics, or {"error": ...}."""
    base_url = f"http://127.0.0.1:{stack['port']}"
    stop_event = threading.Event()
    peak_mem = [0.0]
    peak_cpu = [0.0]

    def monitor():
        while not stop_event.is_set():
            cpu, mem = sample_stats(stack["container"])
            if mem > peak_mem[0]:
                peak_mem[0] = mem
            if cpu > peak_cpu[0]:
                peak_cpu[0] = cpu
            stop_event.wait(1.0)

    t = threading.Thread(target=monitor, daemon=True)
    t.start()

    env = os.environ.copy()
    env["BASE_URL"] = base_url
    env.update(sc["env"])
    env.update(extra_env)

    cmd = ["k6", "run", "--quiet", "--summary-export", str(out_json), str(K6_DIR / sc["script"])]
    res = subprocess.run(cmd, env=env, text=True, capture_output=True)
    stop_event.set()
    t.join(timeout=3.0)

    if res.returncode != 0 and not out_json.exists():
        return {"error": res.stderr}

    m = json.loads(out_json.read_text()).get("metrics", {})
    reqs = m.get("http_reqs", {})
    dur = m.get("http_req_duration", {})
    failed = m.get("http_req_failed", {})
    checks = m.get("checks", {})
    return {
        "rps": round(reqs.get("rate", 0.0), 2),
        "total_reqs": int(reqs.get("count", 0)),
        "p50_ms": round(dur.get("med", 0.0), 2),
        "p95_ms": round(dur.get("p(95)", 0.0), 2),
        "p99_ms": round(dur.get("p(99)", 0.0) if "p(99)" in dur else dur.get("max", 0.0), 2),
        "max_ms": round(dur.get("max", 0.0), 2),
        "err_pct": round(failed.get("value", 0.0) * 100.0, 2),
        "checks_pct": round(checks.get("value", 1.0) * 100.0, 2),
        "peak_mem_mib": round(peak_mem[0], 1),
        "peak_cpu_pct": round(peak_cpu[0], 1),
    }


def median(values):
    v = sorted(values)
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def run_k6_scenario(stack: dict, sc: dict) -> dict:
    """Warm up (thrown away), then measure REPS times and keep the median of each metric and the spread of the rate."""
    reps = 1 if sc.get("once") else REPS
    print(f"  -> {sc['label']}: warm-up {WARMUP}, then {reps} run(s) ...")
    if not sc.get("once"):
        run_k6_once(stack, sc, RESULTS_DIR / ".warmup.json", {"DURATION": WARMUP})
        (RESULTS_DIR / ".warmup.json").unlink(missing_ok=True)

    runs = []
    for i in range(1, reps + 1):
        r = run_k6_once(stack, sc, RESULTS_DIR / f"{stack['name']}_{sc['id']}_r{i}.json", {})
        if "error" in r:
            print(f"  [ERR] k6 failed: {r['error']}")
            return r
        runs.append(r)

    out = {k: round(median([r[k] for r in runs]), 2) for k in runs[0]}
    out["peak_mem_mib"] = round(max(r["peak_mem_mib"] for r in runs), 1)
    out["peak_cpu_pct"] = round(max(r["peak_cpu_pct"] for r in runs), 1)
    out["total_reqs"] = int(median([r["total_reqs"] for r in runs]))
    rates = [r["rps"] for r in runs]
    mean = sum(rates) / len(rates)
    sd = (sum((x - mean) ** 2 for x in rates) / (len(rates) - 1)) ** 0.5 if len(rates) > 1 else 0.0
    out["reps"] = len(runs)
    out["rps_runs"] = rates
    out["rps_min"] = min(rates)
    out["rps_max"] = max(rates)
    out["rps_cv_pct"] = round(sd / mean * 100.0, 1) if mean else 0.0
    return out


def write_meta(run_stacks):
    """What the numbers were measured on, next to them: without it a result cannot be compared or repeated."""
    def out(cmd):
        try:
            return sh(cmd, check=False).stdout.strip()
        except Exception:
            return ""

    ob_version = ""
    if any(s["name"] == "orbita" for s in run_stacks):
        ob_version = out(["docker", "run", "--rm", "--entrypoint", "ob", "bench-orbita:latest", "--version"])
    commit_file = Path(os.environ.get("ORBITA_SRC", "")) / "COMMIT"
    meta = {
        "orbita_commit": commit_file.read_text().strip() if os.environ.get("ORBITA_SRC") and commit_file.exists() else "",
        "label": LABEL,
        "cpus": os.environ.get("BENCH_CPUS", "1"),
        "date": time.strftime("%Y-%m-%d %H:%M:%S %z"),
        "stacks": [s["name"] for s in run_stacks],
        "orbita": ob_version,
        "k6": out(["k6", "version"]),
        "docker": out(["docker", "version", "--format", "{{.Server.Version}} ({{.Server.Os}}/{{.Server.Arch}})"]),
        "docker_cpus": out(["docker", "info", "--format", "{{.NCPU}}"]),
        "docker_memory_bytes": out(["docker", "info", "--format", "{{.MemTotal}}"]),
        "host": out(["uname", "-srm"]),
        "images": {s["name"]: out(["docker", "image", "inspect", "--format", "{{.Id}}", s["image"]])[:19] for s in run_stacks},
        "bench_duration": DURATION,
        "warmup": WARMUP,
        "repetitions": REPS,
        "suite": SUITE,
        "postgres": "postgres:16-alpine, 2 CPUs, shared by every stack (TechEmpower-style scenarios)",
        "soak_duration": SOAK_DURATION,
        "limits": "1.0 vCPU, 2 GB RAM per stack container",
    }
    (RESULTS_DIR / "meta.json").write_text(json.dumps(meta, indent=2))


def main():
    # Optional filter: BENCH_STACKS=rails,django,symfony,springboot,go
    selected = os.environ.get("BENCH_STACKS", "").strip()
    if selected:
        wanted = {s.strip() for s in selected.split(",") if s.strip()}
        run_stacks = [s for s in STACKS if s["name"] in wanted]
    else:
        run_stacks = STACKS

    # Stop any running benchmark containers first
    sh(["docker", "compose", "-f", str(COMPOSE_FILE), "down", "--remove-orphans"], check=False)
    # PostgreSQL for the TechEmpower-style scenarios: started once, and its data starts from init.sql every run
    sh(["docker", "compose", "-f", str(COMPOSE_FILE), "up", "-d", "--wait", "postgres"])

    summary_path = RESULTS_DIR / "summary.json"
    all_results = json.loads(summary_path.read_text()) if summary_path.exists() else {}

    # BENCH_COOLDOWN=<seconds> waits between stacks, so a laptop without a fan can cool down.
    cooldown = float(os.environ.get("BENCH_COOLDOWN", "0") or 0)
    for index, stack in enumerate(run_stacks):
        if index and cooldown > 0:
            print(f"\n  [cooldown] {cooldown:.0f}s before the next stack")
            sh(["docker", "compose", "-f", str(COMPOSE_FILE), "down", "--remove-orphans"], check=False)
            time.sleep(cooldown)
            sh(["docker", "compose", "-f", str(COMPOSE_FILE), "up", "-d", "--wait", "postgres"])
        name = stack["name"]
        print(f"\n=== Benchmarking {name} (1 vCPU, 2 GB RAM) ===")
        image_size = get_image_size(stack["image"])

        sh(["docker", "compose", "-f", str(COMPOSE_FILE), "up", "-d", stack["service"]])
        try:
            cold_start_ms = wait_for_ready(f"http://127.0.0.1:{stack['port']}/api/ping", timeout=45.0)
            time.sleep(1.0)
            _, idle_mem_mib = sample_stats(stack["container"])
            print(f"  [Footprint] Image: {image_size} | Cold Start: {cold_start_ms:.0f} ms | Idle RAM: {idle_mem_mib:.1f} MiB")

            smoke_test(f"http://127.0.0.1:{stack['port']}", name)

            stack_res = {
                "footprint": {
                    "image_size": image_size,
                    "cold_start_ms": round(cold_start_ms, 1),
                    "idle_mem_mib": round(idle_mem_mib, 1),
                },
                "scenarios": {},
            }

            overall_peak_mem = idle_mem_mib
            for sc in ALL_SCENARIOS:
                r = run_k6_scenario(stack, sc)
                stack_res["scenarios"][sc["id"]] = r
                if r.get("peak_mem_mib", 0) > overall_peak_mem:
                    overall_peak_mem = r["peak_mem_mib"]
                print(
                    f"     RPS: {r.get('rps', 0):8.1f} | p50: {r.get('p50_ms', 0):6.1f}ms | "
                    f"p95: {r.get('p95_ms', 0):6.1f}ms | err: {r.get('err_pct', 0):4.1f}% | "
                    f"RAM peak: {r.get('peak_mem_mib', 0):5.1f} MiB | spread: {r.get('rps_cv_pct', 0):4.1f}%"
                )

            stack_res["footprint"]["peak_mem_mib"] = round(overall_peak_mem, 1)
            all_results[name] = stack_res
            # Persist incrementally after each stack
            summary_path.write_text(json.dumps(all_results, indent=2))
        finally:
            sh(["docker", "compose", "-f", str(COMPOSE_FILE), "stop", stack["service"]], check=False)
            sh(["docker", "compose", "-f", str(COMPOSE_FILE), "rm", "-f", stack["service"]], check=False)

    write_meta(run_stacks)
    print(f"\nSaved full JSON results to {summary_path}")

    # Generate Markdown report for all stacks present in summary.json
    present_stacks = [s for s in STACKS if s["name"] in all_results]
    lines = [
        "# Stress Test Report — Simulated \\$12 Droplet (1 vCPU, 2 GB RAM, SQLite WAL)",
        "",
        "## Scenario 8 — Operational Footprint",
        "",
        "| Stack | Image Size | Cold Start (ms) | Idle RAM (MiB) | Peak RAM (MiB) |",
        "| :--- | ---: | ---: | ---: | ---: |",
    ]
    for s in present_stacks:
        fp = all_results[s["name"]]["footprint"]
        lines.append(
            f"| **{s['name']}** | {fp['image_size']} | {fp['cold_start_ms']} | {fp['idle_mem_mib']} | {fp['peak_mem_mib']} |"
        )

    lines += [
        "",
        "## Throughput (RPS, median of the runs) & latency (p50 / p95)",
        "",
        "| Scenario | " + " | ".join(f"{s['name']} (RPS / p50 / p95 / err%)" for s in present_stacks) + " |",
        "| :--- | " + " | ".join(":---" for _ in present_stacks) + " |",
    ]
    for sc in ALL_SCENARIOS:
        row = [sc["label"]]
        for s in present_stacks:
            r = all_results[s["name"]]["scenarios"].get(sc["id"])
            if not r or "rps" not in r:
                row.append("–")
                continue
            row.append(f"**{r['rps']}** / {r['p50_ms']}ms / {r['p95_ms']}ms / {r['err_pct']}%")
        lines.append("| " + " | ".join(row) + " |")

    report_path = RESULTS_DIR / "report.md"
    report_path.write_text("\n".join(lines) + "\n")
    print(f"Saved Markdown report to {report_path}")


if __name__ == "__main__":
    main()
