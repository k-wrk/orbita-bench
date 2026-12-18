#!/bin/sh
# One process, or BENCH_WORKERS processes sharing port 8080 (reusePort). The PostgreSQL pool of 32 is split.
cp /seed/bench.db /data/bench.db
n="${BENCH_WORKERS:-1}"
if [ "$n" -le 1 ]; then exec bun run server.ts; fi
export BENCH_PG_POOL=$(( (32 + n - 1) / n ))
i=0
while [ "$i" -lt "$n" ]; do bun run server.ts & i=$((i + 1)); done
wait
