#!/bin/bash
# The measurement of a release: one vCPU (only the stacks that changed; the others are reused from the earlier release,
# see results/<label>/reused.json), then four vCPUs for every stack. Needs ORBITA_SRC (a source export, scripts/orbita_src.sh).
#   BENCH_LABEL=v0.9.20 scripts/run_both.sh
set -u
export PATH=/usr/local/bin:/opt/homebrew/bin:$HOME/.orbstack/bin:$PATH
cd "$(dirname "$0")/.."
LABEL="${BENCH_LABEL:?set BENCH_LABEL, for example v0.9.20}"
LOG="${BENCH_LOG_DIR:-/tmp}"

BENCH_LABEL="$LABEL" BENCH_STACKS=orbita,orbita-batch,node,bun BENCH_COOLDOWN=120 \
  python3 -u k6/run_all.py > "$LOG/bench_1cpu.log" 2>&1
echo "1cpu finished $(date)" >> "$LOG/bench_status.log"

sleep 300   # let the machine cool before the four-vCPU run
. scripts/env_4cpu.sh
BENCH_LABEL="$LABEL-4cpu" BENCH_REPS=2 BENCH_COOLDOWN=90 \
  python3 -u k6/run_all.py > "$LOG/bench_4cpu.log" 2>&1
echo "4cpu finished $(date)" >> "$LOG/bench_status.log"
