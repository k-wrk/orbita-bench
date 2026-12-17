#!/usr/bin/env python3
"""Seed HelioDB with 1,000 users, 5,000 posts (10 tags), and secondary index on posts.tag."""

import http.client
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

HELIO_URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:6790"
NUM_USERS = 1000
NUM_POSTS = 5000
TAGS = ["rust", "lua", "php", "laravel", "orbita", "heliodb", "devops", "web", "perf", "ssr"]
ROLES = ["user", "editor", "admin"]

parsed = urlparse(HELIO_URL)
HOST = parsed.hostname or "127.0.0.1"
PORT = parsed.port or 6790


def seed_batch(kind: str, ids: list[int]) -> int:
    conn = http.client.HTTPConnection(HOST, PORT, timeout=30)
    headers = {"Content-Type": "application/json"}
    ok = 0
    for i in ids:
        if kind == "users":
            path = f"/v1/collections/users/{i}"
            body = json.dumps({
                "id": i,
                "name": f"User {i}",
                "email": f"user{i}@example.com",
                "role": ROLES[i % len(ROLES)],
            })
        else:
            tag = TAGS[i % len(TAGS)]
            path = f"/v1/collections/posts/{i}"
            body = json.dumps({
                "id": i,
                "user_id": (i % NUM_USERS) + 1,
                "title": f"Post #{i} about {tag} on Orbita + HelioDB",
                "tag": tag,
                "views": (i * 17) % 10000,
            })
        conn.request("PUT", path, body=body, headers=headers)
        resp = conn.getresponse()
        resp.read()
        if 200 <= resp.status < 300:
            ok += 1
        else:
            raise RuntimeError(f"PUT {path} failed: HTTP {resp.status}")
    conn.close()
    return ok


def main():
    t0 = time.time()
    workers = 8

    # 1. Seed users
    user_chunks = [list(range(i, NUM_USERS + 1, workers)) for i in range(1, workers + 1)]
    with ThreadPoolExecutor(max_workers=workers) as ex:
        total_u = sum(ex.map(lambda c: seed_batch("users", c), user_chunks))
    print(f"[seed] Inserted {total_u} users in {time.time() - t0:.2f}s")

    # 2. Seed posts
    t1 = time.time()
    post_chunks = [list(range(i, NUM_POSTS + 1, workers)) for i in range(1, workers + 1)]
    with ThreadPoolExecutor(max_workers=workers) as ex:
        total_p = sum(ex.map(lambda c: seed_batch("posts", c), post_chunks))
    print(f"[seed] Inserted {total_p} posts in {time.time() - t1:.2f}s")

    # 3. Create secondary index on posts.tag
    conn = http.client.HTTPConnection(HOST, PORT, timeout=30)
    conn.request(
        "POST",
        "/v1/indexes/posts",
        body=json.dumps({"field": "tag"}),
        headers={"Content-Type": "application/json"},
    )
    resp = conn.getresponse()
    body = resp.read().decode()
    if resp.status >= 300:
        raise RuntimeError(f"Index creation failed: HTTP {resp.status} {body}")
    print(f"[seed] Created secondary index posts.tag (HTTP {resp.status})")

    # 4. Health check
    conn.request("GET", "/health")
    resp = conn.getresponse()
    print(f"[seed] HelioDB /health: {resp.read().decode()}")
    conn.close()
    print(f"[seed] Done in {time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()
