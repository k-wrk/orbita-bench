import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'http://127.0.0.1:8081';
const DURATION = __ENV.DURATION || '15s';

// Build ~100 KB JSON payload once per VU init
const records = [];
const chunk = 'abcdefghijklmnopqrstuvwxyz0123456789'.repeat(25); // 900 bytes
for (let i = 0; i < 100; i++) {
  records.push({ id: i + 1, payload: `${i}-${chunk}` });
}
const PAYLOAD = JSON.stringify({ records });

export const options = {
  vus: 30,
  duration: DURATION,
};

export default function () {
  const res = http.post(`${BASE}/api/hash`, PAYLOAD, {
    headers: { 'Content-Type': 'application/json' },
  });
  check(res, {
    'status 200': (r) => r.status === 200,
    'has digest': (r) => r.body && r.body.includes('"digest"'),
  });
}
