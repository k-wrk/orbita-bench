<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>{{ $title ?? 'Laravel SSR Benchmark' }}</title>
  <style>
    body { font-family: system-ui, sans-serif; margin: 2rem; color: #111; }
    table { border-collapse: collapse; width: 100%; }
    th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }
    .badge { background: #eef; padding: 2px 6px; border-radius: 4px; font-size: 12px; }
  </style>
</head>
<body>
  <header>
    <h1>{{ $title ?? 'Laravel SSR Benchmark' }}</h1>
  </header>
  <main>
    @yield('content')
  </main>
</body>
</html>
