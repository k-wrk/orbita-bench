<?php

namespace App\Controller;

use PDO;
use Symfony\Bundle\FrameworkBundle\Controller\AbstractController;
use Symfony\Component\HttpFoundation\JsonResponse;
use Symfony\Component\HttpFoundation\Request;
use Symfony\Component\HttpFoundation\Response;
use Symfony\Component\Routing\Attribute\Route;

/** The TechEmpower-style scenarios, on PostgreSQL. */
class TeController extends AbstractController
{
    private static ?PDO $pg = null;

    private function pg(): PDO
    {
        if (self::$pg === null) {
            $dsn = sprintf(
                'pgsql:host=%s;port=%s;dbname=%s',
                getenv('PG_HOST') ?: 'postgres',
                getenv('PG_PORT') ?: '5432',
                getenv('PG_DATABASE') ?: 'bench'
            );
            self::$pg = new PDO($dsn, getenv('PG_USER') ?: 'bench', getenv('PG_PASSWORD') ?: 'bench', [
                PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
                PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
                PDO::ATTR_PERSISTENT => true,
            ]);
        }
        return self::$pg;
    }

    private function count(Request $request): int
    {
        return max(1, min(500, (int) $request->query->get('queries', 1)));
    }

    private function world(int $id): array
    {
        $stmt = $this->pg()->prepare('SELECT randomnumber FROM world WHERE id = ?');
        $stmt->execute([$id]);
        return ['id' => $id, 'randomNumber' => (int) $stmt->fetchColumn()];
    }

    #[Route('/te/plaintext', methods: ['GET'])]
    public function plaintext(): Response
    {
        return new Response('Hello, World!', 200, ['Content-Type' => 'text/plain']);
    }

    #[Route('/te/json', methods: ['GET'])]
    public function json_message(): JsonResponse
    {
        return new JsonResponse(['message' => 'Hello, World!']);
    }

    #[Route('/te/db', methods: ['GET'])]
    public function db(): JsonResponse
    {
        return new JsonResponse($this->world(random_int(1, 10000)));
    }

    #[Route('/te/queries', methods: ['GET'])]
    public function queries(Request $request): JsonResponse
    {
        $out = [];
        for ($i = $this->count($request); $i > 0; $i--) {
            $out[] = $this->world(random_int(1, 10000));
        }
        return new JsonResponse($out);
    }

    #[Route('/te/fortunes', methods: ['GET'])]
    public function fortunes(): Response
    {
        $rows = $this->pg()->query('SELECT id, message FROM fortune')->fetchAll();
        $rows[] = ['id' => 0, 'message' => 'Additional fortune added at request time.'];
        usort($rows, fn ($a, $b) => strcmp($a['message'], $b['message']));
        return $this->render('te_fortunes.html.twig', ['fortunes' => $rows]);
    }

    #[Route('/te/updates', methods: ['GET'])]
    public function updates(Request $request): JsonResponse
    {
        $out = [];
        $update = $this->pg()->prepare('UPDATE world SET randomnumber = ? WHERE id = ?');
        for ($i = $this->count($request); $i > 0; $i--) {
            $w = $this->world(random_int(1, 10000));
            $w['randomNumber'] = random_int(1, 10000);
            $update->execute([$w['randomNumber'], $w['id']]);
            $out[] = $w;
        }
        return new JsonResponse($out);
    }
}
