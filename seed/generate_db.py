#!/usr/bin/env python3
import os
import sqlite3
import sys

DB_PATH = sys.argv[1] if len(sys.argv) > 1 else "bench.db"

if os.path.exists(DB_PATH):
    os.remove(DB_PATH)
for ext in ("-wal", "-shm"):
    if os.path.exists(DB_PATH + ext):
        os.remove(DB_PATH + ext)

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

cur.executescript("""
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;
PRAGMA temp_store = MEMORY;

CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    role TEXT NOT NULL DEFAULT 'member',
    created_at TEXT NOT NULL
);

CREATE TABLE posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    tag TEXT NOT NULL,
    views INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    item TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    total REAL NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE cache (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    expiration INTEGER NOT NULL
);
""")

roles = ["admin", "editor", "member", "member", "member"]
users = [
    (f"User {i}", f"user{i}@example.com", roles[i % len(roles)], "2026-01-01T00:00:00Z")
    for i in range(1, 1001)
]
cur.executemany(
    "INSERT INTO users (name, email, role, created_at) VALUES (?, ?, ?, ?)",
    users,
)

tags = ["rust", "lua", "php", "laravel", "orbita", "sqlite", "devops", "web", "perf", "ssr"]
posts = []
for i in range(1, 50001):
    tag = tags[i % len(tags)]
    user_id = (i % 1000) + 1
    title = f"Benchmark Post #{i} about {tag} & <performance>"
    body = f"Detailed article body for post #{i} discussing {tag}, SQLite WAL concurrency, and 1-vCPU optimization."
    views = (i * 37) % 10000
    posts.append((user_id, title, body, tag, views, "2026-06-01T12:00:00Z"))

cur.executemany(
    "INSERT INTO posts (user_id, title, body, tag, views, created_at) VALUES (?, ?, ?, ?, ?, ?)",
    posts,
)

cur.executescript("""
CREATE INDEX idx_posts_tag_id ON posts (tag, id DESC);
CREATE INDEX idx_posts_user_id ON posts (user_id);
CREATE INDEX idx_orders_user_id ON orders (user_id);
ANALYZE;
PRAGMA wal_checkpoint(TRUNCATE);
""")

conn.commit()
conn.close()
print(f"Seeded {DB_PATH}: 1,000 users, 50,000 posts.")
