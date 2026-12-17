import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'http://127.0.0.1:8081';
const TARGET_RPS = parseInt(__ENV.TARGET_RPS || '3000', 10);
const DURATION = __ENV.DURATION || '10s';
const TAGS = ['rust', 'lua', 'php', 'laravel', 'orbita', 'sqlite', 'devops', 'web', 'perf', 'ssr'];

export const options = {
  scenarios: {
    fixed_rps: {
      executor: 'constant-arrival-rate',
      rate: TARGET_RPS,
      timeUnit: '1s',
      duration: DURATION,
      preAllocatedVUs: Math.min(600, Math.max(50, Math.ceil(TARGET_RPS / 15))),
      maxVUs: 1000,
    },
  },
};

export default function () {
  const r = Math.random();
  let res;
  if (r < 0.50) {
    const tag = TAGS[Math.floor(Math.random() * TAGS.length)];
    res = http.get(`${BASE}/api/posts?page=1&limit=20&tag=${tag}`);
  } else if (r < 0.70) {
    res = http.get(`${BASE}/ssr?limit=50`);
  } else if (r < 0.85) {
    res = http.get(`${BASE}/api/stats`);
  } else if (r < 0.95) {
    const id = Math.floor(Math.random() * 1000) + 1;
    res = http.get(`${BASE}/api/users/${id}`, {
      headers: { 'X-Api-Key': 'bench-secret' },
    });
  } else {
    const userId = Math.floor(Math.random() * 1000) + 1;
    res = http.post(
      `${BASE}/api/orders`,
      JSON.stringify({ user_id: userId, item: 'HumanOrder', quantity: 1, total: 29.9 }),
      { headers: { 'Content-Type': 'application/json' } }
    );
  }
  check(res, { 'status 2xx': (resp) => resp.status >= 200 && resp.status < 300 });
}
