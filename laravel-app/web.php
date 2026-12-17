<?php

use App\Http\Controllers\BenchController;
use Illuminate\Support\Facades\Route;

Route::withoutMiddleware(['web'])->group(function () {
    Route::get('/api/ping', [BenchController::class, 'ping']);
    Route::get('/api/users/{id}', [BenchController::class, 'user']);
    Route::get('/api/posts', [BenchController::class, 'posts']);
    Route::post('/api/orders', [BenchController::class, 'createOrder']);
    Route::get('/api/stats', [BenchController::class, 'stats']);
    Route::post('/api/hash', [BenchController::class, 'hash']);
    Route::get('/te/plaintext', [BenchController::class, 'tePlaintext']);
    Route::get('/te/json', [BenchController::class, 'teJson']);
    Route::get('/te/db', [BenchController::class, 'teDb']);
    Route::get('/te/queries', [BenchController::class, 'teQueries']);
    Route::get('/te/fortunes', [BenchController::class, 'teFortunes']);
    Route::get('/te/updates', [BenchController::class, 'teUpdates']);
});

Route::get('/ssr', [BenchController::class, 'ssr']);
