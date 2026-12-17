import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'http://127.0.0.1:8081';
const SOAK_DURATION = __ENV.SOAK_DURATION || '30s';
const TAGS = ['rust', 'lua', 'php', 'laravel', 'orbita', 'sqlite', 'devops', 'web', 'perf', 'ssr'];

export const options = {
  stages: [
    { duration: '10s', target: 50 },
    { duration: '10s', target: 150 },
    { duration: '15s', target: 300 },
    { duration: '15s', target: 500 },
    { duration: SOAK_DURATION, target: 150 }, // sustained soak after peak
  ],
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
      JSON.stringify({ user_id: userId, item: 'SoakItem', quantity: 1, total: 19.9 }),
      { headers: { 'Content-Type': 'application/json' } }
    );
  }
  check(res, { 'status 2xx': (resp) => resp.status >= 200 && resp.status < 300 });
}
