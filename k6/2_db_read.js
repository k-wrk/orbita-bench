import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'http://127.0.0.1:8081';
const DURATION = __ENV.DURATION || '15s';
const TAGS = ['rust', 'lua', 'php', 'laravel', 'orbita', 'sqlite', 'devops', 'web', 'perf', 'ssr'];

export const options = {
  vus: 50,
  duration: DURATION,
};

export default function () {
  const tag = TAGS[Math.floor(Math.random() * TAGS.length)];
  const page = Math.floor(Math.random() * 10) + 1;
  const res = http.get(`${BASE}/api/posts?page=${page}&limit=20&tag=${tag}`);
  check(res, {
    'status 200': (r) => r.status === 200,
    'has items': (r) => r.body && r.body.includes('"items"'),
  });
}
