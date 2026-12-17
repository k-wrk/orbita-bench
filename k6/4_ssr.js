import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'http://127.0.0.1:8081';
const DURATION = __ENV.DURATION || '15s';

export const options = {
  vus: 50,
  duration: DURATION,
};

export default function () {
  const res = http.get(`${BASE}/ssr?limit=50`);
  check(res, {
    'status 200': (r) => r.status === 200,
    'has table': (r) => r.body && r.body.includes('<table>'),
    'escaped html': (r) => r.body && r.body.includes('&lt;performance&gt;'),
  });
}
