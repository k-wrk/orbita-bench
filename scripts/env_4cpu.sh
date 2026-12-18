# Source this before k6/run_all.py (or k6/smoke.py) to measure with four vCPUs per stack.
# The rule: one worker per vCPU, the threads inside each worker as in the one-vCPU run.
export BENCH_CPUS=4            # every stack
export BENCH_PG_CPUS=4         # PostgreSQL gets four too, so it is not the limit at once
export BENCH_WORKERS=4         # Orbita, Rails (puma -w), Django (gunicorn --workers), Octane and Symfony (FrankenPHP workers), Node (cluster), Bun (processes)
export BENCH_GOMAXPROCS=4      # Go 1.24 does not read the cgroup limit by itself
export BENCH_FPM_CHILDREN=32   # PHP-FPM: 16 children per vCPU would not fit in 2 GB, so 8 per vCPU
export BENCH_NGINX_WORKERS=4
