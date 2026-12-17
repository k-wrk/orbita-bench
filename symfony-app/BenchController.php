<?php

namespace App\Controller;

use PDO;
use Symfony\Bundle\FrameworkBundle\Controller\AbstractController;
use Symfony\Component\Cache\Adapter\FilesystemAdapter;
use Symfony\Component\HttpFoundation\JsonResponse;
use Symfony\Component\HttpFoundation\Request;
use Symfony\Component\HttpFoundation\Response;
use Symfony\Component\Routing\Attribute\Route;
use Symfony\Contracts\Cache\ItemInterface;

class BenchController extends AbstractController
{
    private static ?PDO $pdo = null;
    private static ?FilesystemAdapter $cache = null;

    private function db(): PDO
    {
        if (self::$pdo === null) {
            $path = $_ENV['BENCH_DB'] ?? getenv('BENCH_DB') ?: '/data/bench.db';
            $pdo = new PDO('sqlite:' . $path, null, null, [
                PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
                PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
            ]);
            $pdo->exec('PRAGMA journal_mode = WAL;');
            $pdo->exec('PRAGMA synchronous = NORMAL;');
            $pdo->exec('PRAGMA busy_timeout = 5000;');
            $pdo->exec('PRAGMA foreign_keys = ON;');
            self::$pdo = $pdo;
        }
        return self::$pdo;
    }

    private function cache(): FilesystemAdapter
    {
        if (self::$cache === null) {
            self::$cache = new FilesystemAdapter('bench', 60);
        }
        return self::$cache;
    }

    #[Route('/api/ping', methods: ['GET'])]
    public function ping(): JsonResponse
    {
        return $this->json(['ok' => true, 'stack' => 'symfony']);
    }

    #[Route('/api/users/{id}', methods: ['GET'])]
    public function user(Request $request, string $id): JsonResponse
    {
        if ($request->headers->get('X-Api-Key') !== 'bench-secret') {
            return $this->json(['error' => 'unauthorized'], 401);
        }
        if (!ctype_digit($id)) {
            return $this->json(['error' => 'invalid id'], 400);
        }
        $stmt = $this->db()->prepare('SELECT id, name, email, role FROM users WHERE id = ? LIMIT 1');
        $stmt->execute([(int) $id]);
        $row = $stmt->fetch();
        if (!$row) {
            return $this->json(['error' => 'not found'], 404);
        }
        return $this->json($row);
    }

    #[Route('/api/posts', methods: ['GET'])]
    public function posts(Request $request): JsonResponse
    {
        $page = max(1, (int) $request->query->get('page', 1));
        $limit = max(1, min(100, (int) $request->query->get('limit', 20)));
        $tag = (string) $request->query->get('tag', 'rust');
        $offset = ($page - 1) * $limit;

        $stmt = $this->db()->prepare(
            'SELECT p.id, p.title, p.tag, p.views, u.name AS author
             FROM posts p
             INNER JOIN users u ON u.id = p.user_id
             WHERE p.tag = ?
             ORDER BY p.id DESC
             LIMIT ? OFFSET ?'
        );
        $stmt->bindValue(1, $tag, PDO::PARAM_STR);
        $stmt->bindValue(2, $limit, PDO::PARAM_INT);
        $stmt->bindValue(3, $offset, PDO::PARAM_INT);
        $stmt->execute();
        $items = $stmt->fetchAll();

        return $this->json([
            'page' => $page,
            'limit' => $limit,
            'tag' => $tag,
            'count' => count($items),
            'items' => $items,
        ]);
    }

    #[Route('/api/orders', methods: ['POST'])]
    public function createOrder(Request $request): JsonResponse
    {
        $body = json_decode($request->getContent(), true);
        if (!is_array($body)) {
            return $this->json(['error' => 'invalid json'], 400);
        }

        $userId = $body['user_id'] ?? null;
        $item = $body['item'] ?? null;
        $quantity = $body['quantity'] ?? null;
        $total = $body['total'] ?? null;

        if (
            !is_int($userId) || $userId < 1 ||
            !is_string($item) || trim($item) === '' ||
            !is_int($quantity) || $quantity < 1 ||
            (!is_int($total) && !is_float($total)) || $total < 0
        ) {
            return $this->json(['error' => 'validation failed'], 422);
        }

        $db = $this->db();
        $stmt = $db->prepare(
            "INSERT INTO orders (user_id, item, quantity, total, created_at) VALUES (?, ?, ?, ?, datetime('now'))"
        );
        $stmt->execute([$userId, $item, $quantity, $total]);
        $id = (int) $db->lastInsertId();

        return $this->json(['id' => $id, 'status' => 'created'], 201);
    }

    #[Route('/api/stats', methods: ['GET'])]
    public function stats(Request $request): JsonResponse
    {
        $nocache = $request->query->get('nocache') === '1';
        $compute = function () {
            return $this->db()->query(
                'SELECT tag, COUNT(*) AS post_count, SUM(views) AS total_views, ROUND(AVG(views), 2) AS avg_views
                 FROM posts
                 GROUP BY tag
                 ORDER BY total_views DESC'
            )->fetchAll();
        };

        if ($nocache) {
            $data = $compute();
        } else {
            $data = $this->cache()->get('bench_stats', function (ItemInterface $item) use ($compute) {
                $item->expiresAfter(60);
                return $compute();
            });
        }

        return $this->json(['cached' => !$nocache, 'stats' => $data]);
    }

    #[Route('/api/hash', methods: ['POST'])]
    public function hashPayload(Request $request): JsonResponse
    {
        $body = json_decode($request->getContent(), true);
        $records = is_array($body) ? ($body['records'] ?? null) : null;
        if (!is_array($records)) {
            return $this->json(['error' => 'invalid payload'], 400);
        }

        $acc = '';
        foreach ($records as $rec) {
            $id = $rec['id'] ?? '';
            $payload = $rec['payload'] ?? '';
            $acc = hash('sha256', $acc . $id . ':' . $payload);
        }

        return $this->json(['count' => count($records), 'digest' => $acc]);
    }

    #[Route('/ssr', methods: ['GET'])]
    public function ssr(Request $request): Response
    {
        $limit = max(1, min(100, (int) $request->query->get('limit', 50)));
        $stmt = $this->db()->prepare(
            'SELECT p.id, p.title, p.tag, p.views, u.name AS author
             FROM posts p
             INNER JOIN users u ON u.id = p.user_id
             ORDER BY p.id DESC
             LIMIT ?'
        );
        $stmt->bindValue(1, $limit, PDO::PARAM_INT);
        $stmt->execute();
        $posts = $stmt->fetchAll();

        return $this->render('ssr.html.twig', [
            'title' => 'Symfony 7 SSR Benchmark',
            'total' => count($posts),
            'posts' => $posts,
        ]);
    }
}
