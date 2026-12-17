<?php

namespace App\Http\Controllers;

use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Cache;
use Illuminate\Support\Facades\DB;
use Illuminate\View\View;

class BenchController extends Controller
{
    private function stackName(): string
    {
        return env('BENCH_STACK', 'laravel');
    }

    // Scenario 1a: Baseline ping
    public function ping(): JsonResponse
    {
        return response()->json([
            'ok' => true,
            'stack' => $this->stackName(),
        ]);
    }

    // Scenario 1b: Route param + auth header + PK lookup
    public function user(Request $request, string $id): JsonResponse
    {
        if ($request->header('X-Api-Key') !== 'bench-secret') {
            return response()->json(['error' => 'unauthorized'], 401);
        }
        if (!ctype_digit($id)) {
            return response()->json(['error' => 'invalid id'], 400);
        }
        $user = DB::selectOne(
            'SELECT id, name, email, role FROM users WHERE id = ? LIMIT 1',
            [(int) $id]
        );
        if (!$user) {
            return response()->json(['error' => 'not found'], 404);
        }
        return response()->json($user);
    }

    // Scenario 2: DB Read (Pagination + Filter + JOIN)
    public function posts(Request $request): JsonResponse
    {
        $page = max(1, (int) $request->query('page', 1));
        $limit = max(1, min(100, (int) $request->query('limit', 20)));
        $tag = (string) $request->query('tag', 'rust');
        $offset = ($page - 1) * $limit;

        $items = DB::select(
            'SELECT p.id, p.title, p.tag, p.views, u.name AS author
             FROM posts p
             INNER JOIN users u ON u.id = p.user_id
             WHERE p.tag = ?
             ORDER BY p.id DESC
             LIMIT ? OFFSET ?',
            [$tag, $limit, $offset]
        );

        return response()->json([
            'page' => $page,
            'limit' => $limit,
            'tag' => $tag,
            'count' => count($items),
            'items' => $items,
        ]);
    }

    // Scenario 3: DB Write (JSON validation + SQLite INSERT)
    public function createOrder(Request $request): JsonResponse
    {
        $data = $request->validate([
            'user_id' => 'required|integer|min:1',
            'item' => 'required|string|min:1|max:200',
            'quantity' => 'required|integer|min:1',
            'total' => 'required|numeric|min:0',
        ]);

        $id = DB::table('orders')->insertGetId([
            'user_id' => $data['user_id'],
            'item' => $data['item'],
            'quantity' => $data['quantity'],
            'total' => $data['total'],
            'created_at' => now()->toIso8601String(),
        ]);

        return response()->json([
            'id' => $id,
            'status' => 'created',
        ], 201);
    }

    // Scenario 4: SSR HTML (Blade)
    public function ssr(Request $request): View
    {
        $limit = max(1, min(100, (int) $request->query('limit', 50)));

        $posts = DB::select(
            'SELECT p.id, p.title, p.tag, p.views, u.name AS author
             FROM posts p
             INNER JOIN users u ON u.id = p.user_id
             ORDER BY p.id DESC
             LIMIT ?',
            [$limit]
        );

        return view('ssr', [
            'title' => 'Laravel SSR Benchmark',
            'stack' => $this->stackName(),
            'total' => count($posts),
            'posts' => $posts,
        ]);
    }

    // Scenario 5: Cache Hit vs Cache Miss
    public function stats(Request $request): JsonResponse
    {
        $nocache = $request->query('nocache') === '1';

        $compute = function () {
            return DB::select(
                'SELECT tag,
                        COUNT(*) AS post_count,
                        SUM(views) AS total_views,
                        ROUND(AVG(views), 2) AS avg_views
                 FROM posts
                 GROUP BY tag
                 ORDER BY total_views DESC'
            );
        };

        $stats = $nocache
            ? $compute()
            : Cache::remember('bench:stats', 60, $compute);

        return response()->json([
            'cached' => !$nocache,
            'stats' => $stats,
        ]);
    }

    // Scenario 6: CPU-bound (Large JSON parse + SHA-256 hashing)
    public function hash(Request $request): JsonResponse
    {
        $records = $request->input('records');
        if (!is_array($records)) {
            return response()->json(['error' => 'invalid payload'], 400);
        }

        $acc = '';
        $count = count($records);
        foreach ($records as $rec) {
            $id = $rec['id'] ?? '';
            $payload = $rec['payload'] ?? '';
            $acc = hash('sha256', $acc . $id . ':' . $payload);
        }

        return response()->json([
            'count' => $count,
            'digest' => $acc,
        ]);
    }

    // ---- TechEmpower-style scenarios, on PostgreSQL ----

    private function pg()
    {
        return DB::connection('pg_te');
    }

    private function teCount(Request $request): int
    {
        return max(1, min(500, (int) $request->query('queries', 1)));
    }

    private function teWorld(int $id): array
    {
        $row = $this->pg()->selectOne('SELECT randomnumber FROM world WHERE id = ?', [$id]);
        return ['id' => $id, 'randomNumber' => (int) $row->randomnumber];
    }

    public function tePlaintext()
    {
        return response('Hello, World!', 200, ['Content-Type' => 'text/plain']);
    }

    public function teJson(): JsonResponse
    {
        return response()->json(['message' => 'Hello, World!']);
    }

    public function teDb(): JsonResponse
    {
        return response()->json($this->teWorld(random_int(1, 10000)));
    }

    public function teQueries(Request $request): JsonResponse
    {
        $out = [];
        for ($i = $this->teCount($request); $i > 0; $i--) {
            $out[] = $this->teWorld(random_int(1, 10000));
        }
        return response()->json($out);
    }

    public function teFortunes(): View
    {
        $rows = array_map(fn ($r) => ['id' => $r->id, 'message' => $r->message], $this->pg()->select('SELECT id, message FROM fortune'));
        $rows[] = ['id' => 0, 'message' => 'Additional fortune added at request time.'];
        usort($rows, fn ($a, $b) => strcmp($a['message'], $b['message']));
        return view('te_fortunes', ['fortunes' => $rows]);
    }

    public function teUpdates(Request $request): JsonResponse
    {
        $out = [];
        for ($i = $this->teCount($request); $i > 0; $i--) {
            $w = $this->teWorld(random_int(1, 10000));
            $w['randomNumber'] = random_int(1, 10000);
            $this->pg()->update('UPDATE world SET randomnumber = ? WHERE id = ?', [$w['randomNumber'], $w['id']]);
            $out[] = $w;
        }
        return response()->json($out);
    }
}
