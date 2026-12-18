// Starts BENCH_WORKERS copies of server.js; the cluster module shares port 8080 between them.
// The PostgreSQL pool of 32 is split, so the total stays what the other stacks open.
import cluster from 'node:cluster';

const n = Math.max(1, parseInt(process.env.BENCH_WORKERS || '1', 10));
if (cluster.isPrimary) {
  process.env.BENCH_PG_POOL = String(Math.max(1, Math.ceil(32 / n)));
  cluster.setupPrimary({ exec: new URL('./server.js', import.meta.url).pathname });
  for (let i = 0; i < n; i += 1) cluster.fork();
  cluster.on('exit', () => process.exit(1));
}
