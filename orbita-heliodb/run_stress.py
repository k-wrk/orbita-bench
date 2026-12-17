#!/usr/bin/env python3
"""Run full Orbita + HelioDB stress test on simulated $6 Droplet (1 vCPU, 1 GB RAM, 0 swap)."""

import json
import os
import subprocess
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).parent
CONTAINER = "bench-orbita-heliodb"
BASE_URL = "http://127.0.0.1:8090"
DURATION = os.environ.get("BENCH_DURATION", "15s")
SOAK_DURATION = os.environ.get("SOAK_DURATION", "25s")

SCENARIOS = [
    ("ping", "Baseline Ping (Orbita only, 50 VUs)", 50),
    ("point_read", "Point Read GET /api/users/:id -> HelioDB (50 VUs)", 50),
    ("query_read", "Query Read POST /v1/collections/posts/query (50 VUs)", 50),
    ("indexed_read", "Indexed Read GET /v1/indexes/posts/tag (50 VUs)", 50),
    ("db_write", "Durable Write POST /api/orders -> HelioDB WAL (50 VUs)", 50),
    ("cache_hit", "Cache Hit GET /api/stats (50 VUs)", 50),
    ("saturation", "Mixed Saturation 50->150->300->500 VUs + Soak", 500),
]


def parse_mem_mib(mem_str: str) -> float:
    s = mem_str.split("/")[0].strip()
    if s.endswith("GiB"):
        return float(s[:-3]) * 1024.0
    if s.endswith("MiB"):
        return float(s[:-3])
    if s.endswith("KiB"):
        return float(s[:-3]) / 1024.0
    return 0.0


def sample_process_rss() -> dict:
    """Read RSS (MiB) and CPU% for ob and heliodbd inside the container."""
    try:
        out = subprocess.check_output(
            ["docker", "exec", CONTAINER, "ps", "-eo", "comm=,rss=,%cpu="],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=3,
        )
        res = {"ob_mib": 0.0, "heliodbd_mib": 0.0, "ob_cpu": 0.0, "heliodbd_cpu": 0.0}
        for line in out.splitlines():
            parts = line.split()
            if len(parts) >= 3:
                comm, rss_kb, cpu = parts[0], float(parts[1]), float(parts[2])
                if comm == "ob":
                    res["ob_mib"] += rss_kb / 1024.0
                    res["ob_cpu"] += cpu
                elif comm == "heliodbd":
                    res["heliodbd_mib"] += rss_kb / 1024.0
                    res["heliodbd_cpu"] += cpu
        return res
    except Exception:
        return {}


class ResourceMonitor:
    def __init__(self):
        self._stop = threading.Event()
        self.peak_container_mib = 0.0
        self.peak_cpu_pct = 0.0
        self.peak_ob_mib = 0.0
        self.peak_helio_mib = 0.0
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._thread.join(timeout=5)

    def _run(self):
        while not self._stop.is_set():
            try:
                out = subprocess.check_output(
                    [
                        "docker",
                        "stats",
                        "--no-stream",
                        "--format",
                        "{{.MemUsage}}|{{.CPUPerc}}",
                        CONTAINER,
                    ],
                    text=True,
                    stderr=subprocess.DEVNULL,
                    timeout=3,
                ).strip()
                if "|" in out:
                    mem_s, cpu_s = out.split("|", 1)
                    mib = parse_mem_mib(mem_s)
                    cpu = float(cpu_s.strip().rstrip("%") or 0.0)
                    self.peak_container_mib = max(self.peak_container_mib, mib)
                    self.peak_cpu_pct = max(self.peak_cpu_pct, cpu)
            except Exception:
                pass

            procs = sample_process_rss()
            if procs:
                self.peak_ob_mib = max(self.peak_ob_mib, procs["ob_mib"])
                self.peak_helio_mib = max(self.peak_helio_mib, procs["heliodbd_mib"])

            self._stop.wait(1.0)


def run_scenario(mode: str, label: str, vus: int) -> dict:
    print(f"\n=== {label} ===", flush=True)
    mon = ResourceMonitor()
    mon.start()
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
        summary_path = tf.name

    try:
        env = os.environ.copy()
        env.update({
            "BASE_URL": BASE_URL,
            "MODE": mode,
            "DURATION": DURATION,
            "SOAK_DURATION": SOAK_DURATION,
            "VUS": str(vus),
        })
        proc = subprocess.run(
            ["k6", "run", "--summary-export", summary_path, str(ROOT / "k6_bench.js")],
            env=env,
            text=True,
            capture_output=True,
        )
        mon.stop()
        if proc.returncode != 0:
            print(proc.stderr[-500:] if proc.stderr else proc.stdout[-500:])

        with open(summary_path) as f:
            data = json.load(f)

        m = data.get("metrics", {})
        reqs = m.get("http_reqs", {})
        dur = m.get("http_req_duration", {})
        failed = m.get("http_req_failed", {})

        result = {
            "mode": mode,
            "label": label,
            "rps": round(reqs.get("rate", 0.0), 1),
            "total_reqs": int(reqs.get("count", 0)),
            "err_pct": round(failed.get("value", 0.0) * 100.0, 3),
            "avg_ms": round(dur.get("avg", 0.0), 2),
            "p50_ms": round(dur.get("med", 0.0), 2),
            "p95_ms": round(dur.get("p(95)", 0.0), 2),
            "p99_ms": round(dur.get("p(99)", dur.get("max", 0.0)), 2),
            "peak_container_mib": round(mon.peak_container_mib, 1),
            "peak_ob_mib": round(mon.peak_ob_mib, 1),
            "peak_helio_mib": round(mon.peak_helio_mib, 1),
            "peak_cpu_pct": round(mon.peak_cpu_pct, 1),
        }
        print(
            f"  RPS: {result['rps']} | Err: {result['err_pct']}% | "
            f"p50: {result['p50_ms']}ms | p95: {result['p95_ms']}ms | "
            f"RAM total: {result['peak_container_mib']} MiB "
            f"(ob: {result['peak_ob_mib']} MiB, heliodbd: {result['peak_helio_mib']} MiB) | "
            f"CPU: {result['peak_cpu_pct']}%",
            flush=True,
        )
        return result
    finally:
        if os.path.exists(summary_path):
            os.unlink(summary_path)


def main():
    idle = sample_process_rss()
    print(f"[idle] Process RSS before stress: {idle}", flush=True)

    results = []
    for mode, label, vus in SCENARIOS:
        results.append(run_scenario(mode, label, vus))
        time.sleep(2)

    out_path = ROOT / os.environ.get("RESULTS_FILE", "results_droplet6.json")
    with open(out_path, "w") as f:
        json.dump({"idle": idle, "scenarios": results}, f, indent=2)
    print(f"\n[done] Saved results to {out_path}", flush=True)


if __name__ == "__main__":
    main()
