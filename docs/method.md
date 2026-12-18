---
hide:
  - navigation
---

# How it is measured

## What runs

Every stack runs alone in a container capped like a small virtual machine: **1 vCPU, 2 GB RAM, no swap**
(`--cpus=1.0 --memory=2g --memory-swap=2g`). The load comes from `k6`, running on the host outside the container.
Orbita is built from a release tag (`ORBITA_TAG`, package `orbita-cli`). The other stacks are built from the Dockerfiles in
the repository, which pin the major version of each framework (Go 1.24, Node.js 22, Bun 1.2, Spring Boot 3.4, Symfony 7.4, Django 5, Rails 8,
Laravel with PHP 8.4); the minor versions are the ones current when the image was built, and `meta.json` records the id of
each image that was measured.

| Stack | Server | Notes |
| :--- | :--- | :--- |
| Orbita | `ob run`, one worker | Built from the release tag, or from a commit (recorded in `meta.json`) when the version is not tagged yet. The default setup, written like the other stacks |
| Orbita (batch) | the same image | The same app with `BENCH_BATCH=1`: the statements of `/te/queries` and `/te/updates` go to PostgreSQL in one round trip (`db:batch`). A variant shown beside the default one, never instead of it |
| Go | `net/http` | pgx pool, `html/template` |
| Node.js 22 | Fastify, one process | `pg` pool of 32, `better-sqlite3`, hand-written HTML |
| Bun 1.2 | `Bun.serve`, one process | `Bun.sql` pool of 32, `bun:sqlite`, hand-written HTML |
| Spring Boot 3 | Tomcat, virtual threads | Hikari pool, Thymeleaf |
| Symfony 7 | FrankenPHP worker mode | PDO persistent connection, Twig |
| Django 5 | gunicorn, 2 workers × 4 threads | psycopg 3, Django templates |
| Rails 8 | Puma, 2 workers × 5 threads, YJIT | ActiveRecord, ERB |
| Laravel (FPM) | nginx and PHP-FPM, 16 static children | Query builder (not Eloquent), Blade |
| Laravel (Octane) | FrankenPHP, 2 workers | Query builder, Blade |

## What is configured, and what is not

Every stack runs the way its server starts in production, with these differences from Orbita's own defaults, made so the
comparison is not about them:

- **No request log.** Orbita writes one access-log line per request to standard output by default, and the container
  runtime stores it. The other stacks write none. The Orbita stacks run with `ORBITA_ACCESS_LOG=off`.
- **No response compression.** The load generator asks for gzip, and Orbita compresses JSON and HTML above 1 KB by
  default; the others are configured to send the response as it is. The Orbita stacks run with `ORBITA_COMPRESS=0`.
  I did not check each of the other stacks' servers for compression one by one; a stack that does compress would be
  paying for it in these numbers.

An application that keeps those two on will measure lower than here. Earlier measurements (v0.9.19 and before) ran
Orbita with both on, so they are not comparable with a result from v0.9.20 on.

- **PostgreSQL pool.** Orbita's pool is 16 connections per worker (the default from v0.9.20; it was 4). The Go, Node and
  Bun stacks use 32 connections, Spring Boot's Hikari 8, Rails 16. The pool sizes were not tuned per stack beyond
  what each framework's own defaults give.

## One vCPU and four vCPU

The suite runs twice. With **one vCPU** every stack container is limited to one CPU and runs one worker. With **four
vCPU** every stack gets four CPUs and is configured to use them, one worker per vCPU: four Orbita workers, four Rails and
Django workers, four Octane and Symfony (FrankenPHP) workers, four Node processes (`cluster`) and four Bun processes
sharing the port (`reusePort`), `GOMAXPROCS=4` for Go, 32 PHP-FPM children with four nginx workers. The JVM uses the
CPUs it sees. In both runs PostgreSQL has its own CPUs (2 and 4) so that the database is not the limit by itself. The
settings are in `scripts/env_4cpu.sh`.

The four-vCPU run uses 2 repetitions per scenario and a 90-second pause between stacks; the one-vCPU run uses 3
repetitions and a 120-second pause.

## Results carried over from an earlier release

A stack whose code and configuration did not change is not measured again for every release. Its numbers are copied
from the earlier release; the comparison page names them, and `results/<release>/reused.json` lists them. They were
measured on another day, with the machine at another temperature, so a small difference between one of those rows and a freshly measured row
is not a result. In v0.9.20 the one-vCPU run measured Orbita, Orbita with `db:batch`, Node and Bun; the other seven are
the v0.9.19 numbers. The four-vCPU run measured every stack.

If a scenario returns no requests, it is measured again alone, and the result file says so (`remeasured` in
`meta.json`). That happened once, to Spring Boot's TechEmpower scenarios in the four-vCPU run of v0.9.20.

## WebSockets

A separate run, `scripts/ws_run.py`, measures the stacks that have a plain WebSocket endpoint: Orbita, Go, Bun, Node
(`@fastify/websocket`) and Spring Boot. Every one answers the same three endpoints: `/ws/echo` sends each message back,
`/ws/sub` joins the subscribers, and `POST /ws/publish` sends its body to every subscriber. In Orbita the subscribers use
`ob:broadcast` (the client sends `{"action":"subscribe","channel":"public:bench"}` first); in the others the server keeps
the list of connections.

The client is `wsbench/`, a Go program with the standard library only, run on the host like k6. It measures four things:
connections opened and held (memory is the container's, taken while they are open), echo with 64 connections, fan-out
(subscribers, then 100 published messages), and the rate of opening and closing connections.

- **One vCPU, one worker, for everyone.** Orbita's channels belong to one process, so a message published in one worker
  reaches only the clients of that worker (measured: 24% to 33% of the messages with four workers). The fan-out would be
  wrong with more than one, and every stack runs one process so the comparison is the same.
- **The stacks that are not measured** (Laravel, Symfony, Rails, Django) need another server for WebSockets, which would
  measure that server and not the framework. The page says so instead of showing a number.
- **The client and the server share the machine.** An echo at tens of thousands of messages per second is partly the
  client's own limit; read the differences between stacks, not the absolute figure.
- **Limits of the client host.** Opening thousands of connections from one machine uses its local ports; the connection
  rate scenario opens 5,000 and stops.

## Two groups of scenarios

### PostgreSQL, TechEmpower-style

These follow the structure of the [TechEmpower Framework Benchmarks](https://www.techempower.com/benchmarks/), so they can
be read by someone who knows them. The database is the same PostgreSQL 16 container for every stack, with the `World`
table (10,000 rows) and the `Fortune` table (12 rows) from `postgres/init.sql`.

| Scenario | Endpoint | What the stack does |
| :--- | :--- | :--- |
| Plaintext | `/te/plaintext` | Answers `Hello, World!` as `text/plain` |
| JSON serialization | `/te/json` | Serializes `{"message":"Hello, World!"}` |
| Single query | `/te/db` | Reads one random `World` row |
| 20 queries | `/te/queries?queries=20` | Reads 20 random rows, one query each |
| Fortunes | `/te/fortunes` | Reads all `Fortune` rows, adds one, sorts, renders an escaped HTML table |
| 20 updates | `/te/updates?queries=20` | Reads 20 rows and updates each with a new number, one statement each |

What is the same as in the original rules: the random ids, one query per row, no query cache, the `queries` parameter
clamped between 1 and 500 (anything else is 1), the `randomNumber` key in the JSON, the escaping of the script fortune
and the sort by message. Each stack uses its own standard serializer, template engine and database driver.

What is **not** the same: 128 concurrent connections (the original uses 256 for most tests), runs of 15 seconds instead
of several minutes, `k6` instead of `wrk`, and one machine instead of three. Updates are single autocommitted statements
(no batching). The numbers here are not comparable with the ones TechEmpower publishes.

Before any scenario is measured, a smoke test checks the answers against these rules for every stack: content types, the
JSON shape, the clamping of `queries`, the escaping and the order of the fortunes. A stack that gets them wrong is not
measured.

### SQLite, application scenarios

The earlier suite: an application-shaped workload on an embedded SQLite database (WAL mode, 1,000 users and 50,000 posts,
generated by `seed/generate_db.py`): a ping and an authenticated lookup, a paginated join, a validated insert, 50 rows of
server-rendered HTML, a cache hit and a cache miss, a CPU-bound hash of a 100 KB payload, and a saturation ramp to 500
users followed by a soak.

SQLite is in the process of every stack, so these scenarios say little about databases over a network; they are kept
because they exercise the routing, validation, templating and cache code that a real application also has. Read them as a
second view, not as the main result.

## How a number is produced

1. The stack starts; the time to its first `200 OK` is the cold start, and the idle RAM is read.
2. The smoke test above runs.
3. For each scenario: a **5 second warm-up whose numbers are discarded**, then **3 measured runs of 15 seconds**. The
   result is the **median** of each metric. The saturation scenario runs once, because it is a ramp and a soak, not a rate.
4. The table shows, next to the requests per second, the **spread over the runs** (± the standard deviation as a share of
   the mean). A difference between two numbers that is smaller than their spread is noise.
5. Every run's raw `k6` export is in `results/<release>/`, and `meta.json` records the machine and the versions.

## What this setup cannot tell you

Read these before quoting a number.

- **It is a laptop, not a server.** Apple silicon, Docker running in a virtual machine (8 CPUs, about 4 GB). The load
  generator is outside that virtual machine, so it does not take the container's CPU, but it shares the machine and its
  heat. The architecture is ARM; an x86 server will give other absolute numbers and may change the order of close results.
- **PostgreSQL is shared and not constrained like the stacks** (2 CPUs). When a fast stack asks for 20 queries per
  request, the database can become the limit, and then the ranking among the fastest stacks says more about PostgreSQL than
  about the frameworks. Compare the stacks that are far apart; be careful with the ones that are close.
- **The implementations were written by Orbita's authors.** Every one follows its framework's documentation and uses its
  standard pieces, but a maintainer of Rails or Laravel will know a faster configuration. That is why
  [contributions](contributing.md) are asked for, and why a result is re-measured when an implementation changes.
- **Short runs.** Fifteen seconds shows the steady rate of a stack that is warmed up; it does not show behaviour over
  hours (memory growth, garbage collection, connection churn).
- **One machine, one day.** Compare releases measured on the same machine; do not compare a number from here with one
  measured elsewhere.

## Run it

```bash
python3 seed/generate_db.py seed/bench.db
export ORBITA_TAG=v0.9.19
docker compose build
python3 k6/smoke.py                          # every stack answers what the rules ask
BENCH_LABEL=$ORBITA_TAG python3 -u k6/run_all.py
python3 scripts/build_docs.py
```

Environment variables of `k6/run_all.py`: `BENCH_LABEL` (the folder under `results/`), `BENCH_STACKS` (a comma-separated
subset, for example `orbita,go`), `BENCH_SUITE` (`te`, `sqlite` or `all`), `BENCH_REPS` (default 3), `BENCH_WARMUP`
(default `5s`), `BENCH_DURATION` (default `15s`) and `SOAK_DURATION` (default `30s`).
