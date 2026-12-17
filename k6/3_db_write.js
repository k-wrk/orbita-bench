import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'http://127.0.0.1:8081';
const DURATION = __ENV.DURATION || '15s';

export const options = {
  vus: 50,
  duration: DURATION,
};

export default function () {
  const userId = Math.floor(Math.random() * 1000) + 1;
  const payload = JSON.stringify({
    user_id: userId,
    item: `Benchmark-Widget-${userId}`,
    quantity: (userId % 5) + 1,
    total: 49.90,
  });
  const res = http.post(`${BASE}/api/orders`, payload, {
    headers: { 'Content-Type': 'application/json' },
  });
  check(res, {
    'status 201': (r) => r.status === 201,
  });
}
