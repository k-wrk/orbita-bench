import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'http://127.0.0.1:8081';
const DURATION = __ENV.DURATION || '15s';

export const options = {
  scenarios: {
    ping: {
      executor: 'constant-vus',
      vus: 50,
      duration: DURATION,
      exec: 'testPing',
    },
    user_lookup: {
      executor: 'constant-vus',
      vus: 50,
      duration: DURATION,
      startTime: DURATION,
      exec: 'testUser',
    },
  },
};

export function testPing() {
  const res = http.get(`${BASE}/api/ping`);
  check(res, { 'status 200': (r) => r.status === 200 });
}

export function testUser() {
  const id = Math.floor(Math.random() * 1000) + 1;
  const res = http.get(`${BASE}/api/users/${id}`, {
    headers: { 'X-Api-Key': 'bench-secret' },
  });
  check(res, { 'status 200': (r) => r.status === 200 });
}
