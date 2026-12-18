// Node.js 22 + Fastify. SQLite through better-sqlite3, PostgreSQL through pg (a pool of 32, like the Go stack).
import Fastify from 'fastify';
import websocket from '@fastify/websocket';
import Database from 'better-sqlite3';
import pg from 'pg';
import { createHash } from 'node:crypto';

const app = Fastify({ logger: false });

const db = new Database(process.env.BENCH_DB || '/data/bench.db');
db.pragma('journal_mode = WAL');
db.pragma('synchronous = NORMAL');
db.pragma('busy_timeout = 5000');
db.pragma('foreign_keys = ON');

const q = {
  user: db.prepare('SELECT id, name, email, role FROM users WHERE id = ? LIMIT 1'),
  posts: db.prepare(`SELECT p.id, p.title, p.tag, p.views, u.name AS author FROM posts p
    INNER JOIN users u ON u.id = p.user_id WHERE p.tag = ? ORDER BY p.id DESC LIMIT ? OFFSET ?`),
  ssr: db.prepare(`SELECT p.id, p.title, p.tag, p.views, u.name AS author FROM posts p
    INNER JOIN users u ON u.id = p.user_id ORDER BY p.id DESC LIMIT ?`),
  order: db.prepare("INSERT INTO orders (user_id, item, quantity, total, created_at) VALUES (?, ?, ?, ?, datetime('now'))"),
  stats: db.prepare(`SELECT tag, COUNT(*) AS post_count, SUM(views) AS total_views, ROUND(AVG(views), 2) AS avg_views
    FROM posts GROUP BY tag ORDER BY total_views DESC`),
};

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
const toInt = (v, d) => { const n = parseInt(v, 10); return Number.isNaN(n) ? d : n; };

app.get('/api/ping', async () => ({ ok: true, stack: 'node' }));

app.get('/api/users/:id', async (req, reply) => {
  if (req.headers['x-api-key'] !== 'bench-secret') return reply.code(401).send({ error: 'unauthorized' });
  if (!/^-?\d+$/.test(req.params.id)) return reply.code(400).send({ error: 'invalid id' });
  const u = q.user.get(parseInt(req.params.id, 10));
  if (!u) return reply.code(404).send({ error: 'not found' });
  return u;
});

app.get('/api/posts', async (req) => {
  let page = toInt(req.query.page, 1);
  if (page < 1) page = 1;
  let limit = toInt(req.query.limit, 20);
  if (limit < 1) limit = 20; else if (limit > 100) limit = 100;
  const tag = req.query.tag || 'rust';
  const items = q.posts.all(tag, limit, (page - 1) * limit);
  return { page, limit, tag, count: items.length, items };
});

app.post('/api/orders', async (req, reply) => {
  const b = req.body;
  if (!b || typeof b !== 'object') return reply.code(400).send({ error: 'invalid json' });
  if (!(b.user_id >= 1) || typeof b.item !== 'string' || b.item.trim() === '' || !(b.quantity >= 1) || !(b.total >= 0)) {
    return reply.code(422).send({ error: 'validation failed' });
  }
  const r = q.order.run(b.user_id, b.item, b.quantity, b.total);
  return reply.code(201).send({ id: Number(r.lastInsertRowid), status: 'created' });
});

let statsData = null;
let statsExp = 0;
app.get('/api/stats', async (req) => {
  const nocache = req.query.nocache === '1';
  if (nocache) return { cached: false, stats: q.stats.all() };
  if (!statsData || Date.now() >= statsExp) {
    statsData = q.stats.all();
    statsExp = Date.now() + 60000;
  }
  return { cached: true, stats: statsData };
});

app.post('/api/hash', async (req, reply) => {
  const b = req.body;
  if (!b || !Array.isArray(b.records)) return reply.code(400).send({ error: 'invalid payload' });
  let acc = '';
  for (const rec of b.records) {
    acc = createHash('sha256').update(`${acc}${rec.id}:${rec.payload}`).digest('hex');
  }
  return { count: b.records.length, digest: acc };
});

app.get('/ssr', async (req, reply) => {
  let limit = toInt(req.query.limit, 50);
  if (limit < 1) limit = 50; else if (limit > 100) limit = 100;
  const posts = q.ssr.all(limit);
  const rows = posts.map((p) => `<tr><td>${p.id}</td><td>${esc(p.title)}</td><td>${esc(p.author)}</td>` +
    `<td><span class="badge">${esc(p.tag)}</span></td><td>${p.views}</td></tr>`).join('');
  const html = `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Node SSR Benchmark</title>
  <style>
    body { font-family: system-ui, sans-serif; margin: 2rem; color: #111; }
    table { border-collapse: collapse; width: 100%; }
    th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }
    .badge { background: #eef; padding: 2px 6px; border-radius: 4px; font-size: 12px; }
  </style>
</head>
<body>
  <header><h1>Node SSR Benchmark</h1></header>
  <main>
    <section>
      <p>Rendered <strong>${posts.length}</strong> posts with Node.js and Fastify.</p>
      <table>
        <thead><tr><th>ID</th><th>Title</th><th>Author</th><th>Tag</th><th>Views</th></tr></thead>
        <tbody>${rows || '<tr><td colspan="5">No posts found.</td></tr>'}</tbody>
      </table>
    </section>
  </main>
</body>
</html>`;
  return reply.type('text/html; charset=utf-8').send(html);
});

// ---- TechEmpower-style scenarios, on PostgreSQL ----
const env = process.env;
const pool = new pg.Pool({
  host: env.PG_HOST || 'postgres', port: parseInt(env.PG_PORT || '5432', 10),
  user: env.PG_USER || 'bench', password: env.PG_PASSWORD || 'bench', database: env.PG_DATABASE || 'bench',
  max: parseInt(env.BENCH_PG_POOL || '32', 10),
});

const rid = () => Math.floor(Math.random() * 10000) + 1;
const count = (req) => {
  const n = parseInt(req.query.queries, 10);
  if (Number.isNaN(n) || n < 1) return 1;
  return n > 500 ? 500 : n;
};
const worldRow = { name: 'world-by-id', text: 'SELECT randomnumber FROM world WHERE id = $1' };
const getWorld = async (id) => {
  const r = await pool.query({ ...worldRow, values: [id] });
  return { id, randomNumber: r.rows[0].randomnumber };
};

app.get('/te/plaintext', async (req, reply) => reply.type('text/plain').send('Hello, World!'));
app.get('/te/json', async () => ({ message: 'Hello, World!' }));
app.get('/te/db', async () => getWorld(rid()));

app.get('/te/queries', async (req) => {
  const n = count(req);
  const out = new Array(n);
  for (let i = 0; i < n; i++) out[i] = await getWorld(rid());
  return out;
});

app.get('/te/updates', async (req) => {
  const n = count(req);
  const out = new Array(n);
  for (let i = 0; i < n; i++) {
    const w = await getWorld(rid());
    w.randomNumber = rid();
    await pool.query({ name: 'world-update', text: 'UPDATE world SET randomnumber = $1 WHERE id = $2', values: [w.randomNumber, w.id] });
    out[i] = w;
  }
  return out;
});

app.get('/te/fortunes', async (req, reply) => {
  const r = await pool.query({ name: 'fortunes', text: 'SELECT id, message FROM fortune' });
  const list = r.rows.slice();
  list.push({ id: 0, message: 'Additional fortune added at request time.' });
  list.sort((a, b) => (a.message < b.message ? -1 : a.message > b.message ? 1 : 0));
  const rows = list.map((f) => `<tr><td>${f.id}</td><td>${esc(f.message)}</td></tr>`).join('');
  return reply.type('text/html; charset=utf-8').send(
    `<!DOCTYPE html><html><head><title>Fortunes</title></head><body><table><tr><th>id</th><th>message</th></tr>${rows}</table></body></html>`);
});

// WebSockets of the benchmark: /ws/echo answers every message with the same message; /ws/sub joins the subscribers;
// POST /ws/publish sends its body to every subscriber and answers with their number.
await app.register(websocket);
const subscribers = new Set();
app.get('/ws/echo', { websocket: true }, (socket) => {
  socket.on('message', (msg, isBinary) => socket.send(msg, { binary: isBinary }));
});
app.get('/ws/sub', { websocket: true }, (socket) => {
  subscribers.add(socket);
  socket.on('close', () => subscribers.delete(socket));
});
app.post('/ws/publish', async (req, reply) => {
  const text = typeof req.body === 'string' ? req.body : JSON.stringify(req.body ?? {});
  for (const s of subscribers) s.send(text);
  return reply.type('text/plain').send(String(subscribers.size));
});

await app.listen({ port: 8080, host: '0.0.0.0' });
console.log('Node benchmark server listening on :8080');
