import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'http://127.0.0.1:8081';
const DURATION = __ENV.DURATION || '15s';
const MODE = __ENV.CACHE_MODE || 'hit'; // 'hit' or 'miss'

export const options = {
  vus: 50,
  duration: DURATION,
};

export default function () {
  const url = MODE === 'miss' ? `${BASE}/api/stats?nocache=1` : `${BASE}/api/stats`;
  const res = http.get(url);
  check(res, {
    'status 200': (r) => r.status === 200,
    'has stats': (r) => r.body && r.body.includes('"stats"'),
  });
}
