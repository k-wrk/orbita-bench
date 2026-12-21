#!/usr/bin/env python3
"""Measure Orbita's maximum concurrent VUs under SLA (err < 1%, p95 < 250ms) at 1 vCPU and 4 vCPU."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMPOSE = ROOT / "docker-compose.yml"
STEPS = [100, 250, 500, 1000, 1500, 2000, 3000, 4000]
DURATION = os.environ.get("MAX_VUS_DURATION", "15s")
LABEL = os.environ.get("BENCH_LABEL", "v1.0.0")


def sh(cmd, env=None, check=True):
    return subprocess.run(cmd, env=env, check=check, text=True, capture_output=True)


def mem_mib(container="bench-orbita"):
    r = sh(["docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", container], check=False)
    if r.returncode != 0 or not r.stdout.strip():
        return 0.0
    used = r.stdout.strip().split("/")[0].strip()
    if used.endswith("GiB"):
        return float(used[:-3]) * 1024.0
    if used.endswith("MiB"):
        return float(used[:-3])
    if used.endswith("KiB"):
        return float(used[:-3]) / 1024.0
    return 0.0


def run_profile(cpus: int, workers: int):
    env = os.environ.copy()
    env["BENCH_CPUS"] = str(cpus)
    env["ORBITA_WORKERS"] = str(workers)
    env["BENCH_WORKERS"] = str(workers)

    print(f"\n=== Max Concurrent VUs: Orbita ({cpus} vCPU, {workers} worker(s), 2 GB RAM) ===")
    sh(["docker", "compose", "-f", str(COMPOSE), "down", "--remove-orphans"], env=env, check=False)
    sh(["docker", "compose", "-f", str(COMPOSE), "up", "-d", "--wait", "postgres"], env=env)
    sh(["docker", "compose", "-f", str(COMPOSE), "up", "-d", "orbita"], env=env)

    # Wait for health
    for _ in range(50):
        r = sh(["curl", "-sf", "http://127.0.0.1:8081/api/ping"], check=False)
        if r.returncode == 0:
            break
        time.sleep(0.2)

    # Warm-up 5s at 50 VUs
    sh(["k6", "run", "--quiet", "-e", "VUS=50", "-e", "DURATION=5s", str(ROOT / "k6/max_vus.js")], check=False)

    steps_out = []
    max_passed = 0
    for vus in STEPS:
        summary_file = Path(f"/tmp/k6_max_vus_{cpus}cpu_{vus}.json")
        if summary_file.exists():
            summary_file.unlink()
        print(f"  -> {vus} VUs ({DURATION}) ...", flush=True)
        r = sh(
            [
                "k6", "run", "--quiet",
                "--summary-export", str(summary_file),
                "-e", f"VUS={vus}",
                "-e", f"DURATION={DURATION}",
                str(ROOT / "k6/max_vus.js"),
            ],
            check=False,
        )
        ram = round(mem_mib(), 1)
        data = json.loads(summary_file.read_text()) if summary_file.exists() else {}
        metrics = data.get("metrics", {})
        rps = round(metrics.get("http_reqs", {}).get("rate", 0.0), 1)
        p50 = round(metrics.get("http_req_duration", {}).get("med", 0.0), 1)
        p95 = round(metrics.get("http_req_duration", {}).get("p(95)", 0.0), 1)
        err = round(metrics.get("http_req_failed", {}).get("value", 1.0) * 100.0, 2)
        passed = (err < 1.0) and (p95 < 250.0) and (rps > 0)
        status = "PASS" if passed else "FAIL (SLA)"
        print(f"     RPS: {rps:8.1f} | p50: {p50:6.1f}ms | p95: {p95:6.1f}ms | err: {err:5.2f}% | RAM: {ram:5.1f} MiB | {status}", flush=True)
        steps_out.append({
            "vus": vus,
            "rps": rps,
            "p50_ms": p50,
            "p95_ms": p95,
            "err_pct": err,
            "ram_mib": ram,
            "passed": passed,
        })
        if passed:
            max_passed = vus
        else:
            break

    sh(["docker", "compose", "-f", str(COMPOSE), "down", "--remove-orphans"], env=env, check=False)
    return {"cpus": cpus, "workers": workers, "max_vus": max_passed, "steps": steps_out}


def main():
    out = {
        "release": LABEL,
        "sla": {"max_err_pct": 1.0, "max_p95_ms": 250, "step_duration": DURATION},
        "profiles": {
            "1cpu": run_profile(1, 1),
            "4cpu": run_profile(4, 4),
        },
    }
    dest = ROOT / "results" / LABEL / "max_vus.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=2) + "\n")
    print(f"\nSaved {dest}")


if __name__ == "__main__":
    main()
