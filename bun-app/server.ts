// Bun. Bun.serve, SQLite through bun:sqlite, PostgreSQL through Bun.sql (a pool of 32, like the Go stack).
import { Database } from 'bun:sqlite';
import { SQL } from 'bun';
import { createHash } from 'node:crypto';

const db = new Database(process.env.BENCH_DB || '/data/bench.db');
db.exec('PRAGMA journal_mode = WAL; PRAGMA synchronous = NORMAL; PRAGMA busy_timeout = 5000; PRAGMA foreign_keys = ON;');

const q = {
  user: db.query('SELECT id, name, email, role FROM users WHERE id = ? LIMIT 1'),
  posts: db.query(`SELECT p.id, p.title, p.tag, p.views, u.name AS author FROM posts p
    INNER JOIN users u ON u.id = p.user_id WHERE p.tag = ? ORDER BY p.id DESC LIMIT ? OFFSET ?`),
  ssr: db.query(`SELECT p.id, p.title, p.tag, p.views, u.name AS author FROM posts p
    INNER JOIN users u ON u.id = p.user_id ORDER BY p.id DESC LIMIT ?`),
  order: db.query("INSERT INTO orders (user_id, item, quantity, total, created_at) VALUES (?, ?, ?, ?, datetime('now'))"),
  stats: db.query(`SELECT tag, COUNT(*) AS post_count, SUM(views) AS total_views, ROUND(AVG(views), 2) AS avg_views
    FROM posts GROUP BY tag ORDER BY total_views DESC`),
};

const env = process.env;
const pg = new SQL({
  hostname: env.PG_HOST || 'postgres', port: parseInt(env.PG_PORT || '5432', 10),
  username: env.PG_USER || 'bench', password: env.PG_PASSWORD || 'bench', database: env.PG_DATABASE || 'bench',
  max: parseInt(process.env.BENCH_PG_POOL || '32', 10),
});

const esc = (s: unknown) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
const toInt = (v: string | null, d: number) => { const n = parseInt(v ?? '', 10); return Number.isNaN(n) ? d : n; };
const json = (body: unknown, status = 200) => Response.json(body, { status });
const html = (body: string) => new Response(body, { headers: { 'Content-Type': 'text/html; charset=utf-8' } });
const rid = () => Math.floor(Math.random() * 10000) + 1;
const count = (url: URL) => {
  const n = parseInt(url.searchParams.get('queries') ?? '', 10);
  if (Number.isNaN(n) || n < 1) return 1;
  return n > 500 ? 500 : n;
};
const getWorld = async (id: number) => {
  const r = await pg`SELECT randomnumber FROM world WHERE id = ${id}`;
  return { id, randomNumber: r[0].randomnumber as number };
};

let statsData: unknown = null;
let statsExp = 0;

async function handle(req: Request): Promise<Response> {
  const url = new URL(req.url);
  const path = url.pathname;
  const m = req.method;

  if (m === 'GET') {
    if (path === '/te/plaintext') return new Response('Hello, World!', { headers: { 'Content-Type': 'text/plain' } });
    if (path === '/te/json') return json({ message: 'Hello, World!' });
    if (path === '/te/db') return json(await getWorld(rid()));
    if (path === '/te/queries') {
      const n = count(url);
      const out = new Array(n);
      for (let i = 0; i < n; i++) out[i] = await getWorld(rid());
      return json(out);
    }
    if (path === '/te/updates') {
      const n = count(url);
      const out = new Array(n);
      for (let i = 0; i < n; i++) {
        const w = await getWorld(rid());
        w.randomNumber = rid();
        await pg`UPDATE world SET randomnumber = ${w.randomNumber} WHERE id = ${w.id}`;
        out[i] = w;
      }
      return json(out);
    }
    if (path === '/te/fortunes') {
      const rows = (await pg`SELECT id, message FROM fortune`) as { id: number; message: string }[];
      const list = rows.map((r) => ({ id: r.id, message: r.message }));
      list.push({ id: 0, message: 'Additional fortune added at request time.' });
      list.sort((a, b) => (a.message < b.message ? -1 : a.message > b.message ? 1 : 0));
      const body = list.map((f) => `<tr><td>${f.id}</td><td>${esc(f.message)}</td></tr>`).join('');
      return html(`<!DOCTYPE html><html><head><title>Fortunes</title></head><body><table><tr><th>id</th><th>message</th></tr>${body}</table></body></html>`);
    }
    if (path === '/api/ping') return json({ ok: true, stack: 'bun' });
    if (path.startsWith('/api/users/')) {
      if (req.headers.get('x-api-key') !== 'bench-secret') return json({ error: 'unauthorized' }, 401);
      const raw = path.slice('/api/users/'.length);
      if (!/^-?\d+$/.test(raw)) return json({ error: 'invalid id' }, 400);
      const u = q.user.get(parseInt(raw, 10));
      return u ? json(u) : json({ error: 'not found' }, 404);
    }
    if (path === '/api/posts') {
      let page = toInt(url.searchParams.get('page'), 1);
      if (page < 1) page = 1;
      let limit = toInt(url.searchParams.get('limit'), 20);
      if (limit < 1) limit = 20; else if (limit > 100) limit = 100;
      const tag = url.searchParams.get('tag') || 'rust';
      const items = q.posts.all(tag, limit, (page - 1) * limit);
      return json({ page, limit, tag, count: items.length, items });
    }
    if (path === '/api/stats') {
      if (url.searchParams.get('nocache') === '1') return json({ cached: false, stats: q.stats.all() });
      if (!statsData || Date.now() >= statsExp) {
        statsData = q.stats.all();
        statsExp = Date.now() + 60000;
      }
      return json({ cached: true, stats: statsData });
    }
    if (path === '/ssr') {
      let limit = toInt(url.searchParams.get('limit'), 50);
      if (limit < 1) limit = 50; else if (limit > 100) limit = 100;
      const posts = q.ssr.all(limit) as { id: number; title: string; tag: string; views: number; author: string }[];
      const rows = posts.map((p) => `<tr><td>${p.id}</td><td>${esc(p.title)}</td><td>${esc(p.author)}</td>` +
        `<td><span class="badge">${esc(p.tag)}</span></td><td>${p.views}</td></tr>`).join('');
      return html(`<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Bun SSR Benchmark</title>
  <style>
    body { font-family: system-ui, sans-serif; margin: 2rem; color: #111; }
    table { border-collapse: collapse; width: 100%; }
    th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }
    .badge { background: #eef; padding: 2px 6px; border-radius: 4px; font-size: 12px; }
  </style>
</head>
<body>
  <header><h1>Bun SSR Benchmark</h1></header>
  <main>
    <section>
      <p>Rendered <strong>${posts.length}</strong> posts with Bun.</p>
      <table>
        <thead><tr><th>ID</th><th>Title</th><th>Author</th><th>Tag</th><th>Views</th></tr></thead>
        <tbody>${rows || '<tr><td colspan="5">No posts found.</td></tr>'}</tbody>
      </table>
    </section>
  </main>
</body>
</html>`);
    }
  }

  if (m === 'POST' && path === '/api/orders') {
    let b: any;
    try { b = await req.json(); } catch { return json({ error: 'invalid json' }, 400); }
    if (!b || typeof b !== 'object') return json({ error: 'invalid json' }, 400);
    if (!(b.user_id >= 1) || typeof b.item !== 'string' || b.item.trim() === '' || !(b.quantity >= 1) || !(b.total >= 0)) {
      return json({ error: 'validation failed' }, 422);
    }
    const r = q.order.run(b.user_id, b.item, b.quantity, b.total);
    return json({ id: Number(r.lastInsertRowid), status: 'created' }, 201);
  }

  if (m === 'POST' && path === '/api/hash') {
    let b: any;
    try { b = await req.json(); } catch { return json({ error: 'invalid payload' }, 400); }
    if (!b || !Array.isArray(b.records)) return json({ error: 'invalid payload' }, 400);
    let acc = '';
    for (const rec of b.records) acc = createHash('sha256').update(`${acc}${rec.id}:${rec.payload}`).digest('hex');
    return json({ count: b.records.length, digest: acc });
  }

  return json({ error: 'not found' }, 404);
}

// WebSockets of the benchmark: /ws/echo answers every message with the same message; /ws/sub joins the subscribers;
// POST /ws/publish sends its body to every subscriber (Bun's own topic publish) and answers with their number.
let subscribers = 0;
const server = Bun.serve({
  port: 8080,
  hostname: '0.0.0.0',
  reusePort: true,
  websocket: {
    open(ws: any) {
      if (ws.data.kind === 'sub') { ws.subscribe('bench'); subscribers++; }
    },
    message(ws: any, msg: string | Buffer) {
      if (ws.data.kind === 'echo') ws.send(msg);
    },
    close(ws: any) {
      if (ws.data.kind === 'sub') subscribers--;
    },
  },
  async fetch(req, srv) {
    const url = new URL(req.url);
    if (url.pathname === '/ws/echo' || url.pathname === '/ws/sub') {
      if (srv.upgrade(req, { data: { kind: url.pathname === '/ws/echo' ? 'echo' : 'sub' } })) return undefined as any;
      return new Response('upgrade required', { status: 426 });
    }
    if (url.pathname === '/ws/publish' && req.method === 'POST') {
      srv.publish('bench', await req.text());
      return new Response(String(subscribers), { headers: { 'Content-Type': 'text/plain' } });
    }
    try {
      return await handle(req);
    } catch (e) {
      return json({ error: String(e) }, 500);
    }
  },
});
console.log('Bun benchmark server listening on :8080');
