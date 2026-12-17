<?php

namespace App\Providers;

use Illuminate\Support\Facades\DB;
use Illuminate\Support\ServiceProvider;

class AppServiceProvider extends ServiceProvider
{
    public function register(): void
    {
    }

    public function boot(): void
    {
        // The TechEmpower-style scenarios run on PostgreSQL, next to the SQLite connection of the others.
        config(['database.connections.pg_te' => [
            'driver' => 'pgsql',
            'host' => getenv('PG_HOST') ?: 'postgres',
            'port' => getenv('PG_PORT') ?: '5432',
            'database' => getenv('PG_DATABASE') ?: 'bench',
            'username' => getenv('PG_USER') ?: 'bench',
            'password' => getenv('PG_PASSWORD') ?: 'bench',
            'charset' => 'utf8',
            'prefix' => '',
            'schema' => 'public',
            'sslmode' => 'prefer',
        ]]);
        if (config('database.default') === 'sqlite') {
            try {
                DB::statement('PRAGMA journal_mode = WAL;');
                DB::statement('PRAGMA synchronous = NORMAL;');
                DB::statement('PRAGMA busy_timeout = 5000;');
                DB::statement('PRAGMA foreign_keys = ON;');
            } catch (\Throwable $e) {
                // Ignored during build/artisan commands before DB exists
            }
        }
    }
}
