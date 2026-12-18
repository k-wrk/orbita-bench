#!/usr/bin/env python3
"""WebSocket benchmark. One container per stack (the limits of the compose file: BENCH_CPUS vCPU, 2 GB, one worker), the
client in wsbench/ on the host, the same endpoints on every stack (/ws/echo, /ws/sub, POST /ws/publish).

  BENCH_LABEL=v0.9.20 BENCH_STACKS=orbita,go python3 scripts/ws_run.py

Scenarios: idle connections (1,000 and 5,000: how many open, how many are still open after 20 s, memory per connection),
echo (64 connections, 15 s: messages per second and latency), fan-out (100 and 1,000 subscribers, 100 publishes: how many
messages arrive and how long they take), connection rate (5,000 open and close). Results: results/<label>/ws.json.
Stacks without a WebSocket endpoint are not run; the method page says which and why.
"""
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "k6"))
import run_all as ra  # noqa: E402

WS_STACKS = ["orbita", "springboot", "go", "node", "bun"]
SUBSCRIBE = {"orbita": '{"action":"subscribe","channel":"public:bench"}'}
REPS = int(os.environ.get("BENCH_REPS", "2"))
COOLDOWN = float(os.environ.get("BENCH_COOLDOWN", "0") or 0)
CLIENT = ROOT / "wsbench" / "wsbench"
COMPOSE = ["docker", "compose", "-f", str(ra.COMPOSE_FILE)]


def client(*args, timeout=300):
    out = subprocess.run([str(CLIENT), *args], capture_output=True, text=True, timeout=timeout)
    lines = [l for l in out.stdout.strip().splitlines() if l.startswith("{")]
    if not lines:
        return {"error": (out.stderr or "no output")[-300:]}
    return json.loads(lines[-1])


def median_run(runs, key):
    good = [r for r in runs if "error" not in r]
    if not good:
        return runs[0]
    good.sort(key=lambda r: r.get(key, 0))
    best = dict(good[len(good) // 2])
    best["runs"] = len(good)
    best["spread_pct"] = round(100 * (max(r.get(key, 0) for r in good) - min(r.get(key, 0) for r in good)) / max(best.get(key, 1), 1e-9), 1)
    return best


def idle(stack, base, n):
    """Open n connections, hold them, and take the container's memory while they are open."""
    ws = base.replace("http://", "ws://")
    _, before = ra.sample_stats(stack["container"])
    proc = subprocess.Popen([str(CLIENT), "idle", "-url", f"{ws}/ws/echo", "-n", str(n), "-hold", "25s"], stdout=subprocess.PIPE, text=True)
    time.sleep(n * 0.002 + 14)
    _, during = ra.sample_stats(stack["container"])
    out, _ = proc.communicate(timeout=300)
    lines = [l for l in out.strip().splitlines() if l.startswith("{")]
    r = json.loads(lines[-1]) if lines else {"error": "no output"}
    r["mem_before_mib"] = round(before, 1)
    r["mem_with_connections_mib"] = round(during, 1)
    if "error" not in r and r.get("opened"):
        r["kib_per_connection"] = round((during - before) * 1024 / r["opened"], 2)
    return r


def main():
    wanted = [s for s in os.environ.get("BENCH_STACKS", ",".join(WS_STACKS)).split(",") if s]
    stacks = [s for s in ra.STACKS if s["name"] in wanted and s["name"] in WS_STACKS]
    if not CLIENT.exists():
        subprocess.run(["go", "build", "-o", str(CLIENT), "."], cwd=ROOT / "wsbench", check=True)
    out_path = ra.RESULTS_DIR / "ws.json"
    results = json.loads(out_path.read_text()) if out_path.exists() else {}
    ra.sh(COMPOSE + ["down", "--remove-orphans"], check=False)
    ra.sh(COMPOSE + ["up", "-d", "--wait", "postgres"])
    for index, stack in enumerate(stacks):
        if index and COOLDOWN > 0:
            print(f"\n  [cooldown] {COOLDOWN:.0f}s")
            ra.sh(COMPOSE + ["down", "--remove-orphans"], check=False)
            time.sleep(COOLDOWN)
            ra.sh(COMPOSE + ["up", "-d", "--wait", "postgres"])
        name = stack["name"]
        base = f"http://127.0.0.1:{stack['port']}"
        ws = base.replace("http://", "ws://")
        print(f"\n=== WebSockets: {name} ===")
        ra.sh(COMPOSE + ["up", "-d", stack["service"]])
        res = {}
        try:
            ra.wait_for_ready(f"{base}/api/ping", timeout=60.0)
            time.sleep(2)
            warm = client("echo", "-url", f"{ws}/ws/echo", "-n", "16", "-duration", "5s")
            print(f"  warm-up: {warm.get('msg_per_s', 0):.0f} msg/s")
            for n in (1000, 5000):
                r = idle(stack, base, n)
                res[f"idle_{n}"] = r
                print(f"  idle {n}: opened {r.get('opened')}, open after hold {r.get('alive_after_hold')}, {r.get('kib_per_connection')} KiB each, {r.get('mem_with_connections_mib')} MiB")
                time.sleep(5)
            runs = [client("echo", "-url", f"{ws}/ws/echo", "-n", "64", "-duration", "15s") for _ in range(REPS)]
            res["echo"] = median_run(runs, "msg_per_s")
            print(f"  echo: {res['echo'].get('msg_per_s', 0):.0f} msg/s, p50 {res['echo'].get('p50_ms', 0):.2f} ms, p99 {res['echo'].get('p99_ms', 0):.2f} ms")
            for n in (100, 1000):
                args = ["fanout", "-url", f"{ws}/ws/sub", "-publish", f"{base}/ws/publish", "-n", str(n), "-count", "100", "-gap", "50ms"]
                if name in SUBSCRIBE:
                    args += ["-subscribe", SUBSCRIBE[name]]
                runs = [client(*args) for _ in range(REPS)]
                res[f"fanout_{n}"] = median_run(runs, "p99_ms")
                f = res[f"fanout_{n}"]
                print(f"  fan-out {n}: delivered {f.get('delivered_pct', 0):.1f}%, p50 {f.get('p50_ms', 0):.1f} ms, p99 {f.get('p99_ms', 0):.1f} ms")
                time.sleep(3)
            runs = [client("connect", "-url", f"{ws}/ws/echo", "-n", "16", "-total", "5000") for _ in range(REPS)]
            res["connect"] = median_run(runs, "per_s")
            print(f"  connection rate: {res['connect'].get('per_s', 0):.0f}/s, failed {res['connect'].get('failed')}")
        finally:
            ra.sh(COMPOSE + ["stop", stack["service"]], check=False)
            ra.sh(COMPOSE + ["rm", "-f", stack["service"]], check=False)
        results[name] = res
        out_path.write_text(json.dumps(results, indent=2))
    ra.sh(COMPOSE + ["down", "--remove-orphans"], check=False)
    print(f"\nSaved {out_path}")


if __name__ == "__main__":
    main()
