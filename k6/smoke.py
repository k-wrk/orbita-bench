#!/usr/bin/env python3
"""Starts each named stack, checks that every endpoint answers what the rules ask, and stops it.
   python3 k6/smoke.py orbita go    (no name: every stack)"""
import sys
import time

import run_all as r

names = sys.argv[1:] or [s["name"] for s in r.STACKS]
r.sh(["docker", "compose", "-f", str(r.COMPOSE_FILE), "up", "-d", "--wait", "postgres"])
failed = 0
for stack in r.STACKS:
    if stack["name"] not in names:
        continue
    r.sh(["docker", "compose", "-f", str(r.COMPOSE_FILE), "up", "-d", stack["service"]])
    try:
        ms = r.wait_for_ready(f"http://127.0.0.1:{stack['port']}/api/ping", timeout=60.0)
        r.smoke_test(f"http://127.0.0.1:{stack['port']}", stack["name"])
        print(f"{stack['name']}: ok (ready in {ms:.0f} ms)")
    except Exception as e:  # noqa: BLE001
        failed += 1
        print(f"{stack['name']}: FAILED: {e}")
        print(r.sh(["docker", "logs", "--tail", "25", stack["container"]], check=False).stdout[-1500:])
    finally:
        r.sh(["docker", "compose", "-f", str(r.COMPOSE_FILE), "rm", "-sf", stack["service"]], check=False)
sys.exit(1 if failed else 0)
