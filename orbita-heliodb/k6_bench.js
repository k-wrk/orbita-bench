import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'http://127.0.0.1:8090';
const MODE = __ENV.MODE || 'point_read';
const DURATION = __ENV.DURATION || '15s';
const SOAK_DURATION = __ENV.SOAK_DURATION || '25s';
const VUS = parseInt(__ENV.VUS || '50', 10);

const TAGS = ['rust', 'lua', 'php', 'laravel', 'orbita', 'heliodb', 'devops', 'web', 'perf', 'ssr'];

export const options =
  MODE === 'saturation'
    ? {
        stages: [
          { duration: '8s', target: 50 },
          { duration: '10s', target: 150 },
          { duration: '12s', target: 300 },
          { duration: '12s', target: 500 },
          { duration: SOAK_DURATION, target: 150 },
        ],
      }
    : {
        vus: VUS,
        duration: DURATION,
      };

export default function () {
  if (MODE === 'ping') {
    const res = http.get(`${BASE}/api/ping`);
    check(res, { 'status 200': (r) => r.status === 200 });
    return;
  }

  if (MODE === 'point_read') {
    const id = Math.floor(Math.random() * 1000) + 1;
    const res = http.get(`${BASE}/api/users/${id}`, {
      headers: { 'X-Api-Key': 'bench-secret' },
    });
    check(res, { 'status 200': (r) => r.status === 200 });
    return;
  }

  if (MODE === 'indexed_read') {
    const tag = TAGS[Math.floor(Math.random() * TAGS.length)];
    const res = http.get(`${BASE}/api/posts/indexed?tag=${tag}`);
    check(res, { 'status 200': (r) => r.status === 200 });
    return;
  }

  if (MODE === 'query_read') {
    const tag = TAGS[Math.floor(Math.random() * TAGS.length)];
    const res = http.get(`${BASE}/api/posts?limit=20&tag=${tag}`);
    check(res, { 'status 200': (r) => r.status === 200 });
    return;
  }

  if (MODE === 'db_write') {
    const userId = Math.floor(Math.random() * 1000) + 1;
    const payload = JSON.stringify({
      user_id: userId,
      item: `Widget-${userId}`,
      quantity: (userId % 5) + 1,
      total: 49.9,
    });
    const res = http.post(`${BASE}/api/orders`, payload, {
      headers: { 'Content-Type': 'application/json' },
    });
    check(res, { 'status 201': (r) => r.status === 201 });
    return;
  }

  if (MODE === 'cache_hit') {
    const res = http.get(`${BASE}/api/stats`);
    check(res, { 'status 200': (r) => r.status === 200 });
    return;
  }

  if (MODE === 'saturation') {
    // Realistic mixed workload: 45% point read, 25% query read, 15% cache hit, 15% durable write
    const r = Math.random();
    let res;
    if (r < 0.45) {
      const id = Math.floor(Math.random() * 1000) + 1;
      res = http.get(`${BASE}/api/users/${id}`, {
        headers: { 'X-Api-Key': 'bench-secret' },
      });
    } else if (r < 0.70) {
      const tag = TAGS[Math.floor(Math.random() * TAGS.length)];
      res = http.get(`${BASE}/api/posts?limit=20&tag=${tag}`);
    } else if (r < 0.85) {
      res = http.get(`${BASE}/api/stats`);
    } else {
      const userId = Math.floor(Math.random() * 1000) + 1;
      res = http.post(
        `${BASE}/api/orders`,
        JSON.stringify({ user_id: userId, item: 'SoakItem', quantity: 1, total: 19.9 }),
        { headers: { 'Content-Type': 'application/json' } }
      );
    }
    check(res, { 'status 2xx': (resp) => resp.status >= 200 && resp.status < 300 });
  }
}
