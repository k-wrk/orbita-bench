import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'http://127.0.0.1:8081';
const VUS = parseInt(__ENV.VUS || '100', 10);
const DURATION = __ENV.DURATION || '15s';

export const options = {
  vus: VUS,
  duration: DURATION,
  noConnectionReuse: false,
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<250'],
  },
};

export default function () {
  const r = Math.random();
  let res;
  if (r < 0.4) {
    res = http.get(`${BASE}/api/ping`);
  } else if (r < 0.7) {
    const id = Math.floor(Math.random() * 1000) + 1;
    res = http.get(`${BASE}/api/users/${id}`, {
      headers: { 'X-Api-Key': 'bench-secret' },
    });
  } else if (r < 0.9) {
    const page = Math.floor(Math.random() * 10) + 1;
    res = http.get(`${BASE}/api/posts?page=${page}&limit=20&tag=tech`);
  } else {
    res = http.get(`${BASE}/ssr?limit=50`);
  }
  check(res, { 'status 200': (x) => x.status === 200 });
}
