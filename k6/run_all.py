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
    {"name": "laravel-fpm", "service": "laravel-fpm", "container": "bench-laravel-fpm", "image": "bench-laravel-fpm:latest", "port": 8082},
    {"name": "laravel-octane", "service": "laravel-octane", "container": "bench-laravel-octane", "image": "bench-laravel-octane:latest", "port": 8083},
    {"name": "rails", "service": "rails", "container": "bench-rails", "image": "bench-rails:latest", "port": 8084},
    {"name": "django", "service": "django", "container": "bench-django", "image": "bench-django:latest", "port": 8085},
    {"name": "symfony", "service": "symfony", "container": "bench-symfony", "image": "bench-symfony:latest", "port": 8086},
    {"name": "springboot", "service": "springboot", "container": "bench-springboot", "image": "bench-springboot:latest", "port": 8087},
    {"name": "go", "service": "go", "container": "bench-go", "image": "bench-go:latest", "port": 8088},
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
    {"id": "7_saturation_soak", "label": "7. Saturation (500 VUs) + Soak", "script": "7_saturation_soak.js", "env": {"SOAK_DURATION": SOAK_DURATION}},
]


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
    print(f"  [OK] Smoke test passed for {stack_name}")


def run_k6_scenario(stack: dict, sc: dict) -> dict:
    base_url = f"http://127.0.0.1:{stack['port']}"
    out_json = RESULTS_DIR / f"{stack['name']}_{sc['id']}.json"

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

    cmd = [
        "k6", "run",
        "--quiet",
        "--summary-export", str(out_json),
        str(K6_DIR / sc["script"]),
    ]
    print(f"  -> Running {sc['label']} ...")
    res = subprocess.run(cmd, env=env, text=True, capture_output=True)
    stop_event.set()
    t.join(timeout=3.0)

    if res.returncode != 0 and not out_json.exists():
        print(f"  [ERR] k6 failed: {res.stderr}")
        return {"error": res.stderr}

    data = json.loads(out_json.read_text())
    m = data.get("metrics", {})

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
    meta = {
        "label": LABEL,
        "date": time.strftime("%Y-%m-%d %H:%M:%S %z"),
        "stacks": [s["name"] for s in run_stacks],
        "orbita": ob_version,
        "k6": out(["k6", "version"]),
        "docker": out(["docker", "version", "--format", "{{.Server.Version}} ({{.Server.Os}}/{{.Server.Arch}})"]),
        "docker_cpus": out(["docker", "info", "--format", "{{.NCPU}}"]),
        "docker_memory_bytes": out(["docker", "info", "--format", "{{.MemTotal}}"]),
        "host": out(["uname", "-srm"]),
        "bench_duration": DURATION,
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

    summary_path = RESULTS_DIR / "summary.json"
    all_results = json.loads(summary_path.read_text()) if summary_path.exists() else {}

    for stack in run_stacks:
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
            for sc in SCENARIOS:
                r = run_k6_scenario(stack, sc)
                stack_res["scenarios"][sc["id"]] = r
                if r.get("peak_mem_mib", 0) > overall_peak_mem:
                    overall_peak_mem = r["peak_mem_mib"]
                print(
                    f"     RPS: {r.get('rps', 0):8.1f} | p50: {r.get('p50_ms', 0):6.1f}ms | "
                    f"p95: {r.get('p95_ms', 0):6.1f}ms | err: {r.get('err_pct', 0):4.1f}% | "
                    f"RAM peak: {r.get('peak_mem_mib', 0):5.1f} MiB"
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
        "## Scenarios 1–7 — Throughput (RPS) & Latency (p50 / p95)",
        "",
        "| Scenario | " + " | ".join(f"{s['name']} (RPS / p50 / p95 / err%)" for s in present_stacks) + " |",
        "| :--- | " + " | ".join(":---" for _ in present_stacks) + " |",
    ]
    for sc in SCENARIOS:
        row = [sc["label"]]
        for s in present_stacks:
            r = all_results[s["name"]]["scenarios"][sc["id"]]
            row.append(f"**{r['rps']}** / {r['p50_ms']}ms / {r['p95_ms']}ms / {r['err_pct']}%")
        lines.append("| " + " | ".join(row) + " |")

    report_path = RESULTS_DIR / "report.md"
    report_path.write_text("\n".join(lines) + "\n")
    print(f"Saved Markdown report to {report_path}")


if __name__ == "__main__":
    main()
