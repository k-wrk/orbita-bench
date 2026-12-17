// TechEmpower-style scenarios on PostgreSQL. One script, the endpoint comes from the environment:
//   TE_PATH=/te/json TE_CHECK=message k6 run k6/te.js
import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'http://127.0.0.1:8081';
const DURATION = __ENV.DURATION || '15s';
const VUS = parseInt(__ENV.TE_VUS || '128');
const PATH = __ENV.TE_PATH || '/te/json';
const NEEDLE = __ENV.TE_CHECK || '';
const MIN_ITEMS = parseInt(__ENV.TE_ITEMS || '0');

export const options = { vus: VUS, duration: DURATION };

export default function () {
  const res = http.get(`${BASE}${PATH}`);
  check(res, {
    'status 200': (r) => r.status === 200,
    'body is what the scenario promises': (r) => {
      if (!NEEDLE) return true;
      if (typeof r.body !== 'string' || !r.body.includes(NEEDLE)) return false;
      if (MIN_ITEMS > 0) {
        // /te/queries and /te/updates answer a JSON array with one object per query
        try { return JSON.parse(r.body).length === MIN_ITEMS; } catch (e) { return false; }
      }
      return true;
    },
  });
}
